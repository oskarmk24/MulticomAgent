"""The products a customer names in a question, found in code and not by the model.

The user test found two ways the assistant said "passer" about products the customer never
asked about: with parts in the cart, the rules checked the cart instead of the products in the
question; and a product that does not exist ("i7 4900") was searched for, and the nearest hit
(i9-14900KF) was checked instead. Both are decided here, before the model is involved.

Only model codes are read: words with a digit, such as "14600KF", "Z690", "i7 4900" or
"RTX 5090". Brand and series words alone ("Noctua", "Ryzen 7") are left to the model, which
searches and asks when a name fits several products.
"""

import re
from dataclasses import dataclass, field

from .katalog import Produkt, Produktkilde, navneord, ord_passer

# Words with a digit that are not model codes: sizes, speeds, prices, sockets, standards, years.
_IKKE_KODE = re.compile(
    r"^(?:"
    r"\d+(?:[.,]\d+)?(?:gb|tb|mb|mhz|ghz|hz|w|watt|mm|cm|p|fps|kr|nok|v|%|st|nd|rd|th)"
    r"|\d{1,2}x(?:\d+(?:gb|tb)?)?"
    r"|\d{1,3}k"
    r"|(?:lp)?g?ddr\d+x?|cl\d+|pcie\d*|gen\d+|usb\d*|wifi\d*|m2|atx\d*"
    r"|(?:lga|am|fm|tr|str|sp)\d+"
    r"|(?:19|20)\d\d"
    r")$"
)
# Units written as a word of their own: "6000 MHz", "750 W", "15 000 kr".
_ENHET = {"gb", "tb", "mb", "mhz", "ghz", "hz", "w", "watt", "mm", "cm", "kr", "kroner", "nok", "pin", "fps", "tommer"}
_PRISORD = {"under", "over", "rundt", "ca", "maks", "budsjett", "budsjettet", "opptil", "inntil", "mellom", "koster"}
# Series words that make a bare number a model code: "RTX 5090", "Ryzen 5 5600", "RX 7800".
_SERIE = {"rtx", "gtx", "rx", "ryzen", "core", "ultra", "radeon", "geforce", "arc", "threadripper", "xeon", "pentium", "celeron", "athlon"}
# Words that end the name before a model code ("passer med ASUS TUF B650" -> "ASUS TUF B650").
_SMAORD = {"passer", "med", "og", "eller", "en", "et", "ei", "den", "det", "denne", "dette", "de", "disse", "til", "på", "i",
           "for", "fra", "jeg", "har", "kan", "bruke", "min", "mitt", "mi", "mine", "sammen", "er", "om", "hva", "hvilke",
           "hvilken", "vil", "skal", "ny", "nye", "nytt", "en", "som", "at", "så", "ikke", "dere"}
# Kinds of part, which the name of a product may or may not contain ("B650-kortet", "7600X Prosessor").
_GENERISK = {"kort", "kortet", "hovedkort", "hovedkortet", "prosessor", "prosessoren", "cpu", "cpuen", "skjermkort",
             "skjermkortet", "grafikkort", "grafikkortet", "gpu", "gpuen", "kjøler", "kjøleren", "kabinett", "kabinettet",
             "minne", "minnet", "ram", "ramen", "ssd", "ssden", "hdd", "disk", "disken", "strømforsyning", "strømforsyningen",
             "psu", "psuen", "brikke", "brikken", "modell", "modellen", "versjon", "versjonen", "sett", "settet"}


@dataclass
class Nevnte:
    """What the message names: products found, names that fit several, and names that fit none."""

    funnet: list[tuple[str, Produkt]] = field(default_factory=list)
    flertydige: list[tuple[str, list[Produkt]]] = field(default_factory=list)
    ukjente: list[str] = field(default_factory=list)

    @property
    def noe(self) -> bool:
        return bool(self.funnet or self.flertydige or self.ukjente)

    @property
    def produkter(self) -> list[Produkt]:
        ut: list[Produkt] = []
        for _, p in self.funnet:
            if p.id not in {x.id for x in ut}:
                ut.append(p)
        return ut


@dataclass
class _Ord:
    tekst: str
    start: int
    slutt: int

    @property
    def lav(self) -> str:
        return self.tekst.lower()


@dataclass
class _Omtale:
    tekst: str  # as the customer wrote it, e.g. "ASUS TUF GAMING B650-PLUS"
    koder: list[str]  # the model code, e.g. ["b650", "plus"]
    navneord: list[str]  # brand and series words around it, e.g. ["asus", "tuf", "gaming"]


def _ord_i(melding: str) -> list[_Ord]:
    return [_Ord(m.group(0), m.start(), m.end()) for m in re.finditer(r"[^\s,\-/()?!:;«»\"'.]+", melding)]


def _er_kodedel(o: _Ord) -> bool:
    return any(c.isdigit() for c in o.lav) and not _IKKE_KODE.match(o.lav)


def _er_navneord(o: _Ord) -> bool:
    return not any(c.isdigit() for c in o.lav) and o.lav not in _SMAORD and len(o.lav) > 1


def _omtaler(melding: str) -> list[_Omtale]:
    """Each model code in the message, with the name words written next to it.

    Code words joined by spaces or hyphens are one code ("i7 4900", "i5-14600KF"), and so is a
    word hyphenated onto it ("B650-PLUS", but not "B650-kortet"). A comma or a word such as
    "med" ends a name ("7600X, B650" and "7600X med B650" are two)."""
    ord_ = _ord_i(melding)

    def mellom(a: _Ord, b: _Ord) -> str:
        return melding[a.slutt : b.start]

    ut: list[_Omtale] = []
    i = 0
    while i < len(ord_):
        if not _er_kodedel(ord_[i]):
            i += 1
            continue
        j = i
        while j + 1 < len(ord_):
            neste, skille = ord_[j + 1], mellom(ord_[j], ord_[j + 1])
            if _er_kodedel(neste) and re.fullmatch(r"[\s\-]+", skille):
                j += 1
            elif skille == "-" and neste.lav.isalpha() and neste.lav not in _GENERISK:
                j += 1
            else:
                break
        kode = ord_[i : j + 1]
        for_ = ord_[i - 1].lav if i else ""
        etter = ord_[j + 1].lav if j + 1 < len(ord_) else ""
        # A bare number before a unit or after a price word is a size or a price, not a product.
        if kode[-1].lav.isdigit() and etter in _ENHET:
            kode = kode[:-1]
        if kode and (for_ in _PRISORD or etter in {"kr", "kroner", "nok"}) and all(o.lav.isdigit() for o in kode):
            kode = []
        kodelik = any(any(c.isalpha() for c in o.lav) and any(c.isdigit() for c in o.lav) for o in kode) or for_ in _SERIE
        if kode and kodelik and max(len(o.lav) for o in kode) >= 3:
            # Name words written right before and after the code, up to three each way.
            foran: list[_Ord] = []
            k = i - 1
            while k >= 0 and len(foran) < 3 and _er_navneord(ord_[k]) and re.fullmatch(r"[\s\-]+", mellom(ord_[k], (foran or kode)[0])):
                foran.insert(0, ord_[k])
                k -= 1
            bak: list[_Ord] = []
            k = j + 1
            while k < len(ord_) and len(bak) < 3 and _er_navneord(ord_[k]) and re.fullmatch(r"[\s\-]+", mellom((bak or ord_[j : j + 1])[-1], ord_[k])):
                bak.append(ord_[k])
                k += 1
            start = (foran or kode)[0].start
            ut.append(_Omtale(
                tekst=melding[start : kode[-1].slutt],
                koder=[o.lav for o in kode],
                navneord=[o.lav for o in foran + bak if o.lav not in _GENERISK],
            ))
        i = j + 1
    return ut


def _deler_opp(ord_: list[str]) -> list[str]:
    """"rtx5090" -> "rtx", "5090", for a name written without the space."""
    ut: list[str] = []
    for o in ord_:
        ut += re.findall(r"[a-z]+(?=\d)|\d+[a-z0-9]*|[a-z]+", o) if re.match(r"^[a-z]{2,}\d", o) else [o]
    return ut


def _velg(treff: list[Produkt], omtale: _Omtale, katalog: Produktkilde, i_kontekst: list[Produkt]) -> list[Produkt]:
    """Keeps the products that fit the whole name the customer wrote.

    A brand or series word next to the code must be in the product's name, if any product has it:
    "ASUS TUF GAMING B650-PLUS" is not the store's only B650 board, the ROG STRIX B650-A. Words no
    product has (a typo, an ordinary word) are ignored. Then an exact code beats a shorter one
    (14900K over 14900KF), and a part on the page or in the cart beats the rest of the store."""
    for o in omtale.navneord:
        if katalog.med_ord({o}):
            treff = [p for p in treff if any(ord_passer(o, n) for n in navneord(p.navn))]
    if len(treff) <= 1:
        return treff
    eksakte = [p for p in treff if set(omtale.koder) <= navneord(p.navn)]
    if eksakte:
        treff = eksakte
    kontekst = [p for p in treff if p.id in {x.id for x in i_kontekst}]
    return kontekst if len(kontekst) == 1 else treff


def _felles_start(a: str, b: str) -> int:
    """Length of the common start, where a lone shared digit does not count ("5090" and "5600"),
    but a lone shared letter does (the series in "Z690" and "Z790")."""
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return 0 if n == 1 and a[0].isdigit() else n


def lignende(tekst: str, kandidater: list[Produkt], antall: int = 3) -> list[Produkt]:
    """The products whose model codes look most like a name the store does not have, for "mente du?".

    Scored on the codes alone: "Ryzen 5 5600X" is close to the Ryzen 5 5600, not to a cooler
    whose name says "Ryzen" and "AM5". Only the kind of part the best match is, and none that
    share nothing."""
    koder = [o.lav for o in _ord_i(tekst) if _er_kodedel(o)]

    def poeng(p: Produkt) -> int:
        navn = [n for n in navneord(p.navn) if any(c.isdigit() for c in n)]
        return sum(max((len(k) if k in n else _felles_start(k, n) for n in navn), default=0) for k in koder)

    rangert = sorted((p for p in kandidater if poeng(p) > 0), key=lambda p: -poeng(p))
    return [p for p in rangert if p.kategori == rangert[0].kategori][:antall] if rangert else []


def finn_nevnte(melding: str, katalog: Produktkilde, i_kontekst: list[Produkt]) -> Nevnte:
    nevnte = Nevnte()
    for omtale in _omtaler(melding):
        treff = katalog.med_ord(set(omtale.koder)) or katalog.med_ord(set(_deler_opp(omtale.koder)))
        treff = _velg(treff, omtale, katalog, i_kontekst)
        if len(treff) == 1:
            nevnte.funnet.append((omtale.tekst, treff[0]))
        elif treff:
            nevnte.flertydige.append((omtale.tekst, treff))
        else:
            nevnte.ukjente.append(omtale.tekst)
    return nevnte
