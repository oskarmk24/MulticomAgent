"""Checks on the Dialog-agent's replies that run in code, not in the prompt.

A small local model does not always follow its prompt. The rules that would mislead a
customer if broken are therefore checked here, the same way compatibility is decided
in Python and not by the model (ADR 0001).
"""
import re
from typing import Any, Iterable

from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage

_PRICE = re.compile(r"(\d+)\s*(?:kr\b|kroner\b|,-)", re.IGNORECASE)

# Said to the model when its reply had prices the Spesialist never gave. Kept in the
# system prompt because some providers reject system messages later in the list.
PRICE_RETRY_NOTE = (
    "MERK: Det forrige svaret ditt inneholdt priser som ikke kom fra Spesialisten ({prices} kr). "
    "Skriv svaret på nytt. Oppgi bare priser og totalpriser nøyaktig slik de står i Spesialistens svar, "
    "og regn aldri ut summer selv."
)

# Shown instead of the reply if the model still invents a price after one retry.
PRICE_FALLBACK_REPLY = (
    "Beklager, jeg klarte ikke å sette sammen et svar med priser jeg kan bekrefte. "
    "Prøv gjerne å spørre på nytt, eller se gjeldende priser på multicom.no."
)


def digits_only_numbers(text: str) -> str:
    """'5 180 kr' / '5.180 kr' -> '5180 kr', so prices can be found."""
    return re.sub(r"(?<=\d)[\s .](?=\d{3}\b)", "", text)


def text_of(content: Any) -> str:
    """Message content as text: a string, or the text blocks of a list (e.g. Anthropic)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def invented_prices(reply: str, sources: Iterable[str]) -> list[int]:
    """kr amounts in the reply that appear in none of the sources (tool output, the customer's words)."""
    reply_prices = {int(n) for n in _PRICE.findall(digits_only_numbers(reply))}
    known = {int(n) for text in sources for n in re.findall(r"\d+", digits_only_numbers(text))}
    return sorted(reply_prices - known)


def price_sources(messages: Iterable[BaseMessage]) -> list[str]:
    """Where a price in a reply may come from: the Spesialist's answers and the customer's own messages."""
    return [text_of(m.content) for m in messages if isinstance(m, (ToolMessage, HumanMessage))]
