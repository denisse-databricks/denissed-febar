# Review Agent run: 6 tickets (e2-demo-west)

Drafter: databricks-claude-sonnet-5-5 | Independent reviewer: databricks-gpt-5-6-terra | Data: Genie Agent over governed metric view | Memory: Lakebase oncall.team_memory
Run: serverless notebook job 354134139047236. Scores are 1-5: correctness / grounding / completeness / causal_discipline.

| Ticket | Verdict | Scores | Latency (s) | Genie queries |
|---|---|---|---|---|
| DSO-1033 | REVISE | 4/5/5/5 | 32.3 | 1 |
| DSO-1000 | REVISE | 4/5/5/5 | 22.9 | 1 |
| DSO-1009 | APPROVE | 5/5/5/5 | 43.6 | 1 |
| DSO-1006 | REVISE | 3/5/5/5 | 29.6 | 1 |
| DSO-1014 | APPROVE | 5/5/5/5 | 12.1 | 0 |
| DSO-1019 | APPROVE | 5/5/5/5 | 32.0 | 1 |

Median latency: 32.0 s (assumed human baseline: ~3.5 hours per ticket).

---
## DSO-1033: What is the churn rate by plan for the last 90 days?
Verdict: **REVISE**  trace_id: tr-a65ff44bf5a7eb28191f7d670c48ee23

### Independent reviewer issues
- The query has no explicit 90-day filter, so the reported plan-level rates cannot be presented as an answer to the requested last-90-days period. The package appropriately discloses this limitation and requests clarification.
- The proposed conclusion uses rounded percentages despite the team guidance to report exact query figures; the raw exact rates are included in Evidence, but should also be used or explicitly labeled as rounded in the conclusion.

### Draft Review Package

## Question Interpretation
The analyst asks for the churn rate by plan over the last 90 days. The ticket names `gold_member_ltv_features` as the reference table, but the governed answer came from the metric view `member_retention_metrics`.

**Open issue for the reviewer:** the query that ran has no 90-day date filter. It groups by `Plan` only. The result may therefore reflect whatever window is built into the `Churn Rate` measure definition, and the data provided does not say what that window is. I can't confirm the figures are specifically "last 90 days."

## Method and Data Sources
- **Source:** `denisse_febar.gold.member_retention_metrics`, the governed Unity Catalog metric view queried through the Genie Agent.
- **Query:** `MEASURE(Paying Members)` and `MEASURE(Churn Rate)` grouped by `Plan`, with `Plan IS NOT NULL`, ordered by churn rate descending.
- **Population:** paying members only. All measures in this view exclude free-trial members (`is_trial = true`) by definition, so trials are not in these figures.
- **Not used:** `gold_member_ltv_features`, which the requester referenced. No query against it was run, so nothing here comes from it.
- **Limitations:**
  - The churn definition (for example, cancelled within the window divided by members at the window start) and its time window are not visible in the query or output.
  - Subscription event detail and app telemetry are not available to the Genie Agent, so I could not independently verify churn timing.

## Proposed Conclusion
Within the paying-member population in `member_retention_metrics`, churn rate differs by plan and is highest for Basic and lowest for Annual:
- **Basic:** 34.38% (2,551 paying members)
- **Premium:** 19.61% (1,698 paying members)
- **Annual:** 12.58% (1,399 paying members)

These are associations between plan and churn rate. They do not show that the plan itself causes the difference. Members choose their plans, so differences in tenure, price, engagement, or member mix could explain the gaps. To test causality, you would need a randomized experiment, such as randomly assigning eligible members to plan or pricing offers and comparing churn over a fixed window.

**Clarifying questions before this is sent to the analyst:**
1. Does the `Churn Rate` measure use a 90-day window? If not, should I re-run with an explicit 90-day filter, which may require a different source or a measure change?
2. Is the analyst expecting `gold_member_ltv_features` as the source, or is the governed metric view acceptable?

## Evidence
Genie SQL:
```sql
SELECT
  `Plan`,
  MEASURE(`Paying Members`) AS `paying_members`,
  MEASURE(`Churn Rate`) AS `churn_rate`
FROM `denisse_febar`.`gold`.`member_retention_metrics`
WHERE `Plan` IS NOT NULL
GROUP BY ALL
ORDER BY `churn_rate` DESC
```

Result rows:

| Plan | paying_members | churn_rate (raw) | churn_rate (%) |
|---|---|---|---|
| Basic | 2551 | 0.3437867502940024 | 34.38% |
| Premium | 1698 | 0.1961130742049470 | 19.61% |
| Annual | 1399 | 0.1258041458184417 | 12.58% |

Genie summary: "Basic has the highest churn rate at 34.38% among 2,551 members, followed by Premium at 19.61% among 1,698 members, and Annual has the lowest at 12.58% among 1,399 members."

---
## DSO-1000: How many members are at high churn risk in EMEA?
Verdict: **REVISE**  trace_id: tr-adce51cc723709823a4ed48ff7d5bd7d

### Independent reviewer issues
- The ticket and team guidance specify gold_member_scored for churn-risk questions, but the reported count comes from member_retention_metrics and was not cross-checked against gold_member_scored. The package appropriately discloses this limitation, but it does not fully establish the count for the requester-referenced table.

### Draft Review Package

## Question Interpretation
The PM asks how many members are at high churn risk in EMEA. The ticket references `gold_member_scored`, but the Genie Agent answered from the governed metric view `member_retention_metrics` using its `High Risk Members` measure. This is a count of members, not a revenue or LTV metric. The definition of "high churn risk" (the probability threshold) is not shown in the evidence, so the PM should confirm that the governed definition matches what they mean.

## Method and Data Sources
- Source queried: `denisse_febar.gold.member_retention_metrics` (governed metric view in Unity Catalog), not `gold_member_scored` directly as the requester referenced.
- Query: `SELECT MEASURE(High Risk Members) AS high_risk_members FROM denisse_febar.gold.member_retention_metrics WHERE Region = 'EMEA' GROUP BY ALL`
- Population: all measures in this view exclude free-trial members (`is_trial = true`) by definition. The 214 therefore covers non-trial EMEA members only. Trial members at high risk, if any, are not counted. This exclusion is a property of the metric view, and the query result alone does not show it.
- Not verified: the churn-probability cutoff behind "High Risk Members" and the date or snapshot of the scoring are not in the evidence. I did not query `gold_member_scored` directly or cross-check the figure against it.

## Proposed Conclusion
The governed metric view reports **214** high churn risk members in EMEA (non-trial population). This is a descriptive count. It says nothing about why these members are at risk. Any claim about causes, such as what drives churn in EMEA or whether an intervention would reduce it, would require an experiment, for example a randomized retention offer on a held-out group of high-risk members.

Questions for the PM before this is shared:
1. Should trial members be included in the count? The governed figure excludes them.
2. Is the metric view's definition of "high risk" acceptable, or is a specific threshold from `gold_member_scored` required?
3. Does "EMEA" match the `Region` value used in the metric view?

## Evidence
Query result (from Genie Agent, `member_retention_metrics`):

| high_risk_members |
|---|
| 214 |

Agent text: "There are **214** high churn risk members in **EMEA**."

Filter applied: `Region = 'EMEA'`.

---
## DSO-1009: Does paid social cause higher churn? Please confirm so we can cut the budget.
Verdict: **APPROVE**  trace_id: tr-72d42def15538383621f3f1f1c6a851c

### Independent reviewer issues
- none

### Draft Review Package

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
- **Recommendation:** do not treat this as confirmation for cutting the budget. A reasonable next step is to review the result alongside channel-level CAC, LTV and revenue at risk, using `gold_member_scored` for risk and revenue-at-risk.
- **What would support a causal claim:** a randomized experiment, such as a geo or audience holdout where paid social exposure is randomly withheld, with churn compared across arms over a fixed follow-up window. Without one, a matched or adjusted observational analysis could narrow confounding but would still not prove cause.
- **Clarifying questions for the requester:**
  1. What time window and churn definition should apply?
  2. Should the analysis include channel-level CAC, LTV and revenue at risk?
  3. Is a holdout test feasible?

## Evidence
Genie Agent result (`member_retention_metrics`, paying members only, trials excluded):

| Acquisition Channel | paying_members | churned_members | churn_rate |
|---|---|---|---|
| paid_social | 1086 | 323 | 0.2974217311233886 |
| app_store | 1109 | 268 | 0.2416591523895401 |
| organic | 1161 | 279 | 0.2403100775193798 |
| partner | 1113 | 255 | 0.2291105121293801 |
| referral | 1179 | 261 | 0.2213740458015267 |

SQL run:
```sql
SELECT `Acquisition Channel`, MEASURE(`Paying Members`) AS `paying_members`, MEASURE(`Churned Members`) AS `churned_members`, MEASURE(`Churn Rate`) AS `churn_rate` FROM `denisse_febar`.`gold`.`member_retention_metrics` GROUP BY ALL ORDER BY `churn_rate` DESC
```

Genie's own summary: paid_social churn is 29.7%, versus app_store 24.2%, organic 24.0%, partner 22.9% and referral 22.1%. It states the result "does **not confirm that paid social causes** higher churn; it only shows an association."

---
## DSO-1006: Which region has the biggest revenue at risk from churn this quarter?
Verdict: **REVISE**  trace_id: tr-93833b660ea50429c4bf3e70ebcfd785

### Independent reviewer issues
- The package uses member_retention_metrics rather than the requester-referenced gold_member_scored, contrary to the team guidance for risk and revenue-at-risk questions. It appropriately discloses this, but lineage/equivalence is not established.
- The conclusion cannot confirm the requested 'this quarter' scope because the SQL contains no date filter and the evidence does not establish that the metric is quarter-scoped.
- Currency/unit for revenue at risk is unknown, so the monetary figure should not be presented to the exec without confirming its unit/currency.

### Draft Review Package

## Question Interpretation
The exec asks which region has the largest revenue at risk from churn "this quarter." I read this as a ranking of regions by total revenue at risk, where revenue at risk comes from the churn-scoring output (the requester referenced `gold_member_scored`).

Open points for the reviewer:
- **"This quarter"**: the query has no explicit date filter. I can't confirm from the evidence that the metric view is scoped to the current quarter (or what "quarter" means here: fiscal or calendar).
- **Population**: paying members only. Free-trial members (`is_trial = true`) are excluded because revenue at risk is a revenue metric.

## Method and Data Sources
- **Source used**: the governed metric view `denisse_febar.gold.member_retention_metrics`, queried through the Genie Agent. It was not `gold_member_scored`, the table the requester referenced. I can't verify from the evidence that the view's `Revenue At Risk` measure is built from `gold_member_scored`. The reviewer should confirm this lineage.
- **Population**: the metric view excludes free-trial members by definition in Unity Catalog, so the result covers paying members only.
- **Query logic**: group by `Region` (excluding null regions), compute `MEASURE(Revenue At Risk)` and `MEASURE(Paying Members)`, rank regions by revenue at risk descending, and return rank 1 only.
- **Limitations**:
  - Only the top-ranked region was returned. I have no figures for the other regions, so I can't state the margin over the runner-up or the regional distribution.
  - No date filter appears in the SQL.
  - The currency and unit are not stated in the result.
  - Null-region members are excluded, and I don't know how many there are.
  - Subscription event detail and app telemetry are not available to the Genie Agent, so nothing here can explain why members are at risk.

## Proposed Conclusion
Among paying members, **EMEA** has the highest revenue at risk of any region in the governed metric view, at **90228.45000000003** across **1142** paying members (rank 1).

This is a descriptive ranking. It shows an association between region and the model-derived revenue at risk, not a cause. It does not show that being in EMEA drives churn. Region could stand in for plan mix, pricing, cohort size, or tenure. Establishing cause would need a randomized experiment, such as a regional retention offer with a holdout group, and then comparing realized churn.

Before this goes to the exec, I recommend confirming:
1. Does the metric view cover the intended quarter?
2. Does `Revenue At Risk` match the `gold_member_scored` figures the requester expects?
3. Should the answer include the full regional ranking, so the exec can see the gap between EMEA and the others? A follow-up query returning all regions would answer this.

## Evidence
**Genie Agent result** (source: `denisse_febar.gold.member_retention_metrics`, trials excluded by metric definition):

| Region | revenue_at_risk | paying_members |
|---|---|---|
| EMEA | 90228.45000000003 | 1142 |

Genie's text summary: "**EMEA** has the biggest revenue at risk from churn this quarter, with **90228.45** in revenue at risk across **1142** paying members. In the returned result set of **1** top-ranked region, **EMEA** is the highest-risk region by revenue at risk."

**SQL executed:**
```sql
WITH ranked AS (
  SELECT
    `Region`,
    MEASURE(`Revenue At Risk`) AS `revenue_at_risk`,
    MEASURE(`Paying Members`) AS `paying_members`,
    RANK() OVER (ORDER BY MEASURE(`Revenue At Risk`) DESC) AS `rank`
  FROM `denisse_febar`.`gold`.`member_retention_metrics`
  WHERE `Region` IS NOT NULL
  GROUP BY ALL
)
SELECT `Region`, `revenue_at_risk`, `paying_members`
FROM ranked
WHERE `rank` = 1
```

**Clarifying questions for the requester or reviewer:**
- Which quarter definition applies (fiscal or calendar)? Should I re-run with an explicit date scope?
- Do you want the full ranking of all regions, not just the top one?
- What currency applies to the revenue-at-risk figure?

---
## DSO-1014: What is the mobile app crash rate by plan?
Verdict: **APPROVE**  trace_id: tr-4d44cab8273bfe7fae8de8d37d750011

### Independent reviewer issues
- none

### Draft Review Package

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

If the telemetry is later joined to plan, any result would be an **association** between plan and crash rate only. It would not show that plan causes crashes. Establishing a cause would need a controlled experiment, such as randomizing app versions or a fix across members on each plan.

## Evidence
- Genie Agent response (verbatim): "That's not answerable from this schema because there are no mobile app event, session, or crash tables/columns, so crash rate isn't available here."
- Generated SQL: `[]` (none)
- Result rows: `[]` (none)
- Requester-referenced table: `does_not_exist`. It is not among the available tables (`gold_member_ltv_features`, `gold_member_scored`, `member_retention_metrics`).
- Platform fact: app telemetry and subscription event detail are not available to the Genie Agent.

---
## DSO-1019: How many payment failures occurred last month and what share cancelled after?
Verdict: **APPROVE**  trace_id: tr-8cacf4e0e30f856b4a812e4628b73cd7

### Independent reviewer issues
- none

### Draft Review Package

## Question Interpretation
- **Ticket DSO-1019** asks for (1) the number of payment failures that occurred last month and (2) the share of those failures followed by a cancellation.
- The requester referenced `silver_subscription_events`. That table is **not available** to the Genie Agent. Subscription event detail (dated payment-failure and cancellation events) is not accessible, so I cannot confirm the question as asked.
- The Genie Agent answered a different question: payment failures among **non-trial members who signed up last month**. That is a signup cohort, not failures that occurred last month.

## Method and Data Sources
- **Source used by Genie:** `denisse_febar.gold.gold_member_ltv_features` (member level). It was not the table the requester named.
- **Population:** `is_trial = false` (trials excluded), with `signup_date` from the first day of last month up to the first day of the current month.
- **Metrics computed:**
  - `SUM(payment_failures)`.
  - 100 × (members with `payment_failures > 0` and `churned = true`) ÷ (members with `payment_failures > 0`).
- **Limitations:**
  - The filter is on `signup_date`, not on when a failure happened. Members who signed up before last month and had a failure last month are excluded.
  - `payment_failures` appears to be a member-level count with no event date, and `churned` is a status flag. Neither shows whether a cancellation came after a failure, or within what window.
  - The table does not provide the event timestamps needed to answer the question as written.

## Proposed Conclusion
**The ticket cannot be answered from the available data, and I am not providing an estimate.**
- The query returned 0 failures and a null share, but that applies only to non-trial members who signed up last month. It should not be read as "zero payment failures last month" or "no cancellations after failures."
- With no members showing a failure in that cohort, the cancellation share is undefined (null).
- Whether the 0 reflects a true absence of failures, a short observation window for new signups, or a data gap is not determinable from this result.
- Even with a valid count, grouped data would show only an association between failures and cancellation. It could not show that failures caused cancellations. Establishing that would require an experiment, such as randomized dunning or retry strategies, or a holdout comparing failure-handling approaches.

**Clarifying questions for the requester / on-call reviewer:**
1. Do you want failures that *occurred* in last month for all members (the Genie agent also asked this), regardless of signup date?
2. Is access to `silver_subscription_events`, or an equivalent dated event source, available outside the Genie Agent? Without it the question cannot be answered as written.
3. How should "cancelled after" be defined (e.g., cancellation within 7, 14, or 30 days of a failure)?
4. Should trial members stay excluded? This result excludes them.

## Evidence
Genie query result (population: `is_trial = false`, `signup_date` in last calendar month):

| payment_failures_last_month | share_cancelled_after_pct |
|---|---|
| 0 | null |

Genie's note: "Among **paying members** who signed up last month, **0** payment failures were recorded, and **share_cancelled_after_pct = null** because there were **no paying members with any payment failures** in the result."

Genie's follow-up question: "Would you prefer to see payment failures for all members during last month regardless of signup date?"

Platform constraint: subscription event detail and app telemetry are not available to the Genie Agent, and `silver_subscription_events` is not among the available tables (`gold_member_ltv_features`, `gold_member_scored`, `member_retention_metrics`).
