# Databricks notebook source
# MAGIC %md
# MAGIC # App smoke test
# MAGIC Runs the app's exact Lakebase queries, checks the app service principal's privileges, and shows the latest app-written rows.
# MAGIC Writes are tested inside a transaction that is rolled back.

# COMMAND ----------
# MAGIC %pip install -q "psycopg[binary]" "databricks-sdk>=0.70" --upgrade
# MAGIC dbutils.library.restartPython()

# COMMAND ----------
import json, psycopg
from databricks.sdk import WorkspaceClient
EP = "projects/dsoncall-febar/branches/production/endpoints/primary"
APP_ROLE = "2951bc3a-ebc5-4d15-a944-fcec54721811"
w = WorkspaceClient(); host = w.postgres.get_endpoint(name=EP).status.hosts.host
tok = w.postgres.generate_database_credential(endpoint=EP).token
c = psycopg.connect(host=host, dbname="databricks_postgres", user=w.current_user.me().user_name, password=tok, sslmode="require", autocommit=True)
results = {}

# COMMAND ----------
# 1) the app's read queries
results["queue_rows"] = len(c.execute("""SELECT t.ticket_id, t.priority, t.requester_role, t.summary, t.status, p.verdict, d.decision
    FROM oncall.ticket_queue t LEFT JOIN oncall.review_packages p USING (ticket_id)
    LEFT JOIN LATERAL (SELECT decision FROM oncall.review_decisions x WHERE x.ticket_id=t.ticket_id ORDER BY decided_at DESC LIMIT 1) d ON true
    ORDER BY (p.verdict IS NULL), t.priority, t.ticket_id""").fetchall())
results["memory_rows"] = len(c.execute("SELECT id, lesson, source_ticket, active, created_at FROM oncall.team_memory ORDER BY created_at DESC").fetchall())
results["impact_query"] = c.execute("SELECT count(*), percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_s) FROM oncall.review_packages").fetchone()
results["decision_mix"] = dict(c.execute("SELECT decision, count(*) FROM oncall.review_decisions GROUP BY 1").fetchall())

# COMMAND ----------
# 2) service principal privileges on every table and sequence the app touches
need = {"ticket_queue": ["SELECT", "UPDATE"], "review_packages": ["SELECT", "INSERT", "UPDATE"],
        "review_decisions": ["SELECT", "INSERT"], "team_memory": ["SELECT", "INSERT"]}
priv = {}
for t, ps in need.items():
    priv[t] = {p: c.execute("SELECT has_table_privilege(%s, %s, %s)", (APP_ROLE, f"oncall.{t}", p)).fetchone()[0] for p in ps}
priv["sequences"] = {s: c.execute("SELECT has_sequence_privilege(%s, %s, 'USAGE')", (APP_ROLE, f"oncall.{s}")).fetchone()[0]
                     for s in ["review_decisions_id_seq", "team_memory_id_seq"]}
results["sp_privileges"] = priv
results["sp_missing"] = [f"{t}.{p}" for t, d in priv.items() for p, ok in d.items() if not ok]

# COMMAND ----------
# 3) write path (decision + lesson + status update) inside a rolled-back transaction
with psycopg.connect(host=host, dbname="databricks_postgres", user=w.current_user.me().user_name, password=tok, sslmode="require") as tx:
    tid = tx.execute("SELECT ticket_id FROM oncall.ticket_queue LIMIT 1").fetchone()[0]
    tx.execute("INSERT INTO oncall.review_decisions (ticket_id, decision, lesson, reviewer) VALUES (%s,'accept','smoke test',%s)", (tid, "smoke"))
    tx.execute("INSERT INTO oncall.team_memory (lesson, source_ticket) VALUES ('smoke test', %s)", (tid,))
    tx.execute("UPDATE oncall.ticket_queue SET status='resolved' WHERE ticket_id=%s", (tid,))
    tx.rollback()
results["write_path"] = "ok (rolled back)"

# COMMAND ----------
# 4) what the app has actually written: newest packages and decisions
results["latest_packages"] = [list(map(str, r)) for r in c.execute("SELECT ticket_id, verdict, latency_s, created_at, (trace_id IS NOT NULL) AS traced FROM oncall.review_packages ORDER BY created_at DESC LIMIT 5").fetchall()]
results["latest_decisions"] = [list(map(str, r)) for r in c.execute("SELECT ticket_id, decision, reviewer, decided_at FROM oncall.review_decisions ORDER BY decided_at DESC LIMIT 5").fetchall()]
print(json.dumps(results, indent=1, default=str))
dbutils.notebook.exit(json.dumps(results, default=str))
