# Vitalia DS On-Call Review Agent (FE Bar build)

**Industry:** digital health / subscriptions. **Customer:** Vitalia, a synthetic company. **All data is synthetic; no real customer data is in this repo.**

## The business problem
About 160 analytics tickets a month reach a four-person data science on-call rotation. Answers take days, trial members get counted as revenue, "correlates with" gets reported as "causes", and what one person learns is lost at the weekly rotation. The agent drafts a four-section Review Package in about 30 seconds from governed data; a model from a different vendor reviews it independently; a human accepts, edits or rejects; every decision can save a lesson that the next draft applies.

## Industry alignment
Databricks Healthcare & Life Sciences Industry Outcome Map, Healthcare: Payer / Provider, Health Plan Outcomes. Use cases addressed: **Predict Member Churn** (under Enroll & Retain Members) and **Deliver Digital Health Application** (under Personalize Engagement). Vitalia is a direct-to-consumer digital health program with paid member plans, which is the nearest fit; no outcome map matches a subscription health app exactly.
- **Buyers:** the executive sponsor (VP Data or growth analytics) cares about retained revenue and decision speed; the domain owner (data science on-call lead) cares about hours and answer quality.
- **Regulatory context:** health data is regulated (HIPAA in the US). This build uses synthetic, non-PHI data only. With real member data the design would add Unity Catalog column masks and tags on identifiers, restrict Genie and the app to masked views, use UC audit logs for access review, and use only HIPAA-eligible features. **These controls are not implemented here.**

Business deck: [deck/Vitalia_DS_OnCall_Review_Agent.pdf](deck/Vitalia_DS_OnCall_Review_Agent.pdf) (text copy: `.txt`).

## How the six required stages connect
```
raw JSON (members, events, tickets)
  -> Lakeflow pipeline: bronze -> silver -> gold, expectations, Auto CDC dedup
  -> Unity Catalog: tags, comments, governed metric view (trials excluded by definition)
  -> ML: churn model registered in UC and served; batch scoring through the endpoint writes gold_member_scored
  -> Genie Agent over the metric view (the agent's governed data tool)
  -> Lakebase: ticket queue, drafts, reviewer decisions, team memory
  -> Review agent: recall memory -> Genie -> Claude drafts -> GPT reviews -> MLflow traces
  -> Databricks App (Streamlit): human accept / edit / reject, lessons saved back to memory
  -> Job syncs decisions to Delta (agent_review_outcomes); Genie answers questions about the agent itself
```

| FE Bar stage | What is here | Where |
|---|---|---|
| Lakeflow | Serverless declarative pipeline, 3 bronze / 3 silver (+2 Auto CDC) / 3 gold objects, data-quality expectations | `pipeline/vitalia_pipeline.sql` |
| Unity Catalog | Catalog `denisse_febar`, schema tags, column comments, metric view `member_retention_metrics` | `pipeline/02_governance.sql`, `03_metric_view.sql` |
| Lakebase | Project `dsoncall-febar`, schema `oncall` (queue, packages, decisions, team memory), least-privilege role for the app | `lakebase/` |
| ML | Gradient-boosted churn model, UC registry, serving endpoint `febar-churn-model` returning probabilities; every member is scored through the endpoint | `ml/` |
| Gen AI | Claude Sonnet 5.5 drafts, GPT-5.6 Terra reviews independently, MLflow tracing, offline eval | `agent/` |
| Genie Agent | "Vitalia Churn & Revenue Analyst" over the metric view and member features | `genie/build_genie_space.py` |
| Databricks App | Streamlit review UI running as its own service principal | `app/` |

## Results (all committed as text in `evidence/`)
| Evidence | Finding |
|---|---|
| [01_build_stages.md](evidence/01_build_stages.md) | Events 35,025 raw -> 34,639 clean, tickets 167 -> 160; AUC 0.75; Lakebase loaded (160 tickets, 5 lessons) |
| [09_decisions_to_delta.md](evidence/09_decisions_to_delta.md) | Lakebase decisions synced to Delta; Genie answers "how often are drafts accepted as-is?" (currently 0 human reviews) |
| [08_endpoint_scoring.md](evidence/08_endpoint_scoring.md) | Served model returns probabilities; 6,000 members scored through the endpoint; results match training-time scores to the dollar |
| [05_review_agent_run.md](evidence/05_review_agent_run.md) | 6 tickets: 3 approved, 3 sent back by the independent reviewer; median 32 s to a first draft |
| [06_eval_and_learning_loop.md](evidence/06_eval_and_learning_loop.md) | MLflow judges: safety, relevance, structure, no-causal-claims 1.0; honest-about-gaps 0.5; exact-figures 0.33. One ticket moved REVISE -> APPROVE after a saved lesson |
| [07_app_smoke_test.md](evidence/07_app_smoke_test.md) | App queries, service-principal privileges and write path verified |

## Measured vs modeled
Measured in the build: 32 s median draft time, reviewer verdicts, eval scores, row counts. **Modeled (assumptions, not measurements):** about 2 days and 3.5 hours per ticket today, 1 hour to review a draft, therefore about 560 -> 160 data science hours a month (about 2.5 people). The deck labels each. The dollar value uses about $100 an hour: Levels.fyi US median data scientist total compensation, $182,350 (3,087 salaries, 2026-11-28), is about $88 an hour at 2,080 hours, plus an assumed 15% for benefits. That gives about $480K a year of freed capacity ($360K to $680K from the 25th to 75th percentile); a national median, not the customer's cost.

## Honest limitations
- Synthetic data with built-in signal. The churn model is a pattern demo (AUC 0.75), not production accuracy.
- The only recorded decision is the **scripted** learning-loop demo, so the acceptance rate is not yet meaningful; the learning-loop result is one run; it shows the mechanism, not a statistical improvement.
- The eval exposes a real weakness: drafts round percentages in the conclusion (exact-figures 0.33). That is the next lesson to teach.
- The app's Submit-decision button has not been exercised by a live click; its privileges and SQL are covered by `tests/app_smoke_test.py`.
- n = 6 tickets and LLM judges: treat scores as directional.

## Run order (Databricks workspace with serverless, Unity Catalog, Lakebase, Apps)
1. `data/01_generate_raw_data.py` (notebook) writes JSON to the volume `denisse_febar.raw.landing`.
2. Create a serverless pipeline with `pipeline/vitalia_pipeline.sql` (default catalog `denisse_febar`, schema `bronze`) and run it.
3. Run `pipeline/02_governance.sql`, then `03_metric_view.sql` (the metric view is created as JSON-form YAML).
4. `ml/02_train_churn_model.py`, deploy the latest model version with `databricks serving-endpoints create` (requirements are pinned in the notebook so the container builds), then run `ml/03_score_via_endpoint.py` to score every member through the endpoint.
5. `databricks postgres create-project dsoncall-febar`, then `lakebase/03_setup_lakebase.py`.
6. `genie/build_genie_space.py` prints the Genie payload; create the space with `databricks genie create-space` and set `GENIE_SPACE_ID` in `agent/review_agent.py`.
7. Copy `agent/review_agent.py` to `/Workspace/Users/<you>/febar/`, then run `agent/04_run_review_agent.py` and `05_eval_and_learning_loop.py`.
8. `lakebase/05_sync_decisions_to_delta.py` as a job syncs decisions to Delta; add `gold.agent_review_outcomes` to the Genie space (the builder already includes it).
9. Create the app with resources (warehouse, Genie space, two serving endpoints, MLflow experiment), create its Postgres role, run `lakebase/04_grant_app_role.py`, then `app/stage.sh` and `databricks apps deploy`.

Workspace-specific values to change: catalog name, Lakebase project, Genie space id, app service principal id.

## Build notes: tools, workflow, trade-offs
- **Tools:** built with Claude Code (Databricks CLI and skills), running Databricks serverless notebooks and jobs. Inside the product: Claude Sonnet 5.5 (drafting), GPT-5.6 Terra (review), MLflow tracing and `genai.evaluate`.
- **Workflow:** story and KPIs first, then each stage built, run and verified before the next; evidence captured as text from real runs.
- **Trade-offs:** a different-vendor reviewer instead of self-grading (independence over cost); governed metric view instead of rules in a prompt (trial exclusion is a property of the data); Streamlit instead of AppKit (speed, Python-only team); least-privilege app role instead of broad admin; honest 'modeled' labels instead of inflated impact.
- **Problems found and fixed during the build:** serving image failed on a numpy / scikit-learn mismatch (pinned requirements); the reviewer first flagged everything because it lacked ticket and memory context (now passed); trace ids were being saved from the previous ticket; a seeded lesson went stale after the metric view was built (the reviewer caught it); workspace tag policies rejected free-form tag values.
