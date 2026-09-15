import logging
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI
from pydantic import Field
from shared_models.domain import Contract, HealthResponse, SyntheticId

app = FastAPI(
    title="Communications simulator",
    version="0.1.0",
    description="Synthetic-only placeholder. No production integration.",
)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(service="communications-simulator")


logger = logging.getLogger("uvicorn.error")


class OutboundMessage(Contract):
    recipient_id: SyntheticId
    channel: Literal["synthetic"] = "synthetic"
    body: str = Field(min_length=1, max_length=2000)


class MessageReceipt(Contract):
    message_id: UUID
    status: Literal["logged"] = "logged"
    delivered: Literal[False] = False
    synthetic: Literal[True] = True


@app.post("/messages", response_model=MessageReceipt, status_code=202)
async def send_message(message: OutboundMessage) -> MessageReceipt:
    receipt = MessageReceipt(message_id=uuid4())
    # Record the requested synthetic message as one JSON log line; no email/SMS SDK exists.
    logger.info(
        "synthetic_outbound_message id=%s payload=%s",
        receipt.message_id,
        message.model_dump_json(),
    )
    return receipt
