# Incident runbook — quality on-call

The demo intentionally injects faults in orders for 2026-12-21. This is not real operational data.

| Rule | First checks | Remediation |
|---|---|---|
| Freshness | Confirm source export job and date/time zone; compare upstream maximum timestamp | Restore missing feed and rerun dated snapshot; don't overwrite historical source |
| Volume drop | Compare upstream count, file size, scheduling, partition filters | Backfill only after identifying missing partition; never lower threshold to dismiss genuine loss |
| Duplicates | Inspect duplicate key groups and ingestion retry history | Deduplicate by an approved winning-record policy; fix replay idempotency upstream |
| Null customer | Inspect upstream order-to-customer mapping and schema changes | Repair missing reference, quarantine invalid order rows if policy allows |
| Value range | Check units, currency and sign semantics with table owner | Agree valid bounds; distinguish sales from returns before correction |

1. Run `python -m dq run --date YYYY-MM-DD --snapshot path/to/snapshot --fail-on-incident`. Exit 2 signals a failing rule.
2. Inspect `artifacts/report/check_results.csv` and compare row counts against prior quality-passing days.
3. Open an internal ticket with table, date, rule, observed and expected values; do not attach raw customer records.
4. Escalate to upstream data owner, document root cause and approved correction. Preserve snapshot evidence.
5. Rerun after repair. A same-day execution replaces that day's result; use a separate immutable database/archive for audit-grade replay history.
