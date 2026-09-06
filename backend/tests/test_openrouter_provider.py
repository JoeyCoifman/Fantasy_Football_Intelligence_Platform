"""Provider selection and OpenRouter request/response contracts."""

import io
import json
from urllib.error import HTTPError

import pytest

from app.config import settings
from services.ai_advisor.advisor_service import AIAdvisorService
from services.ai_advisor import openrouter_provider as module


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(settings, "OPENROUTER_MODEL", "openrouter/free")
    monkeypatch.setattr(settings, "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    return module.OpenRouterProvider()


def test_selects_openrouter(provider, monkeypatch):
    monkeypatch.setattr(settings, "FANTASY_IQ_AI_PROVIDER", "openrouter")
    service = AIAdvisorService.__new__(AIAdvisorService)
    assert isinstance(service._build_provider(), module.OpenRouterProvider)


def test_invalid_provider_does_not_silently_use_mock(monkeypatch):
    monkeypatch.setattr(settings, "FANTASY_IQ_AI_PROVIDER", "typo")
    with pytest.raises(RuntimeError, match="Unsupported AI provider"):
        AIAdvisorService.__new__(AIAdvisorService)._build_provider()


def test_structured_generation_request(provider, monkeypatch):
    def respond(request, **kwargs):
        assert request.full_url == "https://openrouter.ai/api/v1/chat/completions"
        assert request.get_header("Authorization") == "Bearer test-key"
        body = json.loads(request.data)
        assert body["model"] == "openrouter/free"
        assert body["response_format"] == {"type": "json_object"}
        assert body["provider"]["require_parameters"] is True
        assert json.loads(body["messages"][1]["content"]) == {"task": "test"}
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": '{"ok": true}'}}]}).encode())
    monkeypatch.setattr(module, "urlopen", respond)
    assert provider.generate_json(system_prompt="Return JSON", payload={"task": "test"}) == {"ok": True}


def test_rejects_non_object_result(provider, monkeypatch):
    monkeypatch.setattr(module, "urlopen", lambda *a, **kw: io.BytesIO(b'{"choices":[{"message":{"content":"[]"}}]}'))
    with pytest.raises(ValueError, match="JSON object"):
        provider.generate_json(system_prompt="Return JSON", payload={})


def test_status_checks_key_without_completion(provider, monkeypatch):
    def respond(request, **kwargs):
        assert request.full_url.endswith("/key")
        assert request.get_method() == "GET"
        return io.BytesIO(b'{"data": {"is_free_tier": true}}')
    monkeypatch.setattr(module, "urlopen", respond)
    assert provider.is_available()


def test_rejected_key_is_unavailable(provider, monkeypatch):
    def reject(*args, **kwargs):
        raise HTTPError("https://openrouter.ai/api/v1/key", 401, "Unauthorized", {}, None)
    monkeypatch.setattr(module, "urlopen", reject)
    assert not provider.is_available()
