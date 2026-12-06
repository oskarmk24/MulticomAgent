"""The checklist before checkout (FK6): what a PC build in the cart still lacks."""

import json

import pytest
from fastapi.testclient import TestClient

from kjopsveileder import api
from kjopsveileder.agent import (
    KNAPP_FOR_KASSEN,
    KNAPP_KUNDESERVICE,
    KNAPP_NY_PC,
    KNAPP_OPPGRADERING,
    KNAPP_SJEKK_HANDLEVOGN,
)
from kjopsveileder.for_kassen import huskeliste, innebygd_grafikk, kjoler_medfolger
from kjopsveileder.katalog import JsonKatalog, Produkt
from kjopsveileder.sprakmodell import Tur


def produkt(id_: str, navn: str, kategori: str, **spes) -> Produkt:
    return Produkt(id=id_, navn=navn, kategori=kategori, pris=1000, spes=spes)


# Names as Multicom writes them in the scraped data.
I5_KF = produkt("CPU-KF", "Intel - Core i5-14600KF, 24MB SmartCache LGA1700, uten integrert grafikkprosessor, 125W-181W, boks uten kjøler", "CPU", socket_type="LGA1700")
I3 = produkt("CPU-I3", "Intel - Core i3-14100, 12MB SmartCache LGA1700, Intel UHD Graphics 730, 60W-110W, boks med kjøler", "CPU", socket_type="LGA1700")
R5_8500G = produkt("CPU-G", "AMD - Ryzen 5 8500G - AM5 6 kjerner, 12 tråder, 3.5GHz - 5.0GHz, 22MB Cache, DDR5, PCIe 5.0, 65W TDP, Radeon 740M", "CPU", socket_type="AM5")
R5_5600 = produkt("CPU-5600", "AMD - Ryzen 5 5600, 3.5GHz-4.4GHz 6 kjerner, 12 tråder, AM4, PCIe 3.0, 32MB cache, 65W, boks med kjøler", "CPU", socket_type="AM4")
R7_9700X = produkt("CPU-9700X", "AMD - Ryzen 7 9700X - AM5 8 kjerner/16 tråder, 3.8GHz - 5.5GHz, 40MB Cache, 65W TDP, uten kjøler", "CPU", socket_type="AM5")
HK = produkt("HK", "ASUS - PRIME B760-PLUS hovedkort - ATX - LGA1700", "Hovedkort", socket_type="LGA1700")
RAM = produkt("RAM", "Kingston FURY 32GB DDR5", "RAM")
SSD = produkt("SSD", "Samsung 990 PRO 1TB M.2", "SSD")
PSU = produkt("PSU", "Corsair RM750e", "PSU")
KAB = produkt("KAB", "Fractal Design North - midi tower - ATX", "Kabinett")
GPU = produkt("GPU", "ASUS Dual GeForce RTX 4060", "GPU")
KJOLER = produkt("KJ", "Noctua NH-U12S", "Kjøler", socket_type="LGA1700, AM5")


@pytest.mark.parametrize("cpu, kjoler, grafikk", [
    (I5_KF, False, False),
    (I3, True, True),
    (R5_8500G, None, True),
    (R5_5600, True, None),  # the name does not say whether it has graphics (it has not): never guessed
    (R7_9700X, False, None),
    (produkt("F", "Intel Core i5-13400F Prosessor", "CPU"), None, False),
])
def test_kjoler_og_grafikk_leses_fra_produktnavnet(cpu, kjoler, grafikk):
    assert kjoler_medfolger(cpu) is kjoler
    assert innebygd_grafikk(cpu) is grafikk


def test_felt_fra_produktfeed_vinner_over_navnet():
    cpu = produkt("X", "Intel Core i5-14600KF boks uten kjøler", "CPU", kjoler_inkludert=True, integrert_grafikk="ja")
    assert kjoler_medfolger(cpu) is True
    assert innebygd_grafikk(cpu) is True


def titler(punkter) -> dict[str, str]:
    return {p.tittel: p.alvor for p in punkter}


def test_ikke_et_pc_bygg_gir_ingen_huskeliste():
    assert huskeliste([GPU, SSD]) == []
    assert huskeliste([]) == []


def test_prosessor_uten_kjoler_og_grafikk():
    assert titler(huskeliste([I5_KF])) == {"Kjøler": "mangler", "Skjermkort": "mangler"}


def test_kjoler_og_skjermkort_i_handlevogna_fjerner_punktene():
    assert huskeliste([I5_KF, KJOLER, GPU]) == []


def test_ukjent_er_usikker_ikke_mangler():
    assert titler(huskeliste([R5_5600])) == {"Skjermkort": "usikker"}


def test_hele_bygget_minner_om_grunndeler_og_windows():
    punkter = titler(huskeliste([I3, HK, KAB]))
    assert punkter == {"Minne": "mangler", "Lagring": "mangler", "Strømforsyning": "mangler", "Windows-lisens": "mangler"}


def test_komplett_bygg_minner_bare_om_windows():
    assert titler(huskeliste([I3, HK, RAM, SSD, PSU, KAB])) == {"Windows-lisens": "mangler"}


def test_oppgradering_gir_bare_punkter_aa_sjekke():
    # A CPU and motherboard for a PC the customer has: no case, PSU, storage or Windows to buy,
    # and the code cannot know what is in the old PC, so nothing is "mangler".
    punkter = huskeliste([I5_KF, HK], ny_pc=False)
    assert titler(punkter) == {"Kjøler": "usikker", "Skjermkort": "usikker", "Minne": "usikker", "Kabinett": "usikker"}
    kjoler = next(p for p in punkter if p.tittel == "Kjøler")
    assert "LGA1700" in kjoler.forklaring and "du har fra før" in kjoler.forklaring


def test_oppgradering_med_bare_prosessor():
    assert titler(huskeliste([I5_KF], ny_pc=False)) == {"Kjøler": "usikker", "Skjermkort": "usikker"}
    assert huskeliste([I3], ny_pc=False) == []


def test_ny_pc_uten_kabinett_minner_ogsaa_om_windows():
    # The case no longer stands in for "new PC": the customer has said so.
    assert titler(huskeliste([I3, HK, RAM, SSD, PSU])) == {"Kabinett": "mangler", "Windows-lisens": "mangler"}


# ---------- in the answer ----------

KATALOG = [
    {"id": "CPU-KF", "navn": I5_KF.navn, "kategori": "CPU", "pris": 2500, "spesifikasjoner": {"socket_type": "LGA1700"}},
    {"id": "HK", "navn": HK.navn, "kategori": "Hovedkort", "pris": 1800, "spesifikasjoner": {"socket_type": "LGA1700", "form_factor": "ATX"}},
    {"id": "KAB", "navn": KAB.navn, "kategori": "Kabinett", "pris": 1500, "spesifikasjoner": {"form_factor": "ATX", "case_max_cooler_mm": 170}},
    {"id": "KJ-LAV", "navn": "Noctua NH-U12S", "kategori": "Kjøler", "pris": 700, "spesifikasjoner": {"socket_type": "LGA1700, AM5", "cooler_height_mm": 158}},
    {"id": "KJ-HOY", "navn": "Høy kjøler 180", "kategori": "Kjøler", "pris": 500, "spesifikasjoner": {"socket_type": "LGA1700", "cooler_height_mm": 180}},
    {"id": "KJ-AM4", "navn": "AM4-kjøler", "kategori": "Kjøler", "pris": 300, "spesifikasjoner": {"socket_type": "AM4", "cooler_height_mm": 120}},
]


class Skriptet:
    def __init__(self, tekst: str = "Si fra om du vil ha hjelp med resten.") -> None:
        self.tekst = tekst

    async def tur(self, *_):
        yield self.tekst
        yield Tur(self.tekst, [])


@pytest.fixture
def klient(tmp_path):
    sti = tmp_path / "katalog.json"
    sti.write_text(json.dumps(KATALOG, ensure_ascii=False), encoding="utf-8")

    def lag(modell=None):
        api.app.dependency_overrides[api.sprakmodell] = lambda: modell or Skriptet()
        api.app.dependency_overrides[api.katalog] = lambda: JsonKatalog(sti)
        return TestClient(api.app)

    yield lag
    api.app.dependency_overrides.clear()


def hendelser(svar) -> list[dict]:
    return [json.loads(linje[5:]) for linje in svar.text.split("\n\n") if linje.startswith("data:")]


def blokker(h, type_):
    return [e["blokk"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == type_]


def handlevogn(*varenr):
    return {"inngang": "handlevogn", "handlevogn": [{"varenr": v, "navn": v, "pris": 0} for v in varenr]}


def trykk(klient, knapp, *varenr, modell=None):
    return hendelser(klient(modell).post("/chat", json={"melding": knapp, "kontekst": handlevogn(*varenr)}))


class IngenModell:
    async def tur(self, *_):
        raise AssertionError("the buttons are answered in code, without the model")
        yield


def test_panelet_apnes_med_hilsen_og_knapper_og_sjekker_ingenting(klient):
    # The panel used to run the check and the checklist the moment it opened: too much at once.
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": None, "kontekst": handlevogn("CPU-KF", "HK", "KAB")}))
    typer = [e["blokk"]["type"] for e in h if e["type"] == "blokk"]
    assert typer == ["tekst", "forslag"]
    assert "KI-assistent" in blokker(h, "tekst")[0]["tekst"]  # FK8: it says it is an AI from the first message
    assert blokker(h, "forslag")[0]["sporsmal"] == [KNAPP_SJEKK_HANDLEVOGN, KNAPP_FOR_KASSEN, KNAPP_KUNDESERVICE]
    assert not [e for e in h if e["type"] == "trinn"]


def test_tom_handlevogn_apnes_med_hilsen_uten_knapper(klient):
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": None, "kontekst": handlevogn()}))
    assert [e["blokk"]["type"] for e in h if e["type"] == "blokk"] == ["tekst"]
    assert "Handlevogna er tom" in blokker(h, "tekst")[0]["tekst"]


def test_sjekkknappen_viser_sjekken_og_tilbyr_huskelisten(klient):
    h = trykk(klient, KNAPP_SJEKK_HANDLEVOGN, "CPU-KF", "HK", "KAB", modell=IngenModell())
    typer = [e["blokk"]["type"] for e in h if e["type"] == "blokk"]
    assert typer == ["kompatibilitet", "tekst", "forslag"]
    assert blokker(h, "forslag")[0]["sporsmal"] == [KNAPP_FOR_KASSEN]


def test_sjekkknappen_tilbyr_ikke_huskelisten_nar_ingenting_mangler(klient):
    h = trykk(klient, KNAPP_SJEKK_HANDLEVOGN, "KJ-LAV", modell=IngenModell())
    assert blokker(h, "forslag") == []


def test_kasseknappen_spor_om_ny_pc_eller_oppgradering_forst(klient):
    h = trykk(klient, KNAPP_FOR_KASSEN, "CPU-KF", "HK", "KAB", modell=IngenModell())
    assert blokker(h, "huskeliste") == []
    assert "ny PC, eller oppgraderer" in blokker(h, "tekst")[0]["tekst"]
    assert blokker(h, "forslag")[0]["sporsmal"] == [KNAPP_NY_PC, KNAPP_OPPGRADERING]


def test_oppgraderingsknappen_viser_bare_det_som_maa_sjekkes(klient):
    h = trykk(klient, KNAPP_OPPGRADERING, "CPU-KF", "HK", "KAB", modell=IngenModell())
    (liste,) = blokker(h, "huskeliste")
    assert {p["alvor"] for p in liste["punkter"]} == {"usikker"}
    assert {p["tittel"] for p in liste["punkter"]} == {"Kjøler", "Skjermkort", "Minne"}  # the case is in the cart


def test_kasseknappen_husker_svaret_fra_tidligere_i_samtalen(klient):
    historikk = [{"rolle": "kunde", "tekst": KNAPP_OPPGRADERING}, {"rolle": "veileder", "tekst": "…"}]
    h = hendelser(klient(IngenModell()).post("/chat", json={
        "melding": KNAPP_FOR_KASSEN, "kontekst": handlevogn("CPU-KF", "HK", "KAB"), "historikk": historikk}))
    (liste,) = blokker(h, "huskeliste")
    assert "Windows-lisens" not in {p["tittel"] for p in liste["punkter"]}


def test_nypcknappen_viser_huskelisten_apen(klient):
    h = trykk(klient, KNAPP_NY_PC, "CPU-KF", "HK", "KAB", modell=IngenModell())
    (liste,) = blokker(h, "huskeliste")
    assert liste["tittel"] == "Før kassen"
    assert liste["apen"] is True
    assert {p["tittel"] for p in liste["punkter"]} == {"Kjøler", "Skjermkort", "Minne", "Lagring", "Strømforsyning", "Windows-lisens"}


def test_kasseknappen_uten_pc_bygg_sier_det(klient):
    h = trykk(klient, KNAPP_FOR_KASSEN, "KJ-LAV", modell=IngenModell())
    assert "ikke et PC-bygg" in blokker(h, "tekst")[0]["tekst"]


def test_kundeserviceknappen(klient):
    h = trykk(klient, KNAPP_KUNDESERVICE, "CPU-KF", modell=IngenModell())
    assert len(blokker(h, "kundeservice")) == 1


def test_kjolere_som_passer_sokkel_og_kabinett_foreslas(klient):
    h = trykk(klient, KNAPP_NY_PC, "CPU-KF", "HK", "KAB")
    kort = [k["vare"]["varenr"] for k in blokker(h, "huskeliste")[0]["kort"]]
    assert kort == ["KJ-LAV"]  # KJ-HOY is too tall for the case, KJ-AM4 has the wrong socket


def test_oppfolgingssporsmal_for_delene_som_mangler(klient):
    h = trykk(klient, KNAPP_NY_PC, "CPU-KF", "HK", "KAB")
    assert blokker(h, "huskeliste")[0]["sporsmal"] == ["Hvilket skjermkort passer?", "Hvilket minne passer med hovedkortet?", "Hvilken SSD passer?"]


def test_skrevet_mangler_jeg_noe_spor_som_knappen(klient):
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": "Mangler jeg noe?", "kontekst": handlevogn("CPU-KF", "HK", "KAB")}))
    assert blokker(h, "forslag")[0]["sporsmal"] == [KNAPP_NY_PC, KNAPP_OPPGRADERING]


@pytest.mark.parametrize("melding, windows", [
    ("Mangler jeg noe? Jeg bygger en ny PC.", True),
    ("Jeg skal oppgradere den gamle PC-en min, mangler jeg noe?", False),
])
def test_skrevet_mangler_jeg_noe_med_svaret_i_samme_melding(klient, melding, windows):
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": melding, "kontekst": handlevogn("CPU-KF", "HK", "KAB")}))
    (liste,) = blokker(h, "huskeliste")
    assert ("Windows-lisens" in {p["tittel"] for p in liste["punkter"]}) is windows


def test_sporsmal_om_noe_annet_viser_ingen_huskeliste(klient):
    h = hendelser(klient().post("/chat", json={"melding": "Hva er forskjellen på DDR4 og DDR5?", "kontekst": handlevogn("CPU-KF", "HK", "KAB")}))
    assert blokker(h, "huskeliste") == []


def test_sporsmal_om_passform_viser_ingen_huskeliste_og_modellen_skal_ikke_gjette_hva_som_mangler(klient):
    # The list assumed a new PC; whether parts are missing is the checklist's question, asked first.
    sett: list[str] = []

    class Lytter(Skriptet):
        async def tur(self, system, meldinger, verktoy):
            sett.append(system)
            async for d in super().tur():
                yield d

    h = hendelser(klient(Lytter("Ja, prosessoren og hovedkortet passer sammen.")).post(
        "/chat", json={"melding": "Passer delene mine sammen?", "kontekst": handlevogn("CPU-KF", "HK")}))
    tekst = "".join(e["tekst"] for e in h if e["type"] == "tekst_delta")
    assert "passer sammen" in tekst
    assert blokker(h, "huskeliste") == []
    assert "bygger en ny PC eller oppgraderer" in sett[0]


def test_luftkjoler_som_kan_sjekkes_foreslas_foran_vannkjoling(klient, tmp_path):
    katalog = KATALOG + [
        {"id": "KJ-VANN", "navn": "Billig 240 vannkjøling", "kategori": "Kjøler", "pris": 100,
         "spesifikasjoner": {"socket_type": "LGA1700", "cooler_type": "vannkjøling"}},
    ]
    sti = tmp_path / "med_vann.json"
    sti.write_text(json.dumps(katalog, ensure_ascii=False), encoding="utf-8")
    k = klient()
    api.app.dependency_overrides[api.katalog] = lambda: JsonKatalog(sti)
    h = hendelser(k.post("/chat", json={"melding": KNAPP_NY_PC, "kontekst": handlevogn("CPU-KF", "HK", "KAB")}))
    assert [k["vare"]["varenr"] for k in blokker(h, "huskeliste")[0]["kort"]] == ["KJ-LAV", "KJ-VANN"]


def test_en_vare_i_tittelen(klient):
    h = trykk(klient, KNAPP_SJEKK_HANDLEVOGN, "CPU-KF")
    assert blokker(h, "kompatibilitet")[0]["tittel"].startswith("1 vare sjekket")


# ---------- the buttons' steps, paced ----------

def trinn(h) -> list[str]:
    return [e["tekst"] for e in h if e["type"] == "trinn"]


def test_sjekkknappen_viser_ett_steg_per_sjekk_for_resultatet(klient):
    h = trykk(klient, KNAPP_SJEKK_HANDLEVOGN, "CPU-KF", "HK", "KAB", modell=IngenModell())
    assert trinn(h) == ["Henter delene i handlevogna", "Sjekker prosessor og hovedkort", "Sjekker hovedkort og kabinett"]
    typer = [e["type"] if e["type"] != "blokk" else e["blokk"]["type"] for e in h]
    assert typer.index("kompatibilitet") > max(i for i, t in enumerate(typer) if t == "trinn")


def test_oppgradering_viser_sine_egne_steg(klient):
    h = trykk(klient, KNAPP_OPPGRADERING, "CPU-KF", "HK", modell=IngenModell())
    assert trinn(h) == [
        "Ser om prosessoren har kjøler",
        "Ser om prosessoren har innebygd grafikk",
        "Ser hva det nye hovedkortet krever av minne og kabinett",
    ]


def test_kasseknappen_viser_stegene_den_gaar_gjennom(klient):
    h = trykk(klient, KNAPP_NY_PC, "CPU-KF", "HK", "KAB", modell=IngenModell())
    assert trinn(h) == [
        "Ser om prosessoren har kjøler",
        "Ser om prosessoren har innebygd grafikk",
        "Ser etter minne, lagring og strømforsyning",
        "Ser etter operativsystem",
    ]


def test_stegene_kommer_med_pause_og_aldri_mer_enn_tre_sekunder_i_alt(klient, monkeypatch):
    from kjopsveileder import agent

    pauser: list[float] = []

    async def sov(s):
        pauser.append(s)

    monkeypatch.setattr(agent, "SJEKK_PAUSE_S", 0.45)
    monkeypatch.setattr(agent.asyncio, "sleep", sov)
    trykk(klient, KNAPP_SJEKK_HANDLEVOGN, "CPU-KF", "HK", "KAB", modell=IngenModell())
    assert pauser == [0.45, 0.45, 0.45]

    pauser.clear()
    monkeypatch.setattr(agent, "SJEKK_MAKS_S", 0.9)
    trykk(klient, KNAPP_SJEKK_HANDLEVOGN, "CPU-KF", "HK", "KAB", modell=IngenModell())
    assert sum(pauser) <= 0.9 + 1e-9
