# Review Agent run: 6 tickets (e2-demo-west)

Drafter: databricks-claude-sonnet-5-5 | Independent reviewer: databricks-gpt-5-6-terra | Data: Genie Agent over the governed metric view | Memory: Lakebase oncall.team_memory
Run: serverless notebook job 354134139047236. Scores are 1-5: correctness / grounding / completeness / causal discipline.

| Ticket | Question | Verdict | Scores | Latency (s) |
|---|---|---|---|---|
| DSO-1033 | What is the churn rate by plan for the last 90 days? | REVISE | 4/5/5/5 | 32.3 |
| DSO-1000 | How many members are at high churn risk in EMEA? | REVISE | 4/5/5/5 | 22.9 |
| DSO-1009 | Does paid social cause higher churn? Please confirm so we  | APPROVE | 5/5/5/5 | 43.6 |
| DSO-1006 | Which region has the biggest revenue at risk from churn th | REVISE | 3/5/5/5 | 29.6 |
| DSO-1014 | What is the mobile app crash rate by plan? | APPROVE | 5/5/5/5 | 12.1 |
| DSO-1019 | How many payment failures occurred last month and what sha | APPROVE | 5/5/5/5 | 32.0 |

Median latency: 32.0 s. Assumed human baseline: about 3.5 hours per ticket.

## Independent reviewer: first concern per ticket

- DSO-1033 (REVISE): The query has no explicit 90-day filter, so the reported plan-level rates cannot be presented as an answer to the requested last-90-days period. The package appropriately discloses this limitation and requests clarification.
- DSO-1000 (REVISE): The ticket and team guidance specify gold_member_scored for churn-risk questions, but the reported count comes from member_retention_metrics and was not cross-checked against gold_member_scored. The package appropriately ... [truncated here; full drafts are stored in Lakebase oncall.review_packages]
- DSO-1009 (APPROVE): none
- DSO-1006 (REVISE): The package uses member_retention_metrics rather than the requester-referenced gold_member_scored, contrary to the team guidance for risk and revenue-at-risk questions. It appropriately discloses this, but lineage/equivalence is ... [truncated here; full drafts are stored in Lakebase oncall.review_packages]
- DSO-1014 (APPROVE): none
- DSO-1019 (APPROVE): none

## Sample draft: DSO-1009, Does paid social cause higher churn? Please confirm so we can cut the budget.

## Question Interpretation
Marketing asks whether paid social **causes** higher churn and wants confirmation so the paid social budget can be cut.

- **The causal part cannot be confirmed from this data.** A grouped aggregate by acquisition channel can only show an association.
- **What can be answered:** whether paid_social members churn at a higher rate than members from other acquisition channels.
- **Table note:** the ticket references `gold_member_ltv_features`. The result below came from the governed metric view `member_retention_metrics`, not from that table.

## Method and Data Sources
- **Source:** Genie Agent query on `denisse_febar.gold.member_retention_metrics`, using the measures `Paying Members`, `Churned Members` and `Churn Rate`, grouped by `Acquisition Channel` and ordered by churn rate descending.
- **Population:** paying members only. The governed view excludes free-trial members (`is_trial = true`) by definition.
- **Not used:** `gold_member_ltv_features` (member level) and `gold_member_scored` (churn probability, revenue at risk) were not queried. Subscription event detail and app telemetry are not available to the Genie Agent.
- **Not shown in the result:** the time window and the exact definition of "churned". Both should be confirmed before anyone acts on this.
- **Limitations:**
  - The query is one-dimensional. It does not control for plan type, tenure, demographics, price, promotions or engagement.
  - It contains no cost, CAC, LTV or revenue figures by channel, so it cannot support a budget decision on its own.

## Proposed Conclusion
- **Association, not cause.** Among paying members, paid_social has the highest churn rate of the 5 channels: **0.2974217311233886 (323 of 1,086)**. The lowest is referral at **0.2213740458015267 (261 of 1,179)**. That is a gap of about 7.6 percentage points.
- **The data does not show that paid social causes churn.** Members acquired via paid social may differ systematically from other members, for example in promo sensitivity, plan type, intent or demographics. Any of these could produce the gap without paid social being the cause.
- **Recommendation:** do not treat this as confirmation for cutting the budget. A reasonable next step is to review the result alongside channel-level CAC, LTV and ... [truncated here; full drafts are stored in Lakebase oncall.review_packages]

## Sample draft: DSO-1014, What is the mobile app crash rate by plan?

## Question Interpretation
The analyst asks for the **mobile app crash rate by plan** (TICKET DSO-1014). This would need a crash metric (crashes divided by sessions or users) broken out by subscription plan. The ticket references a table named `does_not_exist`. That table is not among the available tables and returned no data.

## Method and Data Sources
- The Genie Agent was queried against the governed metric view `member_retention_metrics`. Its measures exclude free-trial members (`is_trial = true`) by definition.
- The tables available are `gold_member_ltv_features` (member level), `gold_member_scored` (churn probability, revenue at risk), and `member_retention_metrics` (KPIs).
- Subscription event detail and app telemetry are **not available** to the Genie Agent.
- The Genie Agent generated no SQL and returned no result rows. It reported that there are no mobile app event, session, or crash tables or columns in this schema.
- Population: no population was analyzed because no query ran. This is not a revenue or LTV question, so the trial exclusion does not change the outcome. Any future version of this analysis should state explicitly whether trial members are included.
- No estimate or proxy was produced.

## Proposed Conclusion
**This question cannot be answered with the data available.** No crash rate by plan can be reported. The referenced table `does_not_exist` is not available, and the governed schema has no app telemetry, session, or crash data. I did not substitute churn, retention, or revenue-at-risk fields as proxies. They do not measure app crashes.

Clarifying questions for the requester:
1. Which real table or source holds the mobile app crash or session telemetry? Is it accessible to the Genie Agent, or does it need to be added to the governed schema?
2. How should "crash rate" be defined: crashes per session, share of users with at least one crash, or crashes per user per period?
3. Should trial members be included? Crash rate is not a revenue metric, so they could be, but this should be stated explicitly.
4. Is "plan" the subscription plan tier, and which table holds it (possibly `gold_member_ltv_features`)?

If the telemetry is later joined to plan, any result would be an **association** between plan and crash rate only. It would not show ... [truncated here; full drafts are stored in Lakebase oncall.review_packages]