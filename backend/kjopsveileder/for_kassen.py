"""The checklist before checkout: what a PC build in the cart still lacks.

Rule FK6 and the "Sjekkliste før kassen" concept from the report (3.2). The compatibility rules say
whether the parts fit each other; these say what is missing for the build to work at all. A missing
part is not a part that does not fit, so it gets its own block and never counts against a claim of fit.

Like the compatibility rules, these never guess: what the product data does not say gives "usikker",
not "mangler". The scraped data has no field for a boxed cooler or built-in graphics, but Multicom's
product names say it ("boks uten kjøler", "uten integrert grafikkprosessor"), so the rules read the
name, and a field from a future product feed wins over it.
"""

import re
from typing import Optional

from .katalog import Produkt
from .kompatibilitet import kortnavn
from .kontrakt import Huskepunkt

_UTEN_KJOLER = re.compile(r"\buten\s+(?:prosessor)?kjøler|\bwithout\s+cooler|\bno\s+cooler", re.I)
_MED_KJOLER = re.compile(r"\bmed\s+(?:prosessor)?kjøler|\bwith\s+cooler|\bboxed\s+cooler", re.I)
_UTEN_GRAFIKK = re.compile(r"\buten\s+(?:integrert|innebygd)\s+grafikk|\bno\s+integrated\s+graphics", re.I)
# Intel's F and KF models have no graphics: "i5-14600KF", "Core i5 12400F".
_INTEL_F = re.compile(r"\bi[3579]-?\s?\d{4,5}K?F\b", re.I)
_MED_GRAFIKK = re.compile(
    r"(?<!uten\s)\b(?:integrert|innebygd)\s+grafikk|\b(?:UHD|Iris\s+Xe|Radeon|Intel)\s+Graphics\b|\bRadeon\s+\d{3}M?\b"
    r"|\bRyzen\s+\d\s+\d{4}G\b",
    re.I,
)

# Parts every PC needs, with what happens without them. Checked only when the cart holds both a CPU and
# a motherboard: then the customer is building a PC, and may still have the rest from before.
_GRUNNDELER: list[tuple[tuple[str, ...], str, str]] = [
    (("RAM",), "Minne", "Handlevogna har ikke minne. PC-en starter ikke uten."),
    (("SSD", "HDD"), "Lagring", "Handlevogna har ingen SSD eller harddisk. Du trenger en til operativsystemet og filene dine."),
    (("PSU",), "Strømforsyning", "Handlevogna har ingen strømforsyning. Uten den får ikke delene strøm."),
    (("Kabinett",), "Kabinett", "Handlevogna har ikke kabinett. Delene trenger et kabinett å monteres i."),
]


def _bool_spes(p: Produkt, felt: str) -> Optional[bool]:
    verdi = p.spes.get(felt)
    if isinstance(verdi, bool):
        return verdi
    if isinstance(verdi, str) and verdi.strip().lower() in {"ja", "nei", "true", "false"}:
        return verdi.strip().lower() in {"ja", "true"}
    return None


def kjoler_medfolger(cpu: Produkt) -> Optional[bool]:
    """Whether a cooler comes in the box: True, False, or None when the data does not say."""
    if (fra_feed := _bool_spes(cpu, "kjoler_inkludert")) is not None:
        return fra_feed
    if _UTEN_KJOLER.search(cpu.navn):
        return False
    if _MED_KJOLER.search(cpu.navn):
        return True
    return None


def innebygd_grafikk(cpu: Produkt) -> Optional[bool]:
    """Whether the CPU can drive a screen on its own: True, False, or None when the data does not say."""
    if (fra_feed := _bool_spes(cpu, "integrert_grafikk")) is not None:
        return fra_feed
    if _UTEN_GRAFIKK.search(cpu.navn) or _INTEL_F.search(cpu.navn):
        return False
    if _MED_GRAFIKK.search(cpu.navn):
        return True
    return None


def huskeliste(produkter: list[Produkt], ny_pc: bool = True) -> list[Huskepunkt]:
    """What the parts in the cart still need. Empty when they are not a PC build (no CPU, no motherboard).

    ny_pc: the customer is building a new PC, so everything a PC needs and the cart lacks is missing.
    False when they are upgrading one they have: the code cannot know what is in it, so nothing is
    "mangler", only what the new parts ask of the old ones, as points to check ("usikker").
    """
    kategorier = {p.kategori for p in produkter}
    cpu = next((p for p in produkter if p.kategori == "CPU"), None)
    hk = next((p for p in produkter if p.kategori == "Hovedkort"), None)
    if not cpu and not hk:
        return []
    punkter: list[Huskepunkt] = []

    if cpu and "Kjøler" not in kategorier:
        navn = kortnavn(cpu.navn)
        kjoler = kjoler_medfolger(cpu)
        if kjoler is False and ny_pc:
            punkter.append(Huskepunkt(alvor="mangler", kategori="Kjøler", tittel="Kjøler",
                                      forklaring=f"{navn} selges uten kjøler. Uten kjøler blir prosessoren for varm."))
        elif kjoler is False:
            sokkel = f"sokkel {cpu.tekst('socket_type')}" if cpu.tekst("socket_type") else "den nye prosessoren"
            punkter.append(Huskepunkt(alvor="usikker", kategori="Kjøler", tittel="Kjøler",
                                      forklaring=f"{navn} selges uten kjøler. Kjøleren du har fra før, må støtte {sokkel}."))
        elif kjoler is None:
            punkter.append(Huskepunkt(alvor="usikker", kategori="Kjøler", tittel="Kjøler",
                                      forklaring=f"Produktdataene sier ikke om det følger kjøler med {navn}. Sjekk produktsiden."))

    if cpu and "GPU" not in kategorier:
        navn = kortnavn(cpu.navn)
        grafikk = innebygd_grafikk(cpu)
        if grafikk is False and ny_pc:
            punkter.append(Huskepunkt(alvor="mangler", kategori="GPU", tittel="Skjermkort",
                                      forklaring=f"{navn} har ikke innebygd grafikk, så PC-en gir ikke bilde uten et skjermkort."))
        elif grafikk is False:
            punkter.append(Huskepunkt(alvor="usikker", kategori="GPU", tittel="Skjermkort",
                                      forklaring=f"{navn} har ikke innebygd grafikk. Har du ikke skjermkort i PC-en fra før, gir den ikke bilde."))
        elif grafikk is None:
            uten = "Uten skjermkort trenger den det for å gi bilde." if ny_pc else "Har du ikke skjermkort fra før, trenger den det for å gi bilde."
            punkter.append(Huskepunkt(alvor="usikker", kategori="GPU", tittel="Skjermkort",
                                      forklaring=f"Produktdataene sier ikke om {navn} har innebygd grafikk. {uten}"))

    if ny_pc and cpu and hk:
        for trengs, tittel, hvorfor in _GRUNNDELER:
            if not kategorier & set(trengs):
                punkter.append(Huskepunkt(alvor="mangler", kategori=trengs[0], tittel=tittel,
                                          forklaring=f"{hvorfor} Har du det ikke fra før, må det med."))
        # A new PC needs an operating system. The catalogue has no licences to look for, so this
        # always reminds (FK6).
        punkter.append(Huskepunkt(alvor="mangler", kategori=None, tittel="Windows-lisens",
                                  forklaring="En ny PC trenger et operativsystem. Har du ikke en Windows-lisens fra før, "
                                             "trenger du en, for eksempel Windows 11 Home."))

    if not ny_pc and hk:
        # A new motherboard in an old PC: the memory and the case it goes into must suit it.
        if "RAM" not in kategorier:
            minne = hk.tekst("minnetype")
            punkter.append(Huskepunkt(alvor="usikker", kategori="RAM", tittel="Minne",
                                      forklaring=f"Hovedkortet bruker {minne}. Er minnet du har en annen type, må du ha nytt."
                                      if minne else "Sjekk at minnet du har passer det nye hovedkortet."))
        if "Kabinett" not in kategorier:
            form = hk.tekst("form_factor")
            punkter.append(Huskepunkt(alvor="usikker", kategori="Kabinett", tittel="Kabinett",
                                      forklaring=f"Sjekk at kabinettet du har, har plass til et {form}-hovedkort."
                                      if form else "Sjekk at det nye hovedkortet får plass i kabinettet du har."))
    return punkter


def huskeliste_trinn(produkter: list[Produkt], ny_pc: bool = True) -> list[str]:
    """The steps the checklist goes through for these parts, shown while it runs."""
    kategorier = {p.kategori for p in produkter}
    cpu, hk = "CPU" in kategorier, "Hovedkort" in kategorier
    if not cpu and not hk:
        return ["Ser over handlevogna"]
    trinn: list[str] = []
    if cpu:
        trinn += ["Ser om prosessoren har kjøler", "Ser om prosessoren har innebygd grafikk"]
    if ny_pc and cpu and hk:
        trinn += ["Ser etter minne, lagring og strømforsyning", "Ser etter operativsystem"]
    if not ny_pc and hk:
        trinn.append("Ser hva det nye hovedkortet krever av minne og kabinett")
    return trinn
