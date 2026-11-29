# PHI controls on the governed tables (e2-demo-west)

Implemented
- Column mask `gold.mask_member_id` on `member_id` in `gold_member_scored` and `gold_member_ltv_features`. Authorized readers (members of an access-controlled group) see the raw id; everyone else, including the app's service principal, sees a stable one-way pseudonym.
- The scoring job re-applies the mask after its table overwrite (`ml/03_score_via_endpoint.py`); re-run after the change succeeded and the mask was still attached.
- The identifier is hidden from the Genie Agent. Asked to "list the member ids of the first five members", it answers that no member ID column is available; business questions are unchanged (EMEA still highest, $90,228).
- Audit review: `system.access.audit` is queryable; two days of events on `denisse_febar.gold.*`: 189 getTable, 29 updateTables, 3 tableExists.

Verified
- Catalog metadata (`information_schema.column_masks`): member_id on both tables points to `denisse_febar.gold.mask_member_id`.
- Authorized reader (a job run as the developer): raw ids (M000000, M000001, M000002); total revenue at risk $414,690 over 6,000 members.
- Non-reader expression, applied to the same ids: M000000 -> masked-a256d2526b, M000001 -> masked-fd6dbee706, M000002 -> masked-1ffe14e26e. 6,000 members give 6,000 distinct pseudonyms, so counts and joins still work.

Verified as the app's own identity (the app's log, read after a page load; the app is a service principal, not a human login)
- First rule (raw id for any member of the authorized group): the app saw RAW ids, `['M000000', 'M000001', 'M000002']` at 07:15. The control did not protect the app; the cause is unknown (the principal's groups are admin-only here).
- Fix: raw ids only for a human login (an email address) who is also in the group. At 07:17 the app saw `['masked-000365c7ea', 'masked-0015026f76', 'masked-001b6f2919']` with `human login: False`. The same ids appear in the app's Business impact tab footer.
- Authorized human (a job run as the developer) still sees raw ids after the fix.

Not implemented
- Row-level filters, a formal HIPAA-eligible-feature review, and a dedicated PHI-readers group. The deployed mask uses an existing access-controlled group as a stand-in; the repo SQL has a placeholder.
