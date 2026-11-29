# Closing the loop: Lakebase decisions to Delta to Genie (e2-demo-west)

Job `febar-sync-decisions-to-delta` (run 180174651188225, SUCCESS) reads Review Packages and human decisions from Lakebase and writes
`denisse_febar.gold.agent_review_outcomes`, one row per drafted package with the independent AI verdict, scores, latency and the latest human decision.
Reviewer identity is reduced to a type (human or scripted demo); no emails are stored.

Result: 6 rows, 1 decided (the scripted learning-loop demo, reviewer_type 'scripted demo'), 0 accepted as-is; AI verdicts: 5 APPROVE, 1 REVISE.
The acceptance rate is therefore not yet meaningful. It becomes real once on-call reviewers submit decisions in the app and the job runs again.

The table is attached to the Genie Agent, so the agent can be asked about itself. Live answers after the change (the first two confirm the business answers did not regress):

Q: Which region has the most revenue at risk?
SQL: WITH ranked_regions AS ( SELECT `Region`, MEASURE(`Revenue At Risk`) AS `revenue_at_risk`, MEASURE(`High Risk Members`) AS `high_risk_member ...
TEXT: **EMEA** has the most revenue at risk, with revenue at risk of **90,228.45** and **214** high-risk members. In this result set, **EMEA** is the top region by revenue at risk.

Q: Does paid social cause higher churn than other channels?
SQL: SELECT `Acquisition Channel`, MEASURE(`Paying Members`) AS `paying_members`, MEASURE(`Churned Members`) AS `churned_members`, MEASURE(`Churn ...
TEXT: This result shows an **association**, not proof of cause: **paid_social** has the **highest churn rate** among the 5 acquisition channels shown at **29.7%** (**323** churned out of **1,086** paying members), compared with **22.1%– ...

Q: How often are drafts accepted as-is?
SQL: SELECT COUNT_IF(`accepted_as_is`) AS `accepted_as_is`, COUNT_IF(`decided`) AS `reviewed`, try_divide(COUNT_IF(`accepted_as_is`),NULLIF(COUNT ...
TEXT: Drafts were accepted as-is **0** times, and the number of reviewed drafts was **0**, so the accepted-as-is rate is **null** because there were no reviewed drafts in `agent_review_outcomes` after excluding reviewer type `scripted d ...

Q: Which tickets did the independent reviewer send back?
SQL: SELECT `ticket_id`, `question`, `ai_verdict`, `correctness` FROM `denisse_febar`.`gold`.`agent_review_outcomes` WHERE `ai_verdict` IN ('REVI ...
TEXT: The independent reviewer sent back **ticket DSO-1006** for the question **"Which region has the biggest revenue at risk from churn this quarter?"** with **ai_verdict = REVISE** and **correctness = 3**. In the visible result, **DSO ...
