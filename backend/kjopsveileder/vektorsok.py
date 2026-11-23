"""Hybrid product search: hard filters, word matches and embeddings (bge-m3 via Ollama).

Filters (category, socket, memory type, price) are never loosened by the embeddings, so a
"socket AM5" search can only return AM5 products. Within the filtered products, two rankings
are fused: whole-word matches on the name (exact model codes such as 7800X3D) and cosine
similarity of embeddings (meaning, synonyms, typos and Norwegian/English mixes).

Product vectors are cached on disk per data file and model, so only new or changed products
are embedded again. If Ollama or the model is unavailable, search falls back to word matches.
"""

import hashlib
import json
import logging
import os
import re
from pathlib import Path
from typing import Optional, Protocol

import httpx
import numpy as np

from .katalog import REPO, JsonKatalog, Produkt

logg = logging.getLogger("kjopsveileder")

CACHE = REPO / ".cache" / "embeddings"
RRF_K = 60  # Reciprocal rank fusion constant; the usual default.


class Embedder(Protocol):
    navn: str

    def vektorer(self, tekster: list[str]) -> np.ndarray: ...


class OllamaEmbedder:
    def __init__(self, modell: Optional[str] = None, base_url: Optional[str] = None):
        self.modell = modell or os.getenv("EMBEDDING_MODEL") or "bge-m3"
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
        self.navn = f"ollama/{self.modell}"

    def vektorer(self, tekster: list[str]) -> np.ndarray:
        ut: list[list[float]] = []
        with httpx.Client(timeout=httpx.Timeout(120, connect=5)) as klient:
            for i in range(0, len(tekster), 64):
                svar = klient.post(f"{self.base_url}/api/embed", json={"model": self.modell, "input": tekster[i : i + 64], "keep_alive": os.getenv("OLLAMA_KEEP_ALIVE") or "60m"})
                svar.raise_for_status()
                ut += svar.json()["embeddings"]
        return _normaliser(np.asarray(ut, dtype=np.float32))


def _normaliser(v: np.ndarray) -> np.ndarray:
    lengde = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(lengde == 0, 1, lengde)


def _ord(tekst: str) -> set[str]:
    # "16GB" and "16 GB" must be the same words, or a 16 GB memory kit beats a "16GB" graphics card.
    tekst = re.sub(r"(\d)(gb|tb|mb|mm|w|mhz|ghz)\b", r"\1 \2", tekst.lower())
    return {o for o in re.split(r"[\s,\-/()]+", tekst) if o}


# Function words that say nothing about which product is meant.
_SMAORD = {"fra", "med", "til", "for", "og", "en", "et", "det", "den", "som", "på", "av", "i",
           "lite", "liten", "stor", "billig", "rimelig", "god", "bra", "beste", "ny", "nytt", "kr"}


def _soke_ord(tekst: str) -> set[str]:
    return _ord(tekst) - _SMAORD


# The words Norwegian customers use for each category, which product names rarely contain
# ("Sapphire PULSE Radeon RX 7800 XT" says neither "skjermkort" nor "grafikkort").
KATEGORINAVN = {
    "CPU": "prosessor (CPU)",
    "Hovedkort": "hovedkort",
    "RAM": "minne (RAM)",
    "GPU": "skjermkort / grafikkort (GPU)",
    "PSU": "strømforsyning (PSU)",
    "Kabinett": "kabinett (PC-kasse)",
    "Kjøler": "prosessorkjøler",
    "SSD": "SSD (lagring)",
    "HDD": "harddisk (HDD, lagring)",
}


def produkttekst(p: Produkt) -> str:
    """What is embedded for a product: name, category and the specs a customer might describe."""
    spes = {k: v for k, v in p.spes.items() if k not in {"har_spesifikasjoner", "data_hentet", "mangler", "lagerstatus"}}
    deler = [f"{KATEGORINAVN.get(p.kategori, p.kategori)}: {p.navn}"] + [f"{k}: {v}" for k, v in spes.items()]
    if beskrivelse := p.spes.get("beskrivelse") or p.spes.get("description"):
        deler.append(str(beskrivelse))
    return ". ".join(deler)


class HybridKatalog(JsonKatalog):
    def __init__(self, sti: Path | str | None = None, embedder: Optional[Embedder] = None, cache: Optional[Path] = CACHE):
        super().__init__(sti)
        self.embedder: Embedder = embedder or OllamaEmbedder()
        self.cache = cache
        self._vektorer: Optional[np.ndarray] = None
        self.feil: Optional[str] = None

    @property
    def beskrivelse(self) -> str:
        if self.feil:
            return f"ordsøk (embeddings utilgjengelig: {self.feil})"
        return f"hybrid ({self.embedder.navn})"

    # ---------- product vectors ----------

    def _cachefil(self) -> Optional[Path]:
        if not self.cache:
            return None
        nokkel = hashlib.sha256(f"{self.embedder.navn}|{self.kilde.resolve()}".encode()).hexdigest()[:16]
        return self.cache / f"{nokkel}.json"

    def produktvektorer(self) -> Optional[np.ndarray]:
        if self._vektorer is not None or self.feil:
            return self._vektorer
        tekster = [produkttekst(p) for p in self.produkter]
        hasher = [hashlib.sha256(t.encode()).hexdigest()[:16] for t in tekster]
        fil = self._cachefil()
        lagret: dict[str, list[float]] = {}
        if fil and fil.exists():
            try:
                lagret = json.loads(fil.read_text())
            except (OSError, ValueError):
                lagret = {}
        mangler = [i for i, h in enumerate(hasher) if h not in lagret]
        try:
            if mangler:
                logg.info("Lager embeddings for %d produkter med %s", len(mangler), self.embedder.navn)
                nye = self.embedder.vektorer([tekster[i] for i in mangler])
                for i, v in zip(mangler, nye):
                    lagret[hasher[i]] = v.tolist()
                if fil:
                    fil.parent.mkdir(parents=True, exist_ok=True)
                    fil.write_text(json.dumps({h: lagret[h] for h in hasher}))
        except Exception as e:  # Ollama down or model missing: keep working with word matches
            self.feil = f"{type(e).__name__}: {e}"
            logg.warning("Embeddings utilgjengelig, bruker ordsøk: %s", self.feil)
            return None
        self._vektorer = _normaliser(np.asarray([lagret[h] for h in hasher], dtype=np.float32))
        return self._vektorer

    # ---------- search ----------

    def sok(
        self,
        tekst: str = "",
        kategori: Optional[str] = None,
        sokkel: Optional[str] = None,
        minnetype: Optional[str] = None,
        maks_pris: Optional[float] = None,
        antall: int = 8,
        min_pris: Optional[float] = None,
    ) -> list[Produkt]:
        if not tekst.strip():
            return super().sok("", kategori, sokkel, minnetype, maks_pris, antall, min_pris)
        vektorer = self.produktvektorer()
        if vektorer is None:
            return super().sok(tekst, kategori, sokkel, minnetype, maks_pris, antall, min_pris)

        # Hard filters first: everything the embeddings may rank must already fit them.
        kandidater = super().sok("", kategori, sokkel, minnetype, maks_pris, len(self.produkter), min_pris)
        if not kandidater:
            return []
        indeks = {p.id: i for i, p in enumerate(self.produkter)}
        try:
            sporring = self.embedder.vektorer([tekst])[0]
        except Exception as e:
            logg.warning("Kunne ikke lage embedding for søket, bruker ordsøk: %s", e)
            return super().sok(tekst, kategori, sokkel, minnetype, maks_pris, antall, min_pris)

        likhet = {p.id: float(vektorer[indeks[p.id]] @ sporring) for p in kandidater}
        etter_mening = sorted(kandidater, key=lambda p: -likhet[p.id])
        sok_ord = _soke_ord(tekst)
        ordtreff = sorted(
            (p for p in kandidater if sok_ord & _ord(p.navn)),
            key=lambda p: (-len(sok_ord & _ord(p.navn)), p.pris),
        )
        poeng: dict[str, float] = {}
        for rangering in (etter_mening, ordtreff):
            for plass, p in enumerate(rangering):
                poeng[p.id] = poeng.get(p.id, 0.0) + 1 / (RRF_K + plass + 1)
        return sorted(kandidater, key=lambda p: -poeng.get(p.id, 0.0))[:antall]


def lag_katalog() -> JsonKatalog:
    """SOK=ord turns embeddings off; anything else uses hybrid search with word search as fallback."""
    if (os.getenv("SOK") or "hybrid").strip().lower() == "ord":
        return JsonKatalog()
    return HybridKatalog()
