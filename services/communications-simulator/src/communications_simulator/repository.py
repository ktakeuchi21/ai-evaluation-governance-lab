from datetime import UTC, datetime
from uuid import UUID, uuid4

from lab_storage.database import Database
from shared_models.workspace import MessageRecord, MessageRequest


class RequestConflict(Exception):
    pass


class MessageRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def record(self, request: MessageRequest) -> MessageRecord:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                """INSERT INTO communications.messages
                   (message_id, request_id, case_id, recipient_id, channel, body, created_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (request_id) DO NOTHING RETURNING *""",
                (
                    uuid4(),
                    request.request_id,
                    request.case_id,
                    request.recipient_id,
                    request.channel,
                    request.body,
                    datetime.now(UTC),
                ),
            )
            row = await cursor.fetchone()
            if row:
                return MessageRecord.model_validate(row)
            cursor = await connection.execute(
                "SELECT * FROM communications.messages WHERE request_id = %s", (request.request_id,)
            )
            existing = MessageRecord.model_validate(await cursor.fetchone())
            if any(getattr(existing, key) != value for key, value in request.model_dump().items()):
                raise RequestConflict("Request ID already belongs to a different message.")
            return existing

    async def get(self, message_id: UUID) -> MessageRecord | None:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                "SELECT * FROM communications.messages WHERE message_id = %s", (message_id,)
            )
            row = await cursor.fetchone()
            return MessageRecord.model_validate(row) if row else None
