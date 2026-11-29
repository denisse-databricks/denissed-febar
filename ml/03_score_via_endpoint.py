# Databricks notebook source
# MAGIC %md
# MAGIC # 03 - Score every member through the model serving endpoint
# MAGIC Batch inference against `febar-churn-model`. Writes `gold_member_scored` (churn probability, risk band, annualized revenue at risk),
# MAGIC which the governed metric view, the Genie Agent and the review agent all read. Trial members carry zero revenue at risk.

# COMMAND ----------
import json, time
import numpy as np, pandas as pd
from databricks.sdk import WorkspaceClient

CATALOG, ENDPOINT = "denisse_febar", "febar-churn-model"
FEATURES = ["plan", "region", "acquisition_channel", "tenure_months", "engagement_score", "payment_failures", "renewals"]
w = WorkspaceClient()
version = w.serving_endpoints.get(ENDPOINT).config.served_entities[0].entity_version
df = spark.table(f"{CATALOG}.gold.gold_member_ltv_features").toPandas()
print(f"{len(df)} members, endpoint {ENDPOINT} serving model version {version}")

# COMMAND ----------
probs, t0, BATCH = [], time.time(), 500
for i in range(0, len(df), BATCH):
    recs = df.iloc[i:i + BATCH][FEATURES].to_dict("records")
    resp = w.serving_endpoints.query(ENDPOINT, dataframe_records=recs)
    probs += [p[1] for p in resp.predictions]          # [P(retained), P(churn)] -> P(churn)
elapsed = round(time.time() - t0, 1)
assert len(probs) == len(df), "endpoint returned a different number of rows"

# COMMAND ----------
df["churn_probability"] = np.round(probs, 4)
df["risk_band"] = pd.cut(df["churn_probability"], [-0.01, 0.2, 0.4, 1.01], labels=["low", "medium", "high"]).astype(str)
df["revenue_at_risk"] = np.where(df["is_trial"], 0.0, df["churn_probability"] * df["monthly_revenue"] * 12).round(2)
df["model_version"] = str(version)
scored = df[["member_id", "plan", "region", "acquisition_channel", "is_trial", "churned", "monthly_revenue",
             "churn_probability", "risk_band", "revenue_at_risk", "model_version"]]
spark.createDataFrame(scored).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{CATALOG}.gold.gold_member_scored")
spark.sql(f"COMMENT ON TABLE {CATALOG}.gold.gold_member_scored IS 'Churn probability and annualized revenue at risk per member, scored through the serving endpoint {ENDPOINT} (model version {version}). Trials have revenue_at_risk = 0.'")

# PHI control: re-apply the member_id column mask (an overwrite can drop it); authorized readers see raw ids, everyone else a pseudonym
spark.sql(f"ALTER TABLE {CATALOG}.gold.gold_member_scored ALTER COLUMN member_id SET MASK {CATALOG}.gold.mask_member_id")

by_region = scored.groupby("region")["revenue_at_risk"].sum().round(0).sort_values(ascending=False).to_dict()
out = {"endpoint": ENDPOINT, "model_version": str(version), "members_scored": len(scored), "seconds": elapsed,
       "high_risk_members": int((scored["risk_band"] == "high").sum()), "revenue_at_risk_by_region": by_region,
       "total_revenue_at_risk": round(float(scored["revenue_at_risk"].sum()), 0)}
print(json.dumps(out, indent=2))
dbutils.notebook.exit(json.dumps(out))
