import re
from typing import Literal, Optional
from pydantic import BaseModel

class SentimentResult(BaseModel):
    should_escalate: bool
    sentiment: Literal["positive", "neutral", "negative"]
    reason: Optional[str] = None

# Only clear frustration or an explicit request for a human escalates. Words that also
# appear in ordinary questions ("kundeservice", "for dyrt") do not escalate on their own:
# "Hva er åpningstidene til kundeservice?" or "Er 5000 kr for dyrt for en CPU?" are normal questions.
FRUSTRATION_PATTERNS = [
    (r"\b(frustrert|forbannet|sint|irritert|oppgitt)\b", "Kunde uttrykker frustrasjon eller sinne"),
    (r"\b(ingenting fungerer|ubrukelig|søppel|dritt|bortkastet)\b", "Kunde uttrykker sterk misnøye med løsningen"),
    (r"\b(lureri|svindel|lurt)\b", "Kunde opplever seg lurt"),
    (
        r"\b(ekte menneske|menneskelig (hjelp|support)"
        r"|(snakke|prate|chatte) med (et |en )?(ekte )?(menneske|person|ansatt|kundeservice)"
        r"|(sett\w*|overfør\w*) meg (over )?til (et |en )?(menneske|kundeservice|ansatt))\b",
        "Kunde ber eksplisitt om et menneske i kundeservice",
    ),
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
