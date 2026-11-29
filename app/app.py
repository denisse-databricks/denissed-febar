"""Vitalia DS On-Call Review app (Streamlit). Ticket queue -> agent draft -> independent review -> human decision -> memory."""
import os, time, json
import pandas as pd
import streamlit as st
import mlflow
from databricks.sdk import WorkspaceClient
from databricks.sdk.core import Config
from databricks import sql as dbsql
import review_agent as ra

st.set_page_config(page_title="DS On-Call Review", page_icon="🩺", layout="wide")
BASELINE_H, REVIEW_H = 3.5, 1.0   # assumptions shown in the deck: hours per ticket without / with the agent

mlflow.set_tracking_uri("databricks")
if os.getenv("MLFLOW_EXPERIMENT_ID"):
    mlflow.set_experiment(experiment_id=os.environ["MLFLOW_EXPERIMENT_ID"])


@st.cache_resource
def get_w():
    return WorkspaceClient()


@st.cache_resource(ttl=2400)  # Lakebase OAuth tokens are short-lived: reconnect before they expire
def get_conn():
    return ra.lakebase_conn(get_w())


def q(sql_text, params=None):
    cur = get_conn().execute(sql_text, params)
    cols = [d.name for d in cur.description] if cur.description else []
    return pd.DataFrame(cur.fetchall(), columns=cols) if cols else None


@st.cache_data(ttl=300)
def lakehouse(sql_text):
    cfg = Config()
    with dbsql.connect(server_hostname=cfg.host, http_path=f"/sql/1.0/warehouses/{os.environ['DATABRICKS_WAREHOUSE_ID']}",
                       credentials_provider=lambda: cfg.authenticate) as c, c.cursor() as cur:
        cur.execute(sql_text)
        return cur.fetchall_arrow().to_pandas()


reviewer = (st.context.headers.get("x-forwarded-email") if hasattr(st, "context") else None) or "on-call-ds"

st.title("🩺 DS On-Call Review")
st.caption("Vitalia (synthetic data). The agent drafts; a different model reviews; a human decides. Every decision teaches the next draft.")

tab_q, tab_mem, tab_imp = st.tabs(["Ticket queue", "Team memory", "Business impact"])

# ------------------------------------------------------------------ queue
with tab_q:
    tickets = q("""SELECT t.ticket_id, t.priority, t.requester_role, t.summary, t.status,
                          p.verdict, d.decision
                   FROM oncall.ticket_queue t
                   LEFT JOIN oncall.review_packages p USING (ticket_id)
                   LEFT JOIN LATERAL (SELECT decision FROM oncall.review_decisions x WHERE x.ticket_id=t.ticket_id
                                      ORDER BY decided_at DESC LIMIT 1) d ON true
                   ORDER BY (p.verdict IS NULL), t.priority, t.ticket_id""")
    left, right = st.columns([2, 3])
    with left:
        only_open = st.toggle("Only tickets without a decision", value=True)
        view = tickets[tickets["decision"].isna()] if only_open else tickets
        st.dataframe(view.rename(columns={"requester_role": "from", "verdict": "AI review"}),
                     use_container_width=True, hide_index=True, height=520)
        tid = st.selectbox("Open ticket", view["ticket_id"].tolist())
    with right:
        if tid:
            row = tickets[tickets["ticket_id"] == tid].iloc[0]
            st.subheader(f"{tid} · {row['priority']} · from {row['requester_role']}")
            st.write(f"**{row['summary']}**")
            pkg = q("SELECT * FROM oncall.review_packages WHERE ticket_id=%s", (tid,))
            if st.button("⚡ Generate Review Package" if pkg.empty else "↻ Regenerate", type="primary"):
                with st.spinner("Recalling memory → asking governed data → drafting → independent review…"):
                    ra.review_ticket(tid, w=get_w(), conn=get_conn())
                st.rerun()
            if not pkg.empty:
                p = pkg.iloc[0]
                sc = p["eval_scores"] if isinstance(p["eval_scores"], dict) else json.loads(p["eval_scores"] or "{}")
                c = st.columns(5)
                c[0].metric("AI verdict", p["verdict"] or "-")
                for i, k in enumerate(["correctness", "grounding", "completeness", "causal_discipline"]):
                    c[i + 1].metric(k.replace("_", " "), f"{sc.get(k, '-')}/5")
                st.caption(f"Drafted by {p['draft_model']} · reviewed independently by {p['eval_model']} · {p['latency_s']} s")
                with st.expander("Independent reviewer concerns", expanded=bool(sc.get("issues"))):
                    for i in sc.get("issues", []) or ["none"]:
                        st.write("• " + i)
                st.markdown(p["draft"])
                st.divider()
                st.markdown("#### Your decision")
                decision = st.radio("Decision", ["accept", "edit", "reject"], horizontal=True)
                edited = st.text_area("Final answer to send", value=p["draft"], height=180) if decision == "edit" else None
                lesson = st.text_input("Lesson for the team (saved to memory; the next draft will apply it)",
                                       placeholder="e.g. Always label rounded percentages or use exact figures")
                if st.button("Submit decision"):
                    if decision != "accept" and not lesson:
                        st.error("Add a short lesson so the agent improves from this edit/rejection.")
                    else:
                        q("INSERT INTO oncall.review_decisions (ticket_id, decision, edited_text, lesson, reviewer) VALUES (%s,%s,%s,%s,%s)",
                          (tid, decision, edited, lesson or None, reviewer))
                        if lesson:
                            q("INSERT INTO oncall.team_memory (lesson, source_ticket) VALUES (%s,%s)", (lesson, tid))
                        q("UPDATE oncall.ticket_queue SET status=%s WHERE ticket_id=%s",
                          ("resolved" if decision != "reject" else "needs_work", tid))
                        st.success("Saved. Decision recorded in Lakebase" + (" and lesson added to team memory." if lesson else "."))
                        time.sleep(1); st.rerun()

# ------------------------------------------------------------------ memory
with tab_mem:
    st.write("Lessons the agent recalls before every draft. They come from reviewer decisions, so the team's knowledge survives the weekly rotation.")
    mem = q("SELECT id, lesson, source_ticket, active, created_at FROM oncall.team_memory ORDER BY created_at DESC")
    st.dataframe(mem, use_container_width=True, hide_index=True)
    with st.form("add_lesson"):
        new = st.text_input("Add a lesson manually")
        if st.form_submit_button("Add") and new:
            q("INSERT INTO oncall.team_memory (lesson) VALUES (%s)", (new,)); st.rerun()

# ------------------------------------------------------------------ impact
with tab_imp:
    d = q("SELECT decision, count(*) n FROM oncall.review_decisions GROUP BY 1")
    n = int(d["n"].sum()) if d is not None and not d.empty else 0
    acc = int(d.loc[d["decision"] == "accept", "n"].sum()) if n else 0
    pk = q("SELECT count(*) n, percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_s) med FROM oncall.review_packages")
    k = st.columns(4)
    k[0].metric("Drafts generated", int(pk.iloc[0]["n"]))
    k[1].metric("Median time to first draft", f"{float(pk.iloc[0]['med'] or 0):.0f} s")
    k[2].metric("Accepted without rework", f"{(acc / n * 100):.0f}%" if n else "n/a", help="MEASURED from reviewer decisions")
    k[3].metric("DS hours freed (modeled)", f"{n * (BASELINE_H - REVIEW_H):.1f} h",
                help=f"Assumption: {BASELINE_H} h per ticket today vs {REVIEW_H} h to review a draft. Reviewed tickets x {BASELINE_H - REVIEW_H} h.")
    st.caption("Decisions and hours come from Lakebase. Time-to-draft is measured; hours freed uses the stated assumption.")
    st.markdown("#### What the tickets are about: governed metrics from the lakehouse")
    c1, c2 = st.columns(2)
    try:
        c1.write("Churn rate by plan (trials excluded)")
        c1.bar_chart(lakehouse("SELECT `Plan` AS plan, ROUND(MEASURE(`Churn Rate`),3) AS churn_rate FROM denisse_febar.gold.member_retention_metrics GROUP BY ALL").set_index("plan"))
        c2.write("Annualized revenue at risk by region (USD)")
        c2.bar_chart(lakehouse("SELECT `Region` AS region, ROUND(MEASURE(`Revenue At Risk`),0) AS revenue_at_risk FROM denisse_febar.gold.member_retention_metrics GROUP BY ALL").set_index("region"))
    except Exception as e:
        st.warning(f"Lakehouse metrics unavailable: {str(e)[:200]}")
    try:  # PHI control check: what this app's own identity sees for member identifiers
        ids = lakehouse("SELECT member_id FROM denisse_febar.gold.gold_member_scored ORDER BY member_id LIMIT 3")["member_id"].tolist()
        print("PHI check: member_id sample as the app identity:", ids, flush=True)
        st.caption("Data protection: member identifiers as this app sees them (column mask): " + ", ".join(ids))
    except Exception as e:
        print("PHI check failed:", str(e)[:200], flush=True)
