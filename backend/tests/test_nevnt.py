"""Finding the products a customer names: never a different product than the one written."""

import json

import pytest

from kjopsveileder.katalog import JsonKatalog
from kjopsveileder.nevnt import finn_nevnte, lignende

PRODUKTER = [
    ("CPU-1", "Intel - Core i5-14600KF, 24MB SmartCache LGA1700", "CPU"),
    ("CPU-2", "Intel Core i9-14900K Prosessor", "CPU"),
    ("CPU-3", "AMD Ryzen 7 7800X3D Prosessor", "CPU"),
    ("MB-1", "ASUS - ROG STRIX B650-A GAMING WIFI, ATX", "Hovedkort"),
    ("MB-2", "MSI PRO Z790-P WIFI Hovedkort", "Hovedkort"),
    ("MB-3", "ASUS TUF GAMING Z790-PLUS WIFI Hovedkort", "Hovedkort"),
    ("GPU-1", "ASUS TUF Gaming GeForce RTX 4070 SUPER 12GB", "GPU"),
    ("CPU-4", "AMD - Ryzen 5 5600, 3.5GHz-4.4GHz 6 kjerner, AM4", "CPU"),
    ("KJ-1", "AMD - Wraith Stealth Ryzen AM4/AM5 Socket Cooler", "Kjøler"),
]


@pytest.fixture(scope="module")
def katalog(tmp_path_factory):
    fil = tmp_path_factory.mktemp("katalog") / "k.json"
    fil.write_text(json.dumps([{"id": i, "navn": n, "kategori": k, "pris": 1000} for i, n, k in PRODUKTER]), encoding="utf-8")
    return JsonKatalog(fil)


def funnet(melding, katalog, i_kontekst=()):
    n = finn_nevnte(melding, katalog, list(i_kontekst))
    return [(t, p.id) for t, p in n.funnet], [(t, [p.id for p in ps]) for t, ps in n.flertydige], n.ukjente


@pytest.mark.parametrize("melding, ukjent", [
    ("Passer i7 4900 med hovedkortet?", "i7 4900"),  # the user test: not the i9-14900K
    ("Passer i5-14600K med denne?", "i5-14600K"),  # the store only has the KF
    ("Passer ASUS TUF GAMING B650 med i9?", "ASUS TUF GAMING B650"),  # not the store's only B650, a ROG STRIX
    ("Har dere noe som passer med RTX 5090?", "RTX 5090"),
    ("Passer Ryzen 7 9800X3D?", "Ryzen 7 9800X3D"),
])
def test_navn_som_ikke_finnes_byttes_ikke_ut(melding, ukjent, katalog):
    assert funnet(melding, katalog) == ([], [], [ukjent])


@pytest.mark.parametrize("melding, varenr", [
    ("Passer i9-14900 med noe?", "CPU-2"),  # 14900 without a suffix: the 14900K
    ("Passer Z790-P med noe?", "MB-2"),
    ("Passer AMD Ryzen 7 7800X3D Prosessor med noe?", "CPU-3"),
    ("Passer rtx4070 i kabinettet?", "GPU-1"),
    ("Passer i5-14600KF med noe?", "CPU-1"),
])
def test_navn_som_finnes(melding, varenr, katalog):
    assert [v for _, v in funnet(melding, katalog)[0]] == [varenr]


def test_navn_som_passer_med_flere_er_flertydig(katalog):
    assert funnet("Passer Z790 med i9?", katalog) == ([], [("Z790", ["MB-2", "MB-3"])], [])


def test_delen_i_handlevogna_vinner_over_resten_av_butikken(katalog):
    i_kurven = [katalog.hent("MB-3")]
    assert funnet("Passer Z790 med i9?", katalog, i_kurven)[0] == [("Z790", "MB-3")]


def test_komma_og_med_skiller_to_produkter(katalog):
    assert [v for _, v in funnet("Passer 7800X3D, B650-A og Z790-P?", katalog)[0]] == ["CPU-3", "MB-1", "MB-2"]


@pytest.mark.parametrize("melding", [
    "Passer 2x16GB DDR5 6000 MHz CL30 med LGA1700-kortet?",
    "Passer noe under 15 000 kr med AM5?",
    "Passer en 14th gen Intel med 750 W?",
    "Passer Ryzen 7 med denne?",
    "Passer den i et kabinett fra 2023 med PCIe5 og 4k?",
])
def test_storrelser_priser_og_sokler_er_ikke_produkter(melding, katalog):
    assert funnet(melding, katalog) == ([], [], [])


@pytest.mark.parametrize("tekst, forste", [
    ("Ryzen 5 5600X", "CPU-4"),  # not the cooler whose name says "Ryzen" and "AM5"
    ("i7 4900", "CPU-2"),
    ("Intel Z690", "MB-2"),
])
def test_mente_du_bygger_pa_modellkodene(tekst, forste, katalog):
    forslag = lignende(tekst, katalog.produkter)
    assert forslag[0].id == forste
    assert len({p.kategori for p in forslag}) == 1


def test_ingen_forslag_nar_ingenting_ligner(katalog):
    assert lignende("RTX 5090", katalog.produkter) == []
