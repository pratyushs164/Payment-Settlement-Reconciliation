# Payment Settlement Reconciliation

Portfolio project for reconciling payment processor settlements against internal
transactions. The pipeline uses Python, PySpark, Delta Lake, Databricks Unity
Catalog, AWS S3, PostgreSQL, DMS, and Airflow.

## Repository layout

- `generator/` — synthetic source data
- `pipelines/bronze/`, `pipelines/silver/`, `pipelines/gold/` — data processing
- `dags/` — Airflow orchestration
- `tests/` — pytest tests
- `infra/` — infrastructure smoke tests and configuration
- `docs/` — setup and project documentation

See [docs/setup.md](docs/setup.md) for AWS and Databricks setup.
