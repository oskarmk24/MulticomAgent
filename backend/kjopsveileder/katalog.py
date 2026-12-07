"""Product source. Today a JSON file shaped like the scraper's output; later Clerk or Multicom's own feed.

Anything with the same methods as `JsonKatalog` can replace it.
"""

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Protocol

from .kontrakt import Vare

REPO = Path(__file__).resolve().parents[2]
# Real product data scraped from multicom.no. Gitignored and made locally with the scraper,
# under Multicom's agreement: only for this project, never committed or shared.
SKRAPTE_DATA = REPO / "data_test.json"
# Made-up products, committed. Used by the tests, and when the scraped file is missing.
DEMOKATALOG = REPO / "widget" / "demo" / "demokatalog.json"


def standard_datafil() -> Path:
    if os.getenv("PRODUKTDATA_PATH"):
        sti = Path(os.environ["PRODUKTDATA_PATH"])
        return sti if sti.is_absolute() else REPO / sti
    return SKRAPTE_DATA if SKRAPTE_DATA.exists() else DEMOKATALOG


@dataclass(frozen=True)
class Produkt:
    id: str
    navn: str
    kategori: str
    pris: float
    url: Optional[str] = None
    spes: dict[str, Any] = field(default_factory=dict)

    def tekst(self, nokkel: str) -> str:
        verdi = self.spes.get(nokkel)
        return "" if verdi is None else str(verdi)

    def tall(self, nokkel: str) -> Optional[float]:
        try:
            verdi = self.spes.get(nokkel)
            return None if verdi in (None, "") else float(verdi)
        except (TypeError, ValueError):
            return None

    def som_vare(self) -> Vare:
        return Vare(
            varenr=self.id,
            navn=self.navn,
            pris=self.pris,
            kategori=self.kategori,
            url=self.url,
            lagerstatus=self.spes.get("lagerstatus"),
            data_hentet=self.spes.get("data_hentet"),
        )

    def kort(self) -> dict[str, Any]:
        """What the language model gets to see about a product: no more than it needs."""
        spes = {k: v for k, v in self.spes.items() if k not in {"har_spesifikasjoner", "data_hentet", "mangler"}}
        return {"varenr": self.id, "navn": self.navn, "kategori": self.kategori, "pris": self.pris, "spesifikasjoner": spes}


def navneord(tekst: str) -> set[str]:
    """Whole words of a product name, so "Ryzen 7" does not match "Ryzen 5 7600X" through the 7 in 7600X."""
    return {o for o in re.split(r"[\s,\-/()]+", (tekst or "").lower()) if o}


def ord_passer(ord_: str, navneord_: str) -> bool:
    """A word the customer wrote matches a word in a product name. A model code that ends in its
    number may leave out the letters after it ("14900" matches 14900K and 14900KF), but nothing
    else: "4900" is not 14900K, and "14600K" is not 14600KF."""
    if ord_ == navneord_:
        return True
    rest = navneord_[len(ord_):]
    return ord_[-1:].isdigit() and navneord_.startswith(ord_) and rest.isalpha()


class Produktkilde(Protocol):
    def hent(self, varenr: str, navn: Optional[str] = None) -> Optional[Produkt]: ...

    def med_ord(self, ord_: set[str]) -> list[Produkt]:
        """Products whose name has every word (see ord_passer). A product feed would do this with an exact-match query."""
        ...

    def sok(
        self,
        tekst: str = "",
        kategori: Optional[str] = None,
        sokkel: Optional[str] = None,
        minnetype: Optional[str] = None,
        maks_pris: Optional[float] = None,
        antall: int = 8,
        min_pris: Optional[float] = None,
    ) -> list[Produkt]: ...


def _norm(tekst: str) -> str:
    return re.sub(r"[\s\-_]+", "", tekst or "").upper()


# The kinds of parts the solution handles. The scraped data also has a few cases, but without the
# measurements a check needs (form factor, room for a graphics card or a cooler), so they are left out
# rather than offered with nothing to say about whether they fit.
KATEGORIER = ["CPU", "Hovedkort", "RAM", "GPU", "PSU", "Kjøler", "SSD", "HDD"]


class JsonKatalog:
    def __init__(self, sti: Path | str | None = None):
        sti = Path(sti) if sti else standard_datafil()
        if not sti.is_absolute():
            sti = REPO / sti
        self.kilde = sti
        rader = json.loads(sti.read_text(encoding="utf-8"))
        self.produkter = [
            Produkt(
                id=str(r["id"]),
                navn=r["navn"],
                kategori=r["kategori"],
                pris=float(r.get("pris") or 0),
                url=r.get("url"),
                spes=dict(r.get("spesifikasjoner") or {}),
            )
            for r in rader
            if r["kategori"] in KATEGORIER
        ]
        self._per_id = {p.id: p for p in self.produkter}

    def hent(self, varenr: str, navn: Optional[str] = None) -> Optional[Produkt]:
        """Finds a product by item number. multicom.no URLs carry the bare number (p1004273116),
        while the scraper stores it as MC-1004273116, so both are tried; then the exact name."""
        for kandidat in (varenr, f"MC-{varenr}", varenr.removeprefix("MC-")):
            if kandidat in self._per_id:
                return self._per_id[kandidat]
        if navn:
            treff = [p for p in self.produkter if p.navn.lower() == navn.lower()]
            if len(treff) == 1:
                return treff[0]
        return None

    def med_ord(self, ord_: set[str]) -> list[Produkt]:
        if not ord_:
            return []
        ut = []
        for p in self.produkter:
            navn = navneord(p.navn)
            if all(any(ord_passer(o, n) for n in navn) for o in ord_):
                ut.append(p)
        return ut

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
        ord_ = [o for o in re.split(r"\s+", tekst.lower()) if len(o) > 1]
        treff: list[tuple[int, Produkt]] = []
        for p in self.produkter:
            if kategori and p.kategori.lower() != kategori.lower():
                continue
            if sokkel and _norm(sokkel) not in [_norm(s) for s in p.tekst("socket_type").split(",")]:
                continue
            if minnetype and minnetype.upper() not in p.tekst("minnetype").upper():
                continue
            if maks_pris is not None and p.pris > maks_pris:
                continue
            if min_pris is not None and p.pris < min_pris:
                continue
            navn = p.navn.lower()
            poeng = sum(1 for o in ord_ if o in navn)
            if ord_ and poeng == 0:
                continue
            treff.append((poeng, p))
        treff.sort(key=lambda t: (-t[0], t[1].pris))
        return [p for _, p in treff[:antall]]
