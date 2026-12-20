# Project: payment settlement reconciliation (portfolio, learner-built)
Stack: Python, PySpark, Delta Lake, Databricks Free Edition (serverless, Unity Catalog),
AWS S3 / RDS Postgres / DMS, Apache Airflow 3 in Docker.
Layout: generator/  pipelines/bronze|silver|gold/  dags/  tests/  infra/  docs/
Rules:
- Money is integer paise. Never use floats.
- Every job takes a run date parameter and is safe to rerun.
- Business logic goes in pure DataFrame-to-DataFrame functions with pytest tests.
- No secrets in code. No RDDs, no cache/persist, no Scala.
- Only do the task asked. Keep diffs small. No new dependency without saying why.
Output:
- You only build. Do not teach or explain concepts unless I ask.

- Reply with the code changes and the command to run and verify them. Keep replies short.

Project state (end of Phase 1):
- Generated data is in data/generated: gateway/date=YYYY-MM-DD/events.jsonl,
  banks/bank=<bank>/date=<settlement_date>/settlement.csv (and settlement_v2.csv),
  ledger/ledger.csv. Truth files are in data/truth and must never be uploaded or read by pipelines.
- S3 prefix landing/ is the landing zone. Databricks Free Edition cannot use an external location,
  so infra/s3_to_volume.py mirrors S3 landing/ into /Volumes/workspace/recon/landing.
- Tables live in workspace.recon. Checkpoints go in /Volumes/workspace/recon/checkpoints.

