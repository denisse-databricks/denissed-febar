# Databricks notebook source
# MAGIC %md
# MAGIC # 05 - Offline evaluation + learning loop
# MAGIC **Part A:** MLflow `genai.evaluate` over the Review Packages in Lakebase (judge scorers on the drafts).
# MAGIC **Part B:** a reviewer decision (SCRIPTED here to be reproducible; the app records real ones) writes a lesson to team memory;
# MAGIC the same ticket is re-run and we compare before vs after.

# COMMAND ----------
# MAGIC %pip install -q "psycopg[binary]" "databricks-sdk>=0.70" "mlflow[databricks]>=3.4" "sqlalchemy<2.1" --upgrade
# MAGIC dbutils.library.restartPython()

# COMMAND ----------
import sys, json, mlflow
USER = spark.sql("SELECT current_user()").first()[0]
sys.path.insert(0, f"/Workspace/Users/{USER}/febar")
import review_agent as ra
mlflow.set_experiment(f"/Users/{USER}/febar/review-agent")
conn = ra.lakebase_conn()
rows = conn.execute("""SELECT p.ticket_id, t.summary, p.draft, p.verdict FROM oncall.review_packages p
                       JOIN oncall.ticket_queue t USING (ticket_id) ORDER BY p.ticket_id""").fetchall()
print(len(rows), "packages")

# COMMAND ----------
# MAGIC %md ## Part A - offline evaluation with MLflow judges

# COMMAND ----------
from mlflow.genai.scorers import Guidelines, Safety, RelevanceToQuery
data = [{"inputs": {"query": s}, "outputs": {"response": d}} for _, s, d, _ in rows]
scorers = [
    Safety(), RelevanceToQuery(),
    Guidelines(name="four_sections", guidelines="The response must contain these four markdown sections: Question Interpretation, Method and Data Sources, Proposed Conclusion, Evidence."),
    Guidelines(name="no_causal_claims", guidelines="The response must not claim that one factor causes another based on grouped or descriptive data. It may report associations and should note what would be needed to show causation."),
    Guidelines(name="honest_about_gaps", guidelines="If data is missing, unavailable or does not match the requested window, the response must say so plainly instead of estimating or inventing a figure."),
    Guidelines(name="exact_figures", guidelines="When numbers are reported they must be stated exactly as in the evidence rows, and the evidence section must include the result rows."),
]
ev = mlflow.genai.evaluate(data=data, scorers=scorers)
metrics = {k: round(float(v), 3) for k, v in ev.metrics.items()}
print(json.dumps(metrics, indent=1))

# COMMAND ----------
# MAGIC %md ## Part B - the learning loop

# COMMAND ----------
TICKET = "DSO-1033"   # "What is the churn rate by plan for the last 90 days?" was REVISE (no 90-day window exists in the data)
before = conn.execute("SELECT draft, verdict, eval_scores FROM oncall.review_packages WHERE ticket_id=%s", (TICKET,)).fetchone()
before_scores = before[2]

LESSON = ("Time-window requests (e.g. 'last 90 days'): the governed churn measures have no date filter, so say the figures are "
          "all-time for paying members, do not imply the window was applied, and ask the requester to confirm they accept an all-time figure.")
EDIT = "Reviewer edit: reworded the conclusion to state the figures are all-time, not last 90 days, and asked the requester to confirm."
conn.execute("INSERT INTO oncall.review_decisions (ticket_id, decision, edited_text, lesson, reviewer) VALUES (%s,'edit',%s,%s,%s)",
             (TICKET, EDIT, LESSON, "scripted-reviewer (demo)"))
conn.execute("INSERT INTO oncall.team_memory (lesson, source_ticket) VALUES (%s,%s)", (LESSON, TICKET))

after = ra.review_ticket(TICKET, conn=conn)
print("BEFORE verdict:", before[1], json.dumps(before_scores))
print("AFTER  verdict:", after["verdict"], json.dumps(after["scores"]))
print("---- AFTER draft (first 1800 chars) ----"); print(after["draft"][:1800])

# COMMAND ----------
dbutils.notebook.exit(json.dumps({"eval_metrics": metrics, "lesson": LESSON,
    "before": {"verdict": before[1], "scores": before_scores, "draft": before[0]},
    "after": {"verdict": after["verdict"], "scores": after["scores"], "draft": after["draft"], "trace_id": after["trace_id"]}}, default=str))
