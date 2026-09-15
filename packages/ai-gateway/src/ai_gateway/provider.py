"""Provider-neutral seam. No network SDK is installed in this milestone."""

from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, JsonValue
from pydantic_settings import BaseSettings, SettingsConfigDict


class AISettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AI_", extra="ignore")
    provider: Literal["mock", "openai", "anthropic", "deepseek", "qwen", "databricks"] = "mock"
    model: str = "mock-v1"


class Generation(BaseModel):
    text: str
    provider: str
    model: str


class AIProvider(ABC):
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
    raise NotImplementedError(f"Provider '{settings.provider}' is reserved for a later milestone.")
