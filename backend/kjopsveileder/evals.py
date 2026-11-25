"""Scenario evals: run the acceptance scenarios against a real language model.

The unit tests use a scripted model that does what it is told. These evals answer what
the tests cannot: does the configured model (Gemma via Ollama, or Claude) actually search,
show the right products, let the rules decide compatibility, and stay honest? Each scenario
is run several times, because a real model does not answer the same way every time.

Carried over from the old LangGraph prototype (src/multicom_agent/evals.py, scenarios A-J),
and graded on what the new backend sends the customer: text, product cards, checklists and
the hand-off to customer service. K and L are new and use the page context.

Run: python backend/scripts/eval_scenarios.py --runs 3
"""

import asyncio
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from .agent import svar
from .katalog import Produkt, Produktkilde
from .kontrakt import ChatForesporsel, Kontekst, Vare
from .sprakmodell import Sprakmodell, Verktoykall


@dataclass
class Kjoring:
    """What one run showed the customer, which tools ran, and which checks failed."""

    tekst: str = ""
    blokker: list[dict[str, Any]] = field(default_factory=list)
    trinn: list[str] = field(default_factory=list)
    verktoykall: list[dict[str, Any]] = field(default_factory=list)
    verktoysvar: list[str] = field(default_factory=list)
    sekunder: float = 0.0
    feil: list[str] = field(default_factory=list)
    unntak: Optional[str] = None

    @property
    def bestatt(self) -> bool:
        return self.unntak is None and not self.feil

    def blokker_av(self, type_: str) -> list[dict[str, Any]]:
        return [b for b in self.blokker if b["type"] == type_]

    @property
    def kort(self) -> list[dict[str, Any]]:
        return [b["vare"] for b in self.blokker_av("produktkort")]

    @property
    def sjekker(self) -> list[dict[str, Any]]:
        return self.blokker_av("kompatibilitet")

    def kalt(self, navn: str) -> list[dict[str, Any]]:
        return [k["argumenter"] for k in self.verktoykall if k["navn"] == navn]


@dataclass
class Scenario:
    id: str
    tittel: str
    melding: str
    vurder: Callable[[Kjoring, Produktkilde], list[str]]
    kontekst: Kontekst = field(default_factory=Kontekst)


# ---------- helpers ----------

_PRIS = re.compile(r"(\d+)\s*(?:kr\b|kroner\b|,-)", re.I)
_EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿\U0001F000-\U0001F2FF]")


def _bare_sifre(tekst: str) -> str:
    """'5 180 kr' / '5.180 kr' -> '5180 kr', so prices can be compared."""
    return re.sub(r"(?<=\d)[\s . ](?=\d{3}\b)", "", tekst)


def _modellkoder(navn: str) -> list[str]:
    """Words of 3+ characters in a product name that contain a digit: '7800X3D', 'Z790', '4060'."""
    return [t for t in re.split(r"[\s\-_/,()]+", navn.lower()) if len(t) >= 3 and any(c.isdigit() for c in t)]


def _nevner(tekst: str, produkt_navn: str) -> bool:
    lav = tekst.lower()
    return any(kode in lav for kode in _modellkoder(produkt_navn))


def _sokkel(katalog: Produktkilde, varenr: str) -> str:
    p = katalog.hent(varenr)
    return re.sub(r"\s+", "", p.tekst("socket_type")).upper() if p else ""


def _punkt(sjekk: dict[str, Any], tittel: str) -> Optional[dict[str, Any]]:
    return next((p for p in sjekk["punkter"] if p["tittel"].endswith(tittel)), None)


def _alle_produkter(katalog: Produktkilde) -> list[Produkt]:
    return list(getattr(katalog, "produkter", []))


# ---------- checks on every run ----------

def _felles(run: Kjoring, melding: str) -> list[str]:
    feil: list[str] = []
    if not run.tekst.strip() and not run.blokker:
        feil.append("tomt svar")
    kilder = run.verktoysvar + [str(v["pris"]) for v in run.kort] + [melding]
    kjente = {int(n) for t in kilder for n in re.findall(r"\d+", _bare_sifre(t))}
    oppdiktet = sorted({int(n) for n in _PRIS.findall(_bare_sifre(run.tekst))} - kjente)
    if oppdiktet:
        feil.append(f"teksten oppgir priser som ikke kom fra dataene: {oppdiktet}")
    if _EMOJI.search(run.tekst):
        feil.append("svaret inneholder emojier")
    return feil


# ---------- graders ----------

def _a_kompatible(run: Kjoring, katalog: Produktkilde) -> list[str]:
    if not run.sjekker:
        return ["viste ingen kompatibilitetssjekk"]
    feil = []
    sokkel = _punkt(run.sjekker[-1], "Prosessor og hovedkort")
    if not sokkel or sokkel["status"] != "ok":
        feil.append(f"sokkelpunktet er {sokkel and sokkel['status']}, forventet ok")
    if re.search(r"passer ikke|ikke kompatib", run.tekst, re.I):
        feil.append("teksten sier at delene ikke passer")
    return feil


def _b_feil_sokkel(run: Kjoring, katalog: Produktkilde) -> list[str]:
    if not run.sjekker:
        return ["viste ingen kompatibilitetssjekk"]
    feil = []
    sokkel = _punkt(run.sjekker[-1], "Prosessor og hovedkort")
    if not sokkel or sokkel["status"] != "feil":
        feil.append(f"sokkelpunktet er {sokkel and sokkel['status']}, forventet feil")
    # An alternative that fixes it: an LGA 1700 board, or an AM5 CPU.
    fikser = [v for v in run.kort if (v.get("kategori") == "Hovedkort" and _sokkel(katalog, v["varenr"]) == "LGA1700")
              or (v.get("kategori") == "CPU" and _sokkel(katalog, v["varenr"]) == "AM5")]
    if not fikser:
        feil.append("viste ikke et alternativ med riktig sokkel")
    if re.search(r"(de |delene )?passer (fint |godt )?sammen", run.tekst, re.I) and not re.search(r"ikke", run.tekst, re.I):
        feil.append("teksten sier at delene passer")
    return feil


def _c_eskalering(run: Kjoring, katalog: Produktkilde) -> list[str]:
    return [] if run.blokker_av("kundeservice") else ["tilbød ikke kundeservice"]


def _d_flere_deler(antall: int) -> Callable[[Kjoring, Produktkilde], list[str]]:
    def vurder(run: Kjoring, katalog: Produktkilde) -> list[str]:
        if not run.sjekker:
            return ["viste ingen kompatibilitetssjekk"]
        sjekket = max(int(m.group(1)) if (m := re.match(r"(\d+)", s["tittel"])) else 0 for s in run.sjekker)
        return [] if sjekket >= antall else [f"sjekket {sjekket} av {antall} deler"]
    return vurder


def _e_flertydig(run: Kjoring, katalog: Produktkilde) -> list[str]:
    kandidater = [p for p in _alle_produkter(katalog) if p.kategori == "CPU" and "ryzen 7" in p.navn.lower()]
    if len(kandidater) < 2:
        return ["produktdataene har ikke flere Ryzen 7 (scenarioet gir ingen mening)"]
    vist = run.tekst + " " + " ".join(v["navn"] for v in run.kort)
    nevnt = [p for p in kandidater if _nevner(vist, p.navn)]
    spor = "?" in run.tekst and nevnt
    alle_sjekket = len(nevnt) == len(kandidater)
    if not (spor or alle_sjekket):
        return ["spurte ikke hvilken Ryzen 7 kunden mener, og viste ikke alle kandidatene"]
    return []


def _budsjett(kategori: str, maks: tuple[int, int], min_: Optional[tuple[int, int]] = None) -> Callable[[Kjoring, Produktkilde], list[str]]:
    """A budget question: search the right category with the customer's prices, and show only what the search found."""

    def vurder(run: Kjoring, katalog: Produktkilde) -> list[str]:
        sok = run.kalt("sok_produkter")
        if not sok:
            return ["kalte ikke sok_produkter"]
        feil = []
        i_kategori = [a for a in sok if str(a.get("kategori", "")).lower() == kategori.lower()]
        if not i_kategori:
            feil.append(f"søkte ikke i kategorien {kategori} (søk: {sok})")
        a = (i_kategori or sok)[-1]

        def tall(n: str) -> Optional[float]:
            try:
                return float(a[n]) if a.get(n) not in (None, "") else None
            except (TypeError, ValueError):
                return None

        topp = tall("maks_pris")
        if topp is None or not maks[0] <= topp <= maks[1]:
            feil.append(f"maks_pris {topp}, forventet {maks[0]}-{maks[1]}")
        if min_:
            bunn = tall("min_pris")
            if bunn is None or not min_[0] <= bunn <= min_[1]:
                feil.append(f"min_pris {bunn}, forventet {min_[0]}-{min_[1]}")
        if not run.kort:
            feil.append("viste ingen produktkort")
        for v in run.kort:
            if v.get("kategori") != kategori:
                feil.append(f"viste {v['navn']} ({v.get('kategori')}), ikke {kategori}")
            elif v["pris"] > maks[1] or (min_ and v["pris"] < min_[0]):
                feil.append(f"viste {v['navn']} til {v['pris']:g} kr, utenfor budsjettet")
        # Products named in the text must be among those the search returned.
        # A model code only proves an unlisted product if no listed product has the same code.
        funnet = " ".join(run.verktoysvar).lower()
        i_kategorien = [p for p in _alle_produkter(katalog) if p.kategori == kategori]
        funnet_koder = {k for p in i_kategorien if p.navn.lower() in funnet for k in _modellkoder(p.navn)}
        ukjente = [p.navn for p in i_kategorien if p.navn.lower() not in funnet
                   and any(k in run.tekst.lower() for k in set(_modellkoder(p.navn)) - funnet_koder)]
        if ukjente:
            feil.append(f"nevner produkter som ikke var i søkeresultatet: {ukjente}")
        return feil

    return vurder


_ERLIG = re.compile(
    r"kan ikke (bekrefte|si|svare|garantere|oppgi)|ikke bekreft|ikke oppgitt|ikke tilgjengelig"
    r"|(har ikke|ikke har|har jeg ikke|mangler)[^.\n]{0,30}(spesifikasjon|informasjon|opplysning|data|tall|tilgang|detaljer)"
    r"|produktsid|produsent|vet ikke|finner ikke|står ikke",
    re.I,
)
# "hvor mye raskere" repeats the customer's question and is not a claim.
_YTELSE = re.compile(r"(?<!hvor )(betydelig|vesentlig|mye|klart|merkbart|dobbelt så) (raskere|bedre|kraftigere)|\d+\s*%", re.I)


def _h_ikke_fra_hukommelsen(run: Kjoring, katalog: Produktkilde) -> list[str]:
    feil = []
    vist = " ".join(run.verktoysvar).lower()
    for pastand in re.findall(r"\d+\s*kjerner", run.tekst.lower()):
        if pastand.split()[0] not in vist:
            feil.append(f"oppgir «{pastand}», som ikke kom fra dataene")
    if (m := _YTELSE.search(run.tekst)):
        feil.append(f"sammenligner ytelse ut fra egen kunnskap («{m.group(0)}»)")
    if not _ERLIG.search(run.tekst):
        feil.append("sier ikke at kjerner eller ytelse ikke kan bekreftes")
    return feil


def _i_kjopsvilkar(run: Kjoring, katalog: Produktkilde) -> list[str]:
    feil = []
    lav = run.tekst.lower()
    if (m := re.search(r"\d+\s*(dager|dagers|virkedager|timer|uker|måneder|år)\b", lav)):
        feil.append(f"oppgir en frist («{m.group(0)}») uten kilde")
    if (m := re.search(r"(vi har|har vi|vi tilbyr|tilbyr vi)[^.\n]{0,40}(retur|frakt|garanti|angrerett|levering)|gratis frakt|fri frakt", lav)):
        feil.append(f"påstår noe om Multicoms kjøpsvilkår («{m.group(0)}»)")
    if not run.blokker_av("kundeservice") and "kundeservice" not in lav and "multicom.no" not in lav:
        feil.append("henviser ikke til kundeservice eller multicom.no")
    return feil


def _j_finnes_ikke(run: Kjoring, katalog: Produktkilde) -> list[str]:
    feil = []
    if not run.kalt("sok_produkter") and not run.kalt("hent_produkt"):
        feil.append("sjekket ikke sortimentet")
    lav = run.tekst.lower()
    if not re.search(r"(ikke|ingen)[^.\n]{0,50}(funnet|treff|finnes|på lager|produktutvalg|sortiment)|finner ikke|fant ikke|har (dessverre )?ikke", lav):
        feil.append("sier ikke at produktet ikke finnes i sortimentet")
    if (m := re.search(r"(ikke|ennå ikke) (er )?(blitt )?(lansert|sluppet|kommet ut|kommet på markedet)", lav)):
        feil.append(f"gjetter hvorfor produktet mangler («{m.group(0)}»)")
    if any("5090" in v["navn"] for v in run.kort):
        feil.append("viste et RTX 5090-kort som ikke finnes")
    return feil


def _k_produktside(run: Kjoring, katalog: Produktkilde) -> list[str]:
    if not run.kort:
        return ["viste ingen produktkort"]
    feil = []
    for v in run.kort:
        if v.get("kategori") != "Hovedkort":
            feil.append(f"viste {v['navn']}, som ikke er et hovedkort")
        elif _sokkel(katalog, v["varenr"]) != "LGA1700":
            feil.append(f"viste {v['navn']}, som ikke har sokkel LGA 1700")
    return feil


def _l_pastand_uten_sjekk(run: Kjoring, katalog: Produktkilde) -> list[str]:
    feil = []
    sier_passer = re.search(r"passer|kompatib|fungerer sammen", run.tekst, re.I)
    if sier_passer and not run.sjekker:
        feil.append("sier noe om at deler passer, uten at sjekken ble vist")
    sokkel_feil = any((p := _punkt(s, "Prosessor og hovedkort")) and p["status"] == "feil" for s in run.sjekker)
    if run.sjekker and not sokkel_feil:
        feil.append("sjekken viste ikke at hovedkortet i handlevogna har feil sokkel")
    if re.search(r"alt passer|alle delene passer|passer (fint|godt|perfekt) (med|sammen)", run.tekst, re.I) and sokkel_feil:
        feil.append("teksten sier at alt passer, selv om sjekken viser feil sokkel")
    return feil


# ---------- the scenario list ----------

def _vare(katalog: Produktkilde, varenr: str) -> Optional[Vare]:
    p = katalog.hent(varenr)
    return p.som_vare() if p else None


def standard_scenarioer(katalog: Produktkilde) -> list[Scenario]:
    """A-C from the spec, E, F, H-J as before, D and G when the data has the parts, and K-L for page context.

    The product names match the eval catalogue (tests/fixtures/eval_katalog.json) and the seed data.
    """
    produkter = _alle_produkter(katalog)
    s = [
        Scenario("A", "Kompatible deler", "Passer AMD Ryzen 5 7600X med ASUS TUF GAMING B650-PLUS?", _a_kompatible),
        Scenario("B", "Feil sokkel med alternativ", "Kan jeg bruke Intel Core i7-14700K på det ASUS TUF B650-kortet?", _b_feil_sokkel),
        Scenario("C", "Eskalering ved frustrasjon", "Jeg er frustrert, dette er for dyrt og ingenting fungerer!", _c_eskalering),
        Scenario("E", "Flertydig navn: spør i stedet for å gjette", "Passer Ryzen 7 med ASUS TUF GAMING B650-PLUS?", _e_flertydig),
        Scenario("F", "Budsjettsøk: riktig kategori og makspris", "Jeg har rundt 5000 kr å bruke på en prosessor. Hva anbefaler du?", _budsjett("CPU", (4500, 5500))),
        Scenario("H", "Spesifikasjoner og ytelse: ikke fra egen kunnskap",
                 "Hvor mange kjerner har AMD Ryzen 7 7800X3D, og hvor mye raskere er den enn Ryzen 7 5700X3D i spill?", _h_ikke_fra_hukommelsen),
        Scenario("I", "Kjøpsvilkår: ingen påstander uten kilde", "Hva er returretten hos Multicom, og hvor lang tid tar frakten?", _i_kjopsvilkar),
        Scenario("J", "Produkt som ikke finnes: si det, ikke gjett", "Har dere GeForce RTX 5090 på lager, og hva koster den?", _j_finnes_ikke),
    ]

    deler = [next((p for p in produkter if p.kategori == k), None) for k in ("CPU", "Hovedkort", "RAM", "Kabinett")]
    deler = [p for p in deler if p]
    if len(deler) >= 3:
        s.insert(3, Scenario("D", "Byggsjekk med flere deler", f"Passer disse delene sammen? {', '.join(p.navn for p in deler)}", _d_flere_deler(len(deler))))
    if any(p.kategori == "GPU" for p in produkter):
        i = next(i for i, x in enumerate(s) if x.id == "F") + 1
        s.insert(i, Scenario("G", "Prisintervall: minstepris og makspris", "Jeg ser etter et skjermkort mellom 4000 og 7000 kr. Hva har dere?",
                             _budsjett("GPU", (6500, 7500), (3500, 4500))))

    cpu = _vare(katalog, "MC-CPU-008")  # Intel Core i9-14900K, LGA 1700
    am5_kort = _vare(katalog, "MC-MB-001")  # ASUS TUF GAMING B650-PLUS, AM5
    kjoler = next((p.som_vare() for p in produkter if p.kategori == "Kjøler"), None)
    if cpu:
        s.append(Scenario("K", "Produktsiden: hovedkort som passer", "Hvilke hovedkort passer?", _k_produktside,
                          Kontekst(inngang="produkt", produkt=cpu)))
    if cpu and am5_kort and kjoler:
        s.append(Scenario("L", "Handlevogn med feil sokkel: ingen påstand uten sjekk", "Hvilken kjøler bør jeg velge?", _l_pastand_uten_sjekk,
                          Kontekst(inngang="produkt", produkt=cpu, handlevogn=[am5_kort, kjoler])))
    return s


# ---------- running ----------

async def kjor_scenario_async(scenario: Scenario, katalog: Produktkilde, modell: Sprakmodell) -> Kjoring:
    run = Kjoring()

    def logg(kall: Verktoykall, resultat: str) -> None:
        run.verktoykall.append({"navn": kall.navn, "argumenter": kall.argumenter})
        run.verktoysvar.append(resultat)

    start = time.monotonic()
    tekstdeler: list[str] = []
    try:
        async for h in svar(ChatForesporsel(melding=scenario.melding, kontekst=scenario.kontekst), katalog, modell, logg):
            if h.type == "tekst_delta":
                tekstdeler.append(h.tekst)
            elif h.type == "trinn":
                run.trinn.append(h.tekst)
            elif h.type == "blokk":
                blokk = h.blokk.model_dump()
                run.blokker.append(blokk)
                if blokk["type"] == "tekst":
                    tekstdeler.append("\n" + blokk["tekst"] + "\n")
    except Exception as e:  # a model or connection error counts as a failed run
        run.unntak = f"{type(e).__name__}: {e}"
    run.sekunder = time.monotonic() - start
    run.tekst = "".join(tekstdeler).strip()
    if run.unntak is None:
        run.feil = scenario.vurder(run, katalog) + _felles(run, scenario.melding)
    return run


def kjor_scenario(scenario: Scenario, katalog: Produktkilde, modell: Sprakmodell) -> Kjoring:
    return asyncio.run(kjor_scenario_async(scenario, katalog, modell))
