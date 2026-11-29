# Databricks notebook source
# MAGIC %md
# MAGIC # 05 - Sync review outcomes from Lakebase to Delta
# MAGIC Closes the loop: operational rows (drafts, independent review, human decisions) become `gold.agent_review_outcomes`,
# MAGIC a governed table the Genie Agent can query ("how often are drafts accepted as-is?"). Reviewer identity is reduced to a type, not stored.

# COMMAND ----------
# MAGIC %pip install -q "psycopg[binary]" "databricks-sdk>=0.70" --upgrade
# MAGIC dbutils.library.restartPython()

# COMMAND ----------
import json, pandas as pd, psycopg
from databricks.sdk import WorkspaceClient
EP, TABLE = "projects/dsoncall-febar/branches/production/endpoints/primary", "denisse_febar.gold.agent_review_outcomes"
w = WorkspaceClient()
tok = w.postgres.generate_database_credential(endpoint=EP).token
with psycopg.connect(host=w.postgres.get_endpoint(name=EP).status.hosts.host, dbname="databricks_postgres",
                     user=w.current_user.me().user_name, password=tok, sslmode="require") as c:
    cur = c.execute("""
      SELECT p.ticket_id, t.requester_role, t.summary AS question, p.verdict AS ai_verdict,
             (p.eval_scores->>'correctness')::int AS correctness, (p.eval_scores->>'grounding')::int AS grounding,
             (p.eval_scores->>'completeness')::int AS completeness, (p.eval_scores->>'causal_discipline')::int AS causal_discipline,
             p.draft_model, p.eval_model, p.latency_s::float AS latency_s, p.created_at AS drafted_at,
             d.decision AS human_decision, d.lesson, d.decided_at,
             CASE WHEN d.reviewer LIKE 'scripted%%' THEN 'scripted demo' WHEN d.reviewer IS NULL THEN NULL ELSE 'human' END AS reviewer_type
      FROM oncall.review_packages p JOIN oncall.ticket_queue t USING (ticket_id)
      LEFT JOIN LATERAL (SELECT * FROM oncall.review_decisions x WHERE x.ticket_id = p.ticket_id ORDER BY decided_at DESC LIMIT 1) d ON true""")
    df = pd.DataFrame(cur.fetchall(), columns=[x.name for x in cur.description])
for col in ("drafted_at", "decided_at"):
    df[col] = pd.to_datetime(df[col], utc=True).dt.tz_localize(None)
df["accepted_as_is"] = df["human_decision"].eq("accept")
df["decided"] = df["human_decision"].notna()
spark.createDataFrame(df.astype(object).where(df.notna(), None)).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(TABLE)
spark.sql(f"COMMENT ON TABLE {TABLE} IS 'One row per drafted Review Package with the independent AI verdict and scores and the latest human decision. Synced from Lakebase. human_decision is accept, edit or reject; NULL means not yet reviewed by a person. reviewer_type scripted demo rows are test data.'")
spark.sql(f"COMMENT ON COLUMN {TABLE}.accepted_as_is IS 'TRUE when the human accepted the draft without rework'")
spark.sql(f"COMMENT ON COLUMN {TABLE}.ai_verdict IS 'Independent reviewer model verdict: APPROVE, REVISE or REJECT'")
out = {"rows": len(df), "decided": int(df["decided"].sum()), "accepted_as_is": int(df["accepted_as_is"].sum()),
       "ai_verdicts": df["ai_verdict"].value_counts().to_dict()}
print(json.dumps(out)); dbutils.notebook.exit(json.dumps(out))
