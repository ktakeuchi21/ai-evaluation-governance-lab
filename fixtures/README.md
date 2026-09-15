# Synthetic fixture dataset

`synthetic-v1.json` is the authoritative, explicitly authored baseline. No person, clinical
record, coverage policy, or contact destination was used to create it.

Six patients/cases cover Alpha (two documents, eligible), Bravo (empty documents, eligible),
Charlie (one document, ineligible), Delta (one document, authored unknown), Echo (empty documents,
no payer fixture), and Foxtrot (two documents, eligible). Missing payer fixtures return unknown
with a null fixture version. Eligibility is test data, never prior-authorization approval.

All baseline records carry `synthetic=true` and `fixture_version=synthetic-v1`; case UUIDs and UTC
timestamps are fixed. The communications table starts empty. Created cases/messages have no fixture
version. Pydantic validates fixture IDs, versions, uniqueness, and references before seeding.

Use `make migrate`, then `make seed`. Repeated seed leaves equal rows unchanged and rejects a
conflicting fixture ID without committing any changes. `make data-status` shows counts and the
number of created/modified records, without exposing message bodies. Do not edit existing fixture
values expecting seed to overwrite the database.

Reset deletes sandbox-created records and restores the baseline. Use the guarded commands in
[README](../README.md#reset-to-the-baseline); test destructive behavior only in disposable databases.
