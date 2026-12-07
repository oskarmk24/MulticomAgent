"""HTTP API for the widget.

POST /chat answers with a server-sent event stream: one `data: {json}` line per event in
kontrakt.Hendelse, ending with {"type": "ferdig"}.

Run: uvicorn kjopsveileder.api:app --app-dir backend --port 8000
"""

import json
import logging
import os
from functools import lru_cache
from typing import AsyncIterator

from dotenv import load_dotenv
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from .agent import svar
from .katalog import Produktkilde
from .kontrakt import BlokkHendelse, ChatForesporsel, FerdigHendelse, TekstBlokk
from .sprakmodell import Sprakmodell, lag_sprakmodell
from .vektorsok import lag_katalog

load_dotenv()
logg = logging.getLogger("kjopsveileder")

app = FastAPI(title="Multicom Kjøpsveileder")
app.add_middleware(
    CORSMiddleware,
    # The widget runs on multicom.no and calls us across origins.
    allow_origins=[o.strip() for o in os.getenv("TILLATTE_OPPRINNELSER", "http://localhost:5173").split(",") if o.strip()],
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
)


@lru_cache
def katalog() -> Produktkilde:
    k = lag_katalog()
    # Embed the products once at start-up (cached on disk), not during a customer's first question.
    if hasattr(k, "produktvektorer"):
        k.produktvektorer()
    return k


@lru_cache
def sprakmodell() -> Sprakmodell:
    return lag_sprakmodell()


@app.get("/helse")
def helse(k: Produktkilde = Depends(katalog), m: Sprakmodell = Depends(sprakmodell)) -> dict:
    return {"ok": True, "modell": m.navn, "produkter": len(getattr(k, "produkter", [])), "kilde": getattr(getattr(k, "kilde", None), "name", None), "sok": getattr(k, "beskrivelse", "ordsøk")}


@app.post("/chat")
async def chat(
    foresporsel: ChatForesporsel,
    k: Produktkilde = Depends(katalog),
    m: Sprakmodell = Depends(sprakmodell),
) -> StreamingResponse:
    async def strom() -> AsyncIterator[str]:
        try:
            async for h in svar(foresporsel, k, m):
                yield f"data: {h.model_dump_json(exclude_none=True)}\n\n"
        except Exception:
            logg.exception("Feil under svar")
            feil = BlokkHendelse(blokk=TekstBlokk(tekst="Beklager, noe gikk galt hos oss. Prøv igjen om litt, eller kontakt kundeservice.", feil=True))
            yield f"data: {feil.model_dump_json()}\n\n"
            yield f"data: {json.dumps(FerdigHendelse().model_dump())}\n\n"

    return StreamingResponse(strom(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
