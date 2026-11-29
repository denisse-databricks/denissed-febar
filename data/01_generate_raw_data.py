# Databricks notebook source
# MAGIC %md
# MAGIC # 01 - Generate synthetic raw data (landing zone)
# MAGIC Fully synthetic digital-health subscription company ("Vitalia"). No real customer data.
# MAGIC Writes JSON files to a Unity Catalog Volume, which the Lakeflow pipeline ingests with Auto Loader.

# COMMAND ----------
import json, random, hashlib
from datetime import date, datetime, timedelta
import numpy as np

CATALOG, SCHEMA, VOLUME = "denisse_febar", "raw", "landing"
spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.{VOLUME}")
BASE = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}"
rng = np.random.default_rng(42); random.seed(42)
N_MEMBERS, TODAY = 6000, date(2026, 11, 1)

# COMMAND ----------
# MAGIC %md ## Members: churn depends on plan, engagement and tenure (so the ML model has real signal)

# COMMAND ----------
plans = ["Basic", "Premium", "Annual"]
price = {"Basic": 17.0, "Premium": 42.0, "Annual": 29.0}
base_churn = {"Basic": 0.37, "Premium": 0.21, "Annual": 0.13}
regions = ["NA-East", "NA-West", "EMEA", "APAC", "LATAM"]
channels = ["organic", "paid_social", "partner", "referral", "app_store"]

members = []
for i in range(N_MEMBERS):
    plan = rng.choice(plans, p=[0.45, 0.30, 0.25])
    signup = TODAY - timedelta(days=int(rng.integers(30, 900)))
    tenure = max(1, (TODAY - signup).days // 30)
    engagement = float(np.clip(rng.normal(55, 20), 0, 100))
    channel = str(rng.choice(channels))
    logit = (np.log(base_churn[plan] / (1 - base_churn[plan]))
             - 0.035 * (engagement - 55) - 0.02 * min(tenure, 24)
             + (0.35 if channel == "paid_social" else 0))
    churned = bool(rng.random() < 1 / (1 + np.exp(-logit)))
    is_trial = bool(rng.random() < 0.06)  # trials: a known data caveat the agent must exclude
    members.append(dict(member_id=f"M{i:06d}", plan=str(plan), region=str(rng.choice(regions)),
        acquisition_channel=channel, signup_date=signup.isoformat(), tenure_months=tenure,
        engagement_score=round(engagement, 1), monthly_revenue=0.0 if is_trial else price[str(plan)],
        is_trial=is_trial, churned=churned))

def write_jsonl(rows, path):
    dbutils.fs.mkdirs(path.rsplit("/", 1)[0])
    dbutils.fs.put(path, "\n".join(json.dumps(r) for r in rows), overwrite=True)

write_jsonl(members, f"{BASE}/members/members_batch1.json")

# COMMAND ----------
# MAGIC %md ## Subscription events (renewals, payment failures, cancels)

# COMMAND ----------
events = []
for m in members:
    signup = date.fromisoformat(m["signup_date"])
    for k in range(min(m["tenure_months"], 6)):
        events.append(dict(event_id=f"E{len(events):07d}", member_id=m["member_id"],
            event_type="renewal", event_ts=datetime.combine(signup + timedelta(days=30 * (k + 1)), datetime.min.time()).isoformat(),
            amount=m["monthly_revenue"]))
    if m["churned"]:
        events.append(dict(event_id=f"E{len(events):07d}", member_id=m["member_id"], event_type="cancel",
            event_ts=datetime.combine(TODAY - timedelta(days=int(rng.integers(1, 120))), datetime.min.time()).isoformat(), amount=0.0))
    if rng.random() < 0.05:
        events.append(dict(event_id=f"E{len(events):07d}", member_id=m["member_id"], event_type="payment_failed",
            event_ts=datetime.combine(TODAY - timedelta(days=int(rng.integers(1, 200))), datetime.min.time()).isoformat(), amount=m["monthly_revenue"]))
# deliberate mess: 1% duplicates + 0.5% orphan member_ids
events += random.sample(events, int(len(events) * 0.01))
events += [dict(event_id=f"EX{j:05d}", member_id="M999999", event_type="renewal", event_ts="2026-10-01T00:00:00", amount=10.0) for j in range(40)]
for part in range(4):
    write_jsonl(events[part::4], f"{BASE}/events/events_part{part}.json")

# COMMAND ----------
# MAGIC %md ## On-call analytics tickets (the work the DS on-call team triages)

# COMMAND ----------
templates = [
 ("analyst", "What is the churn rate by plan for the last 90 days?", "gold_member_ltv_features"),
 ("pm", "Which acquisition channel brings the highest LTV members?", "gold_member_ltv_features"),
 ("marketing", "Does paid social cause higher churn? Please confirm so we can cut the budget.", "gold_member_ltv_features"),
 ("finance", "Give me average monthly revenue per plan excluding trials.", "gold_member_ltv_features"),
 ("pm", "How many members are at high churn risk in EMEA?", "gold_member_scored"),
 ("analyst", "Show engagement score distribution for churned vs retained Premium members.", "gold_member_ltv_features"),
 ("exec", "Which region has the biggest revenue at risk from churn this quarter?", "gold_member_scored"),
 ("growth", "What is average tenure of Annual members who churned?", "gold_member_ltv_features"),
 ("support", "How many payment failures occurred last month and what share cancelled after?", "silver_subscription_events"),
 ("analyst", "What is the mobile app crash rate by plan?", "does_not_exist"),  # unanswerable on purpose
]
tickets = []
for t in range(160):
    role, q, tbl = random.choice(templates)
    created = datetime(2026, 10, 1) + timedelta(hours=int(rng.integers(0, 24 * 30)))
    tickets.append(dict(ticket_id=f"DSO-{1000 + t}", created_at=created.isoformat(timespec="seconds"),
        requester_role=role, summary=q, priority=random.choice(["P1", "P2", "P3", None, "p2"]),
        referenced_table=tbl, status="open"))
tickets += random.sample(tickets, 6)                                   # duplicates
tickets += [dict(ticket_id=None, created_at="2026-10-15T00:00:00", requester_role="pm", summary="", priority="P3",
                 referenced_table=None, status="open")]                 # invalid: no id, no summary
write_jsonl(tickets, f"{BASE}/tickets/tickets_batch1.json")

print(f"members={len(members)} events={len(events)} tickets={len(tickets)}")
print(dbutils.fs.ls(BASE))
