import os
from typing import Any, Optional
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel

load_dotenv()

DEFAULT_MODELS = {
    "openai": "gpt-4o",
    "anthropic": "claude-3-5-sonnet-20241022",
    "ollama": "llama3.1",
}

def get_chat_model(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: float = 0.0,
    **kwargs: Any,
) -> BaseChatModel:
    """Initialize a chat model dynamically based on configuration.
    
    Supports 'openai', 'anthropic', 'ollama', and 'mock'.
    """
    configured_provider = provider or os.getenv("LLM_PROVIDER")
    
    if not configured_provider:
        if os.getenv("OPENAI_API_KEY"):
            configured_provider = "openai"
        elif os.getenv("ANTHROPIC_API_KEY"):
            configured_provider = "anthropic"
        else:
            configured_provider = "ollama"

    configured_provider = configured_provider.lower().strip()
    selected_model = model or os.getenv("LLM_MODEL") or DEFAULT_MODELS.get(configured_provider, "gpt-4o")

    if configured_provider == "ollama":
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        return init_chat_model(
            model=selected_model,
            model_provider="ollama",
            base_url=base_url,
            temperature=temperature,
            **kwargs,
        )

    return init_chat_model(
        model=selected_model,
        model_provider=configured_provider,
        temperature=temperature,
        **kwargs,
    )
