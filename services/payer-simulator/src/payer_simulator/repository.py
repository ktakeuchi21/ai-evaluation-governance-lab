from lab_storage.database import Database
from shared_models.workspace import EligibilityResponse


class EligibilityRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def get(self, patient_id: str) -> EligibilityResponse:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                "SELECT * FROM payer.eligibility_fixtures WHERE patient_id = %s", (patient_id,)
            )
            row = await cursor.fetchone()
            if row:
                return EligibilityResponse.model_validate(row)
            return EligibilityResponse(
                patient_id=patient_id,
                eligibility="unknown",
                message="No synthetic eligibility fixture exists. No determination was performed.",
            )
