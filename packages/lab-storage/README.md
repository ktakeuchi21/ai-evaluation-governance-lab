# lab-storage

Small PostgreSQL connection utility shared by service repositories. It supports a standard DSN,
bounded connection/statement/operation timeouts, dictionary rows, automatic transaction commit or
rollback, and connection closure. FastAPI errors expose a safe 503 without exception text or DSNs.

It contains no domain entities or cross-service SQL. Each service owns repository queries and SQL
migrations. Fixture administration resides in `scripts/manage_data.py` and is not a runtime API.
