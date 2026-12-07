"""The /chat contract, with a scripted model. Proves the wiring, not how a real model behaves."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kjopsveileder import api
from kjopsveileder.katalog import DEMOKATALOG, JsonKatalog
from kjopsveileder.kontrakt import ProduktkortBlokk
from kjopsveileder.sprakmodell import Tur, Verktoykall


class SkriptetModell:
    """Plays back one prepared turn per call and records what it was given."""

    navn = "skriptet"

    def __init__(self, turer: list[list]):
        self.turer = list(turer)
        self.kall: list[dict] = []

    async def tur(self, system, meldinger, verktoy):
        self.kall.append({"system": system, "meldinger": list(meldinger)})
        if not self.turer:
            raise AssertionError("Modellen ble kalt flere ganger enn skriptet")
        for del_ in self.turer.pop(0):
            yield del_


class IngenModell:
    navn = "ingen"

    async def tur(self, *_):
        raise AssertionError("Modellen skal ikke kalles her")
        yield  # pragma: no cover


@pytest.fixture
def klient():
    def lag(modell):
        api.app.dependency_overrides[api.sprakmodell] = lambda: modell
        api.app.dependency_overrides[api.katalog] = lambda: JsonKatalog(DEMOKATALOG)
        return TestClient(api.app)

    yield lag
    api.app.dependency_overrides.clear()


def hendelser(svar) -> list[dict]:
    assert svar.status_code == 200
    assert svar.headers["content-type"].startswith("text/event-stream")
    return [json.loads(linje[5:]) for linje in svar.text.split("\n\n") if linje.startswith("data:")]


def vare(varenr: str, navn: str = "") -> dict:
    return {"varenr": varenr, "navn": navn or varenr, "pris": 0}


def test_handlevogn_sjekkes_uten_modell_og_foreslar_riktig_hovedkort(klient):
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008"), vare("MC-MB-001"), vare("DEMO-RAM-01")]}
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": "Sjekk at delene passer sammen", "kontekst": kontekst}))

    sjekk = next(e["blokk"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "kompatibilitet")
    sokkel = next(p for p in sjekk["punkter"] if p["tittel"] == "Prosessor og hovedkort")
    assert sokkel["status"] == "feil"
    forslag = [e["blokk"]["vare"]["varenr"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "produktkort"]
    assert forslag and set(forslag) <= {"MC-MB-007", "MC-MB-008"}
    assert h[-1] == {"type": "ferdig"}


def test_produktside_apnes_uten_modell(klient):
    kontekst = {"inngang": "produkt", "produkt": vare("MC-CPU-008", "Intel Core i9-14900K Prosessor")}
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": None, "kontekst": kontekst}))
    assert [e["blokk"]["type"] for e in h if e["type"] == "blokk"] == ["tekst", "forslag"]


def test_onske_om_menneske_gir_kundeservice_uten_modell(klient):
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": "Kan jeg få snakke med et menneske?"}))
    assert h[0]["blokk"]["type"] == "kundeservice"


def test_produktkort_far_pris_fra_katalogen_ikke_fra_modellen(klient):
    modell = SkriptetModell([
        ["Her er ", "et hovedkort:", Tur("Her er et hovedkort:", [
            Verktoykall("1", "sok_produkter", {"kategori": "Hovedkort", "sokkel": "LGA 1700"}),
            Verktoykall("2", "vis_produkter", {"produkter": [{"varenr": "MC-MB-008", "begrunnelse": "Sokkel LGA 1700"}, {"varenr": "FINNES-IKKE"}]}),
        ])],
        ["Si fra om du vil sjekke mer.", Tur("Si fra om du vil sjekke mer.", [])],
    ])
    kontekst = {"inngang": "produkt", "produkt": vare("MC-CPU-008")}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hvilke hovedkort passer?", "kontekst": kontekst}))

    typer = [e["type"] if e["type"] != "blokk" else e["blokk"]["type"] for e in h]
    # Text arrives a sentence at a time, so count runs of text, not the pieces.
    sammenslatt = [t for i, t in enumerate(typer) if not (t == "tekst_delta" and i and typer[i - 1] == "tekst_delta")]
    assert sammenslatt == ["tekst_delta", "trinn", "produktkort", "tekst_delta", "ferdig"]
    kort = next(e["blokk"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "produktkort")
    assert kort["vare"]["pris"] == 2490 and kort["vare"]["lagerstatus"] == "På lager"

    # The model saw the product the customer is looking at, and the tool results.
    assert "MC-CPU-008" in modell.kall[0]["system"]
    verktoysvar = [m for m in modell.kall[1]["meldinger"] if m.rolle == "tool"]
    assert "FINNES-IKKE" in verktoysvar[1].tekst


def test_produktkort_sier_nar_pris_og_lager_ble_hentet():
    # Scraped data is a snapshot, so the card carries the day it was collected.
    skrapt = JsonKatalog(Path(__file__).parent / "fixtures" / "eval_katalog.json").hent("MC-MB-008")
    assert ProduktkortBlokk(vare=skrapt.som_vare()).model_dump()["vare"]["data_hentet"] == "2026-11-20"
    # The made-up demo products have no date, and their cards get none.
    oppdiktet = JsonKatalog(DEMOKATALOG).hent("MC-MB-008")
    assert ProduktkortBlokk(vare=oppdiktet.som_vare()).model_dump()["vare"]["data_hentet"] is None


def test_kompatibilitet_avgjores_av_regler(klient):
    modell = SkriptetModell([
        [Tur("", [Verktoykall("1", "sjekk_kompatibilitet", {"varenr": ["MC-CPU-008", "MC-MB-001"]})])],
        ["De passer ikke.", Tur("De passer ikke.", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer i9 med B650?"}))
    sjekk = next(e["blokk"] for e in h if e["type"] == "blokk")
    assert sjekk["type"] == "kompatibilitet"
    assert sjekk["punkter"][0]["status"] == "feil"


def test_historikk_starter_alltid_med_kunden(klient):
    modell = SkriptetModell([["Ok.", Tur("Ok.", [])]])
    historikk = [{"rolle": "veileder", "tekst": "Hei!"}, {"rolle": "kunde", "tekst": "Jeg har en i9"}, {"rolle": "veileder", "tekst": "Fint."}]
    hendelser(klient(modell).post("/chat", json={"melding": "Hva nå?", "historikk": historikk}))
    roller = [m.rolle for m in modell.kall[0]["meldinger"]]
    assert roller == ["user", "assistant", "user"]


def test_modellfeil_gir_hoflig_svar_og_ferdig(klient):
    class Krasj:
        navn = "krasj"

        async def tur(self, *_):
            raise RuntimeError("nede")
            yield  # pragma: no cover

    h = hendelser(klient(Krasj()).post("/chat", json={"melding": "Hei"}))
    assert h[-1] == {"type": "ferdig"}
    assert "noe gikk galt" in h[-2]["blokk"]["tekst"]
    # Marked, so the widget keeps it on screen but does not send it back as the adviser's answer.
    assert h[-2]["blokk"]["feil"] is True


# ---------- guards against a model that does not follow the rules ----------

def blokktyper(h: list[dict]) -> list[str]:
    return [e["blokk"]["type"] for e in h if e["type"] == "blokk"]


def synlig_tekst(h: list[dict]) -> str:
    return "".join(e["tekst"] for e in h if e["type"] == "tekst_delta")


def test_verktoykall_skrevet_som_tekst_skjules_og_utfores(klient):
    tekst = 'Her er en kjøler med riktig sokkel:\n\nvis_produkter(produkter=[{"varenr": "DEMO-KJ-01", "begrunnelse": "LGA 1700"}])'
    biter = [tekst[i : i + 7] for i in range(0, len(tekst), 7)]  # streamed in small pieces
    modell = SkriptetModell([[*biter, Tur(tekst, [])]])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hvilken kjøler?"}))

    assert "vis_produkter" not in synlig_tekst(h)
    assert "Her er en kjøler med riktig sokkel:" in synlig_tekst(h)
    assert blokktyper(h) == ["produktkort"]
    assert len(modell.kall) == 1  # no extra round for a model that cannot call tools


def test_sporsmal_om_passform_sjekkes_med_regler_for_modellen_svarer(klient):
    modell = SkriptetModell([["Nei, se sjekken.", Tur("Nei, se sjekken.", [])]])
    kontekst = {"inngang": "produkt", "produkt": vare("MC-CPU-008"), "handlevogn": [vare("MC-MB-001")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer den med handlevogna mi?", "kontekst": kontekst}))

    assert blokktyper(h)[0] == "kompatibilitet"
    assert "Prosessoren bruker LGA 1700" in modell.kall[0]["system"]


def test_pastand_om_passform_uten_sjekk_far_sjekken_lagt_til(klient):
    modell = SkriptetModell([["Begge kjølerne er kompatible med hovedkortet ditt.", Tur("Begge kjølerne er kompatible med hovedkortet ditt.", [])]])
    kontekst = {"inngang": "produkt", "produkt": vare("MC-CPU-008"), "handlevogn": [vare("MC-MB-001"), vare("DEMO-KJ-01")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hvilken kjøler bør jeg velge?", "kontekst": kontekst}))

    sjekk = next(e["blokk"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "kompatibilitet")
    assert any(p["status"] == "feil" for p in sjekk["punkter"])


def test_samme_sjekk_vises_bare_en_gang(klient):
    modell = SkriptetModell([
        [Tur("", [Verktoykall("1", "sjekk_kompatibilitet", {"varenr": ["MC-CPU-008", "MC-MB-001"]})])],
        ["De passer ikke.", Tur("De passer ikke.", [])],
    ])
    kontekst = {"inngang": "produkt", "produkt": vare("MC-CPU-008"), "handlevogn": [vare("MC-MB-001")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer de?", "kontekst": kontekst}))
    assert blokktyper(h).count("kompatibilitet") == 1


def test_tekst_som_gjentar_forrige_runde_vises_bare_en_gang(klient):
    modell = SkriptetModell([
        ["Ja, jeg fant ", "et hovedkort.\n\n", Tur("Ja, jeg fant et hovedkort.\n\n", [Verktoykall("1", "vis_produkter", {"produkter": [{"varenr": "MC-MB-007"}]})])],
        ["Ja, jeg fant et hoved", "kort.", Tur("Ja, jeg fant et hovedkort.", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer de?"}))
    assert synlig_tekst(h).count("Ja, jeg fant et hovedkort.") == 1


def test_ny_tekst_etter_en_gjentakelse_vises(klient):
    modell = SkriptetModell([
        ["Ja, jeg fant et hovedkort.", Tur("Ja, jeg fant et hovedkort.", [Verktoykall("1", "vis_produkter", {"produkter": [{"varenr": "MC-MB-007"}]})])],
        ["Ja, jeg fant et hovedkort. ", "Vil du se kjølere?", Tur("Ja, jeg fant et hovedkort. Vil du se kjølere?", [])],
    ])
    tekst = synlig_tekst(hendelser(klient(modell).post("/chat", json={"melding": "Passer de?"})))
    assert tekst.count("Ja, jeg fant et hovedkort.") == 1
    assert tekst.endswith("Vil du se kjølere?")


def test_modellens_sjekk_av_to_kjolere_sjekker_begge_og_spor_ikke_om_hovedkort(klient):
    modell = SkriptetModell([
        [Tur("", [Verktoykall("1", "sjekk_kompatibilitet", {"varenr": ["MC-CPU-008", "DEMO-KJ-01", "DEMO-KJ-02"]})])],
        ["Begge passer.", Tur("Begge passer.", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hvilken kjøler passer til i9?"}))
    sjekk = next(e["blokk"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "kompatibilitet")
    titler = [p["tittel"] for p in sjekk["punkter"]]
    assert "Demo Tower 140 luftkjøler: Kjøler og prosessor" in titler
    assert "Demo Loop 360 vannkjøling: Kjøler og prosessor" in titler
    assert not any("Prosessor og hovedkort" in t for t in titler)


def test_nesten_lik_setning_i_neste_runde_vises_ikke(klient):
    forste = "Ja, jeg fant en Noctua-kjøler med god kjøleevne til prosessoren din. "
    andre = "Ja, jeg fant to Noctua-kjølere med god kjøleevne til prosessoren din. Den ene er bekreftet."
    modell = SkriptetModell([
        [forste, Tur(forste, [Verktoykall("1", "vis_produkter", {"produkter": [{"varenr": "DEMO-KJ-01"}]})])],
        [andre[:20], andre[20:], Tur(andre, [])],
    ])
    tekst = synlig_tekst(hendelser(klient(modell).post("/chat", json={"melding": "Noctua?"})))
    assert tekst.count("Ja, jeg fant") == 1
    assert "Den ene er bekreftet." in tekst
    assert "6.0GHz" not in tekst  # sanity: nothing invented


def test_desimaltall_deler_ikke_setninger(klient):
    tekst_inn = "Den går opp til 6.0GHz. Den er rask."
    modell = SkriptetModell([[tekst_inn[:18], tekst_inn[18:], Tur(tekst_inn, [])]])
    assert synlig_tekst(hendelser(klient(modell).post("/chat", json={"melding": "Hei"}))) == tekst_inn


def produktkort(h: list[dict]) -> list[str]:
    return [e["blokk"]["vare"]["varenr"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "produktkort"]


def test_sok_uten_vis_produkter_viser_beste_treff_per_sok(klient):
    # Gemma searched for every missing part, wrote about them, and never showed a product.
    modell = SkriptetModell([
        [Tur("", [
            Verktoykall("1", "sok_produkter", {"kategori": "Hovedkort", "sokkel": "LGA 1700"}),
            Verktoykall("2", "sok_produkter", {"kategori": "RAM"}),
            Verktoykall("3", "sok_produkter", {"kategori": "RAM"}),
        ])],
        ["Du mangler hovedkort og minne.", Tur("Du mangler hovedkort og minne.", [])],
    ])
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hva mangler i kurven min?", "kontekst": kontekst}))

    kort = produktkort(h)
    assert len(kort) == 2
    assert kort[0] in {"MC-MB-007", "MC-MB-008"}
    assert kort[1].startswith("DEMO-RAM")
    assert "MC-CPU-008" not in kort  # already in the cart
    assert [e["tekst"] for e in h if e["type"] == "trinn"].count("Søker etter RAM") == 1


def test_navnesok_gir_ikke_produktkort(klient):
    # Looking up a product the customer named, to ask which one they mean, is not a recommendation.
    modell = SkriptetModell([
        [Tur("", [Verktoykall("1", "sok_produkter", {"tekst": "Z790", "kategori": "Hovedkort"})])],
        ["Mener du ASUS eller MSI?", Tur("Mener du ASUS eller MSI?", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer Z790 med i9?"}))
    assert produktkort(h) == []


def test_sjekk_uten_regler_viser_ingen_tom_boks_og_sier_fra_til_modellen(klient):
    # No rule links a CPU and memory that fits it, so there is nothing to show and nothing that "passer".
    modell = SkriptetModell([
        [Tur("", [Verktoykall("1", "sjekk_kompatibilitet", {"varenr": ["MC-CPU-008", "DEMO-RAM-01"]})])],
        ["Jeg kunne ikke sjekke dem mot hverandre.", Tur("Jeg kunne ikke sjekke dem mot hverandre.", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hva mer trenger jeg?"}))

    assert all(b["punkter"] for b in (e["blokk"] for e in h if e["type"] == "blokk") if b["type"] == "kompatibilitet")
    verktoysvar = next(m for m in modell.kall[1]["meldinger"] if m.rolle == "tool").tekst
    assert "ikke si at" in verktoysvar.lower()


def test_tekstsok_uten_navnetreff_gir_ikke_produktkort(klient):
    # "PSU 1000W" ranked an 850 W unit first; a card for it would look like the answer.
    modell = SkriptetModell([
        [Tur("", [Verktoykall("1", "sok_produkter", {"kategori": "Kjøler", "tekst": "Noctua"})])],
        ["Du trenger en kjøler.", Tur("Du trenger en kjøler.", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hva mangler?"}))
    assert produktkort(h) == []


# ---------- the products the question is about (user test, finding 3) ----------

def sjekkene(h: list[dict]) -> list[dict]:
    return [e["blokk"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "kompatibilitet"]


def test_sporsmal_om_andre_produkter_sjekker_dem_og_ikke_handlevogna(klient):
    # The cart holds parts that fit; the question is about two others. The old flow checked the cart and showed "passer".
    modell = SkriptetModell([["Ja, se sjekken.", Tur("Ja, se sjekken.", [])]])
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008"), vare("MC-MB-008")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer Ryzen 7 7800X3D med ASUS TUF GAMING B650-PLUS?", "kontekst": kontekst}))

    [sjekk] = sjekkene(h)
    assert sjekk["tittel"] == "2 varer sjekket: AMD Ryzen 7 7800X3D og ASUS TUF GAMING B650-PLUS"
    assert next(p for p in sjekk["punkter"] if p["tittel"] == "Prosessor og hovedkort")["status"] == "ok"
    assert "MC-CPU-002" in modell.kall[0]["system"] and "produktene kunden spurte om" in modell.kall[0]["system"]


def test_produkt_som_ikke_finnes_gir_ingen_sjekk_og_ingen_modell(klient):
    # Test person 3 asked about an "i7 4900"; the search gave the i9-14900K and the answer was "passer".
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-002"), vare("MC-MB-001")]}
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": "Passer i7 4900 med hovedkortet mitt?", "kontekst": kontekst}))

    assert sjekkene(h) == []
    tekst = next(e["blokk"]["tekst"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "tekst")
    assert "finner ikke «i7 4900»" in tekst and "ikke sjekket" in tekst
    assert "passer." not in tekst.lower().replace("om den passer", "")
    kort = produktkort(h)
    assert "MC-CPU-008" in kort  # the nearest hit is offered as a question, not checked
    assert not set(kort) & {"MC-CPU-002", "MC-MB-001"}
    assert h[-1] == {"type": "ferdig"}


def test_to_produkter_som_ikke_finnes_med_full_handlevogn(klient):
    # Test person 2: an AMD CPU and an Intel board, neither in the data, and the cart check said "passer".
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008"), vare("MC-MB-008")]}
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": "Passer Ryzen 5 5600X med ROG Strix Z690?", "kontekst": kontekst}))

    assert sjekkene(h) == []
    tekst = next(e["blokk"]["tekst"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "tekst")
    assert "«Ryzen 5 5600X» og «ROG Strix Z690»" in tekst


def test_ett_nevnt_produkt_sjekkes_mot_handlevogna_i_stedet_for_delen_det_erstatter(klient):
    modell = SkriptetModell([["Ja.", Tur("Ja.", [])]])
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008"), vare("MC-MB-001")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer Ryzen 7 7800X3D med hovedkortet mitt?", "kontekst": kontekst}))

    [sjekk] = sjekkene(h)
    assert sjekk["tittel"] == "2 varer sjekket: AMD Ryzen 7 7800X3D og ASUS TUF GAMING B650-PLUS"
    assert next(p for p in sjekk["punkter"] if p["tittel"] == "Prosessor og hovedkort")["status"] == "ok"


def test_flertydig_navn_sjekker_ingenting_og_modellen_spor(klient):
    modell = SkriptetModell([["Hvilken Z790 mener du?", Tur("Hvilken Z790 mener du?", [])]])
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-002"), vare("MC-MB-001")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer Z790 med i9-14900K?", "kontekst": kontekst}))

    assert sjekkene(h) == []
    assert "«Z790» passer med 2 produkter" in modell.kall[0]["system"]
    assert blokktyper(h) == []


def test_flertydig_navn_og_pastand_uten_sjekk_far_en_merknad(klient):
    modell = SkriptetModell([["Ja, den passer fint.", Tur("Ja, den passer fint.", [])]])
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-002"), vare("MC-MB-001")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer Z790 med i9-14900K?", "kontekst": kontekst}))

    assert sjekkene(h) == []
    assert any("Ingenting er sjekket" in e["blokk"]["tekst"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "tekst")


def test_sporsmal_uten_produktnavn_sjekker_fortsatt_handlevogna(klient):
    modell = SkriptetModell([["Nei.", Tur("Nei.", [])]])
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008"), vare("MC-MB-001"), vare("DEMO-RAM-01")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer delene mine sammen?", "kontekst": kontekst}))
    [sjekk] = sjekkene(h)
    assert sjekk["tittel"] == "3 varer sjekket: Intel Core i9-14900K Prosessor, ASUS TUF GAMING B650-PLUS og Demo FURY 32GB DDR5"


# ---------- the model's text may not contradict the rules (report 6.3, first improvement) ----------

from kjopsveileder.agent import er_pastand_om_passform  # noqa: E402


@pytest.mark.parametrize("setning", [
    "Ja, de passer sammen.",
    "Det ser ut som at du har valgt to deler som passer perfekt sammen!",
    "Begge disse modellene er kompatible med CPU-en din.",
    "De fleste skjermkort passer så lenge hovedkortet har PCIe-spor.",  # user test, finding 4
    "Kjøleren passer med hovedkortet ditt.",
])
def test_pastander_om_passform(setning):
    assert er_pastand_om_passform(setning)


@pytest.mark.parametrize("setning", [
    "Dessverre passer disse delene ikke sammen.",
    "Prosessoren og hovedkortet er inkompatible.",
    "Jeg har funnet tre prosessorer som passer godt inn i prisklassen.",
    "Begge er kraftige prosessorer som passer godt til ulike oppgaver.",
    "Jeg kan ikke bekrefte at kjøleren passer.",
    "Hvilken Z790 mener du?",
])
def test_ikke_pastander_om_passform(setning):
    assert not er_pastand_om_passform(setning)


def test_pastand_som_motsier_sjekken_vises_ikke(klient):
    # The scripted worst case: "Ja, de passer sammen." right under a checklist that says no.
    modell = SkriptetModell([["Ja, de passer sammen. ", "Si fra om du vil ha hjelp.", Tur("Ja, de passer sammen. Si fra om du vil ha hjelp.", [])]])
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008"), vare("MC-MB-001")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer delene mine sammen?", "kontekst": kontekst}))

    assert "passer sammen" not in synlig_tekst(h)
    assert "Si fra om du vil ha hjelp." in synlig_tekst(h)
    tekster = [e["blokk"]["tekst"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "tekst"]
    assert any("passer ikke med prosessoren" in t for t in tekster)  # the code says it
    assert not any("fant ikke et godt svar" in t for t in tekster)


def test_pastand_som_sjekken_stotter_vises(klient):
    modell = SkriptetModell([["Ja, de passer sammen.", Tur("Ja, de passer sammen.", [])]])
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008"), vare("MC-MB-007")]}
    h = hendelser(klient(modell).post("/chat", json={"melding": "Passer delene mine sammen?", "kontekst": kontekst}))
    assert "Ja, de passer sammen." in synlig_tekst(h)


def test_pastand_for_sjekken_holdes_tilbake_til_sjekken_er_ferdig(klient):
    # The model claims fit and calls the check in the same turn; the check says no.
    modell = SkriptetModell([
        ["Ja, de passer. ", Tur("Ja, de passer. ", [Verktoykall("1", "sjekk_kompatibilitet", {"varenr": ["MC-CPU-008", "MC-MB-001"]})])],
        ["Se sjekken.", Tur("Se sjekken.", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hei"}))
    assert "Ja, de passer." not in synlig_tekst(h)
    assert "Se sjekken." in synlig_tekst(h)


def test_pastand_slippes_etter_sjekken_nar_den_stemmer(klient):
    modell = SkriptetModell([
        ["Ja, de passer sammen. ", Tur("Ja, de passer sammen. ", [Verktoykall("1", "sjekk_kompatibilitet", {"varenr": ["MC-CPU-008", "MC-MB-007"]})])],
        ["Se sjekken.", Tur("Se sjekken.", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hei"}))
    typer = [e["type"] if e["type"] != "blokk" else e["blokk"]["type"] for e in h]
    assert "Ja, de passer sammen." in synlig_tekst(h)
    assert typer.index("kompatibilitet") < typer.index("tekst_delta")  # held until the check was shown


def test_pastand_uten_regel_vises_ikke_og_kunden_far_vite_hvorfor(klient):
    # User test, finding 4: the model's own judgement where no rule exists.
    tekst = "De fleste skjermkort passer så lenge hovedkortet har PCIe-spor."
    h = hendelser(klient(SkriptetModell([[tekst, Tur(tekst, [])]])).post("/chat", json={"melding": "Passer et skjermkort?"}))
    assert "skjermkort passer" not in synlig_tekst(h)
    assert any("har reglene våre ikke sjekket" in e["blokk"]["tekst"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "tekst")


def test_pastand_nar_sjekken_bare_er_usikker_vises_ikke(klient):
    modell = SkriptetModell([
        [Tur("", [Verktoykall("1", "sjekk_kompatibilitet", {"varenr": ["MC-CPU-008", "UKJENT-1"]})])],
        ["Ja, de passer sammen.", Tur("Ja, de passer sammen.", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hei"}))
    assert "passer sammen." not in synlig_tekst(h)
    assert any("kunne ikke bekrefte" in e["blokk"]["tekst"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "tekst")


def test_passer_om_budsjett_og_bruk_vises_uten_sjekk(klient):
    tekst = "Jeg har funnet tre prosessorer som passer godt inn i prisklassen."
    h = hendelser(klient(SkriptetModell([[tekst, Tur(tekst, [])]])).post("/chat", json={"melding": "Hva får jeg for 3000 kr?"}))
    assert tekst in synlig_tekst(h)


# ---------- "Bytt ut": a part that fits replaces the one in the cart that does not ----------

def test_hovedkort_som_passer_tilbys_som_erstatning_for_det_i_handlevogna(klient):
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008"), vare("MC-MB-001")]}
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": "Sjekk at delene passer sammen", "kontekst": kontekst}))
    kort = [e["blokk"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "produktkort"]
    assert kort and all(k["erstatter"] == "MC-MB-001" for k in kort)
    assert any("Bytt det ut" in e["blokk"]["tekst"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "tekst")


def test_hovedkort_som_ikke_ligger_i_handlevogna_erstattes_ikke(klient):
    # The customer asks about a board on its own: there is nothing in the cart to swap.
    modell = SkriptetModell([
        [Tur("", [Verktoykall("1", "sjekk_kompatibilitet", {"varenr": ["MC-CPU-008", "MC-MB-001"]})])],
        ["Se over.", Tur("Se over.", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hei"}))
    kort = [e["blokk"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "produktkort"]
    assert kort and all("erstatter" not in k for k in kort)
    assert any("Disse hovedkortene har riktig sokkel" in e["blokk"]["tekst"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "tekst")


def kortblokker(h: list[dict]) -> list[dict]:
    return [e["blokk"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "produktkort"]


def tekstblokker(h: list[dict]) -> str:
    return "\n".join(e["blokk"]["tekst"] for e in h if e["type"] == "blokk" and e["blokk"]["type"] == "tekst")


def test_minne_av_feil_type_tilbys_byttet_ut(klient):
    # LGA 1700 CPU and board fit; the board takes DDR5, the kit in the cart is DDR4.
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008"), vare("MC-MB-008"), vare("DEMO-RAM-02")]}
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": "Sjekk at delene passer sammen", "kontekst": kontekst}))
    kort = kortblokker(h)
    assert [k["vare"]["varenr"] for k in kort] == ["DEMO-RAM-01"]
    assert kort[0]["erstatter"] == "DEMO-RAM-02" and kort[0]["begrunnelse"] == "DDR5, 32 GB"
    assert "passer ikke med hovedkortet. Bytt det ut med DDR5-minne" in tekstblokker(h)


def test_hovedkortet_byttes_for_minnet_nar_begge_er_feil(klient):
    # Wrong socket and wrong memory type: which memory fits depends on the new board, so the board comes first.
    kontekst = {"inngang": "handlevogn", "handlevogn": [vare("MC-CPU-008"), vare("MC-MB-001"), vare("DEMO-RAM-02")]}
    h = hendelser(klient(IngenModell()).post("/chat", json={"melding": "Sjekk at delene passer sammen", "kontekst": kontekst}))
    kort = kortblokker(h)
    assert kort and all(k["erstatter"] == "MC-MB-001" for k in kort)
    assert all(k["vare"]["kategori"] == "Hovedkort" for k in kort)


def test_minne_som_ikke_ligger_i_handlevogna_erstattes_ikke(klient):
    modell = SkriptetModell([
        [Tur("", [Verktoykall("1", "sjekk_kompatibilitet", {"varenr": ["MC-MB-008", "DEMO-RAM-02"]})])],
        ["Se over.", Tur("Se over.", [])],
    ])
    h = hendelser(klient(modell).post("/chat", json={"melding": "Hei"}))
    kort = kortblokker(h)
    assert [k["vare"]["varenr"] for k in kort] == ["DEMO-RAM-01"] and "erstatter" not in kort[0]
    assert "Disse minnesettene er DDR5 og passer" in tekstblokker(h)
