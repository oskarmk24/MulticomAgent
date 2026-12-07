"""The shopping assistant: one language model with tools, plus fixed code for anything that must be right.

- Opening the panel is answered without the model (fast, free, always the same).
- The cart check is pure code: the model is not involved in deciding whether parts fit.
- When the model shows products or checks parts, it calls a tool, and the block the customer sees
  (price, stock, verdict) is built from the catalogue, not from the model's text.
"""

import ast
import asyncio
from dataclasses import dataclass, field
import json
import os
import re
from typing import AsyncIterator, Callable, Optional

from .katalog import KATEGORIER, Produkt, Produktkilde, navneord
from .for_kassen import huskeliste, huskeliste_trinn, kjoler_medfolger
from .kompatibilitet import Resultat, kortnavn, minne_og_cpu, minne_og_hovedkort, minnetyper, sjekk_bygg
from .kontrakt import (
    BlokkHendelse,
    ChatForesporsel,
    FerdigHendelse,
    ForslagBlokk,
    Hendelse,
    HuskelisteBlokk,
    KompatibilitetBlokk,
    Kontekst,
    Kontrollpunkt,
    KundeserviceBlokk,
    ProduktkortBlokk,
    TekstBlokk,
    TekstDeltaHendelse,
    TrinnHendelse,
)
from .nevnt import Nevnte, finn_nevnte, lignende
from .sprakmodell import Melding, Sprakmodell, Tur, Verktoy, Verktoykall

MAKS_RUNDER = 6
MAKS_PRODUKTKORT = 3
MAKS_FUNNET_KORT = 5  # cards shown for the model when it searched but showed nothing (one per part)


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

def _liste(navn: list[str]) -> str:
    return navn[0] if len(navn) == 1 else ", ".join(navn[:-1]) + " og " + navn[-1]


def kompatibilitet_blokk(res: Resultat) -> KompatibilitetBlokk:
    """The title names what was checked, so the customer can see that it is what they asked about."""
    navn = [kortnavn(p.navn) for p in res.sjekket] + res.ukjente
    tittel = f"{len(navn)} {'vare' if len(navn) == 1 else 'varer'} sjekket"
    if len(navn) <= 3:
        tittel += ": " + _liste(navn)
    return KompatibilitetBlokk(tittel=tittel, punkter=res.punkter)


def _handlevogna(k: Kontekst, katalog: Produktkilde) -> tuple[list[Produkt], list[str]]:
    produkter: list[Produkt] = []
    ukjente: list[str] = []
    for v in k.handlevogn:
        p = katalog.hent(v.varenr, v.navn)
        (produkter.append(p) if p else ukjente.append(v.navn))
    return produkter, ukjente


TOM_HANDLEVOGN = TekstBlokk(tekst="Handlevogna er tom. Legg i delene du vurderer, så sjekker jeg at de passer sammen.")


def _sjekk_handlevogn(k: Kontekst, katalog: Produktkilde) -> list[Hendelse]:
    """The cart button "Sjekk at delene passer sammen", answered by the rules alone."""
    if not k.handlevogn:
        return [BlokkHendelse(blokk=TOM_HANDLEVOGN)]
    produkter, ukjente = _handlevogna(k, katalog)
    res = sjekk_bygg(produkter, ukjente)

    hendelser: list[Hendelse] = [TrinnHendelse(tekst="Henter delene i handlevogna")]
    hendelser += [TrinnHendelse(tekst=t) for t in _sjekkens_trinn(res)]
    hendelser.append(BlokkHendelse(blokk=kompatibilitet_blokk(res)))
    alternativer, _ = _bytt_ut(res, katalog, Vist(handlevogn={p.id for p in produkter}))
    hendelser += alternativer or [BlokkHendelse(blokk=TekstBlokk(tekst=res.oppsummering()))]
    # What the build lacks is one tap away, not shown on top of the check.
    if huskeliste(produkter):
        hendelser.append(BlokkHendelse(blokk=ForslagBlokk(sporsmal=[KNAPP_FOR_KASSEN])))
    return hendelser


def _smaa(tittel: str) -> str:
    """'Prosessor og hovedkort' -> 'prosessor og hovedkort', but 'M.2-spor' stays."""
    return tittel if tittel[1:2].isupper() or tittel[1:2] == "." else tittel[:1].lower() + tittel[1:]


def _sjekkens_trinn(res: Resultat) -> list[str]:
    """One step per thing the rules checked, in order, so the customer sees what is being checked."""
    trinn: list[str] = []
    for pk in res.punkter:
        if pk.tittel in res.ukjente:
            continue  # "no data about this item" is not a check that ran
        tekst = f"Sjekker {_smaa(pk.tittel)}"
        if tekst not in trinn:
            trinn.append(tekst)
    return trinn or ["Sjekker at delene passer sammen"]


# "Mangler jeg noe?" depends on whether the customer builds a new PC or upgrades one: a new
# motherboard and CPU for an old PC need no power supply or storage. The code cannot tell,
# so it asks, unless the customer already said so in the conversation.
KNAPP_NY_PC = "Jeg bygger en ny PC"
KNAPP_OPPGRADERING = "Jeg oppgraderer PC-en min"
NY_PC = re.compile(r"\bny\s+(?:pc|maskin|datamaskin)\b|\bnytt\s+(?:bygg|oppsett)\b|\bbygger\b|\bfra\s+bunnen\b|\bhel\s+pc\b", re.I)
OPPGRADERING = re.compile(r"\boppgrader\w*|\bbytt\w*\b|\b(?:min|mi|den)\s+gamle\b|\beksisterende\b|\bhar\s+(?:en|allerede)\s+(?:pc|maskin)\b", re.I)


def _ny_pc(f: ChatForesporsel) -> Optional[bool]:
    """Whether the customer builds a new PC (True) or upgrades one (False), from what they said; the
    latest says most. None when they have not said."""
    for tekst in [f.melding or ""] + [t.tekst for t in reversed(f.historikk) if t.rolle == "kunde"]:
        if tekst.strip() == KNAPP_NY_PC or (NY_PC.search(tekst) and not OPPGRADERING.search(tekst)):
            return True
        if tekst.strip() == KNAPP_OPPGRADERING or OPPGRADERING.search(tekst):
            return False
    return None


def _ny_eller_oppgradering() -> list[Hendelse]:
    return [
        BlokkHendelse(blokk=TekstBlokk(tekst="Bygger du en ny PC, eller oppgraderer du en du har? Da vet jeg hva du trenger.")),
        BlokkHendelse(blokk=ForslagBlokk(sporsmal=[KNAPP_NY_PC, KNAPP_OPPGRADERING])),
    ]


def _mangler_i_handlevogna(f: ChatForesporsel, katalog: Produktkilde) -> list[Hendelse]:
    """The button "Mangler jeg noe før kassen?" and its follow-ups, answered by the checklist alone, unfolded."""
    if not f.kontekst.handlevogn:
        return [BlokkHendelse(blokk=TOM_HANDLEVOGN)]
    produkter, _ = _handlevogna(f.kontekst, katalog)
    if not ({"CPU", "Hovedkort"} & {p.kategori for p in produkter}):
        return [BlokkHendelse(blokk=TekstBlokk(tekst="Handlevogna har verken prosessor eller hovedkort, så det er ikke et PC-bygg jeg kan se over."))]
    ny_pc = _ny_pc(f)
    if ny_pc is None:
        return _ny_eller_oppgradering()
    if hendelser := _for_kassen(produkter, katalog, Vist(), apen=True, ny_pc=ny_pc):
        return hendelser
    tekst = "Jeg finner ingen deler som mangler i handlevogna." if ny_pc else "Jeg finner ingenting du må sjekke for oppgraderingen."
    return [BlokkHendelse(blokk=TekstBlokk(tekst=tekst))]


FORSLAG_FOR_MANGLER = {
    "GPU": "Hvilket skjermkort passer?",
    "RAM": "Hvilket minne passer med hovedkortet?",
    "SSD": "Hvilken SSD passer?",
    "PSU": "Hvilken strømforsyning trenger jeg?",
}


def _for_kassen(produkter: list[Produkt], katalog: Produktkilde, vist: "Vist", apen: bool = False, ny_pc: bool = True) -> list[Hendelse]:
    """The checklist before checkout (FK6), with coolers that fit when the CPU comes without one,
    and follow-up questions for the other missing parts, all in one block the widget folds to a
    line unless `apen`. Empty when the parts are not a PC build."""
    if vist.huskeliste_vist:
        return []
    punkter = huskeliste(produkter, ny_pc)
    if not punkter:
        return []
    vist.huskeliste_vist = True
    kort: list[ProduktkortBlokk] = []
    cpu = next((p for p in produkter if p.kategori == "CPU"), None)
    if cpu and any(pk.kategori == "Kjøler" and kjoler_medfolger(cpu) is False for pk in punkter) and cpu.tekst("socket_type"):
        sokkel = cpu.tekst("socket_type")
        # Air coolers first, since a radiator also needs room in the case, then the cheapest.
        kjolere = sorted(
            (k for k in katalog.sok(kategori="Kjøler", sokkel=sokkel, antall=20) if k.id not in vist.kort),
            key=lambda k: (k.tekst("cooler_type") == "vannkjøling", k.pris),
        )[:2]
        vist.kort.update(k.id for k in kjolere)
        kort = [ProduktkortBlokk(vare=k.som_vare(), begrunnelse=f"Kjøler som støtter {sokkel}") for k in kjolere]
    sporsmal = [FORSLAG_FOR_MANGLER[pk.kategori] for pk in punkter if pk.kategori in FORSLAG_FOR_MANGLER]
    blokk = HuskelisteBlokk(tittel="Før kassen", punkter=punkter, kort=kort, sporsmal=sporsmal[:3], apen=apen)
    return [*(TrinnHendelse(tekst=t) for t in huskeliste_trinn(produkter, ny_pc)), BlokkHendelse(blokk=blokk)]


@dataclass
class Vist:
    """What the customer has already been shown in this answer, so nothing is shown twice."""

    sjekker: set[frozenset[str]] = field(default_factory=set)
    kort: set[str] = field(default_factory=set)
    # Searches for a kind of part, with their hits and why they match, in the order they ran.
    sok: dict[str, tuple[list[Produkt], str]] = field(default_factory=dict)
    # Products the customer named in full, as the model found them by name ("Fractal Design North"):
    # the names without a model code, which nevnt.py does not read.
    nevnt: dict[str, Produkt] = field(default_factory=dict)
    # What the rules have shown in this answer, which a claim of fit from the model is held to.
    punkter: list[Kontrollpunkt] = field(default_factory=list)
    ingen_regel: bool = False  # a check was asked for, but no rule links the parts
    sokkelsok: bool = False  # a search filtered on socket or memory type, so its hits fit on that
    dom_vist: bool = False  # the code itself has said in text that something does not fit
    handlevogn: set[str] = field(default_factory=set)  # item numbers in the cart, which a card may replace
    huskeliste_vist: bool = False  # the checklist before checkout is shown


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
    vist.dom_vist = True
    # The board in the cart is the one to swap, so the cards offer to replace it, not to add a second.
    erstatter = hk.id if hk.id in vist.handlevogn else None
    tekst = f"**{hk.navn}** passer ikke med prosessoren. " + (
        "Bytt det ut med et hovedkort med riktig sokkel:" if erstatter else "Disse hovedkortene har riktig sokkel:"
    )
    hendelser: list[Hendelse] = [BlokkHendelse(blokk=TekstBlokk(tekst=tekst))]
    hendelser += [
        BlokkHendelse(blokk=ProduktkortBlokk(
            vare=p.som_vare(), begrunnelse=f"Sokkel {p.tekst('socket_type')}, {p.tekst('minnetype')}", erstatter=erstatter,
        ))
        for p in alternativer
    ]
    til_modellen = f" Kunden har allerede fått vist hovedkort med riktig sokkel: {', '.join(p.navn for p in alternativer)}. Ikke vis dem på nytt."
    return hendelser, til_modellen


def _riktig_minne(res: Resultat, katalog: Produktkilde, vist: Vist) -> tuple[list[Hendelse], str]:
    """When the memory is the wrong type for the motherboard or the CPU, show memory that fits both,
    the same size as the customer's first. Every suggestion passes the same rules, so a swap never
    trades one conflict for another (too many modules for the board's slots, say)."""
    ram = [p for p in res.sjekket if p.kategori == "RAM"]
    feil = {pk.tittel for pk in res.punkter if pk.status == "feil"} & {"Minnetype", "Minne og prosessor"}
    if len(ram) != 1 or not feil:
        return [], ""  # several kits are alternatives the customer is choosing between, not one to swap
    ram_ = ram[0]
    cpu = next((p for p in res.sjekket if p.kategori == "CPU"), None)
    hk = next((p for p in res.sjekket if p.kategori == "Hovedkort"), None)
    krav = [minnetyper(x) for x in (hk, cpu) if x and minnetyper(x)]
    typer = set.intersection(*krav) if krav else set()
    if not typer:
        return [], ""
    typ = max(typer)  # DDR5 before DDR4 when both fit

    def passer(p: Produkt) -> bool:
        punkter = (minne_og_hovedkort(p, hk) if hk else []) + (minne_og_cpu(p, cpu) if cpu else [])
        return all(pk.status != "feil" for pk in punkter)

    treff = [p for p in katalog.sok(kategori="RAM", minnetype=typ, antall=12) if p.id not in vist.kort and p.id != ram_.id and passer(p)]
    treff.sort(key=lambda p: p.tall("ram_gb") != ram_.tall("ram_gb"))  # stable: the search's order within each group
    alternativer = treff[:2]
    if not alternativer:
        return [], ""
    vist.kort.update(p.id for p in alternativer)
    vist.dom_vist = True
    erstatter = ram_.id if ram_.id in vist.handlevogn else None
    mot = "hovedkortet" if "Minnetype" in feil else "prosessoren"
    tekst = f"**{ram_.navn}** passer ikke med {mot}. " + (
        f"Bytt det ut med {typ}-minne:" if erstatter else f"Disse minnesettene er {typ} og passer:"
    )
    hendelser: list[Hendelse] = [BlokkHendelse(blokk=TekstBlokk(tekst=tekst))]
    for p in alternativer:
        gb = p.tall("ram_gb")
        begrunnelse = f"{typ}, {int(gb)} GB" if gb else typ
        hendelser.append(BlokkHendelse(blokk=ProduktkortBlokk(vare=p.som_vare(), begrunnelse=begrunnelse, erstatter=erstatter)))
    til_modellen = f" Kunden har allerede fått vist {typ}-minne som passer: {', '.join(p.navn for p in alternativer)}. Ikke vis dem på nytt."
    return hendelser, til_modellen


def _bytt_ut(res: Resultat, katalog: Produktkilde, vist: Vist) -> tuple[list[Hendelse], str]:
    """Parts that fit, for the one that does not. One swap at a time: the motherboard first, since
    which memory fits depends on the board the customer ends up with."""
    hendelser, til_modellen = _riktig_sokkel(res, katalog, vist)
    return (hendelser, til_modellen) if hendelser else _riktig_minne(res, katalog, vist)


# The cart's buttons. Pressed, they come back as the customer's message and are answered in code,
# at once, like the cart button used to be.
KNAPP_SJEKK_HANDLEVOGN = "Sjekk at delene passer sammen"
KNAPP_FOR_KASSEN = "Mangler jeg noe før kassen?"
KNAPP_KUNDESERVICE = "Snakk med kundeservice"
HILSEN = "Hei! Jeg er Multicoms kjøpsveileder, en KI-assistent."


def _apning(k: Kontekst, katalog: Produktkilde) -> list[Hendelse]:
    """What the panel shows when it opens: a greeting and buttons, so the customer chooses what to
    see. Nothing is checked before that: running the cart check and the checklist at once was too
    much for someone who had only opened the panel. The greeting says it is an AI (FK8)."""
    if k.inngang == "handlevogn":
        if not k.handlevogn:
            return [BlokkHendelse(blokk=TekstBlokk(tekst=f"{HILSEN} {TOM_HANDLEVOGN.tekst}"))]
        return [
            BlokkHendelse(blokk=TekstBlokk(tekst=f"{HILSEN} Jeg kan se over handlevogna di før du går til kassen. Hva vil du gjøre?")),
            BlokkHendelse(blokk=ForslagBlokk(sporsmal=[KNAPP_SJEKK_HANDLEVOGN, KNAPP_FOR_KASSEN, KNAPP_KUNDESERVICE])),
        ]
    if k.inngang == "produkt" and k.produkt:
        p = katalog.hent(k.produkt.varenr, k.produkt.navn)
        navn = p.navn if p else k.produkt.navn
        forslag = ["Hvilke hovedkort passer?", "Følger det med kjøler?", "Passer den med handlevogna mi?"]
        if p and p.kategori != "CPU":
            forslag = ["Hva passer denne med?", "Passer den med handlevogna mi?", "Finnes det et billigere alternativ?"]
        return [
            BlokkHendelse(blokk=TekstBlokk(tekst=f"{HILSEN} Spør meg om **{navn}**, eller om den passer med deler du allerede har.")),
            BlokkHendelse(blokk=ForslagBlokk(sporsmal=forslag)),
        ]
    return [
        BlokkHendelse(blokk=TekstBlokk(tekst=f"{HILSEN} Jeg hjelper deg å finne deler som passer sammen. Hva skal PC-en brukes til?")),
        BlokkHendelse(blokk=ForslagBlokk(sporsmal=["Gaming i 1440p", "Redigering av video", "Kontor og skole"])),
    ]


# The rules answer the cart's buttons in milliseconds. Shown all at once, the result looked like a
# canned reply; a short pause after each step shows the checks being made, one by one. The steps
# are the real checks, only paced. SJEKK_PAUSE_S=0 turns it off (the tests do).
SJEKK_PAUSE_S = float(os.environ.get("SJEKK_PAUSE_S", "0.45"))
SJEKK_MAKS_S = 3.0  # the whole sequence, however many parts the cart holds


async def _i_tempo(hendelser: list[Hendelse]) -> AsyncIterator[Hendelse]:
    trinn = sum(isinstance(h, TrinnHendelse) for h in hendelser)
    pause = min(SJEKK_PAUSE_S, SJEKK_MAKS_S / trinn) if trinn else 0
    for h in hendelser:
        yield h
        if isinstance(h, TrinnHendelse) and pause:
            await asyncio.sleep(pause)


KUNDESERVICE = KundeserviceBlokk(tekst="Jeg kan sende samtalen videre til kundeservice, så slipper du å forklare alt på nytt.")


# ---------- tools ----------

_ord = navneord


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
                f"\nMERK: Ingen produktnavn har alle ordene i «{navn}». Treffene over er bare de som ligner mest, "
                f"ikke «{navn}». Si at «{navn}» ikke finnes i sortimentet nå, og spør om kunden mente et av dem. "
                "Ikke sjekk eller anbefal et av dem i stedet før kunden har svart."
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
            # Every word of the search is in the customer's message, and one product has them all:
            # the customer named that product, even if the words are spread out ("FURY Beast - DDR5").
            if len(treff) == 1 and _ord(navn) <= _ord(melding):
                vist.nevnt[treff[0].id] = treff[0]
        if treff and not tvetydig and hva not in vist.sok:
            hvorfor = ", ".join(
                x for x in (
                    f"Sokkel {a['sokkel']}" if a.get("sokkel") else "",
                    str(a.get("minnetype") or ""),
                    f"Under {a['maks_pris']:g} kr" if isinstance(a.get("maks_pris"), (int, float)) else "",
                ) if x
            )
            vist.sok[hva] = (treff, hvorfor)
        if treff and (a.get("sokkel") or a.get("minnetype")):
            vist.sokkelsok = True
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
        vist.ingen_regel = True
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
    vist.punkter += res.punkter
    alternativer, til_modellen = _bytt_ut(res, katalog, vist)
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


@dataclass
class Sporsmal:
    """The parts a question about fit is about, which the rules check and the guard holds the model to."""

    produkter: list[Produkt]
    ukjente: list[str]
    hele_bygget: bool
    hva: str  # for the model and the customer, e.g. "produktene kunden spurte om"


def _sporsmalets_deler(melding: str, nevnte: Nevnte, i_kontekst: list[Produkt], ukjente_i_kontekst: list[str]) -> Sporsmal:
    """The products the question names, else the parts on the page and in the cart.

    The page and the cart only join named products when the question points at them ("denne",
    "handlevogna"), or when it names just one product ("passer 7800X3D med hovedkortet mitt?").
    A part from the page or cart in a kind the question already names is left out: the customer
    is asking about the named one instead."""
    if not nevnte.funnet:
        return Sporsmal(i_kontekst, ukjente_i_kontekst, True, "produktet og handlevogna")
    produkter = nevnte.produkter
    ukjente: list[str] = []
    if len(produkter) == 1 or VISER_TIL_KONTEKST.search(melding):
        kategorier = {p.kategori for p in produkter}
        produkter = produkter + [p for p in i_kontekst if p.kategori not in kategorier and p.id not in {x.id for x in produkter}]
        ukjente = list(ukjente_i_kontekst)
    return Sporsmal(produkter, ukjente, False, "produktene kunden spurte om")


def _finnes_ikke(nevnte: Nevnte, katalog: Produktkilde, utenfor: set[str]) -> list[Hendelse]:
    """The question names a product the store does not have. Answered in code: a model given the
    nearest hit checked that instead and said "passer" (user test, "i7 4900" -> i9-14900KF)."""
    hendelser: list[Hendelse] = [TrinnHendelse(tekst=f"Søker etter {_liste([f'«{t}»' for t in nevnte.ukjente])}")]
    forslag: list[Produkt] = []
    for tekst in nevnte.ukjente:
        # The prototype's catalogue is small enough to score whole; a product feed would search instead.
        kandidater = list(getattr(katalog, "produkter", None) or katalog.sok(tekst=tekst, antall=30))
        forslag += [p for p in lignende(tekst, kandidater, 2) if p.id not in utenfor and p.id not in {x.id for x in forslag}]
    forslag = forslag[:MAKS_PRODUKTKORT]
    den = "den" if len(nevnte.ukjente) == 1 else "de"
    tekst = f"Jeg finner ikke {_liste([f'«{t}»' for t in nevnte.ukjente])} i sortimentet vårt, så jeg har ikke sjekket om {den} passer."
    if forslag:
        tekst += " Mente du en av disse? Skriv navnet, så sjekker jeg på nytt."
    hendelser.append(BlokkHendelse(blokk=TekstBlokk(tekst=tekst)))
    hendelser += [BlokkHendelse(blokk=ProduktkortBlokk(vare=p.som_vare(), begrunnelse="Ligner på det du skrev")) for p in forslag]
    return hendelser


def _om_nevnte(nevnte: Nevnte) -> str:
    """What the model is told about the products the question names."""
    linjer = [f"«{t}» er {p.navn} (varenr {p.id})." for t, p in nevnte.funnet]
    for t, treff in nevnte.flertydige:
        linjer.append(
            f"«{t}» passer med {len(treff)} produkter: {', '.join(p.navn for p in treff[:5])}. "
            "Spør hvilket kunden mener før du sjekker. Ikke velg selv."
        )
    return "\n\nProduktene kunden nevner i spørsmålet (funnet med kode, ikke gjett andre):\n" + "\n".join(linjer)


# ---------- guards against a model that does not follow the rules ----------

SPOR_OM_PASSFORM = re.compile(r"passer|kompatib|funker sammen|fungerer sammen|handlevogn|kan jeg bruke|\bstøtter\b", re.I)
PASTAND_OM_PASSFORM = re.compile(r"passer|kompatib|fungerer (fint )?sammen|funker sammen", re.I)
# "Mangler jeg noe?": the checklist before checkout answers, not the model.
SPOR_OM_MANGLER = re.compile(
    r"\bmangler\s+(?:jeg|det|noe)\b|\bglemt\s+noe|\btrenger\s+jeg\s+(?:noe|mer|også|flere)\b|\bklar\w*\s+for\s+kassen"
    r"|\balt\s+jeg\s+trenger\b|\ber\s+(?:det|bygget|alt|handlevogna)\s+komplett\b",
    re.I,
)
VISER_TIL_KONTEKST = re.compile(r"\b(den|denne|dette|det her|handlevogn\w*|kurv\w*|mine deler|delene mine|jeg har)\b", re.I)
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


_DELER = (r"(?:prosessor|cpu|hovedkort|kort|minne|ram|kjøler|strømforsyning|psu|skjermkort|grafikkort|gpu|ssd"
           r"|disk|del|sokkel|handlevogn|komponent|maskin|pc|bygg|oppsett)\w*")
# A sentence that says parts fit together. "passer" also means suits ("passer budsjettet",
# "passer til gaming"), so only fit with a part, "sammen", or a bare "de passer" counts.
KOMPATIBEL = re.compile(
    r"kompatib\w*"
    r"|\b(?:fungerer|funker)\s+(?:\w+\s+)?sammen\b"
    r"|\bpasser\b[^.!?\n]{0,30}\bsammen\b"
    rf"|\bpasser\s+(?:\w+\s+){{0,2}}(?:med|til|i|på|for)\s+[^.!?\n]{{0,30}}\b{_DELER}"
    rf"|\b{_DELER}\b[^.!?\n]{{0,25}}\bpasser\b"
    r"|\b(?:de|den|det|disse|denne|dette|begge|alle|alt)\b(?:\s+\w+){0,2}\s+passer\b",
    re.I,
)
NEKTER = re.compile(r"\b(?:ikke|ingen|aldri|uforenlig\w*|inkompatib\w*|feil)\b|passer dårlig", re.I)
ANNEN_BETYDNING = re.compile(r"budsjett|pris|behov|bruk|formål|oppgave|gaming|spill|kontor|redigering", re.I)


def er_pastand_om_passform(setning: str) -> bool:
    """The sentence claims that parts fit, and does not deny it or speak of budget or use."""
    return bool(KOMPATIBEL.search(setning)) and not NEKTER.search(setning) and not ANNEN_BETYDNING.search(setning)


def _belegg(vist: Vist) -> Optional[bool]:
    """Whether the rules back a claim that parts fit: False if they show something that does not fit
    or could not be checked, True if they show something that fits, None if they have said nothing yet."""
    if any(p.status == "feil" for p in vist.punkter):
        return False
    if vist.punkter:
        return any(p.status == "ok" for p in vist.punkter)
    if vist.sokkelsok:
        return True
    return False if vist.ingen_regel else None


class Pastandsfilter:
    """The model's text may not say that parts fit when the rules do not back it.

    The user test found the model saying "passer" where no rule exists ("de fleste skjermkort passer"),
    and a scripted test found it saying "Ja, de passer sammen" right under a checklist that said no.
    A sentence that claims fit is shown only when the checks shown in this answer back it. Until the
    rules have said anything, it and the text after it are held back, so the order stays the same."""

    def __init__(self, vist: Vist) -> None:
        self.vist = vist
        self.holdt: list[str] = []
        self.mot_reglene = 0  # claims dropped because a check said otherwise
        self.uten_grunnlag = 0  # claims dropped because nothing could back them

    def _vurder(self, setning: str, endelig: bool) -> str:
        if not er_pastand_om_passform(setning):
            return setning
        belegg = _belegg(self.vist)
        if belegg:
            return setning
        if belegg is None and not endelig:
            raise _Vent
        if belegg is False and self.vist.punkter:
            self.mot_reglene += 1
        else:
            self.uten_grunnlag += 1
        return "\n" if setning.endswith("\n") else ""

    def _slipp(self, endelig: bool) -> str:
        ut = ""
        while self.holdt:
            try:
                ut += self._vurder(self.holdt[0], endelig)
            except _Vent:
                break
            self.holdt.pop(0)
        return ut

    def mat(self, tekst: str) -> str:
        """Whole sentences in (as Setningsfilter lets them through), the ones that may be shown out."""
        deler = re.split(r"((?<=[.!?:])\s+|\n+)", tekst)
        self.holdt += ["".join(deler[i : i + 2]) for i in range(0, len(deler), 2) if "".join(deler[i : i + 2])]
        return self._slipp(endelig=False)

    def slipp(self, endelig: bool = False) -> str:
        """Call when the rules may have said more (after tools ran), and with endelig at the end of the answer."""
        return self._slipp(endelig)


class _Vent(Exception):
    pass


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

    knapp: Optional[Callable[[ChatForesporsel, Produktkilde], list[Hendelse]]] = {
        KNAPP_SJEKK_HANDLEVOGN: lambda f, katalog: _sjekk_handlevogn(f.kontekst, katalog),
        KNAPP_FOR_KASSEN: _mangler_i_handlevogna,
        KNAPP_NY_PC: _mangler_i_handlevogna,
        KNAPP_OPPGRADERING: _mangler_i_handlevogna,
        KNAPP_KUNDESERVICE: lambda *_: [BlokkHendelse(blokk=KUNDESERVICE)],
    }.get(f.melding.strip())
    # Typed, "mangler jeg noe?" about the cart is the same question as the button.
    if knapp is None and f.kontekst.handlevogn and SPOR_OM_MANGLER.search(f.melding) and not SPOR_OM_PASSFORM.search(f.melding):
        knapp = _mangler_i_handlevogna
    if ONSKER_MENNESKE.search(f.melding) or (knapp and f.kontekst.inngang == "handlevogn") or knapp is _mangler_i_handlevogna:
        hendelser = knapp(f, katalog) if knapp else [BlokkHendelse(blokk=KUNDESERVICE)]
        async for h in _i_tempo(hendelser):
            yield h
        yield FerdigHendelse()
        return

    kontekst_tekst = _kontekst_tekst(f.kontekst, katalog)
    meldinger = _historikk(f)
    vist = Vist(handlevogn={p.id for v in f.kontekst.handlevogn if (p := katalog.hent(v.varenr, v.navn))})
    noe_vist = False
    all_tekst = ""

    # Asked whether things fit: the rules answer first, on the parts the question is about, and the
    # model is told the result instead of being trusted to ask for it. Those are the products the
    # question names, found in code; the page and the cart only when it names none.
    i_kontekst, ukjente_i_kontekst = _produkter_i_kontekst(f.kontekst, katalog)
    sporsmal: Optional[Sporsmal] = Sporsmal(i_kontekst, ukjente_i_kontekst, True, "produktet og handlevogna")
    if SPOR_OM_PASSFORM.search(f.melding):
        nevnte = finn_nevnte(f.melding, katalog, i_kontekst)
        if nevnte.ukjente:
            for h in _finnes_ikke(nevnte, katalog, {p.id for p in i_kontekst}):
                yield h
            yield FerdigHendelse()
            return
        if nevnte.noe:
            kontekst_tekst += _om_nevnte(nevnte)
        # A name that fits several products: the model asks which, and nothing else is checked meanwhile.
        sporsmal = None if nevnte.flertydige else _sporsmalets_deler(f.melding, nevnte, i_kontekst, ukjente_i_kontekst)
        if sporsmal and len(sporsmal.produkter) + len(sporsmal.ukjente) >= 2:
            trinn, hendelser, resultat = _sjekk(sporsmal.produkter, sporsmal.ukjente, katalog, vist, sporsmal.hele_bygget)
            if trinn:
                yield TrinnHendelse(tekst=trinn)
            for h in hendelser:
                noe_vist = True
                yield h
            kontekst_tekst += (
                f"\n\nKompatibilitetssjekk av {sporsmal.hva} (kunden ser allerede resultatet). "
                f"Den gjelder bare {_liste([p.navn for p in sporsmal.produkter] + sporsmal.ukjente)}. "
                "Nevner kunden flere deler, finn dem med sok_produkter og sjekk alle sammen med sjekk_kompatibilitet "
                "før du sier noe om at de passer:\n" + resultat
            )

    # What the cart lacks is answered by the checklist (above, as a button or "mangler jeg noe?"),
    # which first asks whether the PC is new. The model is told not to decide it either.
    if f.kontekst.handlevogn:
        kontekst_tekst += (
            "\n\nSi ikke hvilke deler kunden mangler: det avhenger av om kunden bygger en ny PC eller oppgraderer. "
            f"Vil kunden vite det, be dem trykke «{KNAPP_FOR_KASSEN}»."
        )

    system = SYSTEM.format(kontekst=kontekst_tekst)

    setninger = Setningsfilter()
    pastander = Pastandsfilter(vist)
    viste_trinn: set[str] = set()
    for _ in range(MAKS_RUNDER):
        tur: Optional[Tur] = None
        filter_ = Tekstfilter()
        async for del_ in modell.tur(system, meldinger, VERKTOY):
            if isinstance(del_, Tur):
                tur = del_
            elif del_ and (synlig := pastander.mat(setninger.mat(filter_.mat(del_)))):
                noe_vist = True
                yield TekstDeltaHendelse(tekst=synlig)
        if rest := pastander.mat(setninger.mat(filter_.slutt()) + setninger.slutt()):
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
        # A check may have run: text held back for it can now be judged.
        if frigitt := pastander.slipp():
            noe_vist = True
            yield TekstDeltaHendelse(tekst=frigitt)
        if not (tur and tur.verktoykall):
            break  # Calls rescued from text are shown, but the small model gets no further round.

    if not vist.kort and (funnet := _funne_produkter(vist, {p.id for p in i_kontekst})):
        noe_vist = True
        for h in funnet:
            yield h

    # The model said something fits, but no check covered everything the question is about
    # (none at all, or one that left parts out): run the rules on all of it and show the truth.
    pastand = PASTAND_OM_PASSFORM.search(all_tekst)
    if sporsmal is not None:
        produkter = sporsmal.produkter
        if not sporsmal.hele_bygget:
            # The question named products, and the model found more of them by their full names
            # (memory and a case, listed with the CPU and board): the check must cover those too.
            produkter = produkter + [p for p in vist.nevnt.values() if p.id not in {x.id for x in produkter}]
        alle = {p.id for p in produkter} | set(sporsmal.ukjente)
        dekket = any(alle <= s for s in vist.sjekker)
        if not dekket and pastand and len(alle) >= 2:
            trinn, hendelser, _ = _sjekk(produkter, sporsmal.ukjente, katalog, vist, sporsmal.hele_bygget)
            if hendelser:
                noe_vist = True
                hvem = "delene dine" if sporsmal.hele_bygget else "produktene du spurte om"
                yield TrinnHendelse(tekst=trinn or "Sjekker at delene passer sammen")
                yield BlokkHendelse(blokk=TekstBlokk(tekst=f"Her er hva reglene våre sier om {hvem}:"))
                for h in hendelser:
                    yield h
    elif pastand and not vist.sjekker:
        # A name fit several products, and the model spoke of fit without checking any of them.
        noe_vist = True
        pastander.uten_grunnlag = -1  # this says it already
        yield BlokkHendelse(blokk=TekstBlokk(tekst="Ingenting er sjekket mot reglene våre ennå. Si hvilken modell du mener, så sjekker jeg."))

    # The rest of the model's text, now that every check has run. A claim of fit the rules do not
    # back is left out, and the customer is told what the rules found instead.
    if frigitt := pastander.slipp(endelig=True):
        noe_vist = True
        yield TekstDeltaHendelse(tekst=frigitt)
    if pastander.mot_reglene and not vist.dom_vist:
        noe_vist = True
        feil = any(p.status == "feil" for p in vist.punkter)
        yield BlokkHendelse(blokk=TekstBlokk(
            tekst="Sjekken viser at ikke alt passer sammen." if feil else "Sjekken kunne ikke bekrefte at delene passer sammen."
        ))
    elif pastander.uten_grunnlag > 0 and not pastander.mot_reglene:
        noe_vist = True
        yield BlokkHendelse(blokk=TekstBlokk(tekst="Om dette passer sammen, har reglene våre ikke sjekket, så det kan jeg ikke bekrefte."))

    if not noe_vist:
        yield BlokkHendelse(blokk=TekstBlokk(tekst="Beklager, jeg fant ikke et godt svar. Prøv å spørre på en annen måte, eller kontakt kundeservice."))
    yield FerdigHendelse()
