"""Run explicitly against Compose or an equivalent live local stack."""

import os

import httpx
import pytest
from orchestrator.database import Database

pytestmark = pytest.mark.integration


def test_live_stack_health_and_reachability() -> None:
    origin = os.getenv("TEST_ORCHESTRATOR_URL", "http://127.0.0.1:8000")
    with httpx.Client(base_url=origin, timeout=15) as client:
        assert client.get("/health").json()["status"] == "ok"
        result = client.get("/system/status")
        result.raise_for_status()
        status = result.json()
        assert status["status"] == "healthy", status
        assert len(status["services"]) == 5
        assert all(item["status"] == "healthy" for item in status["services"].values())
        assert status["database"]["status"] == "healthy"
        assert status["ai_provider"]["status"] == "mock"


async def test_real_postgres_connection() -> None:
    dsn = os.getenv("TEST_DATABASE_URL", "postgresql://lab:lab_local_only@127.0.0.1:5432/lab")
    await Database(dsn, timeout=5).ping()
