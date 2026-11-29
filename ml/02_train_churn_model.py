# Databricks notebook source
# MAGIC %md
# MAGIC # 02 - Churn model (train and register in Unity Catalog)
# MAGIC The model is served on an endpoint that returns churn probabilities; members are scored through that endpoint in `03_score_via_endpoint.py`.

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
    sig = infer_signature(Xte, pipe.predict_proba(Xte))   # serve probabilities: [P(retained), P(churn)] per row
    import sklearn
    # Pin the exact training-time versions so the serving container builds a compatible environment
    reqs = [f"scikit-learn=={sklearn.__version__}", f"numpy=={np.__version__}", f"pandas=={pd.__version__}"]
    info = mlflow.sklearn.log_model(pipe, "model", signature=sig, input_example=Xte.head(3),
                                    registered_model_name=MODEL_NAME, pip_requirements=reqs,
                                    pyfunc_predict_fn="predict_proba")
    print("pinned:", reqs)
print(metrics)

# COMMAND ----------
from mlflow import MlflowClient
client = MlflowClient()
ver = max(int(v.version) for v in client.search_model_versions(f"name='{MODEL_NAME}'"))
client.set_registered_model_alias(MODEL_NAME, "champion", ver)

# COMMAND ----------
out = {"model": MODEL_NAME, "version": ver, "run_id": run.info.run_id, "metrics": metrics}
print(json.dumps(out, indent=2))
dbutils.notebook.exit(json.dumps(out))
