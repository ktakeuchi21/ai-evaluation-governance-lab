from datetime import UTC, datetime
from uuid import UUID, uuid4

from lab_storage.database import Database
from shared_models.workspace import CaseRecord


class CaseRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def get(self, case_id: UUID) -> CaseRecord | None:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                "SELECT * FROM orchestrator.cases WHERE case_id = %s", (case_id,)
            )
            row = await cursor.fetchone()
            return CaseRecord.model_validate(row) if row else None

    async def list(self, limit: int, offset: int) -> tuple[list[CaseRecord], int]:
        async with self.database.connection() as connection:
            cursor = await connection.execute("SELECT count(*) AS total FROM orchestrator.cases")
            count = await cursor.fetchone()
            assert count is not None
            cursor = await connection.execute(
                "SELECT * FROM orchestrator.cases ORDER BY created_at, case_id LIMIT %s OFFSET %s",
                (limit, offset),
            )
            return [CaseRecord.model_validate(row) for row in await cursor.fetchall()], count[
                "total"
            ]

    async def create(self, patient_id: str) -> CaseRecord:
        now = datetime.now(UTC)
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                """INSERT INTO orchestrator.cases
                   (case_id, patient_id, status, created_at, updated_at)
                   VALUES (%s, %s, 'draft', %s, %s) RETURNING *""",
                (uuid4(), patient_id, now, now),
            )
            return CaseRecord.model_validate(await cursor.fetchone())
