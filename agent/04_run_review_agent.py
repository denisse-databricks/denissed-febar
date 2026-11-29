# Databricks notebook source
# MAGIC %md
# MAGIC # 04 - Run the Review Agent on a representative set of tickets
# MAGIC One ticket of each kind: plain metric, risk question, a causal trap, a region question and two the data cannot answer.

# COMMAND ----------
# MAGIC %pip install -q "psycopg[binary]" "databricks-sdk>=0.70" "mlflow-skinny>=3.4" --upgrade
# MAGIC dbutils.library.restartPython()

# COMMAND ----------
import sys, json, mlflow
USER = spark.sql("SELECT current_user()").first()[0]
sys.path.insert(0, f"/Workspace/Users/{USER}/febar")
import review_agent as ra
mlflow.set_experiment(f"/Users/{USER}/febar/review-agent")

conn = ra.lakebase_conn()
PICKS = ["What is the churn rate by plan%", "How many members are at high churn risk in EMEA%",
         "Does paid social cause higher churn%", "Which region has the biggest revenue at risk%",
         "What is the mobile app crash rate%", "How many payment failures occurred%"]
ids = []
for p in PICKS:
    r = conn.execute("SELECT ticket_id FROM oncall.ticket_queue WHERE summary LIKE %s ORDER BY ticket_id LIMIT 1", (p,)).fetchone()
    if r: ids.append(r[0])
print("tickets:", ids)

# COMMAND ----------
results = []
for tid in ids:
    try:
        r = ra.review_ticket(tid, conn=conn)
        results.append(r)
        print(f"{tid} | {r['verdict']} | {r['scores'].get('correctness')}/{r['scores'].get('grounding')}/"
              f"{r['scores'].get('completeness')}/{r['scores'].get('causal_discipline')} | {r['latency_s']}s | {r['summary'][:60]}")
    except Exception as e:
        print(tid, "ERROR", str(e)[:300])

# COMMAND ----------
for r in results:
    print("=" * 100); print(r["ticket_id"], "-", r["summary"]); print(r["draft"][:2500])
    print("--- INDEPENDENT REVIEW:", json.dumps(r["scores"]))
dbutils.notebook.exit(json.dumps(results))
