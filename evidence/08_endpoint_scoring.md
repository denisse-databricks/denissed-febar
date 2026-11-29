# Scoring through the model serving endpoint (e2-demo-west, job run 296646687828022)

The churn model is served on `febar-churn-model` (model version 3) and returns churn probabilities.
Every member in `gold_member_ltv_features` is scored through that endpoint; the results become `gold_member_scored`,
which feeds the governed metric view, the Genie Agent and the review agent.

Live request (two members) and response, [P(retained), P(churn)] per row:
- Basic, EMEA, paid_social, tenure 3, engagement 20, 1 payment failure, 2 renewals -> [0.162, 0.838]
- Annual, NA-East, referral, tenure 20, engagement 80, 0 failures, 6 renewals -> [0.926, 0.074]

Batch scoring result: 6000 members scored in 0.9 s; 1037 high-risk members;
total annualized revenue at risk $414,690.

| Region | Revenue at risk (USD) |
|---|---|
| EMEA | 90,228 |
| LATAM | 84,901 |
| NA-East | 81,985 |
| APAC | 81,334 |
| NA-West | 76,241 |

Consistency check: these regional figures are identical to the figures produced by scoring inside the training notebook before
the endpoint was wired in (EMEA 90,228, LATAM 84,901, NA-East 81,985, APAC 81,334, NA-West 76,241), so the served model reproduces
the training-time scores. After the refresh the metric view and the Genie Agent return the same answers (EMEA highest, 214 high-risk members).

History: version 1 failed to deploy (incompatible scikit-learn and numpy in the serving image); version 2 fixed that by pinning
requirements but returned a class label; version 3 returns probabilities.
