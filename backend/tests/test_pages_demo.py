"""The GitHub Pages demo (pages/): the backend run in the browser, without a language model.

Pyodide runs pages/nettleser_backend.py; here it runs in ordinary Python, on the same demo products,
so a change in the backend that breaks the demo fails in CI instead of on the published page.
"""

import asyncio
import importlib
import json
import re
import sys
from pathlib import Path

import pytest

from kjopsveileder.agent import PASTAND_OM_PASSFORM, er_pastand_om_passform

REPO = Path(__file__).resolve().parents[2]
HANDLEVOGN = [
    {"varenr": "MC-CPU-008", "navn": "Intel Core i9-14900K Prosessor"},
    {"varenr": "MC-MB-001", "navn": "ASUS TUF GAMING B650-PLUS Hovedkort"},
]


@pytest.fixture
def demo(monkeypatch):
    monkeypatch.setenv("DEMO_KATALOG", str(REPO / "widget" / "demo" / "demokatalog.json"))
    monkeypatch.syspath_prepend(str(REPO / "pages"))
    sys.modules.pop("nettleser_backend", None)
    return importlib.import_module("nettleser_backend")


def kjor(demo, melding, handlevogn=HANDLEVOGN) -> list[dict]:
    ut: list[str] = []
    foresporsel = {"melding": melding, "kontekst": {"inngang": "handlevogn", "handlevogn": handlevogn}, "historikk": []}
    asyncio.run(demo.kjor(json.dumps(foresporsel), ut.append))
    return [json.loads(h) for h in ut]


def tekst(hendelser) -> str:
    modell = "".join(h["tekst"] for h in hendelser if h["type"] == "tekst_delta")
    return " ".join([modell] + [h["blokk"].get("tekst", "") for h in hendelser if h["type"] == "blokk"])


def test_svaret_uten_sprakmodell_er_ingen_pastand_om_passform(demo):
    assert not PASTAND_OM_PASSFORM.search(demo.UTEN_SPRAKMODELL)
    for setning in re.split(r"(?<=[.!?])\s+", demo.UTEN_SPRAKMODELL):
        assert not er_pastand_om_passform(setning), setning


def test_apningen_og_sjekken_av_handlevogna(demo):
    apning = kjor(demo, None)
    assert apning[-1]["type"] == "ferdig"
    assert any(h["type"] == "blokk" and h["blokk"]["type"] == "forslag" for h in apning)

    sjekk = kjor(demo, "Sjekk at delene passer sammen")
    punkter = [p for h in sjekk if h["type"] == "blokk" and h["blokk"]["type"] == "kompatibilitet" for p in h["blokk"]["punkter"]]
    assert any(p["status"] == "feil" for p in punkter)


def test_produkt_som_ikke_finnes(demo):
    assert "finner ikke «i7 4900»" in tekst(kjor(demo, "Passer i7 4900 med hovedkortet mitt?"))


def test_eksempelet_i_svaret_blir_sjekket_av_reglene(demo):
    hendelser = kjor(demo, "Passer Intel Core i9-14900K med MSI PRO Z790-P WIFI?", handlevogn=[])
    assert any(h["type"] == "blokk" and h["blokk"]["type"] == "kompatibilitet" for h in hendelser)
    assert demo.UTEN_SPRAKMODELL not in tekst(hendelser)


def test_fritekst_far_fast_svar_og_ingen_sjekk(demo):
    hendelser = kjor(demo, "Hvilket skjermkort anbefaler du for gaming?")
    assert demo.UTEN_SPRAKMODELL in tekst(hendelser)
    assert not any(h["type"] == "blokk" and h["blokk"]["type"] == "kompatibilitet" for h in hendelser)
