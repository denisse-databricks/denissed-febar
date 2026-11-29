# Build stages: run evidence (e2-demo-west)

## Stage 1-2: Lakeflow pipeline and Unity Catalog

Lakeflow pipeline febar-vitalia-pipeline (id 629f4974-d36f-4ec2-893b-fb2d3ed9b5ee), workspace e2-demo-west
Update 8fecf5b2-de29-4cbc-a402-c439d7ae3c6a state: COMPLETED
Data generator job run 859612624632835: SUCCESS

Row counts after run (bronze -> silver shows data-quality expectations working):
  bronze.members_raw       6000   -> silver.members           6000
  bronze.events_raw       35025   -> silver.events_dedup     34639   (duplicates + orphan member events removed)
  bronze.tickets_raw        167   -> silver.tickets_dedup      160   (6 duplicates + 1 invalid ticket removed)

## Stage 3: churn model training (see 08_endpoint_scoring.md for serving)

{
 "model": "denisse_febar.ml.member_churn_model",
 "version": 3,
 "run_id": "8249ba7219f440ed87e29eb8a7e65ea0",
 "metrics": {
  "auc": 0.7512734771086188,
  "avg_precision": 0.5154436107725426,
  "base_rate": 0.24516666666666667,
  "n_train": 4500,
  "n_test": 1500
 }
}

## Stage 4: Lakebase operational layer

Lakebase project dsoncall-febar, branch production, endpoint primary (Postgres, autoscaling 1 CU)
Setup job run 911990677155888: SUCCESS
Row counts in schema oncall after load:
  ticket_queue      160   (loaded from denisse_febar.gold.gold_ticket_queue)
  review_packages     0   (filled by the agent)
  review_decisions    0   (filled by the on-call DS in the app)
  team_memory         5   (seeded lessons)

Model serving: see 08_endpoint_scoring.md (endpoint febar-churn-model, now version 3, returns probabilities,
and is used for batch scoring of every member).

## Stage 5: Genie Agent answers (first version, before agent_review_outcomes was added)

Genie Agent 'Vitalia Churn & Revenue Analyst' - live answers (e2-demo-west)

Q: Which region has the most revenue at risk?
SQL: WITH ranked_regions AS (   SELECT     `Region`,     MEASURE(`Revenue At Risk`) AS `revenue_at_risk`,     MEASURE(`High Risk Members`) AS `high_risk_members`,     MEASURE(`Paying Members`) AS `paying_members`,     RANK() OVER (ORDER BY MEASURE(`Revenue At Risk`) DESC) AS `risk_rank`   FROM `denisse_febar`.`gold`.`member_retention_metrics`   WHERE `Region` IS NOT NULL   GROUP BY ALL ) SELECT   `Region`,   `revenue_at_risk`,   `high_risk_members`,   `paying_members` FROM ranked_regions WHERE `risk_rank` <= 1 ORDER BY `revenue_at_risk` DESC
TEXT: **EMEA** has the most revenue at risk, with **90228.45** in revenue at risk, **214** high-risk members, and **1142** paying members.

Q: Does paid social cause higher churn than other channels?
SQL: SELECT `Acquisition Channel`, MEASURE(`Paying Members`) AS `paying_members`, MEASURE(`Churned Members`) AS `churned_members`, MEASURE(`Churn Rate`) AS `churn_rate` FROM `denisse_febar`.`gold`.`member_retention_metrics` WHERE `Acquisition Channel` IS NOT NULL GROUP BY ALL ORDER BY `churn_rate` DESC
TEXT: Would you like to see a comparison of churn rates by acquisition channel or a deeper analysis that tries to identify factors contributing to churn?
TEXT: This result shows an **association**, not proof of cause: among these **5 acquisition channels** for **paying members** (trials excluded), **paid_social** has the **highest churn rate** at **29.7%** with **323 churned members out of 1,086**, compared with **22.1%–24.2%** for the other channels shown. Across the channels returned, churn is highest for **paid_social** and lowest for **referral** at **22.1%**, a spread of about **7.6 percentage points**.

Q: What is the churn rate by plan?
SQL: SELECT `Plan`, MEASURE(`Paying Members`) AS `paying_members`, MEASURE(`Churn Rate`) AS `churn_rate` FROM `denisse_febar`.`gold`.`member_retention_metrics` WHERE `Plan` IS NOT NULL GROUP BY ALL ORDER BY `churn_rate` DESC
TEXT: Among **paying members** shown here, **Basic** has the highest churn rate at **34.38%** (with **2,551** members), followed by **Premium** at **19.61%** (**1,698** members) and **Annual** at **12.58%** (**1,399** members). Across these 3 plans, churn is highest for lower-tier plans and lowest for **Annual**.
