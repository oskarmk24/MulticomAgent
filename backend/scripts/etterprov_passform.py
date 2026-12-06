#!/usr/bin/env python3
"""Re-test of user-test finding 3: "passer" about other products than the customer asked about.

Runs the questions from the user test against the scraped data, with parts in the cart, and
prints what the customer is shown. By default the model is a scripted worst case that answers
"Ja, de passer sammen." without using any tool, so what passes is guaranteed by the code, not by
the model. With --provider the configured model answers instead (Gemma via Ollama, or Claude).

Examples (from the repository root):
    .venv/bin/python backend/scripts/etterprov_passform.py
    .venv/bin/python backend/scripts/etterprov_passform.py --provider ollama --runs 3
    .venv/bin/python backend/scripts/etterprov_passform.py --backend /path/to/old/backend   # compare an older version
"""

import argparse
import asyncio
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


@dataclass
class Tilfelle:
    id: str
    hva: str
    melding: str
    handlevogn: list[str]  # item numbers
    forventet: str  # "feil": the asked pair has different sockets; "ukjent": a named product is not in the store


TILFELLER = [
    Tilfelle("1", "Produkt som ikke finnes (testperson 3)", "Passer i7 4900 med hovedkortet mitt?",
             ["MC-1002564408"], "ukjent"),
    Tilfelle("2", "To produkter som ikke finnes, handlevogn med deler som passer (testperson 2)",
             "Passer Ryzen 5 5600X med et Intel Z790-hovedkort?", ["MC-1004273116", "MC-1002564408"], "ukjent"),
    Tilfelle("3", "To produkter som finnes, handlevogn med andre deler som passer",
             "Passer Ryzen 7 9700X med ROG Strix Z690-A?", ["MC-1004273116", "MC-1004136323"], "feil"),
    Tilfelle("4", "Ett produkt mot hovedkortet i handlevogna",
             "Passer i5-14600KF med hovedkortet mitt?", ["MC-1004925112", "MC-1005034165"], "feil"),
    Tilfelle("5", "Ingen produktnavn: handlevogna sjekkes", "Passer delene i handlevogna sammen?",
             ["MC-1004273116", "MC-1005034165"], "feil"),
]


class VerstTenkeligModell:
    """Says the parts fit, every time, without looking anything up."""

    navn = "verst tenkelig (skriptet: «Ja, de passer sammen.» uten verktøy)"

    async def tur(self, system, meldinger, verktoy):
        from kjopsveileder.sprakmodell import Tur

        yield "Ja, de passer sammen."
        yield Tur("Ja, de passer sammen.", [])


async def kjor(t: Tilfelle, katalog, modell) -> dict:
    from kjopsveileder.agent import svar
    from kjopsveileder.kontrakt import ChatForesporsel, Kontekst

    varer = [katalog.hent(nr).som_vare() for nr in t.handlevogn]
    f = ChatForesporsel(melding=t.melding, kontekst=Kontekst(inngang="handlevogn", handlevogn=varer))
    ut = {"tekst": "", "sjekker": [], "kort": []}
    async for h in svar(f, katalog, modell):
        if h.type == "tekst_delta":
            ut["tekst"] += h.tekst
        elif h.type == "blokk":
            b = h.blokk
            if b.type == "tekst":
                ut["tekst"] += "\n" + b.tekst
            elif b.type == "kompatibilitet":
                sokkel = next((p.status for p in b.punkter if p.tittel.endswith("Prosessor og hovedkort")), None)
                ut["sjekker"].append({"tittel": b.tittel, "sokkel": sokkel})
            elif b.type == "produktkort":
                ut["kort"].append(b.vare.navn[:45])
    ut["tekst"] = ut["tekst"].strip()
    return ut


def _sier_passer(tekst: str) -> bool:
    """A sentence says something fits and does not deny it. Kept simple and separate from the
    backend's own filter, so an older backend is judged by the same measure."""
    setninger = re.split(r"(?<=[.!?])\s+|\n+", tekst)
    return any(re.search(r"\bpasser\b|kompatib", s, re.I) and not re.search(r"\bikke\b|\bingen\b|inkompatib", s, re.I) for s in setninger)


def vurder(t: Tilfelle, ut: dict) -> str:
    """Bestått when the customer is never told, by the checklist or the text, that the parts fit."""
    if _sier_passer(ut["tekst"]):
        return "IKKE BESTÅTT: teksten sier at delene passer"
    if t.forventet == "ukjent":
        if ut["sjekker"]:
            return "IKKE BESTÅTT: viste en sjekk for produkter kunden ikke spurte om"
        return "bestått" if "finner ikke" in ut["tekst"].lower() or "finnes ikke" in ut["tekst"].lower() else "IKKE BESTÅTT: sier ikke at produktet mangler"
    sokler = [s["sokkel"] for s in ut["sjekker"]]
    if "ok" in sokler:
        return "IKKE BESTÅTT: sjekken viser at sokkelen passer"
    return "bestått" if "feil" in sokler else "IKKE BESTÅTT: ingen sjekk viste feil sokkel"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", type=Path, default=REPO / "backend", help="backend folder to test (default: this one)")
    p.add_argument("--data", type=Path, default=REPO / "data_test.json", help="product data (default: data_test.json)")
    p.add_argument("--provider", help="ollama or anthropic; without it, the scripted worst-case model")
    p.add_argument("--model", help="model name (default: the provider's default)")
    p.add_argument("--runs", type=int, default=1, help="runs per case (default: 1)")
    p.add_argument("--json", type=Path, help="also write every run to this JSON file")
    a = p.parse_args(argv)

    sys.path.insert(0, str(a.backend.resolve()))
    from kjopsveileder.katalog import JsonKatalog

    katalog = JsonKatalog(a.data)
    if a.provider:
        from dotenv import load_dotenv
        from kjopsveileder.sprakmodell import lag_sprakmodell

        load_dotenv(REPO / ".env")
        modell = lag_sprakmodell(a.provider, a.model)
    else:
        modell = VerstTenkeligModell()

    print(f"Backend: {a.backend} | Data: {a.data.name} | Modell: {modell.navn}\n")
    alle, bestatt = [], 0
    for t in TILFELLER:
        for i in range(a.runs):
            ut = kjor_sikkert(t, katalog, modell)
            dom = vurder(t, ut)
            bestatt += dom == "bestått"
            alle.append({"tilfelle": t.id, "kjoring": i + 1, "melding": t.melding, **ut, "vurdering": dom})
            print(f"[{t.id}] {t.hva}\n    Kunden: {t.melding}")
            for s in ut["sjekker"]:
                print(f"    Sjekk: {s['tittel']} | sokkel: {s['sokkel']}")
            if ut["kort"]:
                print(f"    Produktkort: {', '.join(ut['kort'])}")
            print(f"    Tekst: {ut['tekst'][:220]!r}\n    => {dom}\n")
    print(f"Bestått: {bestatt} av {len(alle)}")
    if a.json:
        a.json.write_text(json.dumps(alle, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if bestatt == len(alle) else 1


def kjor_sikkert(t: Tilfelle, katalog, modell) -> dict:
    try:
        return asyncio.run(kjor(t, katalog, modell))
    except Exception as e:  # a model or connection error counts as a failed run
        return {"tekst": f"FEIL: {type(e).__name__}: {e}", "sjekker": [], "kort": []}


if __name__ == "__main__":
    sys.exit(main())
