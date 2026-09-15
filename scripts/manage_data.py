"""Explicit migrations, fixtures, and guarded reset for the synthetic sandbox."""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row
from pydantic import BaseModel, ValidationError, model_validator
from shared_models.domain import Contract
from shared_models.workspace import (
    CaseRecord,
    DocumentPatient,
    EligibilityResponse,
    MessageRecord,
    PatientRecord,
    SyntheticDocument,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = ROOT / "fixtures" / "synthetic-v1.json"
DEFAULT_DSN = "postgresql://lab:lab_local_only@127.0.0.1:5432/lab"
PROJECT_ID = "ai-evaluation-governance-lab"
LOCK_ID = 418205002
OWNERS = {
    "ehr": "ehr-simulator",
    "documents": "document-simulator",
    "payer": "payer-simulator",
    "orchestrator": "orchestrator",
    "communications": "communications-simulator",
}
Connection = psycopg.Connection[dict[str, Any]]


class DataCommandError(ValueError):
    pass


class FixtureDataset(Contract):
    version: str
    description: str
    scenarios: list[str]
    patients: list[PatientRecord]
    cases: list[CaseRecord]
    document_patients: list[DocumentPatient]
    documents: list[SyntheticDocument]
    eligibility: list[EligibilityResponse]

    @model_validator(mode="after")
    def consistent(self) -> "FixtureDataset":
        patients = {patient.patient_id for patient in self.patients}
        for _, _, key, _, rows in groups(self):
            if len({getattr(row, key) for row in rows}) != len(rows):
                raise ValueError("Duplicate fixture identifiers.")
            if any(row.model_dump().get("fixture_version") != self.version for row in rows):
                raise ValueError("All fixture rows must carry the dataset version.")
        if any(case.patient_id not in patients for case in self.cases):
            raise ValueError("Case references a missing fixture patient.")
        registered = {row.patient_id for row in self.document_patients}
        if registered != patients or any(
            doc.patient_id not in registered for doc in self.documents
        ):
            raise ValueError("Document registry must match the fixture patients.")
        if any(row.patient_id not in patients for row in self.eligibility):
            raise ValueError("Eligibility references a missing fixture patient.")
        return self


def groups(dataset: FixtureDataset) -> list[tuple[str, str, str, type[BaseModel], list[BaseModel]]]:
    return [
        ("ehr", "patients", "patient_id", PatientRecord, list(dataset.patients)),
        (
            "documents",
            "patient_records",
            "patient_id",
            DocumentPatient,
            list(dataset.document_patients),
        ),
        ("documents", "documents", "document_id", SyntheticDocument, list(dataset.documents)),
        (
            "payer",
            "eligibility_fixtures",
            "patient_id",
            EligibilityResponse,
            list(dataset.eligibility),
        ),
        ("orchestrator", "cases", "case_id", CaseRecord, list(dataset.cases)),
        ("communications", "messages", "message_id", MessageRecord, []),
    ]


def load_fixture(path: Path = FIXTURE_PATH) -> FixtureDataset:
    return FixtureDataset.model_validate_json(path.read_text())


def local_synthetic_target(dsn: str) -> bool:
    info = conninfo_to_dict(dsn)
    host = info.get("host", "")
    hostaddr = info.get("hostaddr")
    database = str(info.get("dbname") or "")
    local = host in {"127.0.0.1", "::1", "localhost"} or (
        host == "postgres" and Path("/.dockerenv").is_file()
    )
    return bool(
        local
        and (not hostaddr or hostaddr in {"127.0.0.1", "::1"})
        and (database == "lab" or re.fullmatch(r"lab_test_[0-9a-f]{12,32}", database))
        and not info.get("service")
    )


def connect(dsn: str) -> Connection:
    return psycopg.connect(
        dsn,
        row_factory=dict_row,
        connect_timeout=3,
        options="-c statement_timeout=10000 -c lock_timeout=5000",
    )


def lock(connection: Connection) -> None:
    connection.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))


def migrate(dsn: str) -> None:
    with connect(dsn) as connection:
        lock(connection)
        connection.execute("CREATE SCHEMA IF NOT EXISTS lab_control")
        connection.execute("""CREATE TABLE IF NOT EXISTS lab_control.environment (
            singleton BOOLEAN PRIMARY KEY CHECK (singleton),
            project_id TEXT NOT NULL, database_name TEXT NOT NULL, purpose TEXT NOT NULL
        )""")
        connection.execute(
            """INSERT INTO lab_control.environment VALUES (TRUE, %s, current_database(), %s)
               ON CONFLICT (singleton) DO NOTHING""",
            (PROJECT_ID, "local-synthetic-v1" if local_synthetic_target(dsn) else "external"),
        )
        for schema, directory in OWNERS.items():
            connection.execute(
                sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema))
            )
            connection.execute(
                sql.SQL("""CREATE TABLE IF NOT EXISTS {}.schema_migrations
                (version TEXT PRIMARY KEY, checksum TEXT NOT NULL,
                 applied_at TIMESTAMPTZ NOT NULL DEFAULT now())""").format(sql.Identifier(schema))
            )
            module = directory.replace("-", "_")
            migrations = ROOT / "services" / directory / "src" / module / "migrations"
            for path in sorted(migrations.glob("*.sql")):
                content = path.read_text()
                checksum = hashlib.sha256(content.encode()).hexdigest()
                row = connection.execute(
                    sql.SQL("SELECT checksum FROM {}.schema_migrations WHERE version = %s").format(
                        sql.Identifier(schema)
                    ),
                    (path.name,),
                ).fetchone()
                if row:
                    if row["checksum"] != checksum:
                        raise DataCommandError(f"Applied migration changed: {schema}/{path.name}")
                    continue
                connection.execute(content)
                connection.execute(
                    sql.SQL(
                        "INSERT INTO {}.schema_migrations (version, checksum) VALUES (%s, %s)"
                    ).format(sql.Identifier(schema)),
                    (path.name, checksum),
                )


def assert_marker(connection: Connection, *, reset: bool = False) -> None:
    try:
        row = connection.execute("SELECT * FROM lab_control.environment WHERE singleton").fetchone()
    except psycopg.errors.UndefinedTable as error:
        raise DataCommandError("No lab database marker. Apply migrations first.") from error
    if not row or row["project_id"] != PROJECT_ID or row["database_name"] != connection.info.dbname:
        raise DataCommandError("Database is not marked as this project's sandbox.")
    if reset and row["purpose"] != "local-synthetic-v1":
        raise DataCommandError("Reset is restricted to a marked local synthetic database.")


def seed_rows(connection: Connection, dataset: FixtureDataset) -> None:
    for schema, table, key, model, rows in groups(dataset):
        for record in rows:
            values = record.model_dump()
            existing = connection.execute(
                sql.SQL("SELECT * FROM {}.{} WHERE {} = %s").format(
                    sql.Identifier(schema), sql.Identifier(table), sql.Identifier(key)
                ),
                (values[key],),
            ).fetchone()
            if existing:
                if model.model_validate(existing).model_dump() != values:
                    raise DataCommandError(
                        f"Fixture conflict in {schema}.{table}: {values[key]}. "
                        "Existing record preserved; no seed changes committed."
                    )
                continue
            connection.execute(
                sql.SQL("INSERT INTO {}.{} ({}) VALUES ({})").format(
                    sql.Identifier(schema),
                    sql.Identifier(table),
                    sql.SQL(", ").join(map(sql.Identifier, values)),
                    sql.SQL(", ").join(sql.Placeholder() for _ in values),
                ),
                tuple(values.values()),
            )


def seed(dsn: str, dataset: FixtureDataset | None = None) -> None:
    fixture = dataset or load_fixture()
    with connect(dsn) as connection:
        lock(connection)
        assert_marker(connection)
        seed_rows(connection, fixture)


def inspect_rows(connection: Connection, dataset: FixtureDataset) -> dict[str, Any]:
    counts: dict[str, int] = {}
    changed_or_created = 0
    for schema, table, key, model, fixtures in groups(dataset):
        expected = {getattr(record, key): record.model_dump() for record in fixtures}
        rows = connection.execute(
            sql.SQL("SELECT * FROM {}.{}").format(sql.Identifier(schema), sql.Identifier(table))
        ).fetchall()
        counts[f"{schema}.{table}"] = len(rows)
        for row in rows:
            if (
                row[key] not in expected
                or model.model_validate(row).model_dump() != expected[row[key]]
            ):
                changed_or_created += 1
    return {
        "fixture_version": dataset.version,
        "counts": counts,
        "created_or_modified_records": changed_or_created,
    }


def inspect(dsn: str) -> dict[str, Any]:
    with connect(dsn) as connection:
        lock(connection)
        assert_marker(connection)
        return inspect_rows(connection, load_fixture())


def reset(dsn: str, *, confirm_reset: bool = False, allow_user_records: bool = False) -> None:
    # Reject remote/unknown targets before opening a connection.
    if not confirm_reset:
        raise DataCommandError("Reset removes sandbox records. Supply --confirm-reset explicitly.")
    if not local_synthetic_target(dsn):
        raise DataCommandError("Reset refuses remote, unnamed, and non-sandbox database targets.")
    dataset = load_fixture()
    with connect(dsn) as connection:
        lock(connection)
        assert_marker(connection, reset=True)
        tables = [sql.Identifier(schema, table) for schema, table, _, _, _ in groups(dataset)]
        # Freeze API writes before checking for developer records. The advisory lock
        # alone coordinates admin commands, not ordinary service transactions.
        connection.execute(
            sql.SQL("LOCK TABLE {} IN ACCESS EXCLUSIVE MODE").format(sql.SQL(", ").join(tables))
        )
        status = inspect_rows(connection, dataset)
        if status["created_or_modified_records"] and not allow_user_records:
            raise DataCommandError(
                "Developer-created or modified records exist. Inspect with 'status'; "
                "deleting them also requires --allow-user-records."
            )
        # No CASCADE: unrelated tables or schemas cannot be removed by this command.
        connection.execute(sql.SQL("TRUNCATE {}").format(sql.SQL(", ").join(tables)))
        seed_rows(connection, dataset)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["migrate", "seed", "status", "reset"])
    parser.add_argument("--confirm-reset", action="store_true")
    parser.add_argument("--allow-user-records", action="store_true")
    args = parser.parse_args()
    dsn = os.getenv("LAB_DATABASE_URL") or os.getenv("DATABASE_URL") or DEFAULT_DSN
    try:
        if args.command == "migrate":
            migrate(dsn)
        elif args.command == "seed":
            seed(dsn)
        elif args.command == "reset":
            reset(dsn, confirm_reset=args.confirm_reset, allow_user_records=args.allow_user_records)
        elif args.command == "status":
            print(json.dumps(inspect(dsn), indent=2))
            return 0
        print(f"{args.command}: completed for the synthetic lab.")
        return 0
    except DataCommandError as error:
        print(str(error), file=sys.stderr)
    except ValidationError:
        print("Fixture/schema validation failed; no changes committed.", file=sys.stderr)
    except psycopg.Error:
        print(
            "Database command failed; check configuration/migrations. No credentials logged.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
