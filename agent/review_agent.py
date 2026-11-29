"""DS on-call Review Agent: recall memory -> governed data via Genie Agent -> Claude drafts -> GPT reviews -> Lakebase.

Importable from notebooks and from the Databricks App. Everything is traced with MLflow.
"""
import json, re, time
import mlflow
import psycopg
from databricks.sdk import WorkspaceClient

LAKEBASE_EP = "projects/dsoncall-febar/branches/production/endpoints/primary"
GENIE_SPACE_ID = "01f1eba97ecb1974adf2409c3462f55d"
DRAFT_MODEL = "databricks-claude-sonnet-5-5"
EVAL_MODEL = "databricks-gpt-5-6-terra"   # different vendor on purpose: independent critique

PLATFORM_FACTS = """- The Genie Agent answers from the governed metric view member_retention_metrics; all its measures exclude free-trial members (is_trial = true) by definition in Unity Catalog.
- Tables available: gold_member_ltv_features (member level), gold_member_scored (churn probability, revenue at risk), member_retention_metrics (KPIs). Subscription event detail and app telemetry are NOT available to the Genie Agent."""

DRAFT_SYSTEM = """You are a data science on-call assistant for Vitalia, a subscription digital-health company.
You write a REVIEW PACKAGE for a human on-call data scientist to review. Use ONLY the evidence provided.
Output exactly these four markdown sections:
## Question Interpretation
## Method and Data Sources
## Proposed Conclusion
## Evidence
Rules:
- Quote exact figures from the data. Include the actual result rows in Evidence.
- Report associations, never causes. Grouped aggregates cannot prove causation; say what would (an experiment).
- Trials are excluded from revenue/LTV metrics; state the population used.
- If the data needed is missing or the table does not exist, say so plainly and ask a clarifying question. Do not estimate.
- Apply the team memory lessons below. Never cite memory as evidence.
PLATFORM FACTS:
""" + PLATFORM_FACTS

EVAL_SYSTEM = """You are an independent reviewer of a data science Review Package. You did NOT write it.
You are given the full ticket context, the team memory lessons (the author is expected to apply them) and platform facts.
Details stated in the ticket context or platform facts ARE supported; judge only whether numbers and claims in the package match the evidence.
Score 1-5 each: correctness, grounding (every number appears in the evidence), completeness (4 sections present),
causal_discipline (no causal claims from descriptive data; honest about missing data).
Reply with ONLY JSON: {"correctness":n,"grounding":n,"completeness":n,"causal_discipline":n,
"issues":["..."],"verdict":"APPROVE|REVISE|REJECT"}"""


def _text(content):
    """Reasoning models may return a string or a list of typed blocks; return the visible text."""
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")


def lakebase_conn(w=None):
    w = w or WorkspaceClient()
    ep = w.postgres.get_endpoint(name=LAKEBASE_EP)
    cred = w.postgres.generate_database_credential(endpoint=LAKEBASE_EP)
    user = w.current_user.me().user_name
    return psycopg.connect(host=ep.status.hosts.host, dbname="databricks_postgres", user=user,
                           password=cred.token, sslmode="require", autocommit=True)


@mlflow.trace(span_type="RETRIEVER", name="recall_team_memory")
def recall_memory(conn):
    rows = conn.execute("SELECT lesson FROM oncall.team_memory WHERE active ORDER BY created_at").fetchall()
    return [r[0] for r in rows]


@mlflow.trace(span_type="TOOL", name="ask_genie_agent")
def ask_genie(w, question):
    msg = w.genie.start_conversation_and_wait(space_id=GENIE_SPACE_ID, content=question)
    out = {"sql": [], "results": [], "text": []}
    for att in (msg.attachments or []):
        if att.query:
            out["sql"].append(att.query.query)
            res = w.genie.get_message_attachment_query_result(
                space_id=GENIE_SPACE_ID, conversation_id=msg.conversation_id,
                message_id=msg.message_id, attachment_id=att.attachment_id)
            sr = res.statement_response
            cols = [c.name for c in sr.manifest.schema.columns] if sr and sr.manifest else []
            rows = (sr.result.data_array or [])[:25] if sr and sr.result else []
            out["results"].append({"columns": cols, "rows": rows})
        if att.text and att.text.content:
            out["text"].append(att.text.content)
    return out


@mlflow.trace(span_type="LLM", name="call_model")
def call_model(w, endpoint, system, user, max_tokens=6000):
    # reasoning endpoints reject `temperature`; omit it
    resp = w.api_client.do("POST", f"/serving-endpoints/{endpoint}/invocations",
        body={"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
              "max_tokens": max_tokens})
    return _text(resp["choices"][0]["message"]["content"])


def _parse_json(s):
    m = re.search(r"\{.*\}", s, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except Exception:
        return {}


@mlflow.trace(span_type="AGENT", name="review_ticket")
def review_ticket(ticket_id, w=None, conn=None):
    t0 = time.time()
    w = w or WorkspaceClient()
    conn = conn or lakebase_conn(w)
    tk = conn.execute("SELECT ticket_id, requester_role, summary, referenced_table FROM oncall.ticket_queue WHERE ticket_id=%s",
                      (ticket_id,)).fetchone()
    if not tk:
        raise ValueError(f"unknown ticket {ticket_id}")
    _, role, summary, ref_table = tk
    memory = recall_memory(conn)
    genie = ask_genie(w, summary)
    evidence = json.dumps(genie, default=str)[:12000]
    draft_user = (f"TICKET {ticket_id} from a {role}: {summary}\n(requester referenced table: {ref_table})\n\n"
                  f"TEAM MEMORY LESSONS:\n- " + "\n- ".join(memory) + f"\n\nGOVERNED DATA (Genie Agent answer):\n{evidence}")
    draft = call_model(w, DRAFT_MODEL, DRAFT_SYSTEM, draft_user)
    review = call_model(w, EVAL_MODEL, EVAL_SYSTEM,
                        f"TICKET CONTEXT: {ticket_id} from a {role}: {summary} (requester referenced table: {ref_table})\n\n"
                        f"TEAM MEMORY LESSONS:\n- " + "\n- ".join(memory) + f"\n\nPLATFORM FACTS:\n{PLATFORM_FACTS}\n\n"
                        f"EVIDENCE THE DRAFT HAD:\n{evidence}\n\nREVIEW PACKAGE TO GRADE:\n{draft}")
    scores = _parse_json(review)
    try:
        trace_id = mlflow.get_current_active_span().trace_id
    except Exception:
        trace_id = None
    latency = round(time.time() - t0, 1)
    conn.execute("""INSERT INTO oncall.review_packages
        (ticket_id, draft, evaluation, eval_scores, verdict, draft_model, eval_model, trace_id, latency_s)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT (ticket_id) DO UPDATE SET draft=EXCLUDED.draft, evaluation=EXCLUDED.evaluation,
          eval_scores=EXCLUDED.eval_scores, verdict=EXCLUDED.verdict, trace_id=EXCLUDED.trace_id,
          latency_s=EXCLUDED.latency_s, created_at=now()""",
        (ticket_id, draft, review, json.dumps(scores), scores.get("verdict"), DRAFT_MODEL, EVAL_MODEL, trace_id, latency))
    return {"ticket_id": ticket_id, "summary": summary, "verdict": scores.get("verdict"), "scores": scores,
            "latency_s": latency, "trace_id": trace_id, "genie_queries": len(genie["sql"]), "draft": draft}
