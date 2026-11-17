from multicom_agent.agent.llm import get_chat_model


def test_anthropic_uses_current_model_without_temperature(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    model = get_chat_model(provider="anthropic")
    assert model.model == "claude-opus-5-5"
    # Current Claude models reject temperature; it must not be sent.
    assert model.temperature is None
    assert model.max_tokens == 16000


def test_ollama_keeps_deterministic_temperature(monkeypatch):
    monkeypatch.delenv("LLM_MODEL", raising=False)
    model = get_chat_model(provider="ollama")
    assert model.model == "gemma4:e4b"
    assert model.temperature == 0.0
