"""Provider-neutral seam, with explicit opt-in to remote inference."""

from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, JsonValue
from pydantic_settings import BaseSettings, SettingsConfigDict


class AISettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AI_", extra="ignore")
    provider: Literal[
        "mock", "azure_foundry", "openai", "anthropic", "deepseek", "qwen", "databricks"
    ] = "mock"
    model: str = "mock-v1"


class GenerationMetadata(BaseModel):
    """Small request receipt; no prompts, outputs, credentials, or raw SDK objects."""

    response_id: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


class Generation(BaseModel):
    text: str
    provider: str
    model: str
    metadata: GenerationMetadata | None = None


class AIProvider(ABC):
    # Per-call receipt, reset before each remote attempt. Providers are not shared concurrently.
    last_metadata: GenerationMetadata | None = None

    @abstractmethod
    async def generate(self, prompt: str) -> Generation:
        """Return text through a provider adapter."""

    @abstractmethod
    async def generate_structured[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        """Return output validated against the caller's Pydantic schema."""


class MockProvider(AIProvider):
    def __init__(
        self, model: str = "mock-v1", structured_fixture: dict[str, JsonValue] | None = None
    ) -> None:
        self.model = model
        self.structured_fixture = structured_fixture or {}

    async def generate(self, prompt: str) -> Generation:
        return Generation(
            text="Synthetic mock response. No model inference was performed.",
            provider="mock",
            model=self.model,
        )

    async def generate_structured[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        # Explicit fixtures keep tests deterministic; missing required fields fail validation.
        return schema.model_validate(self.structured_fixture)


def create_provider(settings: AISettings) -> AIProvider:
    if settings.provider == "mock":
        return MockProvider(model=settings.model)
    if settings.provider == "azure_foundry":
        from ai_gateway.foundry import FoundryProvider, FoundrySettings

        return FoundryProvider(model=settings.model, settings=FoundrySettings())
    raise NotImplementedError(f"Provider '{settings.provider}' is reserved for a later milestone.")
