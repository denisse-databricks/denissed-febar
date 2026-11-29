"""Builds the opening slides (Intro / What we heard / How we fix it / Agenda) from a copy of the team template deck.
Usage: python3 build_deck.py <presentation_id> <access_token>
Idempotent: removes slides created by earlier runs (object ids prefixed 'febar_') and the template's sample slides."""
import json, os, sys, urllib.request

PID, TOKEN = sys.argv[1], sys.argv[2]
H = {"Authorization": f"Bearer {TOKEN}", "x-goog-user-project": os.environ["GOOGLE_QUOTA_PROJECT"], "Content-Type": "application/json"}

def call(method, url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers=H, method=method)
    return json.load(urllib.request.urlopen(req))

def batch(reqs):
    return call("POST", f"https://slides.googleapis.com/v1/presentations/{PID}:batchUpdate", {"requests": reqs})

LTITLE, L3, L3CARDS, LBASIC = "g3e39cfa5aac_1_6", "g3e39cfa5aac_1_64", "g3e39cfa5aac_1_88", "g3e39cfa5aac_1_36"

def slide(sid, layout, mapping, texts):
    """mapping: {(type, index): objectId}; texts: {objectId: text}"""
    reqs = [{"createSlide": {"objectId": sid, "slideLayoutReference": {"layoutId": layout},
             "placeholderIdMappings": [{"layoutPlaceholder": ({"type": t, "index": i} if i else {"type": t}), "objectId": oid}
                                       for (t, i), oid in mapping.items()]}}]
    reqs += [{"insertText": {"objectId": oid, "text": txt}} for oid, txt in texts.items()]
    return reqs

intro = slide("febar_s0", LTITLE, {("CENTERED_TITLE", 0): "febar_s0_t", ("SUBTITLE", 0): "febar_s0_sub", ("SUBTITLE", 1): "febar_s0_meta"}, {
    "febar_s0_t": "Faster, trusted churn answers for Vitalia",
    "febar_s0_sub": "A governed AI review agent for the data science on-call team",
    "febar_s0_meta": "Synthetic customer and data  |  November 2026"})

heard = slide("febar_s1", L3, {("TITLE", 0): "febar_s1_t", ("SUBTITLE", 0): "febar_s1_sub",
        ("SUBTITLE", 3): "febar_s1_h1", ("SUBTITLE", 4): "febar_s1_h2", ("SUBTITLE", 5): "febar_s1_h3",
        ("BODY", 0): "febar_s1_b1", ("BODY", 1): "febar_s1_b2", ("BODY", 2): "febar_s1_b3"}, {
    "febar_s1_t": "What we heard",
    "febar_s1_sub": "Four on-call data scientists, about 160 analytics tickets a month, and decisions waiting on answers",
    "febar_s1_h1": "Answers take too long",
    "febar_s1_b1": "“I wait about two days for a churn number.”\nAbout 560 data science hours a month go to ticket work (modeled)",
    "febar_s1_h2": "We can't always trust them",
    "febar_s1_b2": "“Trial members got counted as revenue.”\n“It said paid social causes churn. Does it?”",
    "febar_s1_h3": "We forget what we learn",
    "febar_s1_b3": "“The lessons leave with the rotation.”\nFour data scientists rotate weekly; fixes live in people's heads"})

fix = slide("febar_s2", L3CARDS, {("TITLE", 0): "febar_s2_t", ("SUBTITLE", 0): "febar_s2_sub",
        ("SUBTITLE", 1): "febar_s2_h1", ("SUBTITLE", 2): "febar_s2_h2", ("SUBTITLE", 3): "febar_s2_h3",
        ("BODY", 0): "febar_s2_b1", ("BODY", 1): "febar_s2_b2", ("BODY", 2): "febar_s2_b3"}, {
    "febar_s2_t": "How we fix it with Databricks",
    "febar_s2_sub": "One governed journey: Lakeflow, Unity Catalog, ML, Genie, Lakebase, app",
    "febar_s2_h1": "Faster",
    "febar_s2_b1": "A draft in about 30 seconds\nThe agent asks a Genie Agent over governed data and writes a four-section Review Package\nMeasured median: 32 s",
    "febar_s2_h2": "More trustworthy",
    "febar_s2_b2": "A governed metric view excludes trials by definition\nA second model from another vendor reviews every draft\nAssociation is never reported as cause",
    "febar_s2_h3": "Smarter every week",
    "febar_s2_b3": "Every accept, edit or reject saves a lesson in Lakebase\nThe next draft applies it\nThe team's knowledge outlives the rotation"})

agenda = slide("febar_s3", LBASIC, {("TITLE", 0): "febar_s3_t", ("SUBTITLE", 0): "febar_s3_sub", ("BODY", 0): "febar_s3_b"}, {
    "febar_s3_t": "Agenda",
    "febar_s3_sub": "One ticket, from request to decision",
    "febar_s3_b": "The business problem and what it costs\nLive: one ticket from request to reviewed answer\nUnder the hood: Lakeflow, Unity Catalog, ML, Genie, Lakebase\nImpact: what we measured and what we modeled\nNext steps"})

# 1) create new slides  2) delete everything else (template samples and earlier febar_ runs)
pres = call("GET", f"https://slides.googleapis.com/v1/presentations/{PID}?fields=slides.objectId")
old = [s["objectId"] for s in pres.get("slides", [])]
batch([{"deleteObject": {"objectId": o}} for o in old if o.startswith("febar_")]) if any(o.startswith("febar_") for o in old) else None
pres = call("GET", f"https://slides.googleapis.com/v1/presentations/{PID}?fields=slides.objectId")
old = [s["objectId"] for s in pres.get("slides", [])]
batch(intro + heard + fix + agenda)
bullets = [{"createParagraphBullets": {"objectId": o, "textRange": {"type": "ALL"}, "bulletPreset": "BULLET_DISC_CIRCLE_SQUARE"}}
           for o in ("febar_s3_b",)]
batch(bullets)
if old:
    batch([{"deleteObject": {"objectId": o}} for o in old])
print("slides:", [s["objectId"] for s in call("GET", f"https://slides.googleapis.com/v1/presentations/{PID}?fields=slides.objectId").get("slides", [])])

