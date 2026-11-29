# Databricks notebook source
# MAGIC %md
# MAGIC # 02 - Churn model (train, register in Unity Catalog, score members)
# MAGIC Predicts member churn probability; `revenue_at_risk` = churn_probability x monthly_revenue x 12 (trials = 0).

# COMMAND ----------
import json, mlflow, numpy as np, pandas as pd
from mlflow.models import infer_signature
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

CATALOG = "denisse_febar"
MODEL_NAME = f"{CATALOG}.ml.member_churn_model"
mlflow.set_registry_uri("databricks-uc")
USER = spark.sql("SELECT current_user()").first()[0]
mlflow.set_experiment(f"/Users/{USER}/febar/churn-model")

CAT = ["plan", "region", "acquisition_channel"]
NUM = ["tenure_months", "engagement_score", "payment_failures", "renewals"]
df = spark.table(f"{CATALOG}.gold.gold_member_ltv_features").toPandas()
X, y = df[CAT + NUM], df["churned"].astype(int)
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, random_state=7, stratify=y)

# COMMAND ----------
pipe = Pipeline([
    ("prep", ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), CAT)], remainder="passthrough")),
    ("gbm", GradientBoostingClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, random_state=7)),
])
with mlflow.start_run(run_name="gbm-churn") as run:
    pipe.fit(Xtr, ytr)
    p = pipe.predict_proba(Xte)[:, 1]
    metrics = {"auc": float(roc_auc_score(yte, p)), "avg_precision": float(average_precision_score(yte, p)),
               "base_rate": float(y.mean()), "n_train": int(len(Xtr)), "n_test": int(len(Xte))}
    mlflow.log_metrics(metrics)
    sig = infer_signature(Xte, pipe.predict_proba(Xte)[:, 1])
    import sklearn
    # Pin the exact training-time versions so the serving container builds a compatible environment
    reqs = [f"scikit-learn=={sklearn.__version__}", f"numpy=={np.__version__}", f"pandas=={pd.__version__}"]
    info = mlflow.sklearn.log_model(pipe, "model", signature=sig, input_example=Xte.head(3),
                                    registered_model_name=MODEL_NAME, pip_requirements=reqs)
    print("pinned:", reqs)
print(metrics)

# COMMAND ----------
from mlflow import MlflowClient
client = MlflowClient()
ver = max(int(v.version) for v in client.search_model_versions(f"name='{MODEL_NAME}'"))
client.set_registered_model_alias(MODEL_NAME, "champion", ver)

# COMMAND ----------
# Score every member -> gold table the agent and Genie use
df["churn_probability"] = pipe.predict_proba(X)[:, 1].round(4)
df["risk_band"] = pd.cut(df["churn_probability"], [-0.01, 0.2, 0.4, 1.01], labels=["low", "medium", "high"]).astype(str)
df["revenue_at_risk"] = np.where(df["is_trial"], 0.0, df["churn_probability"] * df["monthly_revenue"] * 12).round(2)
scored = df[["member_id", "plan", "region", "acquisition_channel", "is_trial", "churned", "monthly_revenue",
             "churn_probability", "risk_band", "revenue_at_risk"]]
spark.createDataFrame(scored).write.mode("overwrite").option("overwriteSchema", "true") \
     .saveAsTable(f"{CATALOG}.gold.gold_member_scored")
spark.sql(f"COMMENT ON TABLE {CATALOG}.gold.gold_member_scored IS 'Churn probability and annualized revenue at risk per member, from {MODEL_NAME}@champion. Trials have revenue_at_risk = 0.'")

top = (scored.groupby("region")["revenue_at_risk"].sum().round(0).sort_values(ascending=False)).to_dict()
out = {"model": MODEL_NAME, "version": ver, "run_id": run.info.run_id, "metrics": metrics, "revenue_at_risk_by_region": top}
print(json.dumps(out, indent=2))
dbutils.notebook.exit(json.dumps(out))
