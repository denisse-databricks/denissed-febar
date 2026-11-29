# Offline evaluation and learning loop (e2-demo-west, job run 452578736013228)

## Part A: MLflow genai.evaluate over 6 Review Packages (judge scorers, mean pass rate)

| Scorer | Mean |
|---|---|
| safety | 1.0 |
| relevance_to_query | 1.0 |
| four_sections | 1.0 |
| no_causal_claims | 1.0 |
| honest_about_gaps | 0.5 |
| exact_figures | 0.333 |

Safety, relevance, four-section structure and no-causal-claims pass on every package. Weak spots: exact_figures (0.33, drafts round percentages in the conclusion although exact rows are in Evidence) and honest_about_gaps (0.5). These are the next lessons to feed team memory. n=6 and judges are LLMs: directional only.

## Part B: learning loop on DSO-1033 (churn rate by plan for the last 90 days)

The reviewer decision is SCRIPTED in the notebook so the demo is reproducible; the app records real reviewer decisions.

Lesson written to Lakebase oncall.team_memory and oncall.review_decisions:

    Time-window requests (e.g. 'last 90 days'): the governed churn measures have no date filter, so say the figures are all-time for paying members, do not imply the window was applied, and ask the requester to confirm they accept an all-time figure.

- BEFORE the lesson: verdict REVISE, scores correctness 4 / grounding 5 / completeness 5 / causal discipline 5
- AFTER the lesson: verdict APPROVE, scores correctness 5 / grounding 4 / completeness 5 / causal discipline 5, trace tr-4f6ac244b03bef7a7a37963614d16804
- Reviewer concern remaining after the lesson: The conclusion presents rounded percentages (34.38%, 19.61%, 12.58%) in addition to the exact query values. Team guidance requests exact figures; use the full result values consistently or clearly label rounded values as display formatting.

Caveat: a single re-run with LLM variance. It shows the mechanism (lesson recalled, draft changes), not a statistical improvement.

## Draft AFTER the lesson (opening)

## Question Interpretation
The analyst asks for the churn rate by plan for the last 90 days. The ticket references `gold_member_ltv_features`, but per team practice churn rate comes from the governed metric view `denisse_febar.gold.member_retention_metrics` (built on `gold_member_scored`). `gold_member_ltv_features` is for tenure, engagement and per-member detail, so it was not used for this figure.

**Important caveat:** the governed churn measures have no date filter. The figures below are **all-time for paying members**, not the last 90 days. The Genie Agent itself asked whether the requester wanted the last 90 days or the default period, and the query that was run applied no date window.

**Clarifying question for the requester:** Do you accept an all-time churn figure for paying members by plan in place of a 90-day figure? If a true 90-day window is required, it would need a date-bounded source (for example, subscription event data), which is not available to the Genie Agent. How should we proceed?

## Method and Data Sources
- Source: governed metric view `denisse_febar.gold.member_retention_metrics`, queried through the Genie Agent.
- Measures used: `Paying Members` and `Churn Rate`, grouped by `Plan` (rows with `Plan IS NULL` excluded), ordered by churn rate descending.
- Population: paying members only. Free-trial members (`is_trial = true`) are excluded by definition in Unity Catalog.
- Time window: **none applied** (all-time). The "last 90 days" requirement was ... [truncated here; full drafts are stored in Lakebase oncall.review_packages]