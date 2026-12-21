import asyncio
import json
from collections.abc import Iterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Literal
from unittest.mock import AsyncMock, MagicMock, patch

import httpx2
import pytest
from ai_gateway.foundry import FoundryError, FoundryProvider, FoundrySettings
from ai_gateway.provider import AISettings, create_provider
from azure.ai.projects.aio import AIProjectClient
from azure.core.credentials import AccessToken, AccessTokenInfo
from azure.core.exceptions import ClientAuthenticationError
from openai import APIStatusError, AsyncOpenAI
from pydantic import BaseModel, ConfigDict, Field, ValidationError

ENDPOINT = "https://lab-demo.services.ai.azure.com/api/projects/case-prep"


class DemoOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    message: str


class BoundedOutput(DemoOutput):
    message: str = Field(min_length=1, max_length=40)
    notes: list[DemoOutput] = Field(min_length=1, max_length=2)
    action: Literal["none"] = "none"


def sdk_response(**overrides: object) -> SimpleNamespace:
    values: dict[str, object] = {
        "id": "resp_test123",
        "model": "deployed-model-version",
        "usage": SimpleNamespace(input_tokens=12, output_tokens=34, total_tokens=46),
        "status": "completed",
        "error": None,
        "output": [],
        "output_text": "Synthetic summary.",
        "output_parsed": DemoOutput(message="Synthetic summary."),
    }
    return SimpleNamespace(**(values | overrides))


@dataclass
class Clients:
    credential_factory: MagicMock
    project_factory: MagicMock
    credential: MagicMock
    project: MagicMock
    responses_client: MagicMock


@pytest.fixture
def clients() -> Iterator[Clients]:
    with (
        patch("ai_gateway.foundry.AzureCliCredential") as credential_factory,
        patch("ai_gateway.foundry.AIProjectClient") as project_factory,
    ):
        credential = credential_factory.return_value
        credential.__aenter__.return_value = credential
        credential.__aexit__.return_value = False
        project = project_factory.return_value
        project.__aenter__.return_value = project
        project.__aexit__.return_value = False
        responses_client = project.get_openai_client.return_value
        responses_client.__aenter__.return_value = responses_client
        responses_client.__aexit__.return_value = False
        responses_client.responses.create = AsyncMock(return_value=sdk_response())
        responses_client.responses.parse = AsyncMock(return_value=sdk_response())
        yield Clients(credential_factory, project_factory, credential, project, responses_client)


def provider() -> FoundryProvider:
    return FoundryProvider(
        model="case-prep-mini", settings=FoundrySettings(project_endpoint=ENDPOINT)
    )


def test_foundry_factory_does_not_create_clients(
    monkeypatch: pytest.MonkeyPatch, clients: Clients
) -> None:
    monkeypatch.setenv("AZURE_FOUNDRY_PROJECT_ENDPOINT", ENDPOINT)
    result = create_provider(AISettings(provider="azure_foundry", model="case-prep-mini"))
    assert isinstance(result, FoundryProvider)
    assert result.last_metadata is None
    clients.credential_factory.assert_not_called()
    clients.project_factory.assert_not_called()


@pytest.mark.parametrize(
    "endpoint",
    [
        "",
        "http://lab-demo.services.ai.azure.com/api/projects/case-prep",
        "https://127.0.0.1/api/projects/case-prep",
        "https://lab-demo.services.ai.azure.com.evil.test/api/projects/case-prep",
        "https://lab-demo.openai.azure.com/api/projects/case-prep",
        "https://user:secret-value@lab-demo.services.ai.azure.com/api/projects/case-prep",
        "https://lab-demo.services.ai.azure.com:443/api/projects/case-prep",
        ENDPOINT + "?api-key=secret-value",
        ENDPOINT + "#secret-value",
        ENDPOINT + "?",
        ENDPOINT + "#",
        "\n" + ENDPOINT,
        "https://lab-demo.services.ai.azure.com/api/projects/",
        "https://lab-demo.services.ai.azure.com/api/projects/case-prep/other",
        "https://lab-demo.services.ai.azure.com/api/projects/%2e%2e",
        "https://your-resource.services.ai.azure.com/api/projects/your-project",
        "https://YOUR_RESOURCE.services.ai.azure.com/api/projects/YOUR_PROJECT",
    ],
)
def test_project_endpoint_rejects_unsafe_or_placeholder_values(endpoint: str) -> None:
    with pytest.raises(ValidationError) as error:
        FoundrySettings(project_endpoint=endpoint)
    assert "secret-value" not in str(error.value)


def test_settings_have_bounded_limits_and_normalize_trailing_slash() -> None:
    assert FoundrySettings(project_endpoint=ENDPOINT + "/").project_endpoint == ENDPOINT
    assert FoundrySettings(project_endpoint=ENDPOINT).max_output_tokens == 4096
    with pytest.raises(ValidationError):
        FoundrySettings(project_endpoint=ENDPOINT, timeout_seconds=301)
    with pytest.raises(ValidationError):
        FoundrySettings(project_endpoint=ENDPOINT, max_output_tokens=0)


@pytest.mark.parametrize("model", ["", "mock-v1", "your-deployment", "has spaces", "<model>"])
def test_model_must_be_an_actual_deployment_name(model: str, clients: Clients) -> None:
    with pytest.raises(FoundryError, match="actual Foundry model deployment name"):
        FoundryProvider(model=model, settings=FoundrySettings(project_endpoint=ENDPOINT))
    clients.credential_factory.assert_not_called()


async def test_text_call_is_bounded_and_closes_all_clients(clients: Clients) -> None:
    adapter = provider()
    result = await adapter.generate("Synthetic prompt")
    assert result.text == "Synthetic summary."
    assert result.provider == "azure_foundry"
    assert result.model == "case-prep-mini"
    assert result.metadata is not None
    assert result.metadata.model == "deployed-model-version"
    assert result.metadata.total_tokens == 46
    assert adapter.last_metadata == result.metadata
    clients.project.get_openai_client.assert_called_once_with(timeout=60, max_retries=0)
    clients.project_factory.assert_called_once_with(
        endpoint=ENDPOINT, credential=clients.credential, retry_total=0, logging_enable=False
    )
    clients.responses_client.responses.create.assert_awaited_once_with(
        model="case-prep-mini", input="Synthetic prompt", max_output_tokens=4096, store=False
    )
    clients.responses_client.__aexit__.assert_awaited_once()
    clients.project.__aexit__.assert_awaited_once()
    clients.credential.__aexit__.assert_awaited_once()


async def test_structured_output_uses_caller_schema(clients: Clients) -> None:
    clients.responses_client.responses.create.return_value = sdk_response(
        output_text='{"message":"Synthetic summary."}'
    )
    result = await provider().generate_structured("Synthetic prompt", DemoOutput)
    assert result == DemoOutput(message="Synthetic summary.")
    call = clients.responses_client.responses.create.call_args.kwargs
    assert call["model"] == "case-prep-mini"
    assert call["input"] == "Synthetic prompt"
    assert call["store"] is False
    assert call["text"]["format"]["schema"] == DemoOutput.model_json_schema()
    clients.responses_client.responses.parse.assert_not_called()


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"output_text": ""}, "empty_response"),
        ({"output_text": '{"message": 123, "raw": "secret-value"}'}, "invalid_response"),
        ({"output_text": "secret-value, not json"}, "invalid_response"),
        ({"status": "incomplete", "output_text": "secret-value"}, "incomplete"),
        ({"status": "failed", "error": "secret-value"}, "service_error"),
        (
            {
                "output": [
                    SimpleNamespace(
                        type="message",
                        content=[SimpleNamespace(type="refusal", refusal="secret-value")],
                    )
                ]
            },
            "refusal",
        ),
    ],
)
async def test_invalid_incomplete_and_refused_outputs_fail_without_leaks(
    clients: Clients, overrides: dict[str, object], code: str
) -> None:
    clients.responses_client.responses.create.return_value = sdk_response(**overrides)
    adapter = provider()
    with pytest.raises(FoundryError) as error:
        await adapter.generate_structured("Synthetic prompt", DemoOutput)
    assert error.value.code == code
    assert "secret-value" not in str(error.value)
    assert adapter.last_metadata is not None
    assert adapter.last_metadata.total_tokens == 46
    clients.responses_client.responses.create.assert_awaited_once()
    clients.responses_client.__aexit__.assert_awaited_once()
    clients.project.__aexit__.assert_awaited_once()
    clients.credential.__aexit__.assert_awaited_once()


async def test_empty_text_is_not_a_success(clients: Clients) -> None:
    clients.responses_client.responses.create.return_value = sdk_response(output_text="  ")
    with pytest.raises(FoundryError) as error:
        await provider().generate("Synthetic prompt")
    assert error.value.code == "empty_response"


async def test_full_local_constraints_still_apply(clients: Clients) -> None:
    clients.responses_client.responses.create.return_value = sdk_response(
        output_text=json.dumps({"message": "x" * 41, "notes": [], "action": "none"})
    )
    with pytest.raises(FoundryError) as error:
        await provider().generate_structured("Synthetic prompt", BoundedOutput)
    assert error.value.code == "invalid_response"


async def test_unsupported_dictionary_schema_fails_before_authentication(clients: Clients) -> None:
    class DictionaryOutput(BaseModel):
        mapping: dict[str, str]

    with pytest.raises(FoundryError) as error:
        await provider().generate_structured("Synthetic prompt", DictionaryOutput)
    assert error.value.code == "schema_not_supported"
    clients.credential_factory.assert_not_called()


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (400, "request_rejected"),
        (401, "authentication"),
        (403, "permission"),
        (404, "not_found"),
        (429, "rate_limit"),
        (503, "service_error"),
    ],
)
async def test_sdk_errors_are_sanitized_and_not_retried(
    clients: Clients, status: int, code: str
) -> None:
    request = httpx2.Request("POST", ENDPOINT)
    failure = APIStatusError(
        "secret-value",
        response=httpx2.Response(status, request=request),
        body={"raw_output": "secret-value"},
    )
    clients.responses_client.responses.create.side_effect = failure
    adapter = provider()
    with pytest.raises(FoundryError) as error:
        await adapter.generate("Synthetic prompt")
    assert error.value.code == code
    assert "secret-value" not in str(error.value)
    assert error.value.__suppress_context__
    assert adapter.last_metadata is None
    clients.responses_client.responses.create.assert_awaited_once()
    clients.responses_client.__aexit__.assert_awaited_once()


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (ClientAuthenticationError("secret-value"), "authentication"),
        (TimeoutError("secret-value"), "timeout"),
        (RuntimeError("secret-value"), "provider_error"),
    ],
)
async def test_credential_timeout_and_unknown_errors_are_sanitized(
    clients: Clients, failure: Exception, code: str
) -> None:
    clients.responses_client.responses.create.side_effect = failure
    with pytest.raises(FoundryError) as error:
        await provider().generate("Synthetic prompt")
    assert error.value.code == code
    assert "secret-value" not in str(error.value)


async def test_metadata_is_reset_between_attempts(clients: Clients) -> None:
    adapter = provider()
    await adapter.generate("Synthetic prompt")
    assert adapter.last_metadata is not None
    clients.responses_client.responses.create.side_effect = TimeoutError()
    with pytest.raises(FoundryError):
        await adapter.generate("Another synthetic prompt")
    assert adapter.last_metadata is None


async def test_missing_usage_is_not_fabricated(clients: Clients) -> None:
    clients.responses_client.responses.create.return_value = sdk_response(usage=None)
    adapter = provider()
    await adapter.generate("Synthetic prompt")
    assert adapter.last_metadata is not None
    assert adapter.last_metadata.total_tokens is None


async def test_total_deadline_cancels_and_closes_clients(clients: Clients) -> None:
    async def never_finishes(**kwargs: object) -> None:
        await asyncio.Event().wait()

    clients.responses_client.responses.create.side_effect = never_finishes
    adapter = FoundryProvider(
        model="case-prep-mini",
        settings=FoundrySettings(project_endpoint=ENDPOINT, timeout_seconds=1),
    )
    with pytest.raises(FoundryError) as error:
        await adapter.generate("Synthetic prompt")
    assert error.value.code == "timeout"
    clients.responses_client.__aexit__.assert_awaited_once()
    clients.project.__aexit__.assert_awaited_once()
    clients.credential.__aexit__.assert_awaited_once()


async def test_real_sdk_serializes_strict_schema_and_parses_without_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx2.Request] = []

    def transport(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(
            200,
            json={
                "id": "resp_offline",
                "object": "response",
                "created_at": 1780000000,
                "status": "completed",
                "error": None,
                "incomplete_details": None,
                "instructions": None,
                "metadata": {},
                "model": "test-model-version",
                "output": [
                    {
                        "id": "msg_offline",
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {
                                "type": "output_text",
                                "annotations": [],
                                "text": json.dumps(
                                    {
                                        "message": "Validated synthetic summary.",
                                        "notes": [{"message": "Source checked."}],
                                        "action": "none",
                                    }
                                ),
                            }
                        ],
                    }
                ],
                "parallel_tool_calls": False,
                "temperature": 1,
                "tool_choice": "auto",
                "tools": [],
                "top_p": 1,
                "usage": {
                    "input_tokens": 11,
                    "input_tokens_details": {"cached_tokens": 0},
                    "output_tokens": 22,
                    "output_tokens_details": {"reasoning_tokens": 0},
                    "total_tokens": 33,
                },
            },
        )

    credential = MagicMock()
    credential.__aenter__.return_value = credential
    credential.__aexit__.return_value = False
    credential.get_token = AsyncMock(return_value=AccessToken("offline-test-token", 4102444800))
    credential.get_token_info = AsyncMock(
        return_value=AccessTokenInfo("offline-test-token", 4102444800)
    )
    monkeypatch.setattr("ai_gateway.foundry.AzureCliCredential", lambda **kwargs: credential)
    http_client = httpx2.AsyncClient(transport=httpx2.MockTransport(transport))
    original_get_client = AIProjectClient.get_openai_client

    def get_client(project: AIProjectClient, *, timeout: float, max_retries: int) -> AsyncOpenAI:
        return original_get_client(
            project, timeout=timeout, max_retries=max_retries, http_client=http_client
        )

    monkeypatch.setattr(AIProjectClient, "get_openai_client", get_client)
    adapter = provider()
    result = await adapter.generate_structured("Synthetic prompt", BoundedOutput)
    assert result.message == "Validated synthetic summary."
    assert len(requests) == 1
    request = requests[0]
    assert str(request.url) == ENDPOINT + "/openai/v1/responses"
    assert request.headers["authorization"] == "Bearer offline-test-token"
    body = json.loads(request.content)
    assert body["model"] == "case-prep-mini"
    assert body["store"] is False
    assert body["max_output_tokens"] == 4096
    assert body["text"]["format"]["strict"] is True
    assert body["text"]["format"]["schema"]["additionalProperties"] is False
    wire_schema = body["text"]["format"]["schema"]
    assert wire_schema["properties"]["action"]["enum"] == ["none"]
    assert wire_schema["required"] == ["message", "notes", "action"]
    encoded_schema = json.dumps(wire_schema)
    for keyword in ("minLength", "maxLength", "minItems", "maxItems", "default", "const"):
        assert f'"{keyword}":' not in encoded_schema
    assert adapter.last_metadata is not None
    assert adapter.last_metadata.total_tokens == 33
    assert http_client.is_closed
    credential.__aexit__.assert_awaited_once()
