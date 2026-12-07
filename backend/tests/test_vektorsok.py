"""Hybrid search with a fake embedder, so the tests need neither Ollama nor bge-m3.

The fake turns text into character-trigram counts: crude, but like a real model it puts
"Rizen" close to "Ryzen", which plain word matching cannot.
"""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from kjopsveileder.agent import Vist, _utfor
from kjopsveileder.katalog import JsonKatalog
from kjopsveileder.sprakmodell import Verktoykall
from kjopsveileder.vektorsok import HybridKatalog

EVAL = Path(__file__).parent / "fixtures" / "eval_katalog.json"


class TrigramEmbedder:
    navn = "test/trigram"

    def __init__(self):
        self.antall_tekster = 0

    def vektorer(self, tekster):
        self.antall_tekster += len(tekster)
        ut = np.zeros((len(tekster), 512), dtype=np.float32)
        for i, t in enumerate(tekster):
            t = f"  {t.lower()}  "
            for j in range(len(t) - 2):
                ut[i, int(hashlib.md5(t[j : j + 3].encode()).hexdigest(), 16) % 512] += 1
        return ut / np.linalg.norm(ut, axis=1, keepdims=True)


class NedeEmbedder:
    navn = "test/nede"

    def vektorer(self, tekster):
        raise ConnectionError("Ollama kjører ikke")


@pytest.fixture
def katalog(tmp_path):
    return HybridKatalog(EVAL, embedder=TrigramEmbedder(), cache=tmp_path)


def test_skrivefeil_finner_produktet_som_ordsok_ikke_finner(katalog):
    assert JsonKatalog(EVAL).sok("Rizen", kategori="CPU") == []
    treff = katalog.sok("Rizen", kategori="CPU", antall=3)
    assert treff and all("Ryzen" in p.navn for p in treff)


def test_modellkoden_vinner_fortsatt(katalog):
    assert katalog.sok("7800X3D", kategori="CPU")[0].id == "MC-CPU-002"


def test_filtrene_slakkes_aldri(katalog):
    treff = katalog.sok("Ryzen 7 7800X3D", sokkel="AM4")  # 7800X3D is AM5, so it must not appear
    assert treff and all("AM4" in p.tekst("socket_type").split(", ") for p in treff)
    assert "MC-CPU-002" not in [p.id for p in treff]
    assert all(p.pris <= 2000 for p in katalog.sok("skjermkort", kategori="GPU", maks_pris=2000))


def test_faller_tilbake_til_ordsok_nar_ollama_er_nede(tmp_path):
    k = HybridKatalog(EVAL, embedder=NedeEmbedder(), cache=tmp_path)
    assert [p.id for p in k.sok("7800X3D")] == [p.id for p in JsonKatalog(EVAL).sok("7800X3D")]
    assert k.beskrivelse.startswith("ordsøk")


def test_produktvektorene_lagres_og_gjenbrukes(tmp_path):
    forste = TrigramEmbedder()
    HybridKatalog(EVAL, embedder=forste, cache=tmp_path).produktvektorer()
    assert forste.antall_tekster == len(json.loads(EVAL.read_text()))

    andre = TrigramEmbedder()
    HybridKatalog(EVAL, embedder=andre, cache=tmp_path).sok("Rizen")
    assert andre.antall_tekster == 1  # only the query; the products came from the cache


def sok(katalog, melding: str, **argumenter) -> str:
    _, _, resultat = _utfor(Verktoykall("1", "sok_produkter", argumenter), katalog, Vist(), melding)
    return resultat


def test_produkt_som_ikke_finnes_merkes_som_bare_lignende(katalog):
    resultat = sok(katalog, "Har dere RTX 5090?", tekst="RTX 5090", kategori="GPU")
    rader = json.loads(resultat.split("\nMERK")[0])
    assert rader and all(r["treff"] == "lignende" for r in rader)
    assert "Ingen produktnavn har alle ordene i «RTX 5090»" in resultat


def test_navnetreff_merkes_og_gir_ingen_merknad(katalog):
    resultat = sok(katalog, "Hva med 7800X3D?", tekst="7800X3D", kategori="CPU")
    rader = json.loads(resultat)
    assert rader[0]["treff"] == "navn"
    assert "MERK" not in resultat
