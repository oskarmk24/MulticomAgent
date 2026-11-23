"""Deterministic compatibility checks. The language model never decides whether parts fit.

Every check ends as ok, feil or ikke_verifisert. Missing data gives ikke_verifisert, never a guess.
The rules are carried over from the old prototype (src/multicom_agent/tools/compatibility.py),
rewritten to work on products already looked up by item number and to speak to the customer.
"""

import re
from dataclasses import dataclass, field
from typing import Optional

from .katalog import Produkt
from .kontrakt import Kontrollpunkt, Status

# Assumed draw of everything except CPU and GPU, when a PSU can only be compared with the CPU.
RESTEN_AV_MASKINEN_W = 150

_FORMFAKTOR_RANG = {"MINI-ITX": 1, "MICRO-ATX": 2, "ATX": 3, "E-ATX": 4}


@dataclass
class Resultat:
    punkter: list[Kontrollpunkt] = field(default_factory=list)
    sjekket: list[Produkt] = field(default_factory=list)
    ukjente: list[str] = field(default_factory=list)
    hoppet_over: list[Produkt] = field(default_factory=list)

    @property
    def antall_feil(self) -> int:
        return sum(p.status == "feil" for p in self.punkter)

    @property
    def antall_usikre(self) -> int:
        return sum(p.status == "ikke_verifisert" for p in self.punkter)

    def oppsummering(self) -> str:
        if not self.punkter:
            return "Det er ingen deler å sjekke mot hverandre."
        if self.antall_feil:
            return f"{self.antall_feil} av punktene passer ikke."
        if self.antall_usikre:
            return "Ingenting som kunne sjekkes er feil, men noen punkter kunne ikke sjekkes."
        return "Alt som ble sjekket passer sammen."


def _punkt(status: Status, tittel: str, forklaring: str) -> Kontrollpunkt:
    return Kontrollpunkt(status=status, tittel=tittel, forklaring=forklaring)


def _mangler(tittel: str, *produkter: Produkt) -> Kontrollpunkt:
    navn = " og ".join(p.navn for p in produkter)
    return _punkt("ikke_verifisert", tittel, f"Vi mangler data om {navn}, så dette kunne ikke sjekkes. Sjekk hos produsenten.")


def _sokler(p: Produkt) -> list[str]:
    return [re.sub(r"\s+", "", s).upper() for s in p.tekst("socket_type").split(",") if s.strip()]


def _minnetyper(p: Produkt) -> set[str]:
    return {m.strip().upper() for m in p.tekst("minnetype").split(",") if m.strip()}


def _formfaktorer(tekst: str) -> list[str]:
    rest, funnet = tekst or "", []
    for navn, monster in [
        ("E-ATX", r"\b(?:E-?ATX|utvidet\s+ATX)\b"),
        ("MICRO-ATX", r"\b(?:micro-?ATX|mATX|µATX)\b"),
        ("MINI-ITX", r"\bmini-?ITX\b"),
        ("ATX", r"(?<![\w-])ATX\b"),
    ]:
        if re.search(monster, rest, re.I):
            funnet.append(navn)
            rest = re.sub(monster, " ", rest, flags=re.I)
    return funnet


def cpu_og_hovedkort(cpu: Produkt, hk: Produkt) -> list[Kontrollpunkt]:
    t = "Prosessor og hovedkort"
    a, b = _sokler(cpu), _sokler(hk)
    if not a or not b:
        return [_mangler(t, *(p for p, s in ((cpu, a), (hk, b)) if not s))]
    if a[0] == b[0]:
        return [_punkt("ok", t, f"Begge bruker sokkel {cpu.tekst('socket_type')}.")]
    return [_punkt("feil", t, f"Prosessoren bruker {cpu.tekst('socket_type')}, men hovedkortet har {hk.tekst('socket_type')}. De passer ikke sammen.")]


def minne_og_hovedkort(ram: Produkt, hk: Produkt) -> list[Kontrollpunkt]:
    punkter: list[Kontrollpunkt] = []
    a, b = _minnetyper(ram), _minnetyper(hk)
    if not a or not b:
        punkter.append(_mangler("Minnetype", *(p for p, s in ((ram, a), (hk, b)) if not s)))
    elif a & b:
        punkter.append(_punkt("ok", "Minnetype", f"Hovedkortet bruker {', '.join(sorted(b))}, og minnet er {', '.join(sorted(a))}."))
    else:
        punkter.append(_punkt("feil", "Minnetype", f"Hovedkortet bruker {', '.join(sorted(b))}, men minnet er {', '.join(sorted(a))}."))

    brikker, spor = ram.tall("ram_modules"), hk.tall("ram_slots")
    if brikker is not None and spor is not None:
        if brikker <= spor:
            punkter.append(_punkt("ok", "Minnespor", f"{int(brikker)} minnebrikker passer i {int(spor)} spor."))
        else:
            punkter.append(_punkt("feil", "Minnespor", f"Minnesettet har {int(brikker)} brikker, men hovedkortet har bare {int(spor)} spor."))

    gb, maks = ram.tall("ram_gb"), hk.tall("max_ram_gb")
    if gb is not None and maks is not None and gb > maks:
        punkter.append(_punkt("feil", "Mengde minne", f"Minnesettet er {int(gb)} GB, men hovedkortet tar maks {int(maks)} GB."))
    return punkter


def minne_og_cpu(ram: Produkt, cpu: Produkt) -> list[Kontrollpunkt]:
    a, b = _minnetyper(ram), _minnetyper(cpu)
    if not a or not b or a & b:
        return []  # The board check covers the common case; only report a real conflict here.
    return [_punkt("feil", "Minne og prosessor", f"Minnet er {', '.join(sorted(a))}, men prosessoren støtter bare {', '.join(sorted(b))}.")]


def kjoler_og_sokkel(kjoler: Produkt, mal: Produkt) -> list[Kontrollpunkt]:
    t = "Kjøler og prosessor"
    a, b = _sokler(kjoler), _sokler(mal)
    if not a or not b:
        return [_mangler(t, *(p for p, s in ((kjoler, a), (mal, b)) if not s))]
    if b[0] in a:
        return [_punkt("ok", t, f"Kjøleren støtter sokkel {mal.tekst('socket_type')}.")]
    return [_punkt("feil", t, f"Kjøleren støtter ikke sokkel {mal.tekst('socket_type')}.")]


def kjoler_og_kabinett(kjoler: Produkt, kabinett: Optional[Produkt]) -> list[Kontrollpunkt]:
    if kjoler.tekst("cooler_type") == "vannkjøling":
        if kabinett is None:
            return []
        return [_punkt("ikke_verifisert", "Plass til radiatoren", "Vi har ikke data om hvilke radiatorstørrelser kabinettet støtter. Sjekk hos produsenten.")]
    hoyde = kjoler.tall("cooler_height_mm")
    if kabinett is None:
        if hoyde is None:
            return [_punkt("ikke_verifisert", "Kjølerhøyde", "Produsenten har ikke oppgitt høyden på kjøleren, så vi kan ikke si om den får plass i et kabinett.")]
        return []
    maks = kabinett.tall("case_max_cooler_mm")
    if hoyde is None or maks is None:
        return [_mangler("Kjølerhøyde og kabinett", *(p for p, v in ((kjoler, hoyde), (kabinett, maks)) if v is None))]
    if hoyde <= maks:
        return [_punkt("ok", "Kjølerhøyde og kabinett", f"Kjøleren er {hoyde:g} mm, og kabinettet har plass til {maks:g} mm.")]
    return [_punkt("feil", "Kjølerhøyde og kabinett", f"Kjøleren er {hoyde:g} mm, men kabinettet har bare plass til {maks:g} mm.")]


def hovedkort_og_kabinett(hk: Produkt, kabinett: Produkt) -> list[Kontrollpunkt]:
    t = "Hovedkort og kabinett"
    a, b = _formfaktorer(hk.tekst("form_factor")), _formfaktorer(kabinett.tekst("form_factor"))
    if not a or not b:
        return [_mangler(t, *(p for p, s in ((hk, a), (kabinett, b)) if not s))]
    if a[0] in b or _FORMFAKTOR_RANG.get(a[0], 99) <= max(_FORMFAKTOR_RANG.get(f, 0) for f in b):
        return [_punkt("ok", t, f"Et {a[0]}-hovedkort får plass i kabinettet.")]
    return [_punkt("feil", t, f"Hovedkortet er {a[0]}, men kabinettet har bare plass til {', '.join(b)}.")]


def skjermkort_og_kabinett(gpu: Produkt, kabinett: Produkt) -> list[Kontrollpunkt]:
    t = "Skjermkort og kabinett"
    lengde, maks = gpu.tall("length_mm"), kabinett.tall("case_max_gpu_mm")
    if lengde is None or maks is None:
        return [_mangler(t, *(p for p, v in ((gpu, lengde), (kabinett, maks)) if v is None))]
    if lengde <= maks:
        return [_punkt("ok", t, f"Skjermkortet er {lengde:g} mm, og kabinettet har plass til {maks:g} mm.")]
    return [_punkt("feil", t, f"Skjermkortet er {lengde:g} mm, men kabinettet har bare plass til {maks:g} mm.")]


def stromforsyning(psu: Produkt, gpu: Optional[Produkt], cpu: Optional[Produkt]) -> list[Kontrollpunkt]:
    t = "Strømforsyning"
    watt = psu.tall("watt")
    if gpu is not None:
        krav = gpu.tall("min_psu_w")
        if watt is None or krav is None:
            return [_mangler(t, *(p for p, v in ((psu, watt), (gpu, krav)) if v is None))]
        if watt >= krav:
            return [_punkt("ok", t, f"{int(watt)} W dekker skjermkortets anbefaling på {int(krav)} W.")]
        return [_punkt("feil", t, f"{int(watt)} W er under skjermkortets anbefaling på {int(krav)} W.")]
    if cpu is not None:
        cpu_w = cpu.tall("cpu_power_w")
        if watt is None or cpu_w is None:
            return [_mangler(t, *(p for p, v in ((psu, watt), (cpu, cpu_w)) if v is None))]
        behov = cpu_w + RESTEN_AV_MASKINEN_W
        if watt >= behov:
            return [_punkt("ok", t, f"{int(watt)} W dekker prosessoren ({int(cpu_w)} W) og resten av maskinen (ca. {RESTEN_AV_MASKINEN_W} W). Skjermkort er ikke regnet med.")]
        return [_punkt("feil", t, f"{int(watt)} W er for lite: prosessoren ({int(cpu_w)} W) og resten av maskinen (ca. {RESTEN_AV_MASKINEN_W} W) trenger {int(behov)} W.")]
    return []


def ssd_og_hovedkort(ssd: Produkt, hk: Produkt) -> list[Kontrollpunkt]:
    if not (ssd.spes.get("m2_size") or "m.2" in ssd.navn.lower()):
        return []
    spor = hk.tall("m2_slots")
    if spor is None:
        return [_mangler("M.2-spor", hk)]
    if spor >= 1:
        return [_punkt("ok", "M.2-spor", f"Hovedkortet har {int(spor)} M.2-spor til SSD-en.")]
    return [_punkt("feil", "M.2-spor", "Hovedkortet har ikke M.2-spor til denne SSD-en.")]


def sjekk_bygg(produkter: list[Produkt], ukjente: Optional[list[str]] = None) -> Resultat:
    res = Resultat(ukjente=list(ukjente or []))
    per_kategori: dict[str, Produkt] = {}
    for p in produkter:
        if p.kategori in per_kategori:
            res.hoppet_over.append(p)
        else:
            per_kategori[p.kategori] = p
            res.sjekket.append(p)

    cpu, hk, ram = per_kategori.get("CPU"), per_kategori.get("Hovedkort"), per_kategori.get("RAM")
    gpu, psu, kab = per_kategori.get("GPU"), per_kategori.get("PSU"), per_kategori.get("Kabinett")
    kjoler, ssd = per_kategori.get("Kjøler"), per_kategori.get("SSD")

    if cpu and hk:
        res.punkter += cpu_og_hovedkort(cpu, hk)
    elif cpu or hk:
        mangler = "hovedkort" if cpu else "prosessor"
        res.punkter.append(_punkt("ikke_verifisert", "Prosessor og hovedkort", f"Det er ingen {mangler} med, så sokkelen kunne ikke sjekkes."))
    if ram and hk:
        res.punkter += minne_og_hovedkort(ram, hk)
    if ram and cpu:
        res.punkter += minne_og_cpu(ram, cpu)
    if kjoler and (cpu or hk):
        res.punkter += kjoler_og_sokkel(kjoler, cpu or hk)  # type: ignore[arg-type]
    if kjoler:
        res.punkter += kjoler_og_kabinett(kjoler, kab)
    if hk and kab:
        res.punkter += hovedkort_og_kabinett(hk, kab)
    if gpu and kab:
        res.punkter += skjermkort_og_kabinett(gpu, kab)
    if psu and (gpu or cpu):
        res.punkter += stromforsyning(psu, gpu, cpu)
    if ssd and hk:
        res.punkter += ssd_og_hovedkort(ssd, hk)

    for p in res.hoppet_over:
        res.punkter.append(_punkt("ikke_verifisert", p.navn, f"Det er flere varer i kategorien {p.kategori}. Bare den første ble sjekket mot resten."))
    for navn in res.ukjente:
        res.punkter.append(_punkt("ikke_verifisert", navn, "Vi har ikke tekniske data om denne varen."))
    return res
