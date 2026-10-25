import re
from typing import Literal, Optional
from pydantic import BaseModel

class SentimentResult(BaseModel):
    should_escalate: bool
    sentiment: Literal["positive", "neutral", "negative"]
    reason: Optional[str] = None

FRUSTRATION_PATTERNS = [
    (r"\b(frustrert|forbannet|sint|irritert|oppgitt)\b", "Kunde uttrykker frustrasjon eller sinne"),
    (r"\b(ingenting fungerer|ubrukelig|søppel|dritt|bortkastet)\b", "Kunde uttrykker sterk misnøye med løsningen"),
    (r"\b(for dyrt|lureri|svindel|ran)\b", "Kunde klager på priser eller opplever seg lurt"),
    (r"\b(ekte menneske|snakke med et menneske|kundeservice|kontaktperson|menneskelig support)\b", "Kunde ber eksplisitt om et menneske i kundeservice"),
]

def analyze_sentiment(text: str) -> SentimentResult:
    """Analyze customer message for negative sentiment and escalation triggers."""
    cleaned = text.strip().lower()
    
    for pattern, reason in FRUSTRATION_PATTERNS:
        if re.search(pattern, cleaned):
            return SentimentResult(
                should_escalate=True,
                sentiment="negative",
                reason=reason,
            )

    return SentimentResult(
        should_escalate=False,
        sentiment="neutral",
        reason=None,
    )
