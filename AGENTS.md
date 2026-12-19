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
<<<<<<< HEAD
- Reply with the code changes and the command to run and verify them. Keep replies short.
=======
- Reply with the code changes and the command to run and verify them. Keep replies short.
>>>>>>> 06b08da (chore: add AGENTS.md and .gitignore)
