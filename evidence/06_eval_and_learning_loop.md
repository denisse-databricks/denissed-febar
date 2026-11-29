# Offline evaluation and learning loop (e2-demo-west, job run 452578736013228)

## Part A - MLflow genai.evaluate over 6 Review Packages (judge scorers, mean pass rate)

| Scorer | Mean |
|---|---|
| safety | 1.0 |
| relevance_to_query | 1.0 |
| four_sections | 1.0 |
| no_causal_claims | 1.0 |
| honest_about_gaps | 0.5 |
| exact_figures | 0.333 |

Reading: safety, relevance, four-section structure and no-causal-claims all pass on every package.
Weak spots the eval exposes: exact_figures (0.33: drafts round percentages in the conclusion even though exact rows are in Evidence)
and honest_about_gaps (0.5). These are the next lessons to feed team memory. n=6 and judges are LLMs, so treat as directional.

## Part B - learning loop on DSO-1033 ("churn rate by plan for the last 90 days")

The reviewer decision below is SCRIPTED in the notebook (reproducible demo); the app records real reviewer decisions.

Lesson written to Lakebase oncall.team_memory and oncall.review_decisions:

    Time-window requests (e.g. 'last 90 days'): the governed churn measures have no date filter, so say the figures are all-time for paying members, do not imply the window was applied, and ask the requester to confirm they accept an all-time figure.

BEFORE the lesson: verdict REVISE  scores {"issues": ["The query has no explicit 90-day filter, so the reported plan-level rates cannot be presented as an answer to the requested last-90-days period. The package appropriately discloses this limitation and requests clarification.", "The proposed conclusion uses rounded percentages despite the team guidance to report exact query figures; the raw exact rates are included in Evidence, but should also be used or explicitly labeled as rounded in the conclusion."], "verdict": "REVISE", "grounding": 5, "correctness": 4, "completeness": 5, "causal_discipline": 5}
AFTER the lesson : verdict APPROVE  scores {"correctness": 5, "grounding": 4, "completeness": 5, "causal_discipline": 5, "issues": ["The conclusion presents rounded percentages (34.38%, 19.61%, 12.58%) in addition to the exact query values. Team guidance requests exact figures; use the full result values consistently or clearly label rounded values as display formatting."], "verdict": "APPROVE"}  trace tr-4f6ac244b03bef7a7a37963614d16804

Caveat: a single re-run with LLM variance; it shows the mechanism (lesson recalled -> draft changes), not a statistical improvement.

### Draft BEFORE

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

### Draft AFTER

## Question Interpretation
The analyst asks for the churn rate by plan for the last 90 days. The ticket references `gold_member_ltv_features`, but per team practice churn rate comes from the governed metric view `denisse_febar.gold.member_retention_metrics` (built on `gold_member_scored`). `gold_member_ltv_features` is for tenure, engagement and per-member detail, so it was not used for this figure.

**Important caveat:** the governed churn measures have no date filter. The figures below are **all-time for paying members**, not the last 90 days. The Genie Agent itself asked whether the requester wanted the last 90 days or the default period, and the query that was run applied no date window.

**Clarifying question for the requester:** Do you accept an all-time churn figure for paying members by plan in place of a 90-day figure? If a true 90-day window is required, it would need a date-bounded source (for example, subscription event data), which is not available to the Genie Agent. How should we proceed?

## Method and Data Sources
- Source: governed metric view `denisse_febar.gold.member_retention_metrics`, queried through the Genie Agent.
- Measures used: `Paying Members` and `Churn Rate`, grouped by `Plan` (rows with `Plan IS NULL` excluded), ordered by churn rate descending.
- Population: paying members only. Free-trial members (`is_trial = true`) are excluded by definition in Unity Catalog.
- Time window: **none applied** (all-time). The "last 90 days" requirement was not applied.
- Not used: `gold_member_ltv_features`. Subscription event detail and app telemetry are not available to the Genie Agent.
- Revenue/LTV metrics were not requested. The trial exclusion still applies to the population.

## Proposed Conclusion
Pending the requester's confirmation of the all-time scope, the data show that, among paying members and trials excluded, churn differs by plan:
- Basic has the highest churn rate, at 34.38% (0.3437867502940024) among 2,551 paying members.
- Premium follows at 19.61% (0.1961130742049470) among 1,698 paying members.
- Annual has the lowest, at 12.58% (0.1258041458184417) among 1,399 paying members.

These are associations between plan and churn rate only. The aggregates cannot show that the plan causes the difference in churn. Members who choose Basic, Premium or Annual may differ in other ways (for example, price sensitivity or commitment length). Testing causality would require an experiment, such as randomly assigning eligible members to different plan offers or pricing and comparing churn over a fixed follow-up window.

**This should not be reported as a last-90-days figure.**

## Evidence
Query run (Genie Agent):
```sql
SELECT `Plan`, MEASURE(`Paying Members`) AS `paying_members`, MEASURE(`Churn Rate`) AS `churn_rate`
FROM `denisse_febar`.`gold`.`member_retention_metrics`
WHERE `Plan` IS NOT NULL
GROUP BY ALL
ORDER BY `churn_rate` DESC
```

Result rows:

| Plan | paying_members | churn_rate |
|---|---|---|
| Basic | 2551 | 0.3437867502940024 |
| Premium | 1698 | 0.1961130742049470 |
| Annual | 1399 | 0.1258041458184417 |

Notes:
- The query contains no date predicate, so the results are not restricted to the last 90 days.
- The Genie Agent's own response asked whether the requester wanted the 90-day window or the default period. That question is still open.
