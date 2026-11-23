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


def test_ukjent_vare_blir_ikke_verifisert():
    res = sjekk_bygg([p("MC-CPU-008"), p("MC-MB-007")], ukjente=["Ukjent vifte"])
    assert status(res, "Ukjent vifte") == "ikke_verifisert"


def test_to_hovedkort_er_alternativer_og_sjekkes_hver_for_seg():
    res = sjekk_bygg([p("MC-CPU-008"), p("MC-MB-001"), p("MC-MB-007")])
    assert status(res, "ASUS TUF GAMING B650-PLUS: Prosessor og hovedkort") == "feil"
    assert status(res, "ASUS TUF GAMING Z790-PLUS: Prosessor og hovedkort") == "ok"
    assert len(res.sjekket) == 3


def test_to_kjolere_sjekkes_hver_for_seg_mot_prosessoren():
    # "Which cooler fits this CPU?": both coolers are checked, and no motherboard is asked for.
    res = sjekk_bygg([p("MC-CPU-008"), p("DEMO-KJ-01"), p("DEMO-KJ-02")], hele_bygget=False)
    titler = [pk.tittel for pk in res.punkter]
    assert status(res, "Demo Tower 140 luftkjøler: Kjøler og prosessor") == "ok"
    assert status(res, "Demo Loop 360 vannkjøling: Kjøler og prosessor") == "ok"
    assert status(res, "Demo Tower 140 luftkjøler: Kjølerhøyde") == "ikke_verifisert"
    assert not any("Prosessor og hovedkort" in t for t in titler)


def test_hele_bygget_sier_fra_om_manglende_hovedkort():
    assert status(sjekk_bygg([p("MC-CPU-008"), p("DEMO-KJ-01")]), "Prosessor og hovedkort") == "ikke_verifisert"


def test_multicom_varenummer_uten_prefiks_finnes():
    assert K.hent("CPU-008") is not None  # multicom.no URLs carry the number without "MC-"
