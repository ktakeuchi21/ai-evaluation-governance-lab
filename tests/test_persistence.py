from uuid import UUID, uuid4

import psycopg
import pytest

from scripts import manage_data
from scripts.manage_data import (
    DataCommandError,
    connect,
    inspect,
    load_fixture,
    local_synthetic_target,
    migrate,
    reset,
    seed,
)
from scripts.test_stack import SandboxDatabase

pytestmark = pytest.mark.integration


def test_migrations_and_seed_are_repeatable(database: SandboxDatabase) -> None:
    migrate(database.dsn)
    migrate(database.dsn)
    seed(database.dsn)
    before = inspect(database.dsn)
    seed(database.dsn)
    assert inspect(database.dsn) == before
    assert before["counts"] == {
        "ehr.patients": 6,
        "documents.patient_records": 6,
        "documents.documents": 6,
        "payer.eligibility_fixtures": 5,
        "orchestrator.cases": 6,
        "communications.messages": 0,
    }


def test_seed_conflict_preserves_data_and_rolls_back(database: SandboxDatabase) -> None:
    migrate(database.dsn)
    seed(database.dsn)
    with connect(database.dsn) as connection:
        connection.execute("DELETE FROM ehr.patients WHERE patient_id = 'syn-patient-001'")
        connection.execute(
            "UPDATE ehr.patients SET first_name = 'Edited demo' "
            "WHERE patient_id = 'syn-patient-002'"
        )
    with pytest.raises(DataCommandError, match="Fixture conflict"):
        seed(database.dsn)
    with connect(database.dsn) as connection:
        assert (
            connection.execute(
                "SELECT * FROM ehr.patients WHERE patient_id = 'syn-patient-001'"
            ).fetchone()
            is None
        )
        row = connection.execute(
            "SELECT first_name FROM ehr.patients WHERE patient_id = 'syn-patient-002'"
        ).fetchone()
        assert row is not None and row["first_name"] == "Edited demo"


def test_reset_requires_flags_preserves_unrelated_data_and_restores_fixtures(
    database: SandboxDatabase,
) -> None:
    migrate(database.dsn)
    seed(database.dsn)
    with connect(database.dsn) as connection:
        connection.execute("CREATE TABLE public.unrelated_test (value TEXT)")
        connection.execute("INSERT INTO public.unrelated_test VALUES ('keep me')")
        connection.execute(
            """INSERT INTO orchestrator.cases
               (case_id, patient_id, status, created_at, updated_at)
               VALUES (%s, 'syn-patient-001', 'draft', now(), now())""",
            (uuid4(),),
        )
        connection.execute(
            "UPDATE ehr.patients SET last_name='Edited' WHERE patient_id='syn-patient-001'"
        )
        connection.execute("DELETE FROM documents.documents WHERE document_id='syn-document-1-1'")
    assert inspect(database.dsn)["created_or_modified_records"] == 2
    with pytest.raises(DataCommandError, match="confirm-reset"):
        reset(database.dsn)
    with pytest.raises(DataCommandError, match="Developer-created"):
        reset(database.dsn, confirm_reset=True)
    reset(database.dsn, confirm_reset=True, allow_user_records=True)
    assert inspect(database.dsn)["created_or_modified_records"] == 0
    assert inspect(database.dsn)["counts"]["documents.documents"] == 6
    with connect(database.dsn) as connection:
        row = connection.execute("SELECT value FROM public.unrelated_test").fetchone()
        assert row == {"value": "keep me"}


def test_reset_refuses_missing_or_wrong_database_marker(database: SandboxDatabase) -> None:
    with pytest.raises(DataCommandError, match="marker"):
        reset(database.dsn, confirm_reset=True)
    migrate(database.dsn)
    with connect(database.dsn) as connection:
        connection.execute("UPDATE lab_control.environment SET purpose='external'")
    with pytest.raises(DataCommandError, match="marked local"):
        reset(database.dsn, confirm_reset=True)


def test_reset_rolls_back_when_restoring_fixtures_fails(
    database: SandboxDatabase, monkeypatch: pytest.MonkeyPatch
) -> None:
    migrate(database.dsn)
    seed(database.dsn)
    with connect(database.dsn) as connection:
        connection.execute(
            "UPDATE ehr.patients SET first_name='Keep this edit' WHERE patient_id='syn-patient-001'"
        )
    before = inspect(database.dsn)

    def fail_restore(
        connection: manage_data.Connection, dataset: manage_data.FixtureDataset
    ) -> None:
        raise DataCommandError("Simulated restore failure")

    monkeypatch.setattr(manage_data, "seed_rows", fail_restore)
    with pytest.raises(DataCommandError, match="restore failure"):
        reset(database.dsn, confirm_reset=True, allow_user_records=True)
    assert inspect(database.dsn) == before
    with connect(database.dsn) as connection:
        assert connection.execute(
            "SELECT first_name FROM ehr.patients WHERE patient_id='syn-patient-001'"
        ).fetchone() == {"first_name": "Keep this edit"}


@pytest.mark.parametrize(
    "dsn",
    [
        "postgresql://lab@hosted.example/lab",
        "postgresql://lab@127.0.0.1/production",
        "postgresql://lab@127.0.0.1/postgres",
        "dbname=lab",
        "host=localhost hostaddr=8.8.8.8 dbname=lab",
        "host=127.0.0.1,remote.example dbname=lab",
    ],
)
def test_reset_rejects_unsafe_targets_before_connecting(dsn: str) -> None:
    assert not local_synthetic_target(dsn)
    with pytest.raises(DataCommandError, match="refuses"):
        reset(dsn, confirm_reset=True)


def test_changed_migration_checksum_is_rejected(database: SandboxDatabase) -> None:
    migrate(database.dsn)
    with connect(database.dsn) as connection:
        connection.execute("UPDATE ehr.schema_migrations SET checksum='unexpected'")
    with pytest.raises(DataCommandError, match="Applied migration changed"):
        migrate(database.dsn)


def test_fixture_version_and_domain_constraints(database: SandboxDatabase) -> None:
    dataset = load_fixture()
    assert len(dataset.patients) == len(dataset.cases) == 6
    assert {item.eligibility for item in dataset.eligibility} == {
        "eligible",
        "ineligible",
        "unknown",
    }
    migrate(database.dsn)
    seed(database.dsn)
    with pytest.raises(psycopg.errors.CheckViolation), connect(database.dsn) as connection:
        connection.execute(
            """INSERT INTO communications.messages
               (message_id, request_id, recipient_id, body, created_at, delivered)
               VALUES (%s, %s, 'syn-provider-001', 'Synthetic test', now(), TRUE)""",
            (UUID(int=1), uuid4()),
        )
