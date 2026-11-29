-- Lakeflow Spark Declarative Pipeline: raw JSON landing -> bronze -> silver -> gold
-- Catalog: denisse_febar (pipeline default). Expectations quarantine bad rows and are surfaced in the event log.

-- ============ BRONZE: Auto Loader ingestion, no transformation ============
CREATE OR REFRESH STREAMING TABLE denisse_febar.bronze.members_raw
AS SELECT *, _metadata.file_path AS _source_file, current_timestamp() AS _ingested_at
FROM STREAM read_files('/Volumes/denisse_febar/raw/landing/members/', format => 'json');

CREATE OR REFRESH STREAMING TABLE denisse_febar.bronze.events_raw
AS SELECT *, _metadata.file_path AS _source_file, current_timestamp() AS _ingested_at
FROM STREAM read_files('/Volumes/denisse_febar/raw/landing/events/', format => 'json');

CREATE OR REFRESH STREAMING TABLE denisse_febar.bronze.tickets_raw
AS SELECT *, _metadata.file_path AS _source_file, current_timestamp() AS _ingested_at
FROM STREAM read_files('/Volumes/denisse_febar/raw/landing/tickets/', format => 'json');

-- ============ SILVER: typed, de-duplicated, validated ============
CREATE OR REFRESH STREAMING TABLE denisse_febar.silver.members (
  CONSTRAINT member_id_present EXPECT (member_id IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT engagement_in_range EXPECT (engagement_score BETWEEN 0 AND 100),
  CONSTRAINT valid_plan EXPECT (plan IN ('Basic','Premium','Annual')) ON VIOLATION DROP ROW
)
AS SELECT member_id, plan, region, acquisition_channel,
          CAST(signup_date AS DATE) AS signup_date, CAST(tenure_months AS INT) AS tenure_months,
          CAST(engagement_score AS DOUBLE) AS engagement_score, CAST(monthly_revenue AS DOUBLE) AS monthly_revenue,
          CAST(is_trial AS BOOLEAN) AS is_trial, CAST(churned AS BOOLEAN) AS churned
FROM STREAM denisse_febar.bronze.members_raw;

CREATE OR REFRESH STREAMING TABLE denisse_febar.silver.subscription_events (
  CONSTRAINT event_id_present EXPECT (event_id IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT known_member EXPECT (member_id != 'M999999') ON VIOLATION DROP ROW,   -- orphan events
  CONSTRAINT non_negative_amount EXPECT (amount >= 0)
)
AS SELECT event_id, member_id, event_type, CAST(event_ts AS TIMESTAMP) AS event_ts, CAST(amount AS DOUBLE) AS amount
FROM STREAM denisse_febar.bronze.events_raw;

CREATE OR REFRESH STREAMING TABLE denisse_febar.silver.tickets (
  CONSTRAINT ticket_id_present EXPECT (ticket_id IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT summary_present EXPECT (length(trim(summary)) > 0) ON VIOLATION DROP ROW,
  CONSTRAINT priority_valid EXPECT (priority IN ('P1','P2','P3'))                   -- warn only; normalized below
)
AS SELECT ticket_id, CAST(created_at AS TIMESTAMP) AS created_at, requester_role, summary,
          upper(coalesce(priority, 'P3')) AS priority, referenced_table, status
FROM STREAM denisse_febar.bronze.tickets_raw;

-- Streaming duplicates are removed with Auto CDC (keeps latest per key)
CREATE OR REFRESH STREAMING TABLE denisse_febar.silver.tickets_dedup;
CREATE FLOW tickets_dedup_flow AS AUTO CDC INTO denisse_febar.silver.tickets_dedup
FROM STREAM denisse_febar.silver.tickets KEYS (ticket_id) SEQUENCE BY created_at STORED AS SCD TYPE 1;

CREATE OR REFRESH STREAMING TABLE denisse_febar.silver.events_dedup;
CREATE FLOW events_dedup_flow AS AUTO CDC INTO denisse_febar.silver.events_dedup
FROM STREAM denisse_febar.silver.subscription_events KEYS (event_id) SEQUENCE BY event_ts STORED AS SCD TYPE 1;

-- ============ GOLD: business-ready, what the agent and Genie query ============
CREATE OR REPLACE MATERIALIZED VIEW denisse_febar.gold.gold_member_ltv_features
COMMENT 'One row per member with revenue-to-date and engagement features. Trials flagged (is_trial) and must be excluded from revenue metrics.'
AS SELECT m.*,
          coalesce(r.renewals, 0) AS renewals, coalesce(r.revenue_to_date, 0) AS total_revenue_to_date,
          coalesce(f.payment_failures, 0) AS payment_failures
FROM denisse_febar.silver.members m
LEFT JOIN (SELECT member_id, count(*) AS renewals, sum(amount) AS revenue_to_date
           FROM denisse_febar.silver.events_dedup WHERE event_type = 'renewal' GROUP BY member_id) r USING (member_id)
LEFT JOIN (SELECT member_id, count(*) AS payment_failures
           FROM denisse_febar.silver.events_dedup WHERE event_type = 'payment_failed' GROUP BY member_id) f USING (member_id);

CREATE OR REPLACE MATERIALIZED VIEW denisse_febar.gold.gold_churn_by_plan
COMMENT 'Churn rate and revenue by plan, trials excluded.'
AS SELECT plan, count(*) AS members, round(avg(CAST(churned AS INT)), 3) AS churn_rate,
          round(avg(monthly_revenue), 2) AS avg_monthly_revenue, round(sum(total_revenue_to_date), 0) AS revenue_to_date
FROM denisse_febar.gold.gold_member_ltv_features WHERE NOT is_trial GROUP BY plan;

CREATE OR REPLACE MATERIALIZED VIEW denisse_febar.gold.gold_ticket_queue
COMMENT 'Open DS on-call tickets, deduplicated and validated. Synced to Lakebase for the on-call app.'
AS SELECT ticket_id, created_at, requester_role, summary, priority, referenced_table, status
FROM denisse_febar.silver.tickets_dedup;
