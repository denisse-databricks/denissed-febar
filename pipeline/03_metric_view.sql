CREATE OR REPLACE VIEW denisse_febar.gold.member_retention_metrics
WITH METRICS
LANGUAGE YAML
AS $$
{
 "version": "1.1",
 "source": "denisse_febar.gold.gold_member_scored",
 "comment": "Governed churn and revenue-at-risk KPIs for Vitalia subscription members. All measures exclude free-trial members.",
 "dimensions": [
  {
   "name": "Plan",
   "expr": "plan",
   "synonyms": [
    "subscription plan",
    "tier"
   ]
  },
  {
   "name": "Region",
   "expr": "region"
  },
  {
   "name": "Acquisition Channel",
   "expr": "acquisition_channel",
   "synonyms": [
    "channel",
    "source"
   ]
  },
  {
   "name": "Risk Band",
   "expr": "risk_band",
   "comment": "Model-predicted churn risk: low, medium, high"
  }
 ],
 "measures": [
  {
   "name": "Paying Members",
   "expr": "COUNT(1) FILTER (WHERE NOT is_trial)",
   "comment": "Members excluding free trials"
  },
  {
   "name": "Churned Members",
   "expr": "COUNT(1) FILTER (WHERE NOT is_trial AND churned)"
  },
  {
   "name": "Churn Rate",
   "expr": "MEASURE(`Churned Members`) * 1.0 / MEASURE(`Paying Members`)",
   "comment": "Share of paying members who cancelled",
   "synonyms": [
    "cancellation rate",
    "attrition"
   ]
  },
  {
   "name": "High Risk Members",
   "expr": "COUNT(1) FILTER (WHERE NOT is_trial AND risk_band = 'high')",
   "synonyms": [
    "members at risk"
   ]
  },
  {
   "name": "Revenue At Risk",
   "expr": "SUM(revenue_at_risk)",
   "comment": "Annualized USD revenue at risk = churn probability x monthly revenue x 12. Trials are zero.",
   "synonyms": [
    "ARR at risk",
    "revenue exposure"
   ]
  },
  {
   "name": "Avg Monthly Revenue",
   "expr": "AVG(monthly_revenue) FILTER (WHERE NOT is_trial)"
  }
 ]
}
$$
