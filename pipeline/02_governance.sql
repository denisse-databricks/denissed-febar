-- Unity Catalog governance for the Vitalia DS on-call build (applied; this workspace enforces governed-tag policies)
COMMENT ON CATALOG denisse_febar IS 'FE Bar: synthetic digital-health DS on-call review agent. All data is synthetic.';
ALTER SCHEMA denisse_febar.gold SET TAGS ('layer' = 'gold', 'data_classification' = 'internal');
ALTER SCHEMA denisse_febar.bronze SET TAGS ('layer' = 'bronze');
ALTER SCHEMA denisse_febar.silver SET TAGS ('layer' = 'silver');
ALTER MATERIALIZED VIEW denisse_febar.gold.gold_member_ltv_features SET TAGS ('domain' = 'customer', 'certified' = 'true');
ALTER TABLE denisse_febar.gold.gold_member_ltv_features ALTER COLUMN member_id SET TAGS ('pii_proxy' = 'member_identifier');
COMMENT ON COLUMN denisse_febar.gold.gold_member_ltv_features.is_trial IS 'TRUE for free-trial members. Trial rows have zero revenue; EXCLUDE from revenue/LTV metrics.';
COMMENT ON COLUMN denisse_febar.gold.gold_member_ltv_features.churned IS 'TRUE if the member cancelled. Label for churn analysis.';
COMMENT ON COLUMN denisse_febar.gold.gold_member_ltv_features.total_revenue_to_date IS 'Sum of renewal amounts over the last 6 billing cycles (USD).';

-- PHI control: column mask on the member identifier. Replace <PHI_READERS_GROUP> with an access-controlled group.
-- Only human users (email logins) in the group see the raw id; service principals and everyone else see a stable one-way pseudonym.
CREATE OR REPLACE FUNCTION denisse_febar.gold.mask_member_id(member_id STRING) RETURNS STRING
RETURN CASE WHEN is_member('<PHI_READERS_GROUP>') AND current_user() LIKE '%@%' THEN member_id ELSE concat('masked-', substr(sha2(member_id, 256), 1, 10)) END;
ALTER TABLE denisse_febar.gold.gold_member_scored ALTER COLUMN member_id SET MASK denisse_febar.gold.mask_member_id;
ALTER MATERIALIZED VIEW denisse_febar.gold.gold_member_ltv_features ALTER COLUMN member_id SET MASK denisse_febar.gold.mask_member_id;
