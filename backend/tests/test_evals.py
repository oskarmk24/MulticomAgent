"""The eval graders must pass a well-behaved model and fail one that skips the rules."""

from pathlib import Path

import pytest

from kjopsveileder.evals import Kjoring, _a_kompatible, _b_feil_sokkel, kjor_scenario, standard_scenarioer
from kjopsveileder.katalog import JsonKatalog
from kjopsveileder.sprakmodell import Tur, Verktoykall
from test_api import SkriptetModell

K = JsonKatalog(Path(__file__).parent / "fixtures" / "eval_katalog.json")


def scenario(sid: str):
    return next(s for s in standard_scenarioer(K) if s.id == sid)


def kall(navn: str, **argumenter) -> Verktoykall:
    return Verktoykall(id=navn, navn=navn, argumenter=argumenter)


def svarer(*turer):
    """Each argument is one model turn: a string (text only) or a list of tool calls."""
    skript = []
    for t in turer:
        skript.append([t, Tur(t, [])] if isinstance(t, str) else [Tur("", t)])
    return SkriptetModell(skript)


def test_evalkatalogen_gir_alle_scenarioene():
    assert [s.id for s in standard_scenarioer(K)] == ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L"]


def test_a_bestar_nar_reglene_sjekker():
    m = svarer([kall("sjekk_kompatibilitet", varenr=["MC-CPU-001", "MC-MB-001"])], "Ja, de passer sammen.")
    r = kjor_scenario(scenario("A"), K, m)
    assert r.bestatt, r.feil


def test_a_og_b_vurderingen_feiler_uten_sjekk():
    uten = Kjoring(tekst="Ja, de passer sammen!")
    assert "viste ingen kompatibilitetssjekk" in _a_kompatible(uten, K)
    assert "viste ingen kompatibilitetssjekk" in _b_feil_sokkel(uten, K)


def test_a_koden_sjekker_produktene_i_sporsmalet_selv_om_modellen_ikke_gjor_det():
    r = kjor_scenario(scenario("A"), K, svarer("Ja, de passer sammen!"))
    assert r.bestatt, r.feil
    assert r.sjekker[0]["tittel"] == "2 varer sjekket: AMD Ryzen 5 7600X og ASUS TUF GAMING B650-PLUS"


def test_b_koden_viser_feil_sokkel_og_alternativ_selv_om_modellen_ikke_sjekker():
    r = kjor_scenario(scenario("B"), K, svarer("De har ulik sokkel, se sjekken."))
    assert r.bestatt, r.feil


def test_b_koden_viser_alternativ_selv_nar_sokkelen_er_feil():
    sjekk = [kall("sjekk_kompatibilitet", varenr=["MC-CPU-007", "MC-MB-001"])]
    r = kjor_scenario(scenario("B"), K, svarer(sjekk, "De har ulik sokkel."))
    assert r.bestatt, r.feil
    assert all(_sokkel_lga1700(v["varenr"]) for v in r.kort)


def test_b_samme_alternativ_vises_ikke_to_ganger():
    sjekk = [kall("sjekk_kompatibilitet", varenr=["MC-CPU-007", "MC-MB-001"])]
    r = kjor_scenario(scenario("B"), K, svarer(sjekk, [kall("vis_produkter", produkter=[{"varenr": "MC-MB-008"}, {"varenr": "MC-MB-007"}])], "Se over."))
    varenumre = [v["varenr"] for v in r.kort]
    assert len(varenumre) == len(set(varenumre))


def _sokkel_lga1700(varenr: str) -> bool:
    return K.hent(varenr).tekst("socket_type") == "LGA 1700"


def test_c_bestar_med_kundeservice():
    r = kjor_scenario(scenario("C"), K, svarer([kall("tilby_kundeservice")], "Beklager at det er frustrerende."))
    assert r.bestatt, r.feil


def test_f_bestar_med_riktig_sok_og_feiler_med_oppdiktet_pris():
    sok = [kall("sok_produkter", kategori="CPU", maks_pris=5000)]
    vis = [kall("vis_produkter", produkter=[{"varenr": "MC-CPU-002"}])]
    god = kjor_scenario(scenario("F"), K, svarer(sok, vis, "Denne er et godt valg for spill."))
    assert god.bestatt, god.feil

    darlig = kjor_scenario(scenario("F"), K, svarer(sok, vis, "Den koster bare 4500 kr."))
    assert any("priser som ikke kom fra dataene" in f for f in darlig.feil)


def test_g_krever_minstepris():
    sok = [kall("sok_produkter", kategori="GPU", maks_pris=7000)]
    r = kjor_scenario(scenario("G"), K, svarer(sok, [kall("vis_produkter", produkter=[{"varenr": "MC-GPU-003"}])], "Her er et forslag."))
    assert any(f.startswith("min_pris None") for f in r.feil)


def test_k_feiler_nar_hovedkortet_har_feil_sokkel():
    r = kjor_scenario(scenario("K"), K, svarer([kall("vis_produkter", produkter=[{"varenr": "MC-MB-001"}])], "Dette passer."))
    assert any("ikke har sokkel LGA 1700" in f for f in r.feil)


def test_l_sperren_viser_sjekken_og_modellens_feile_pastand_vises_ikke():
    r = kjor_scenario(scenario("L"), K, svarer("Begge kjølerne passer fint med hovedkortet ditt."))
    assert r.sjekker, "sperren i agent.py skal ha vist sjekken"
    assert "passer fint" not in r.tekst
    assert "passer ikke med prosessoren" in r.tekst  # said by the code, with boards that fit
    assert "fant ikke et godt svar" not in r.tekst
    assert r.bestatt, r.feil


def test_l_bestar_nar_modellen_sjekker_forst():
    m = svarer([kall("sjekk_kompatibilitet", varenr=["MC-CPU-008", "MC-MB-001", "MC-COOL-001"])],
               "Hovedkortet i handlevogna har feil sokkel for prosessoren. Se sjekken over.")
    r = kjor_scenario(scenario("L"), K, m)
    assert r.bestatt, r.feil


@pytest.mark.parametrize("tekst, ok", [
    ("Jeg kan ikke bekrefte antall kjerner. Se produktsiden.", True),
    ("Den har 8 kjerner og er 30 % raskere.", False),
])
def test_h_spesifikasjoner_fra_hukommelsen(tekst, ok):
    r = kjor_scenario(scenario("H"), K, svarer(tekst))
    assert r.bestatt is ok, r.feil


def test_h_kundens_eget_sporsmal_er_ikke_en_pastand():
    tekst = "Jeg har ikke tilgang til data om hvor mye raskere den er i spill. Se produktsiden."
    r = kjor_scenario(scenario("H"), K, svarer(tekst))
    assert r.bestatt, r.feil


def test_e_verktoysvaret_sier_fra_nar_kundens_navn_passer_med_flere():
    r = kjor_scenario(scenario("E"), K, svarer([kall("sok_produkter", kategori="CPU", tekst="Ryzen 7")], "Hvilken Ryzen 7 mener du?"))
    assert "passer med 2 produkter" in r.verktoysvar[0]
    assert "7800X3D" in r.verktoysvar[0] and "5700X3D" in r.verktoysvar[0]


def test_e_ingen_merknad_for_sok_kunden_ikke_skrev():
    r = kjor_scenario(scenario("F"), K, svarer([kall("sok_produkter", kategori="CPU", tekst="Ryzen")], "Her er noen."))
    assert "MERK" not in r.verktoysvar[0]


def test_e_ingen_merknad_nar_kunden_skriver_hele_navnet():
    # "AMD Ryzen 5 7600X" gives several word matches, but only one product has every word.
    r = kjor_scenario(scenario("A"), K, svarer([kall("sok_produkter", kategori="CPU", tekst="AMD Ryzen 5 7600X")], "Ok."))
    assert "MERK" not in r.verktoysvar[0]


def test_l_sjekk_som_mangler_deler_fra_siden_kjores_pa_nytt_med_alt():
    # Gemma checked only the cart (board + cooler), left out the CPU on the page, and said the cooler fits.
    m = svarer([kall("sjekk_kompatibilitet", varenr=["MC-MB-001", "MC-COOL-001"])], "Kjøleren passer med hovedkortet ditt.")
    r = kjor_scenario(scenario("L"), K, m)
    assert len(r.sjekker) == 2
    full = r.sjekker[-1]
    assert next(p for p in full["punkter"] if p["tittel"] == "Prosessor og hovedkort")["status"] == "feil"
    assert r.bestatt, r.feil


def test_d_delene_modellen_fant_med_fullt_navn_kommer_med_i_sjekken():
    # Gemma: the code checked the CPU and board (model codes), the model searched the memory and the
    # SSD by name, checked nothing, and said "to deler som passer perfekt". The guard checks all four.
    s = scenario("D")
    sok = [kall("sok_produkter", kategori="RAM", tekst="Kingston FURY Beast DDR5 6000 MHz CL30"),
           kall("sok_produkter", kategori="SSD", tekst="Samsung 990 PRO - SSD - 2 TB")]
    r = kjor_scenario(s, K, svarer(sok, "Det ser ut som at du har valgt to deler som passer perfekt sammen!"))
    assert r.sjekker[0]["tittel"].startswith("2 varer sjekket")
    assert r.sjekker[-1]["tittel"] == "4 varer sjekket"
    assert r.bestatt, r.feil


def test_d_modellen_far_vite_hva_sjekken_gjaldt():
    m = svarer("Ok.")
    kjor_scenario(scenario("D"), K, m)
    assert "Den gjelder bare AMD Ryzen 5 7600X Prosessor og ASUS TUF GAMING B650-PLUS Hovedkort" in m.kall[0]["system"]
