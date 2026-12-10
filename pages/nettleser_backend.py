"""The backend's agent, run in the browser with Pyodide for the GitHub Pages demo.

The page's JavaScript calls `kjor(foresporsel_json, send)`, and `send` gets the same events,
as JSON, that POST /chat streams from the real backend. The code is backend/kjopsveileder as it
is: the opening, the buttons, the rules, "finnes ikke" and the checklist run unchanged. There is
no language model, so a question only the model could answer gets a fixed reply instead.
"""

import os
import sys
import types

# sprakmodell imports httpx for the real models at the top; the demo never calls them.
sys.modules.setdefault("httpx", types.ModuleType("httpx"))
os.environ.setdefault("SJEKK_PAUSE_S", "0.45")

from kjopsveileder.agent import svar  # noqa: E402
from kjopsveileder.katalog import JsonKatalog  # noqa: E402
from kjopsveileder.kontrakt import BlokkHendelse, ChatForesporsel, FerdigHendelse, TekstBlokk  # noqa: E402
from kjopsveileder.sprakmodell import Tur  # noqa: E402

UTEN_SPRAKMODELL = (
    "Denne demoen har ingen språkmodell, så spørsmål skrevet med egne ord får ikke et ekte svar her. "
    "Prøv knappene, eller eksemplene under «Slik prøver du den» på siden. "
    "Den fullstendige løsningen bruker språkmodellen Gemma."
)
# The reply must not use the words the agent reads as a claim that parts fit ("passer", "kompatibel"):
# it would hide the sentence, or run a check of the cart under it (backend/tests/test_pages_demo.py).


class IngenSprakmodell:
    """Stands in for the language model. After a check the rules ran, it says nothing more:
    the customer already sees the result."""

    navn = "ingen (demo i nettleseren)"

    async def tur(self, system, meldinger, verktoy):
        tekst = "" if "Kompatibilitetssjekk av" in system else UTEN_SPRAKMODELL
        if tekst:
            yield tekst
        yield Tur(tekst=tekst, verktoykall=[])


_katalog: JsonKatalog | None = None
modell = IngenSprakmodell()


def katalog() -> JsonKatalog:
    """nettleser-backend.js writes the products to /home/pyodide; the tests point DEMO_KATALOG elsewhere."""
    global _katalog
    if _katalog is None:
        _katalog = JsonKatalog(os.environ.get("DEMO_KATALOG", "/home/pyodide/demokatalog.json"))
    return _katalog


async def kjor(foresporsel_json: str, send) -> None:
    try:
        foresporsel = ChatForesporsel.model_validate_json(foresporsel_json)
        async for hendelse in svar(foresporsel, katalog(), modell):
            send(hendelse.model_dump_json(exclude_none=True))
    except Exception as feil:  # shown like the real backend's error message
        print("Feil i demoen:", repr(feil))
        tekst = "Beklager, noe gikk galt i demoen. Last siden på nytt og prøv igjen."
        send(BlokkHendelse(blokk=TekstBlokk(tekst=tekst, feil=True)).model_dump_json())
        send(FerdigHendelse().model_dump_json())
