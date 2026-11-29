"""Builds the serialized_space payload for the Vitalia Genie Agent and prints it as JSON."""
import json, uuid

def nid(): return uuid.uuid4().hex
MV = "denisse_febar.gold.member_retention_metrics"
FT = "denisse_febar.gold.gold_member_ltv_features"
AO = "denisse_febar.gold.agent_review_outcomes"

examples = [
 ("What is the churn rate by plan?",
  "SELECT `Plan`, MEASURE(`Paying Members`) AS paying_members, ROUND(MEASURE(`Churn Rate`), 3) AS churn_rate FROM %s GROUP BY ALL ORDER BY churn_rate DESC" % MV),
 ("Which acquisition channel has the highest churn rate?",
  "SELECT `Acquisition Channel`, ROUND(MEASURE(`Churn Rate`), 3) AS churn_rate FROM %s GROUP BY ALL ORDER BY churn_rate DESC" % MV),
 ("Which region has the most revenue at risk?",
  "SELECT `Region`, ROUND(MEASURE(`Revenue At Risk`), 0) AS revenue_at_risk, MEASURE(`High Risk Members`) AS high_risk_members FROM %s GROUP BY ALL ORDER BY revenue_at_risk DESC" % MV),
 ("How many members are at high churn risk in EMEA?",
  "SELECT MEASURE(`High Risk Members`) AS high_risk_members FROM %s WHERE `Region` = 'EMEA'" % MV),
 ("How often are drafts accepted as-is?",
  "SELECT COUNT_IF(agent_review_outcomes.accepted_as_is) AS accepted_as_is, COUNT_IF(agent_review_outcomes.decided) AS reviewed, ROUND(COUNT_IF(agent_review_outcomes.accepted_as_is) / NULLIF(COUNT_IF(agent_review_outcomes.decided), 0), 3) AS accepted_share FROM %s WHERE agent_review_outcomes.reviewer_type IS DISTINCT FROM 'scripted demo'" % AO),
 ("Which tickets did the independent reviewer send back?",
  "SELECT agent_review_outcomes.ticket_id, agent_review_outcomes.question, agent_review_outcomes.ai_verdict, agent_review_outcomes.correctness FROM %s WHERE agent_review_outcomes.ai_verdict IN ('REVISE', 'REJECT') ORDER BY agent_review_outcomes.ticket_id" % AO),
 ("What is the average tenure of churned Annual members?",
  "SELECT ROUND(AVG(gold_member_ltv_features.tenure_months), 1) AS avg_tenure_months FROM %s WHERE gold_member_ltv_features.plan = 'Annual' AND gold_member_ltv_features.churned = true AND gold_member_ltv_features.is_trial = false" % FT),
]
samples = ["What is the churn rate by plan?", "Which region has the most revenue at risk?",
           "How many Premium members are at high churn risk?", "Compare churn for paid social vs other channels",
           "What is the average engagement score of churned vs retained members?",
           "How often are drafts accepted as-is?"]

space = {
 "version": 2,
 "config": {"sample_questions": sorted([{"id": nid(), "question": [q]} for q in samples], key=lambda x: x["id"])},
 "data_sources": {
   "tables": [{"identifier": AO, "column_configs": sorted([
        {"column_name": "ai_verdict", "enable_format_assistance": True, "enable_entity_matching": True},
        {"column_name": "human_decision", "enable_format_assistance": True, "enable_entity_matching": True},
        {"column_name": "reviewer_type", "enable_format_assistance": True, "enable_entity_matching": True},
        {"column_name": "accepted_as_is", "description": ["TRUE when a person accepted the AI draft without rework."], "synonyms": ["accepted without rework", "accepted as is"]}],
        key=lambda c: c["column_name"])},
              {"identifier": FT, "column_configs": sorted([
        {"column_name": "plan", "enable_format_assistance": True, "enable_entity_matching": True},
        {"column_name": "region", "enable_format_assistance": True, "enable_entity_matching": True},
        {"column_name": "acquisition_channel", "enable_format_assistance": True, "enable_entity_matching": True},
        {"column_name": "is_trial", "description": ["TRUE for free-trial members with zero revenue. Exclude from revenue and LTV questions."], "synonyms": ["free trial", "trial member"]},
        {"column_name": "member_id", "exclude": True}, {"column_name": "_source_file", "exclude": True}, {"column_name": "_ingested_at", "exclude": True}],
        key=lambda c: c["column_name"])}],
   "metric_views": [{"identifier": MV, "column_configs": sorted([
        {"column_name": "Plan", "enable_format_assistance": True, "enable_entity_matching": True},
        {"column_name": "Region", "enable_format_assistance": True, "enable_entity_matching": True},
        {"column_name": "Acquisition Channel", "enable_format_assistance": True, "enable_entity_matching": True},
        {"column_name": "Risk Band", "enable_format_assistance": True, "enable_entity_matching": True}],
        key=lambda c: c["column_name"])}],
 },
 "instructions": {
   "example_question_sqls": sorted([{"id": nid(), "question": [q], "sql": [s]} for q, s in examples], key=lambda x: x["id"]),
   "text_instructions": [{"id": nid(), "content": [
     "## PURPOSE\n- Answer churn, retention, revenue and revenue-at-risk questions about Vitalia subscription members (synthetic data).\n\n"
     "## CONSTRAINTS\n- Use the member_retention_metrics metric view for churn rate, revenue at risk and member counts; use gold_member_ltv_features for tenure, engagement and per-member detail; use agent_review_outcomes for questions about how the review agent is performing (acceptance, verdicts, latency), excluding reviewer_type 'scripted demo' rows.\n- Always exclude trial members (is_trial = true) from revenue and LTV answers.\n\n"
     "## Instructions you must follow when providing summaries\n- Report associations, never causes: grouped aggregates cannot show that one factor causes churn.\n- State exact figures from the result and the population (paying members, trials excluded)."]}],
 },
}
space["instructions"]["text_instructions"].sort(key=lambda x: x["id"])
if __name__ == "__main__":
    print(json.dumps(space))
