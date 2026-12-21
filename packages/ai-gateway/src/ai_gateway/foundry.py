"""Opt-in Foundry project Responses adapter authenticated by an explicit local az login."""

import asyncio
import re
from typing import Any
from urllib.parse import urlsplit

from azure.ai.projects.aio import AIProjectClient
from azure.core.exceptions import ClientAuthenticationError, HttpResponseError
from azure.identity.aio import AzureCliCredential
from openai import APIConnectionError, APIStatusError, APITimeoutError
from openai.types.responses import Response
from pydantic import BaseModel, Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from ai_gateway.provider import AIProvider, Generation, GenerationMetadata

_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")
_HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.services\.ai\.azure\.com")
_PLACEHOLDERS = frozenset(
    {
        "your-resource",
        "your-project",
        "your-deployment",
        "resource-name",
        "project-name",
        "deployment-name",
        "replace-me",
        "example",
        "placeholder",
        "mock-v1",
    }
)


def _valid_name(value: str) -> bool:
    return (
        bool(_NAME.fullmatch(value))
        and value.lower() not in _PLACEHOLDERS
        and not value.lower().startswith(("your-", "your_", "replace-", "replace_"))
    )


class FoundrySettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AZURE_FOUNDRY_", extra="ignore", hide_input_in_errors=True
    )
    project_endpoint: str
    timeout_seconds: float = Field(default=60, ge=1, le=300)
    max_output_tokens: int = Field(default=4096, ge=1, le=16384)

    @field_validator("project_endpoint")
    @classmethod
    def validate_endpoint(cls, value: str) -> str:
        message = (
            "Set AZURE_FOUNDRY_PROJECT_ENDPOINT to the public Azure project endpoint: "
            "https://RESOURCE.services.ai.azure.com/api/projects/PROJECT; "
            "credentials, query strings, fragments, and placeholders are not accepted."
        )
        # Validate before urlsplit, which otherwise strips some whitespace/control characters.
        if (
            not value
            or "?" in value
            or "#" in value
            or any(character.isspace() or ord(character) < 32 for character in value)
        ):
            raise ValueError(message)
        try:
            endpoint = urlsplit(value)
            hostname = endpoint.hostname or ""
            valid = (
                endpoint.scheme == "https"
                and _HOST.fullmatch(hostname) is not None
                and endpoint.username is None
                and endpoint.password is None
                and endpoint.port is None
                and not endpoint.query
                and not endpoint.fragment
            )
        except ValueError:
            raise ValueError(message) from None
        parts = endpoint.path.rstrip("/").split("/")
        if (
            not valid
            or len(parts) != 4
            or parts[:3] != ["", "api", "projects"]
            or not _valid_name(parts[3])
            or not _valid_name(hostname.split(".")[0])
        ):
            raise ValueError(message)
        return value.rstrip("/")


class FoundryError(RuntimeError):
    """Sanitized failure for CLI output; raw SDK exception text must never be emitted."""

    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        self.detail = detail
        super().__init__(detail)


def _strict_wire_schema(schema: type[BaseModel]) -> dict[str, Any]:
    """Use Azure's supported JSON-schema subset; enforce full constraints after the call."""
    local_only = {
        "default",
        "minLength",
        "maxLength",
        "pattern",
        "format",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "multipleOf",
        "minItems",
        "maxItems",
        "uniqueItems",
        "minProperties",
        "maxProperties",
    }
    unsupported = {
        "allOf",
        "oneOf",
        "not",
        "if",
        "then",
        "else",
        "dependentRequired",
        "dependentSchemas",
        "patternProperties",
        "propertyNames",
        "unevaluatedProperties",
        "unevaluatedItems",
        "contains",
        "minContains",
        "maxContains",
        "prefixItems",
        "discriminator",
    }

    def convert(node: dict[str, Any]) -> dict[str, Any]:
        if unsupported.intersection(node):
            raise FoundryError(
                "schema_not_supported", "This output schema uses unsupported Azure schema features."
            )
        result: dict[str, Any] = {}
        for key, value in node.items():
            if key in local_only:
                continue
            if key == "const":
                result["enum"] = [value]
            elif key in {"properties", "$defs"}:
                result[key] = {name: convert(child) for name, child in value.items()}
            elif key == "anyOf":
                result[key] = [convert(child) for child in value]
            elif key == "items":
                result[key] = convert(value)
            else:
                result[key] = value
        if result.get("type") == "object" or "properties" in result:
            if node.get("additionalProperties") not in (None, False):
                raise FoundryError(
                    "schema_not_supported", "Open dictionary output schemas are not supported."
                )
            result["additionalProperties"] = False
            result["required"] = list(result.get("properties", {}))
        return result

    result = convert(schema.model_json_schema())
    if result.get("type") != "object":
        raise FoundryError(
            "schema_not_supported", "Foundry output schema must have an object root."
        )
    return result


def _failure(error: Exception) -> FoundryError:
    if isinstance(error, (TimeoutError, APITimeoutError)):
        return FoundryError("timeout", "Foundry request timed out. No retry was attempted.")
    if isinstance(error, ClientAuthenticationError):
        return FoundryError(
            "authentication",
            "Azure CLI authentication failed. Run az login for the intended tenant.",
        )
    if isinstance(error, (APIStatusError, HttpResponseError)):
        status = error.status_code
        if status == 401:
            return FoundryError("authentication", "Azure rejected authentication. Check az login.")
        if status == 403:
            return FoundryError(
                "permission", "Azure denied access. Check your project role and network access."
            )
        if status == 404:
            return FoundryError(
                "not_found",
                "Foundry project or model deployment was not found. Check configuration.",
            )
        if status == 429:
            return FoundryError(
                "rate_limit", "Foundry quota or rate limit reached. No retry was attempted."
            )
        if status == 400:
            return FoundryError(
                "request_rejected",
                "Foundry rejected the request. Check deployment support for Responses and "
                "structured outputs, and the configured output-token limit.",
            )
        return FoundryError(
            "service_error", "Foundry service request failed. No retry was attempted."
        )
    if isinstance(error, APIConnectionError):
        return FoundryError(
            "connection", "Could not reach Foundry. Check the project endpoint and network access."
        )
    if isinstance(error, ValidationError):
        return FoundryError(
            "invalid_response", "Foundry output did not match the requested schema."
        )
    return FoundryError(
        "provider_error",
        "Foundry request failed. Check Azure CLI setup and deployment configuration.",
    )


class FoundryProvider(AIProvider):
    """One bounded request per call. Construction never authenticates or contacts Azure."""

    def __init__(self, model: str, settings: FoundrySettings) -> None:
        if not _valid_name(model):
            raise FoundryError(
                "configuration", "Set AI_MODEL to your actual Foundry model deployment name."
            )
        self.model = model
        self.settings = settings
        self.last_metadata = None

    def _record_metadata(self, response: Response) -> None:
        usage = response.usage
        self.last_metadata = GenerationMetadata(
            response_id=response.id,
            model=response.model,
            input_tokens=usage.input_tokens if usage is not None else None,
            output_tokens=usage.output_tokens if usage is not None else None,
            total_tokens=usage.total_tokens if usage is not None else None,
        )

    def _check_response(self, response: Response) -> None:
        self._record_metadata(response)
        if any(
            content.type == "refusal"
            for item in response.output
            if item.type == "message"
            for content in item.content
        ):
            raise FoundryError(
                "refusal", "Foundry refused this request. Review the synthetic input."
            )
        if response.error is not None or response.status == "failed":
            raise FoundryError("service_error", "Foundry returned a failed response.")
        if response.status != "completed":
            raise FoundryError(
                "incomplete",
                "Foundry did not complete the response. Review input and output limits.",
            )

    async def _request[T: BaseModel](
        self, prompt: str, schema: type[T] | None = None
    ) -> tuple[str, T | None]:
        self.last_metadata = None
        try:
            wire_schema = _strict_wire_schema(schema) if schema is not None else None
            async with asyncio.timeout(self.settings.timeout_seconds):
                async with AzureCliCredential(
                    process_timeout=min(10, int(self.settings.timeout_seconds))
                ) as credential:
                    async with AIProjectClient(
                        endpoint=self.settings.project_endpoint,
                        credential=credential,
                        retry_total=0,
                        logging_enable=False,
                    ) as project:
                        async with project.get_openai_client(
                            timeout=self.settings.timeout_seconds, max_retries=0
                        ) as client:
                            if schema is not None and wire_schema is not None:
                                response = await client.responses.create(
                                    model=self.model,
                                    input=prompt,
                                    text={
                                        "format": {
                                            "type": "json_schema",
                                            "name": re.sub(r"[^A-Za-z0-9_-]", "_", schema.__name__)[
                                                :64
                                            ],
                                            "strict": True,
                                            "schema": wire_schema,
                                        }
                                    },
                                    max_output_tokens=self.settings.max_output_tokens,
                                    store=False,
                                )
                            else:
                                response = await client.responses.create(
                                    model=self.model,
                                    input=prompt,
                                    max_output_tokens=self.settings.max_output_tokens,
                                    store=False,
                                )
                            self._check_response(response)
                            if not response.output_text.strip():
                                raise FoundryError("empty_response", "Foundry returned no text.")
                            parsed = (
                                schema.model_validate_json(response.output_text)
                                if schema is not None
                                else None
                            )
                            return response.output_text, parsed
        except FoundryError:
            raise
        except Exception as error:
            raise _failure(error) from None

    async def generate(self, prompt: str) -> Generation:
        text, _ = await self._request(prompt)
        return Generation(
            text=text,
            provider="azure_foundry",
            model=self.model,
            metadata=self.last_metadata,
        )

    async def generate_structured[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        _, parsed = await self._request(prompt, schema)
        if parsed is None:
            # Defensive contract guard; _request already rejects absent structured output.
            raise FoundryError("invalid_response", "Foundry returned no structured output.")
        return parsed
