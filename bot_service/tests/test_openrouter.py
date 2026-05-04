import httpx
import pytest
import respx

from app.core import config as config_module
from app.services import openrouter_client
from app.services.openrouter_client import OpenRouterError, call_openrouter


@pytest.fixture(autouse=True)
def _set_api_key(monkeypatch):
    monkeypatch.setattr(config_module.settings, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(openrouter_client.settings, "OPENROUTER_API_KEY", "test-key")


@respx.mock
def test_call_openrouter_returns_text():
    route = respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"role": "assistant", "content": "Привет!"}}
                ]
            },
        )
    )
    text = call_openrouter("Hello?")
    assert text == "Привет!"
    assert route.called


@respx.mock
def test_call_openrouter_non_200_raises():
    respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
        return_value=httpx.Response(500, text="boom")
    )
    with pytest.raises(OpenRouterError):
        call_openrouter("Hello?")


@respx.mock
def test_call_openrouter_unexpected_shape_raises():
    respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
        return_value=httpx.Response(200, json={"nope": True})
    )
    with pytest.raises(OpenRouterError):
        call_openrouter("Hello?")
