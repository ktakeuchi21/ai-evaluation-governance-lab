import pytest
from ai_gateway.provider import AIProvider, AISettings, MockProvider, create_provider
from pydantic import BaseModel, ValidationError


class DemoOutput(BaseModel):
    message: str


async def test_mock_text_is_deterministic() -> None:
    provider: AIProvider = create_provider(AISettings(provider="mock"))
    first = await provider.generate("A synthetic prompt")
    assert first == await provider.generate("Another synthetic prompt")
    assert first.provider == "mock"


async def test_mock_structured_output_is_validated() -> None:
    provider = MockProvider(structured_fixture={"message": "synthetic"})
    assert (await provider.generate_structured("test", DemoOutput)).message == "synthetic"
    with pytest.raises(ValidationError):
        await MockProvider().generate_structured("test", DemoOutput)


def test_remote_provider_is_not_silently_replaced() -> None:
    with pytest.raises(NotImplementedError):
        create_provider(AISettings(provider="anthropic"))
