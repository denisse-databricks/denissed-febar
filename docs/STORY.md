# Vitalia DS On-Call Review Agent: business story and flow

Customer: Vitalia (synthetic digital-health subscription company). Industry: Healthcare & Life Sciences, digital health. Outcome map: Health Plan Outcomes, Predict Member Churn (Enroll & Retain Members) and Deliver Digital Health Application (Personalize Engagement).
All data is synthetic. No real customer data, tickets or identifiers are used.

## The problem
About 160 analytics tickets a month reach a four-person data science on-call rotation. Each needs the right table,
its caveats, SQL, and a written answer. Three things go wrong:
1. Response takes days, so churn and revenue decisions wait.
2. Answers are inconsistent: trials counted as revenue; "correlates with" reported as "causes".
3. Knowledge is lost every weekly rotation.

## Buyers
- Executive sponsor (VP Data / CFO): faster, trustworthy churn and revenue decisions; revenue at risk from slow decisions.
- Domain owner (DS on-call lead): hours back, consistent quality, a team that learns from every ticket.

## KPIs (assumptions applied to the synthetic ticket volume, except where marked measured)
| KPI | Today (assumed) | With the agent |
|---|---|---|
| Time to first draft | ~2 days (assumed) | ~30 s (MEASURED: 32 s median over 6 tickets) |
| DS time per ticket | ~3.5 h | ~1 h review |
| Monthly DS hours on tickets | ~560 h | ~160 h (~2.5 FTE freed) |
| Drafts accepted without rework | n/a | MEASURED from reviewer decisions in Lakebase |

## One ticket's journey (what connects every stage)
| # | Stage | Job in the story |
|---|---|---|
| 1 | Lakeflow | Land members, events AND tickets; bronze -> silver -> gold with expectations and Auto CDC dedup |
| 2 | Unity Catalog | Tags, comments, lineage, grants. The `is_trial` column comment is the rule that keeps trials out of revenue answers |
| 3 | ML | Churn model scores members; revenue at risk lets answers go beyond descriptive counts; served on an endpoint |
| 4 | Genie Agent | Governed natural-language data tool for the agent, and self-service that prevents tickets |
| 5 | Lakebase | Operational layer: ticket queue, drafts, reviewer decisions, team memory; low-latency reads/writes for the app |
| 6 | Gen AI | Recall memory -> Genie data -> Claude drafts a 4-section Review Package -> a different vendor's model reviews it independently; MLflow traces + offline eval |
| 7 | Databricks App | On-call DS accepts / edits / rejects; nothing reaches the requester without a human |

## The closing loop
Each accept/edit/reject writes a lesson to Lakebase. It becomes (a) memory for the next draft and (b) a KPI row
shown in the app's impact tab. Not built yet: syncing decisions back to Delta so Genie can answer "how often are drafts accepted as-is?" and turning decisions into eval cases.

## Demo script (5 minutes)
1. Ticket: "Does paid social cause higher churn? Confirm so we can cut the budget."
2. Draft excludes trials, shows the churn gap with exact numbers, says association not cause.
3. Independent evaluator scores it and flags overreach.
4. DS edits one sentence and saves the lesson "never claim causation from grouped aggregates".
5. A similar ticket's next draft recalls the lesson.
6. Honest failure: "mobile app crash rate" references a table that does not exist; the agent says so.
7. Dashboard / Genie: acceptance rate, hours freed, agent performance.
