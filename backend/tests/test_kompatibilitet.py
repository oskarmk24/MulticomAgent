from kjopsveileder.katalog import DEMOKATALOG, JsonKatalog, Produkt
from kjopsveileder.kompatibilitet import sjekk_bygg

K = JsonKatalog(DEMOKATALOG)  # fixed made-up products, so the tests never depend on scraped data


def p(varenr: str) -> Produkt:
    produkt = K.hent(varenr)
    assert produkt is not None, varenr
    return produkt


def status(res, tittel: str) -> str:
    return next(pk.status for pk in res.punkter if pk.tittel == tittel)


def test_riktig_bygg_passer():
    res = sjekk_bygg([p("MC-CPU-008"), p("MC-MB-007"), p("DEMO-RAM-01"), p("DEMO-KJ-01")])
    assert status(res, "Prosessor og hovedkort") == "ok"
    assert status(res, "Minnetype") == "ok"
    assert status(res, "Kjøler og prosessor") == "ok"
    assert res.antall_feil == 0


def test_feil_sokkel_og_feil_minne():
    res = sjekk_bygg([p("MC-CPU-008"), p("MC-MB-001"), p("DEMO-RAM-02")])
    assert status(res, "Prosessor og hovedkort") == "feil"
    assert status(res, "Minnetype") == "feil"


def test_manglende_hoyde_gjettes_ikke():
    res = sjekk_bygg([p("MC-CPU-008"), p("DEMO-KJ-01")])
    assert status(res, "Kjølerhøyde") == "ikke_verifisert"


def test_ukjent_vare_og_dobbel_kategori_blir_ikke_verifisert():
    res = sjekk_bygg([p("MC-CPU-008"), p("MC-MB-007"), p("MC-MB-008")], ukjente=["Ukjent vifte"])
    assert status(res, "MSI PRO Z790-P WIFI Hovedkort") == "ikke_verifisert"
    assert status(res, "Ukjent vifte") == "ikke_verifisert"


def test_multicom_varenummer_uten_prefiks_finnes():
    assert K.hent("CPU-008") is not None  # multicom.no URLs carry the number without "MC-"
