from unittest.mock import AsyncMock, patch

import httpx
import pytest
from ai_gateway.provider import AISettings
from fastapi.testclient import TestClient
from orchestrator.config import Settings
from orchestrator.main import create_app
from pydantic import SecretStr


def response(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200, json={"service": request.url.host, "status": "ok", "synthetic_only": True}
    )


def configuration() -> Settings:
    return Settings(
        payer_service_url="http://payer-simulator",
        ehr_service_url="http://ehr-simulator",
        document_service_url="http://document-simulator",
        communications_service_url="http://communications-simulator",
        databricks_host="",
        databricks_token=SecretStr(""),
        mlflow_tracking_uri="",
    )


def test_all_dependencies_are_checked() -> None:
    app = create_app(
        configuration(), AISettings(provider="mock"), http_transport=httpx.MockTransport(response)
    )
    with TestClient(app) as client:
        app.state.database.ping = AsyncMock()
        result = client.get("/system/status")
        assert result.status_code == 200
        data = result.json()
        assert data["status"] == "healthy"
        assert len(data["services"]) == 5
        app.state.database.ping.assert_awaited_once()
        assert data["database"]["status"] == "healthy"
        assert data["ai_provider"]["status"] == "mock"
        assert data["databricks"]["status"] == data["mlflow"]["status"] == "disabled"


@pytest.mark.parametrize("failure", ["timeout", "http", "invalid", "identity"])
def test_failed_simulator_degrades_status(failure: str) -> None:
    def failing(request: httpx.Request) -> httpx.Response:
        if request.url.host != "payer-simulator":
            return response(request)
        if failure == "timeout":
            raise httpx.ConnectTimeout("test", request=request)
        if failure == "http":
            return httpx.Response(503)
        if failure == "invalid":
            return httpx.Response(200, json={"status": "wrong"})
        return httpx.Response(
            200, json={"service": "wrong-service", "status": "ok", "synthetic_only": True}
        )

    app = create_app(
        configuration(), AISettings(provider="mock"), http_transport=httpx.MockTransport(failing)
    )
    with TestClient(app) as client:
        app.state.database.ping = AsyncMock()
        data = client.get("/system/status").json()
        assert data["status"] == "degraded"
        assert data["services"]["payer-simulator"]["status"] == "unavailable"
        assert data["services"]["ehr-simulator"]["status"] == "healthy"
        assert client.get("/health").status_code == 200


def test_database_failure_is_redacted() -> None:
    app = create_app(
        configuration(), AISettings(provider="mock"), http_transport=httpx.MockTransport(response)
    )
    with TestClient(app) as client:
        app.state.database.ping = AsyncMock(side_effect=RuntimeError("secret-dsn-value"))
        result = client.get("/system/status")
        assert result.json()["status"] == "degraded"
        assert result.json()["database"]["status"] == "unavailable"
        assert "secret-dsn-value" not in result.text


def test_configured_integrations_are_not_reported_as_connected() -> None:
    config = configuration().model_copy(
        update={
            "databricks_host": "https://synthetic.invalid",
            "databricks_token": SecretStr("test-token-only"),
            "mlflow_tracking_uri": "https://synthetic.invalid",
        }
    )
    app = create_app(
        config, AISettings(provider="openai"), http_transport=httpx.MockTransport(response)
    )
    with TestClient(app) as client:
        app.state.database.ping = AsyncMock()
        result = client.get("/system/status")
        data = result.json()
        assert data["databricks"]["status"] == "configured_not_connected"
        assert data["mlflow"]["status"] == "configured_not_connected"
        assert data["ai_provider"]["status"] == "not_implemented"
        assert data["status"] == "degraded"
        assert "test-token-only" not in result.text


def test_foundry_is_disabled_in_web_without_authenticating() -> None:
    with patch("orchestrator.main.create_provider") as create:
        app = create_app(
            configuration(),
            AISettings(provider="azure_foundry", model="case-prep-mini"),
            http_transport=httpx.MockTransport(response),
        )
        with TestClient(app) as client:
            app.state.database.ping = AsyncMock()
            data = client.get("/system/status").json()
            assert data["ai_provider"] == {
                "status": "disabled",
                "detail": (
                    "Case operations do not invoke models; "
                    "the evaluation service reports its own connection."
                ),
            }
            assert data["status"] == "degraded"
            assert client.get("/health").status_code == 200
            assert app.state.ai_provider is None
        create.assert_not_called()
