from lab_storage.database import Database
from shared_models.workspace import DocumentList, SyntheticDocument


class DocumentRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def get(self, patient_id: str) -> DocumentList | None:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                "SELECT patient_id FROM documents.patient_records WHERE patient_id = %s",
                (patient_id,),
            )
            if await cursor.fetchone() is None:
                return None
            cursor = await connection.execute(
                "SELECT * FROM documents.documents WHERE patient_id = %s ORDER BY document_id",
                (patient_id,),
            )
            return DocumentList(
                patient_id=patient_id,
                documents=[
                    SyntheticDocument.model_validate(row) for row in await cursor.fetchall()
                ],
            )
