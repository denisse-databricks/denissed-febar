# Databricks notebook source
# MAGIC %md
# MAGIC # 03 - Lakebase operational layer
# MAGIC Tables the on-call app reads/writes with low latency: ticket queue, review packages, reviewer decisions, team memory.
# MAGIC The queue is loaded from the governed gold table; decisions flow back to Delta for KPIs and evals.

# COMMAND ----------
# MAGIC %pip install -q "psycopg[binary]" "databricks-sdk>=0.70" --upgrade
# MAGIC dbutils.library.restartPython()

# COMMAND ----------
import json, psycopg
from databricks.sdk import WorkspaceClient

EP = "projects/dsoncall-febar/branches/production/endpoints/primary"
w = WorkspaceClient()
ep = w.postgres.get_endpoint(name=EP)
host = ep.status.hosts.host
cred = w.postgres.generate_database_credential(endpoint=EP)
user = w.current_user.me().user_name

def conn():
    return psycopg.connect(host=host, dbname="databricks_postgres", user=user, password=cred.token, sslmode="require", autocommit=True)

DDL = """
CREATE SCHEMA IF NOT EXISTS oncall;
CREATE TABLE IF NOT EXISTS oncall.ticket_queue (
  ticket_id text PRIMARY KEY, created_at timestamptz, requester_role text, summary text,
  priority text, referenced_table text, status text DEFAULT 'open', assigned_to text);
CREATE TABLE IF NOT EXISTS oncall.review_packages (
  ticket_id text PRIMARY KEY REFERENCES oncall.ticket_queue(ticket_id),
  draft text, evaluation text, eval_scores jsonb, verdict text,
  draft_model text, eval_model text, trace_id text, latency_s numeric, created_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS oncall.review_decisions (
  id bigserial PRIMARY KEY, ticket_id text REFERENCES oncall.ticket_queue(ticket_id),
  decision text CHECK (decision IN ('accept','edit','reject')), edited_text text,
  lesson text, reviewer text, decided_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS oncall.team_memory (
  id bigserial PRIMARY KEY, lesson text NOT NULL, source_ticket text, active boolean DEFAULT true,
  created_at timestamptz DEFAULT now());
"""
SEED = [
 "Exclude trial members (is_trial = true) from every revenue, LTV and ARPU metric; their revenue is zero by design.",
 "Report associations, never causes. Grouped aggregates cannot support a causal claim; say what experiment would.",
 "For churn rate, high-risk counts and revenue at risk use the governed metric view denisse_febar.gold.member_retention_metrics (built on gold_member_scored); use gold_member_ltv_features for tenure, engagement and per-member detail.",
 "Give exact figures from the query result, not rounded ranges, and include the result rows in the Evidence section.",
 "If a requested table or column does not exist, say so and ask a clarifying question instead of estimating.",
]
with conn() as c:
    c.execute(DDL)
    c.execute("DELETE FROM oncall.team_memory WHERE source_ticket IS NULL")
    for s in SEED:
        c.execute("INSERT INTO oncall.team_memory (lesson) VALUES (%s)", (s,))

# COMMAND ----------
# Load the governed gold queue into Lakebase (upsert keeps reviewer-set status)
rows = spark.table("denisse_febar.gold.gold_ticket_queue").collect()
with conn() as c:
    for r in rows:
        c.execute("""INSERT INTO oncall.ticket_queue (ticket_id, created_at, requester_role, summary, priority, referenced_table, status)
                     VALUES (%s,%s,%s,%s,%s,%s,%s)
                     ON CONFLICT (ticket_id) DO UPDATE SET summary=EXCLUDED.summary, priority=EXCLUDED.priority""",
                  (r.ticket_id, r.created_at, r.requester_role, r.summary, r.priority, r.referenced_table, r.status))
    out = {t: c.execute(f"SELECT count(*) FROM oncall.{t}").fetchone()[0]
           for t in ["ticket_queue", "review_packages", "review_decisions", "team_memory"]}
print(out)
dbutils.notebook.exit(json.dumps({"host": host, "rows": out}))
