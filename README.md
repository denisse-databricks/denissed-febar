# Vitalia DS On-Call Review Agent (FE Bar build)

**Industry:** digital health / subscriptions. **Customer:** Vitalia, a synthetic company. **All data is synthetic; no real customer data is in this repo.**

## The business problem
About 160 analytics tickets a month reach a four-person data science on-call rotation. Answers take days, trial members get counted as revenue, "correlates with" gets reported as "causes", and what one person learns is lost at the weekly rotation. The agent drafts a four-section Review Package in about 30 seconds from governed data; a model from a different vendor reviews it independently; a human accepts, edits or rejects; every decision can save a lesson that the next draft applies.

## Industry alignment
Databricks Healthcare & Life Sciences Industry Outcome Map, Healthcare: Payer / Provider, Health Plan Outcomes. Use cases addressed: **Predict Member Churn** (under Enroll & Retain Members) and **Deliver Digital Health Application** (under Personalize Engagement). Vitalia is a direct-to-consumer digital health program with paid plans, the nearest fit; no map matches a subscription health app exactly.
- **Buyers and scorecards (typical, to confirm with the customer):** executive sponsor (VP growth analytics): member retention and revenue retained; finance partner: marketing spend efficiency and forecast accuracy; on-call lead: time to first response, backlog, rework rate. The build speeds and de-risks the decisions behind them; it does not cut churn by itself.
- **Positioning (our view, not a market study):** members switch apps easily, so learning fastest why they leave is the edge. Versus hiring more data scientists (about $480K a year for the same capacity), a generic chatbot (no governed trial rule or independent check), dashboards (known questions only) or separate tools (more to govern), one governed journey is the differentiator.
- **Regulatory context:** health data is regulated (HIPAA in the US); this build is synthetic and non-PHI. Implemented: a Unity Catalog column mask on `member_id` (authorized readers see raw ids, others a stable pseudonym), the identifier hidden from Genie, and audit-log review. **Not implemented:** row filters, a HIPAA-eligible-feature review, a dedicated PHI-readers group. Non-member execution is unverified (`evidence/10_phi_controls.md`).

Deck: [deck/Vitalia_DS_OnCall_Review_Agent.pdf](deck/Vitalia_DS_OnCall_Review_Agent.pdf).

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
| Lakeflow | Serverless pipeline: 3 bronze, 3 silver (+2 Auto CDC), 3 gold objects, expectations | `pipeline/vitalia_pipeline.sql` |
| Unity Catalog | Catalog `denisse_febar`, schema tags, column comments, metric view `member_retention_metrics` | `pipeline/02_governance.sql`, `03_metric_view.sql` |
| Lakebase | Project `dsoncall-febar`, schema `oncall` (queue, packages, decisions, team memory), least-privilege role for the app | `lakebase/` |
| ML | Churn model in the UC registry, served on `febar-churn-model` (returns probabilities); all members scored through it | `ml/` |
| Gen AI | Claude Sonnet 5.5 drafts, GPT-5.6 Terra reviews independently, MLflow tracing, offline eval | `agent/` |
| Genie Agent | "Vitalia Churn & Revenue Analyst" over the metric view and member features | `genie/build_genie_space.py` |
| Databricks App | Streamlit review UI running as its own service principal | `app/` |

## Results (all committed as text in `evidence/`)
| Evidence | Finding |
|---|---|
| [01_build_stages.md](evidence/01_build_stages.md) | Events 35,025 -> 34,639 clean, tickets 167 -> 160; AUC 0.75; Lakebase loaded |
| [09_decisions_to_delta.md](evidence/09_decisions_to_delta.md) | Decisions synced to Delta; Genie answers "how often are drafts accepted as-is?" (0 human reviews so far) |
| [08_endpoint_scoring.md](evidence/08_endpoint_scoring.md) | Endpoint returns probabilities; 6,000 members scored through it; matches training-time scores |
| [05_review_agent_run.md](evidence/05_review_agent_run.md) | 6 tickets: 3 approved, 3 sent back by the reviewer; median 32 s to a first draft |
| [06_eval_and_learning_loop.md](evidence/06_eval_and_learning_loop.md) | MLflow judges: safety, relevance, structure, no-causal-claims 1.0; honest-about-gaps 0.5; exact-figures 0.33. REVISE -> APPROVE after a saved lesson |
| [07_app_smoke_test.md](evidence/07_app_smoke_test.md) | App queries, service-principal privileges, write path |
| [10_phi_controls.md](evidence/10_phi_controls.md) | Column mask on member ids, hidden from Genie; 6,000 unique pseudonyms |

## Measured vs modeled
Measured: 32 s median draft time, reviewer verdicts, eval scores, row counts. **Modeled (assumptions, not measurements):** about 2 days and 3.5 hours per ticket today, 1 hour to review a draft, therefore about 560 -> 160 data science hours a month (about 2.5 people). The dollar value uses about $100 an hour: Levels.fyi US median data scientist total compensation, $182,350 (3,087 salaries, 2026-11-28), is about $88 an hour at 2,080 hours, plus an assumed 15% for benefits. That gives about $480K a year of freed capacity ($360K to $680K from the 25th to 75th percentile); a national median, not the customer's cost. The deck labels each.

## Honest limitations
- Synthetic data with built-in signal; the churn model (AUC 0.75) is a pattern demo, not production accuracy.
- The only recorded decision is the **scripted** learning-loop demo (one run): it shows the mechanism, not a statistical improvement, and the acceptance rate is not yet meaningful.
- The eval exposes a real weakness: drafts round percentages in the conclusion (exact-figures 0.33), the next lesson to teach. n = 6 tickets and LLM judges: directional only.
- The app's Submit-decision button has not been exercised by a live click; its privileges and SQL are covered by `tests/app_smoke_test.py`.

## Run order (Databricks workspace with serverless, Unity Catalog, Lakebase, Apps)
1. `data/01_generate_raw_data.py` (notebook) writes JSON to the volume `denisse_febar.raw.landing`.
2. Create a serverless pipeline from `pipeline/vitalia_pipeline.sql` (catalog `denisse_febar`, schema `bronze`) and run it.
3. Run `pipeline/02_governance.sql` (set the PHI group), then `03_metric_view.sql`.
4. `ml/02_train_churn_model.py`, deploy the latest model version with `databricks serving-endpoints create`, then run `ml/03_score_via_endpoint.py`.
5. `databricks postgres create-project dsoncall-febar`; run `lakebase/03_*`.
6. `genie/build_genie_space.py` prints the Genie payload; create the space with `databricks genie create-space` and set `GENIE_SPACE_ID` in `agent/review_agent.py`.
7. Copy `agent/review_agent.py` to `/Workspace/Users/<you>/febar/`; run `agent/04_*` and `05_*`.
8. `lakebase/05_sync_decisions_to_delta.py` as a job syncs decisions to Delta; add `gold.agent_review_outcomes` to the Genie space.
9. Create the app with its resources (warehouse, Genie space, two model endpoints, MLflow experiment) and Postgres role, run `lakebase/04_grant_app_role.py`, then `app/stage.sh` and `databricks apps deploy`.

Change per workspace: catalog, Lakebase project, Genie space id, app principal id.

## Build notes: tools, workflow, trade-offs
- **Tools:** Claude Code with the Databricks CLI and skills, running serverless notebooks and jobs. In the product: Claude Sonnet 5.5 (drafting), GPT-5.6 Terra (review), MLflow tracing and `genai.evaluate`.
- **Workflow:** story and KPIs first, then each stage built, run and verified in turn.
- **Trade-offs:** a different-vendor reviewer instead of self-grading (independence over cost); governed metric view instead of rules in a prompt (trial exclusion is a property of the data); Streamlit instead of AppKit (speed); least-privilege app role instead of broad admin; honest 'modeled' labels over inflated impact.
- **Problems found and fixed during the build:** serving image failed on a numpy / scikit-learn mismatch (pinned); the reviewer flagged everything until given ticket and memory context; trace ids came from the previous ticket; a seeded lesson went stale after the metric view (the reviewer caught it); tag policies rejected free-form values.
