"""The shopping assistant: one language model with tools, plus fixed code for anything that must be right.

- Opening the panel is answered without the model (fast, free, always the same).
- The cart check is pure code: the model is not involved in deciding whether parts fit.
- When the model shows products or checks parts, it calls a tool, and the block the customer sees
  (price, stock, verdict) is built from the catalogue, not from the model's text.
"""

import ast
from dataclasses import dataclass, field
import json
import re
from typing import Any, AsyncIterator, Callable, Optional

from .katalog import Produkt, Produktkilde
from .kompatibilitet import Resultat, sjekk_bygg
from .kontrakt import (
    BlokkHendelse,
    ChatForesporsel,
    FerdigHendelse,
    ForslagBlokk,
    Hendelse,
    KompatibilitetBlokk,
    Kontekst,
    KundeserviceBlokk,
    ProduktkortBlokk,
    TekstBlokk,
    TekstDeltaHendelse,
    TrinnHendelse,
)
from .sprakmodell import Melding, Sprakmodell, Tur, Verktoy, Verktoykall

MAKS_RUNDER = 6
MAKS_PRODUKTKORT = 3
MAKS_FUNNET_KORT = 5  # cards shown for the model when it searched but showed nothing (one per part)

KATEGORIER = ["CPU", "Hovedkort", "RAM", "GPU", "PSU", "Kabinett", "Kjøler", "SSD", "HDD"]

ONSKER_MENNESKE = re.compile(
    r"(snakke|prate|chatte)\s+med\s+(et\s+|en\s+)?(menneske|person|ekte|noen|kundeservice|selger)|ekte\s+person|menneskelig\s+hjelp",
    re.I,
)

VERKTOY = [
    Verktoy(
        "sok_produkter",
        "Søk i Multicoms sortiment. Bruk filtrene når du vet kategori, sokkel, minnetype eller budsjett.",
        {
            "type": "object",
            "properties": {
                "tekst": {"type": "string", "description": "Ord som skal finnes i produktnavnet, f.eks. 'ryzen 7' eller 'noctua'"},
                "kategori": {"type": "string", "enum": KATEGORIER},
                "sokkel": {"type": "string", "description": "F.eks. 'AM5' eller 'LGA 1700'"},
                "minnetype": {"type": "string", "enum": ["DDR4", "DDR5"]},
                "maks_pris": {"type": "number", "description": "Høyeste pris i kroner"},
                "min_pris": {"type": "number", "description": "Laveste pris i kroner, når kunden oppgir et prisintervall"},
            },
        },
    ),
    Verktoy(
        "hent_produkt",
        "Hent alle tekniske data om ett produkt.",
        {"type": "object", "properties": {"varenr": {"type": "string"}}, "required": ["varenr"]},
    ),
    Verktoy(
        "vis_produkter",
        f"Vis produktkort til kunden (bilde, pris, lager, kjøpsknapp). Maks {MAKS_PRODUKTKORT}. "
        "Bruk dette hver gang du anbefaler et produkt, i stedet for å skrive navn og pris i teksten.",
        {
            "type": "object",
            "properties": {
                "produkter": {
                    "type": "array",
                    "maxItems": MAKS_PRODUKTKORT,
                    "items": {
                        "type": "object",
                        "properties": {
                            "varenr": {"type": "string"},
                            "begrunnelse": {"type": "string", "description": "Kort grunn, f.eks. 'Sokkel LGA 1700, DDR5'"},
                        },
                        "required": ["varenr"],
                    },
                }
            },
            "required": ["produkter"],
        },
    ),
    Verktoy(
        "sjekk_kompatibilitet",
        "Sjekk med faste regler om to eller flere produkter passer sammen. Resultatet vises for kunden. "
        "Bruk dette ALLTID før du sier at noe passer eller ikke passer. Varenumrene finner du med sok_produkter.",
        {
            "type": "object",
            "properties": {"varenr": {"type": "array", "items": {"type": "string"}, "minItems": 2}},
            "required": ["varenr"],
        },
    ),
    Verktoy(
        "tilby_kundeservice",
        "Tilby å sende samtalen til kundeservice. Bruk når kunden er frustrert, vil snakke med et menneske, "
        "eller spør om noe du ikke kan svare på (levering, retur, garanti, bestillinger).",
        {"type": "object", "properties": {}},
    ),
]

SYSTEM = """Du er Multicoms kjøpsveileder i nettbutikken. Du hjelper kunder å velge PC-deler som passer sammen.

Regler:
- Skriv kort og vennlig på norsk bokmål: 1–3 setninger. Ingen overskrifter eller lister med mindre kunden ber om det.
- Kunden kjenner ikke varenumre. Nevner kunden et produkt ved navn, finn det selv med sok_produkter (tekst = navnet). Be aldri kunden om varenummer.
- Passer navnet kunden skrev med flere produkter (f.eks. «Ryzen 7»), spør hvilket av dem kunden mener, og nevn dem. Ikke velg ett selv.
- Anbefal bare produkter du har funnet med sok_produkter eller hent_produkt. Vis dem med vis_produkter.
- Finner du ikke et produkt, si at det ikke finnes i sortimentet nå. Ikke gjett hvorfor, for eksempel at det ikke er lansert.
- Skriv aldri priser eller varenumre i teksten. Det står på produktkortene.
- Kall verktøyene som verktøy. Skriv aldri et verktøykall som tekst.
- Før du sier at deler passer eller ikke passer sammen, bruk sjekk_kompatibilitet. Gjengi ikke hvert punkt, kunden ser dem.
- Gjett aldri tekniske data. Mangler noe, si det rett ut.
- Spørsmål om levering, retur, garanti eller bestillinger: bruk tilby_kundeservice.

{kontekst}"""


def _kontekst_tekst(k: Kontekst, katalog: Produktkilde) -> str:
    deler: list[str] = []
    if k.produkt:
        p = katalog.hent(k.produkt.varenr, k.produkt.navn)
        data = p.kort() if p else k.produkt.model_dump(exclude_none=True)
        deler.append("Kunden ser nå på dette produktet:\n" + json.dumps(data, ensure_ascii=False))
    if k.handlevogn:
        varer = []
        for v in k.handlevogn:
            p = katalog.hent(v.varenr, v.navn)
            varer.append(p.kort() if p else {"varenr": v.varenr, "navn": v.navn, "merknad": "ingen tekniske data"})
        deler.append("Dette ligger i handlevogna:\n" + json.dumps(varer, ensure_ascii=False))
    return "\n\n".join(deler) or "Kunden har ikke valgt noe produkt ennå."


# ---------- fixed answers ----------

def kompatibilitet_blokk(res: Resultat) -> KompatibilitetBlokk:
    antall = len(res.sjekket) + len(res.ukjente)
    return KompatibilitetBlokk(tittel=f"{antall} varer sjekket", punkter=res.punkter)


def _sjekk_handlevogn(k: Kontekst, katalog: Produktkilde) -> list[Hendelse]:
    if not k.handlevogn:
        return [BlokkHendelse(blokk=TekstBlokk(tekst="Handlevogna er tom. Legg i delene du vurderer, så sjekker jeg at de passer sammen."))]
    produkter: list[Produkt] = []
    ukjente: list[str] = []
    for v in k.handlevogn:
        p = katalog.hent(v.varenr, v.navn)
        (produkter.append(p) if p else ukjente.append(v.navn))
    res = sjekk_bygg(produkter, ukjente)

    hendelser: list[Hendelse] = [
        TrinnHendelse(tekst="Henter delene i handlevogna"),
        TrinnHendelse(tekst="Sjekker at delene passer sammen"),
        BlokkHendelse(blokk=kompatibilitet_blokk(res)),
    ]
    alternativer, _ = _riktig_sokkel(res, katalog, Vist())
    hendelser += alternativer or [BlokkHendelse(blokk=TekstBlokk(tekst=res.oppsummering()))]
    return hendelser


@dataclass
class Vist:
    """What the customer has already been shown in this answer, so nothing is shown twice."""

    sjekker: set[frozenset[str]] = field(default_factory=set)
    kort: set[str] = field(default_factory=set)
    # Searches for a kind of part, with their hits and why they match, in the order they ran.
    sok: dict[str, tuple[list[Produkt], str]] = field(default_factory=dict)


def _riktig_sokkel(res: Resultat, katalog: Produktkilde, vist: Vist) -> tuple[list[Hendelse], str]:
    """When the CPU and motherboard do not fit, show motherboards that do. Decided in code, because
    a small model often explains the problem well but forgets to offer a way out."""
    cpu = next((p for p in res.sjekket if p.kategori == "CPU"), None)
    hk = next((p for p in res.sjekket if p.kategori == "Hovedkort"), None)
    if not (cpu and hk and any(pk.tittel.endswith("Prosessor og hovedkort") and pk.status == "feil" for pk in res.punkter)):
        return [], ""
    alternativer = [p for p in katalog.sok(kategori="Hovedkort", sokkel=cpu.tekst("socket_type"), antall=4) if p.id not in vist.kort][:2]
    if not alternativer:
        return [], ""
    vist.kort.update(p.id for p in alternativer)
    hendelser: list[Hendelse] = [BlokkHendelse(blokk=TekstBlokk(tekst=f"**{hk.navn}** passer ikke med prosessoren. Disse hovedkortene har riktig sokkel:"))]
    hendelser += [
        BlokkHendelse(blokk=ProduktkortBlokk(vare=p.som_vare(), begrunnelse=f"Sokkel {p.tekst('socket_type')}, {p.tekst('minnetype')}"))
        for p in alternativer
    ]
    til_modellen = f" Kunden har allerede fått vist hovedkort med riktig sokkel: {', '.join(p.navn for p in alternativer)}. Ikke vis dem på nytt."
    return hendelser, til_modellen


def _apning(k: Kontekst, katalog: Produktkilde) -> list[Hendelse]:
    if k.inngang == "handlevogn":
        return _sjekk_handlevogn(k, katalog)
    if k.inngang == "produkt" and k.produkt:
        p = katalog.hent(k.produkt.varenr, k.produkt.navn)
        navn = p.navn if p else k.produkt.navn
        forslag = ["Hvilke hovedkort passer?", "Følger det med kjøler?", "Passer den med handlevogna mi?"]
        if p and p.kategori != "CPU":
            forslag = ["Hva passer denne med?", "Passer den med handlevogna mi?", "Finnes det et billigere alternativ?"]
        return [
            BlokkHendelse(blokk=TekstBlokk(tekst=f"Hei! Spør meg om **{navn}**, eller om den passer med deler du allerede har.")),
            BlokkHendelse(blokk=ForslagBlokk(sporsmal=forslag)),
        ]
    return [
        BlokkHendelse(blokk=TekstBlokk(tekst="Hei! Jeg hjelper deg å finne deler som passer sammen. Hva skal PC-en brukes til?")),
        BlokkHendelse(blokk=ForslagBlokk(sporsmal=["Gaming i 1440p", "Redigering av video", "Kontor og skole"])),
    ]


KUNDESERVICE = KundeserviceBlokk(tekst="Jeg kan sende samtalen videre til kundeservice, så slipper du å forklare alt på nytt.")


# ---------- tools ----------

def _ord(tekst: str) -> set[str]:
    """Whole words, so "Ryzen 7" does not match "Ryzen 5 7600X" through the 7 in 7600X."""
    return {o for o in re.split(r"[\s,\-/()]+", tekst.lower()) if o}


def _utfor(
    kall: Verktoykall,
    katalog: Produktkilde,
    vist: Vist,
    melding: str = "",
) -> tuple[Optional[str], list[Hendelse], str]:
    """Returns (step shown to the customer, blocks for the customer, result for the model)."""
    a = kall.argumenter or {}
    if kall.navn == "sok_produkter":
        treff = katalog.sok(
            tekst=str(a.get("tekst") or ""),
            kategori=a.get("kategori"),
            sokkel=a.get("sokkel"),
            minnetype=a.get("minnetype"),
            maks_pris=a.get("maks_pris"),
            min_pris=a.get("min_pris"),
        )
        hva = " ".join(str(x) for x in (a.get("kategori"), a.get("sokkel"), a.get("tekst")) if x) or "produkter"
        navn = str(a.get("tekst") or "").strip()
        rader = [p.kort() for p in treff]
        if navn:
            # The search also returns products that are only similar (meaning, typos), so the model
            # is told which hits actually carry every word it searched for.
            for rad, p in zip(rader, treff):
                rad["treff"] = "navn" if _ord(navn) <= _ord(p.navn) else "lignende"
        resultat = json.dumps(rader, ensure_ascii=False)
        if navn and treff and all(r["treff"] == "lignende" for r in rader):
            resultat += (
                f"\nMERK: Ingen produktnavn har alle ordene i «{navn}». Treffene over er de som ligner mest. "
                "Er det tydelig at kunden mente ett av dem (for eksempel en skrivefeil), bruk det. "
                f"Ellers: si at «{navn}» ikke finnes i sortimentet nå, og tilby gjerne et av de lignende."
            )
        tvetydig = False
        if navn and navn.lower() in melding.lower():
            # The customer named a product. The search ranks any word match, so only products whose
            # name has every word count; if several do, the name is ambiguous and a small model
            # tends to pick one.
            ord_ = _ord(navn)
            alle_ord = [p for p in treff if ord_ <= _ord(p.navn)]
            if len(alle_ord) > 1:
                tvetydig = True
                resultat += (
                    f"\nMERK: «{navn}», som kunden skrev, passer med {len(alle_ord)} produkter: "
                    f"{', '.join(p.navn for p in alle_ord)}. "
                    "Spør kunden hvilket av dem som menes før du sjekker eller anbefaler."
                )
        if navn:
            # "PSU 1000W" can rank an 850 W unit first; only hits with every word may become a card.
            treff = [p for p, rad in zip(treff, rader) if rad["treff"] == "navn"]
        if treff and not tvetydig and hva not in vist.sok:
            hvorfor = ", ".join(
                x for x in (
                    f"Sokkel {a['sokkel']}" if a.get("sokkel") else "",
                    str(a.get("minnetype") or ""),
                    f"Under {a['maks_pris']:g} kr" if isinstance(a.get("maks_pris"), (int, float)) else "",
                ) if x
            )
            vist.sok[hva] = (treff, hvorfor)
        return f"Søker etter {hva}", [], resultat

    if kall.navn == "hent_produkt":
        p = katalog.hent(str(a.get("varenr", "")))
        return "Leser produktdata", [], json.dumps(p.kort(), ensure_ascii=False) if p else "Fant ikke varenummeret."

    if kall.navn == "vis_produkter":
        hendelser: list[Hendelse] = []
        ukjente: list[str] = []
        for rad in (a.get("produkter") or [])[:MAKS_PRODUKTKORT]:
            p = katalog.hent(str(rad.get("varenr", "")))
            if p is None:
                ukjente.append(str(rad.get("varenr")))
                continue
            if p.id in vist.kort:
                continue
            vist.kort.add(p.id)
            hendelser.append(BlokkHendelse(blokk=ProduktkortBlokk(vare=p.som_vare(), begrunnelse=rad.get("begrunnelse"))))
        svar = f"Viste {len(hendelser)} produktkort."
        if ukjente:
            svar += f" Disse varenumrene finnes ikke og ble ikke vist: {', '.join(ukjente)}."
        return None, hendelser, svar

    if kall.navn == "sjekk_kompatibilitet":
        produkter, ukjente = [], []
        for nr in a.get("varenr") or []:
            p = katalog.hent(str(nr))
            (produkter.append(p) if p else ukjente.append(str(nr)))
        # The model picked these parts for a question, so a missing motherboard is not the point.
        return _sjekk(produkter, ukjente, katalog, vist, hele_bygget=False)

    if kall.navn == "tilby_kundeservice":
        return None, [BlokkHendelse(blokk=KUNDESERVICE)], "Kunden har fått tilbud om kundeservice."

    return None, [], f"Ukjent verktøy: {kall.navn}"


def _sjekk(
    produkter: list[Produkt],
    ukjente: list[str],
    katalog: Produktkilde,
    vist: Vist,
    hele_bygget: bool = True,
) -> tuple[Optional[str], list[Hendelse], str]:
    """Runs the rules and shows the checklist, unless the same parts were already shown in this answer."""
    res = sjekk_bygg(produkter, ukjente, hele_bygget)
    if not res.punkter:
        # E.g. a CPU and a graphics card: no rule links them. An empty checklist looks like
        # "nothing wrong", and the model read it as "they fit".
        return None, [], (
            "INGEN SJEKK: Ingen av reglene våre gjelder mellom disse delene, så ingenting ble sjekket. "
            "Ikke si at de passer sammen. Si heller hvilke deler som mangler for en hel PC."
        )
    resultat = json.dumps({"oppsummering": res.oppsummering(), "punkter": [pk.model_dump() for pk in res.punkter]}, ensure_ascii=False)
    resultat += _hva_modellen_kan_si(res)
    nokkel = frozenset([p.id for p in produkter] + ukjente)
    if nokkel in vist.sjekker:
        return None, [], resultat + " (Allerede vist for kunden.)"
    vist.sjekker.add(nokkel)
    alternativer, til_modellen = _riktig_sokkel(res, katalog, vist)
    return "Sjekker at delene passer sammen", [BlokkHendelse(blokk=kompatibilitet_blokk(res)), *alternativer], resultat + til_modellen


def _hva_modellen_kan_si(res: Resultat) -> str:
    """Spelled out per status, because a small model tends to read "ikke sjekket" as "passer":
    asked about two coolers where only one could be checked, it said both fit."""
    etter_status: dict[str, list[str]] = {"ok": [], "feil": [], "ikke_verifisert": []}
    for pk in res.punkter:
        etter_status[pk.status].append(pk.tittel)
    deler = []
    if etter_status["ok"]:
        deler.append("Passer: " + "; ".join(etter_status["ok"]) + ".")
    if etter_status["feil"]:
        deler.append("Passer IKKE: " + "; ".join(etter_status["feil"]) + ".")
    if etter_status["ikke_verifisert"]:
        deler.append("Kunne IKKE sjekkes (ukjent, si det til kunden): " + "; ".join(etter_status["ikke_verifisert"]) + ".")
    return "\nKORT: " + " ".join(deler) + " Si bare at noe passer når det står under «Passer»."


def _funne_produkter(vist: Vist, utenfor: set[str]) -> list[Hendelse]:
    """The model searched for parts but showed none of them (small models often describe the hits
    in text and forget vis_produkter). Show the best hit of each search, decided in code."""
    kort: list[Hendelse] = []
    for treff, hvorfor in vist.sok.values():
        p = next((p for p in treff if p.id not in vist.kort and p.id not in utenfor), None)
        if p is None:
            continue
        vist.kort.add(p.id)
        kort.append(BlokkHendelse(blokk=ProduktkortBlokk(vare=p.som_vare(), begrunnelse=hvorfor or None)))
        if len(kort) == MAKS_FUNNET_KORT:
            break
    if not kort:
        return []
    intro = "Her er det beste treffet for hver del jeg søkte etter. Legg dem i handlevogna, så sjekker jeg at alt passer sammen."
    return [BlokkHendelse(blokk=TekstBlokk(tekst=intro)), *kort]


def _produkter_i_kontekst(k: Kontekst, katalog: Produktkilde) -> tuple[list[Produkt], list[str]]:
    produkter: list[Produkt] = []
    ukjente: list[str] = []
    for v in ([k.produkt] if k.produkt else []) + list(k.handlevogn):
        p = katalog.hent(v.varenr, v.navn)
        if p is None:
            ukjente.append(v.navn)
        elif p.id not in {x.id for x in produkter}:
            produkter.append(p)
    return produkter, ukjente


# ---------- guards against a model that does not follow the rules ----------

SPOR_OM_PASSFORM = re.compile(r"passer|kompatib|funker sammen|fungerer sammen|handlevogn", re.I)
PASTAND_OM_PASSFORM = re.compile(r"passer|kompatib|fungerer (fint )?sammen|funker sammen", re.I)
VERKTOYNAVN = [v.navn for v in VERKTOY]


class Setningsfilter:
    """Small local models often say the same thing again in the next round, worded a little
    differently ("Ja, jeg fant to Noctua-kjølere ..." three times in one answer). Text is let
    through a sentence at a time, and a sentence that mostly repeats one already shown in this
    answer is dropped. Lasts for the whole answer, across rounds."""

    LIKHET = 0.6  # share of words in common (Jaccard) that counts as the same sentence

    def __init__(self) -> None:
        self.buffer = ""
        self.vist: list[set[str]] = []

    @staticmethod
    def _ord(setning: str) -> set[str]:
        return set(re.findall(r"\w+", setning.lower()))

    def _slipp(self, setning: str) -> str:
        ord_ = self._ord(setning)
        if len(ord_) >= 3:
            if any(len(ord_ & v) / len(ord_ | v) >= self.LIKHET for v in self.vist):
                return ""
            self.vist.append(ord_)
        return setning

    def mat(self, biter: str) -> str:
        self.buffer += biter
        ut = ""
        # A sentence ends at . ! ? : followed by whitespace, or at a line break ("6.0GHz" does not end one).
        while (m := re.search(r"[.!?:](\s+)|\n+", self.buffer)):
            setning, self.buffer = self.buffer[: m.end()], self.buffer[m.end():]
            ut += self._slipp(setning)
        return ut

    def slutt(self) -> str:
        rest, self.buffer = self.buffer, ""
        return self._slipp(rest) if rest.strip() else rest


class Tekstfilter:
    """Small local models sometimes write a tool call as text, e.g. `vis_produkter(produkter=[...])`.

    Lines that start like a tool call are held back from the customer and run as real calls instead.
    Text is still streamed: a partial line is let through as soon as it cannot become a tool call.
    """

    def __init__(self) -> None:
        self.linje = ""
        self.midt_i_linje = False
        self.skjulte: list[str] = []

    @staticmethod
    def _ren(tekst: str) -> str:
        return tekst.strip().strip("`*").strip()

    def _er_kall(self, linje: str) -> bool:
        return any(self._ren(linje).startswith(f"{n}(") for n in VERKTOYNAVN)

    def _kan_bli_kall(self, start: str) -> bool:
        r = self._ren(start)
        return not r or any(f"{n}(".startswith(r) or r.startswith(f"{n}(") for n in VERKTOYNAVN)

    def mat(self, biter: str) -> str:
        ut = ""
        for tegn_blokk in re.split(r"(\n)", biter):
            if tegn_blokk == "\n":
                if self.midt_i_linje:
                    ut += "\n"
                elif self._er_kall(self.linje):
                    self.skjulte.append(self.linje)
                else:
                    ut += self.linje + "\n"
                self.linje, self.midt_i_linje = "", False
                continue
            if self.midt_i_linje:
                ut += tegn_blokk
                continue
            self.linje += tegn_blokk
            if not self._kan_bli_kall(self.linje):
                ut += self.linje
                self.linje, self.midt_i_linje = "", True
        return ut

    def slutt(self) -> str:
        rest, self.linje = self.linje, ""
        if rest and not self.midt_i_linje and self._er_kall(rest):
            self.skjulte.append(rest)
            return ""
        return rest

    def kall(self) -> list[Verktoykall]:
        funnet = []
        for i, linje in enumerate(self.skjulte):
            try:
                uttrykk = ast.parse(self._ren(linje), mode="eval").body
                if not isinstance(uttrykk, ast.Call) or not isinstance(uttrykk.func, ast.Name):
                    continue
                args = {k.arg: ast.literal_eval(k.value) for k in uttrykk.keywords if k.arg}
                funnet.append(Verktoykall(id=f"tekst-{i}", navn=uttrykk.func.id, argumenter=args))
            except (SyntaxError, ValueError):
                continue
        return funnet


def _historikk(f: ChatForesporsel) -> list[Melding]:
    meldinger: list[Melding] = []
    for t in f.historikk:
        rolle = "user" if t.rolle == "kunde" else "assistant"
        if not meldinger and rolle == "assistant":
            continue  # The conversation must start with the customer.
        if meldinger and meldinger[-1].rolle == rolle:
            meldinger[-1].tekst += "\n" + t.tekst
        else:
            meldinger.append(Melding(rolle=rolle, tekst=t.tekst))
    if meldinger and meldinger[-1].rolle == "user":
        meldinger[-1].tekst += "\n" + (f.melding or "")
    else:
        meldinger.append(Melding(rolle="user", tekst=f.melding or ""))
    return meldinger


# ---------- the loop ----------

VerktoyLogg = Callable[[Verktoykall, str], None]


async def svar(
    f: ChatForesporsel,
    katalog: Produktkilde,
    modell: Sprakmodell,
    logg: Optional[VerktoyLogg] = None,
) -> AsyncIterator[Hendelse]:
    """`logg` is told about every tool call that ran and what it returned (used by the scenario evals)."""
    if f.melding is None:
        for h in _apning(f.kontekst, katalog):
            yield h
        yield FerdigHendelse()
        return

    if ONSKER_MENNESKE.search(f.melding):
        yield BlokkHendelse(blokk=KUNDESERVICE)
        yield FerdigHendelse()
        return

    kontekst_tekst = _kontekst_tekst(f.kontekst, katalog)
    meldinger = _historikk(f)
    vist = Vist()
    noe_vist = False
    all_tekst = ""

    # Asked whether things fit, with parts on the page or in the cart: the rules answer first,
    # and the model is told the result instead of being trusted to ask for it.
    i_kontekst, ukjente_i_kontekst = _produkter_i_kontekst(f.kontekst, katalog)
    if SPOR_OM_PASSFORM.search(f.melding) and len(i_kontekst) + len(ukjente_i_kontekst) >= 2:
        trinn, hendelser, resultat = _sjekk(i_kontekst, ukjente_i_kontekst, katalog, vist)
        if trinn:
            yield TrinnHendelse(tekst=trinn)
        for h in hendelser:
            noe_vist = True
            yield h
        kontekst_tekst += "\n\nKompatibilitetssjekk av produktet og handlevogna (kunden ser allerede resultatet):\n" + resultat

    system = SYSTEM.format(kontekst=kontekst_tekst)

    setninger = Setningsfilter()
    viste_trinn: set[str] = set()
    for _ in range(MAKS_RUNDER):
        tur: Optional[Tur] = None
        filter_ = Tekstfilter()
        async for del_ in modell.tur(system, meldinger, VERKTOY):
            if isinstance(del_, Tur):
                tur = del_
            elif del_ and (synlig := setninger.mat(filter_.mat(del_))):
                noe_vist = True
                yield TekstDeltaHendelse(tekst=synlig)
        if rest := setninger.mat(filter_.slutt()) + setninger.slutt():
            noe_vist = True
            yield TekstDeltaHendelse(tekst=rest)
        if tur is not None:
            all_tekst += tur.tekst

        kall = (tur.verktoykall if tur else []) or filter_.kall()
        if not kall:
            break
        meldinger.append(Melding(rolle="assistant", tekst=tur.tekst if tur else "", verktoykall=kall))
        for k in kall:
            trinn, hendelser, resultat = _utfor(k, katalog, vist, f.melding)
            if logg:
                logg(k, resultat)
            if trinn and trinn not in viste_trinn:
                viste_trinn.add(trinn)
                yield TrinnHendelse(tekst=trinn)
            for h in hendelser:
                noe_vist = True
                yield h
            meldinger.append(Melding(rolle="tool", tekst=resultat, svar_pa=k))
        if not (tur and tur.verktoykall):
            break  # Calls rescued from text are shown, but the small model gets no further round.

    if not vist.kort and (funnet := _funne_produkter(vist, {p.id for p in i_kontekst})):
        noe_vist = True
        for h in funnet:
            yield h

    # The model said something fits, but no check covered everything on the page and in the cart
    # (none at all, or one that left parts out): run the rules on all of it and show the truth.
    alt_i_kontekst = {p.id for p in i_kontekst} | set(ukjente_i_kontekst)
    dekket = any(alt_i_kontekst <= s for s in vist.sjekker)
    if not dekket and PASTAND_OM_PASSFORM.search(all_tekst) and len(alt_i_kontekst) >= 2:
        trinn, hendelser, _ = _sjekk(i_kontekst, ukjente_i_kontekst, katalog, vist)
        if hendelser:
            yield TrinnHendelse(tekst=trinn or "Sjekker at delene passer sammen")
            yield BlokkHendelse(blokk=TekstBlokk(tekst="Her er hva reglene våre sier om delene dine:"))
            for h in hendelser:
                yield h

    if not noe_vist:
        yield BlokkHendelse(blokk=TekstBlokk(tekst="Beklager, jeg fant ikke et godt svar. Prøv å spørre på en annen måte, eller kontakt kundeservice."))
    yield FerdigHendelse()
