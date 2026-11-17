import os
from typing import Any, Optional
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel

load_dotenv()

DEFAULT_MODELS = {
    "openai": "gpt-4o",
    "anthropic": "claude-opus-5-5",
    "ollama": "gemma4:e4b",
}

# Current Claude models reject sampling parameters such as temperature (HTTP 400),
# so they are only sent to providers that accept them.
PROVIDERS_WITHOUT_TEMPERATURE = {"anthropic"}

# Room for Claude's thinking plus the answer; LangChain's own default is much lower.
ANTHROPIC_MAX_TOKENS = 16000

def get_chat_model(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = 0.0,
    **kwargs: Any,
) -> BaseChatModel:
    """Initialize a chat model dynamically based on configuration.
    
    Defaults to local Ollama running Gemma (gemma4:e4b).
    """
    configured_provider = provider or os.getenv("LLM_PROVIDER", "ollama")
    configured_provider = configured_provider.lower().strip()

    selected_model = model or os.getenv("LLM_MODEL") or DEFAULT_MODELS.get(configured_provider, "gemma4:e4b")

    if configured_provider == "ollama":
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        return init_chat_model(
            model=selected_model,
            model_provider="ollama",
            base_url=base_url,
            temperature=temperature,
            **kwargs,
        )

    if configured_provider in PROVIDERS_WITHOUT_TEMPERATURE:
        temperature = None
    if configured_provider == "anthropic":
        kwargs.setdefault("max_tokens", ANTHROPIC_MAX_TOKENS)
    if temperature is not None:
        kwargs["temperature"] = temperature

    return init_chat_model(
        model=selected_model,
        model_provider=configured_provider,
        **kwargs,
    )
