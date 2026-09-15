from lab_storage.database import Database
from shared_models.workspace import PatientRecord


class PatientRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def get(self, patient_id: str) -> PatientRecord | None:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                "SELECT * FROM ehr.patients WHERE patient_id = %s", (patient_id,)
            )
            row = await cursor.fetchone()
            return PatientRecord.model_validate(row) if row else None
