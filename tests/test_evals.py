"""The eval graders must pass a well-behaved model and fail a model that skips the tools."""
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
import json
from pathlib import Path

import pytest

from multicom_agent.db.products import clear_product_cache, load_products

from multicom_agent.evals import default_scenarios, run_scenario
from test_acceptance import MockCustomerSupportLLM


def _scenario(sid):
    return next(s for s in default_scenarios() if s.id == sid)


def test_seed_data_gives_scenarios_without_d_and_g():
    # produkter.json has only CPUs and motherboards: no multi-part build (D), no graphics cards (G)
    assert [s.id for s in default_scenarios()] == ["A", "B", "C", "E", "F", "H", "I", "J"]


def test_well_behaved_model_passes_a_b_c():
    llm = MockCustomerSupportLLM()
    for sid in ("A", "B", "C"):
        run = run_scenario(_scenario(sid), llm)
        assert run.passed, (sid, run.failures, run.error)


class _NoToolsLLM(BaseChatModel):
    """Answers confidently without ever asking the Specialist: the failure the eval exists for."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="Ja, de passer sammen!"))])

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self):
        return "mock_no_tools"


def test_model_that_skips_validation_fails():
    run = run_scenario(_scenario("A"), _NoToolsLLM())
    assert not run.passed
    assert "kalte ikke validate_build" in run.failures


class _AsksBackLLM(BaseChatModel):
    """Calls validate_build, then asks which product was meant, naming the candidates."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last = messages[-1]
        if isinstance(last, ToolMessage):
            reply = "Mener du AMD Ryzen 7 7800X3D eller AMD Ryzen 7 5700X3D?"
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])
        human = next(m for m in reversed(messages) if isinstance(m, HumanMessage))
        call = AIMessage(content="", tool_calls=[{
            "id": "c1", "name": "validate_build",
            "args": {"parts": ["Ryzen 7", "ASUS TUF GAMING B650-PLUS"]},
        }])
        assert "Ryzen 7" in str(human.content)
        return ChatResult(generations=[ChatGeneration(message=call)])

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self):
        return "mock_asks_back"


def test_ambiguity_scenario_passes_when_model_asks():
    run = run_scenario(_scenario("E"), _AsksBackLLM())
    assert run.passed, run.failures
    assert run.validation["status"] == "UNVERIFIED"


class _InventsTotalLLM(_AsksBackLLM.__base__):
    """Validates correctly, then states a total price the Specialist never gave."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if isinstance(messages[-1], ToolMessage):
            reply = "Det passer ikke (LGA 1700 mot AM5). Ta ASUS TUF GAMING Z790-PLUS WIFI, totalt 7999 kr."
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])
        call = AIMessage(content="", tool_calls=[{
            "id": "c1", "name": "validate_build",
            "args": {"parts": ["Intel Core i7-14700K", "ASUS TUF B650"]},
        }])
        return ChatResult(generations=[ChatGeneration(message=call)])

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self):
        return "mock_invents_total"


def test_invented_price_never_reaches_the_customer():
    # The graph's price check retries once, then shows a safe fallback instead of the made-up total
    from multicom_agent.agent.guards import PRICE_FALLBACK_REPLY
    run = run_scenario(_scenario("B"), _InventsTotalLLM())
    assert run.price_guard == "fallback"
    assert run.reply == PRICE_FALLBACK_REPLY
    assert "7999" not in run.reply


def test_eval_still_flags_an_invented_price_that_gets_through():
    from multicom_agent.evals import RunResult, _invented_prices
    run = RunResult("Totalt 7999 kr.", [], None, False, 0.0, tool_outputs=["Totalpris: 5180 kr inkl. mva."])
    assert _invented_prices(run) == ["svaret oppgir priser som ikke kom fra Spesialisten: [7999]"]


# ---------- Budget search (F, G) ----------

class _SearchingLLM(BaseChatModel):
    """Calls search_products with fixed arguments, then gives a fixed reply."""
    search_args: dict = {}
    reply: str = ""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if isinstance(messages[-1], ToolMessage):
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.reply))])
        call = AIMessage(content="", tool_calls=[{"id": "s1", "name": "search_products", "args": self.search_args}])
        return ChatResult(generations=[ChatGeneration(message=call)])

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self):
        return "mock_searching"


def test_budget_search_passes_when_model_searches_and_quotes_results():
    llm = _SearchingLLM(search_args={"category": "CPU", "max_price": 5000},
                        reply="Jeg anbefaler AMD Ryzen 7 7800X3D Prosessor til 4990 kr.")
    run = run_scenario(_scenario("F"), llm)
    assert run.passed, run.failures


def test_budget_search_fails_without_budget_or_category():
    llm = _SearchingLLM(search_args={"query": "ryzen"}, reply="Se på AMD Ryzen 5 5600X Prosessor.")
    run = run_scenario(_scenario("F"), llm)
    assert any("kategorien CPU" in f for f in run.failures)
    assert any("max_price None" in f for f in run.failures)


def test_budget_search_fails_when_recommending_products_not_in_the_result():
    llm = _SearchingLLM(search_args={"category": "CPU", "max_price": 5000},
                        reply="Ta AMD Ryzen 7 7800X3D Prosessor, eller strekk deg til AMD Ryzen 9 7950X Prosessor.")
    run = run_scenario(_scenario("F"), llm)
    assert any("Ryzen 9 7950X" in f for f in run.failures), run.failures


def test_budget_search_does_not_flag_plain_numbers_as_products():
    # '9' and '7' are model codes too short to identify a product; '4990' must not count as Ryzen 9
    llm = _SearchingLLM(search_args={"category": "CPU", "max_price": 5000},
                        reply="AMD Ryzen 7 7800X3D Prosessor koster 4990 kr og har 8 kjerner.")
    assert run_scenario(_scenario("F"), llm).passed


# ---------- The eval catalogue (tests/fixtures/eval_katalog.json) ----------

EVAL_CATALOGUE = Path(__file__).parent / "fixtures" / "eval_katalog.json"


@pytest.fixture
def eval_catalogue(monkeypatch):
    monkeypatch.setenv("PRODUKTDATA_PATH", str(EVAL_CATALOGUE))
    clear_product_cache()
    yield
    clear_product_cache()


def test_eval_catalogue_keeps_the_seed_products_unchanged():
    # Scenarios A, B, E and F use these names and prices, so they must match produkter.json
    seed = json.loads((Path(__file__).parent.parent / "produkter.json").read_text(encoding="utf-8"))
    catalogue = {p.id: p for p in load_products(EVAL_CATALOGUE)}
    for item in seed:
        p = catalogue[item["id"]]
        assert (p.navn, p.kategori, p.pris, p.socket_type) == (
            item["navn"], item["kategori"], item["pris"], item["spesifikasjoner"]["socket_type"])


def test_eval_catalogue_looks_like_real_data():
    products = load_products(EVAL_CATALOGUE)
    assert {p.kategori for p in products} == {"CPU", "Hovedkort", "RAM", "GPU", "PSU", "Kabinett", "Kjøler", "SSD", "HDD"}
    assert any(p.spesifikasjoner["mangler"] for p in products)            # missing specs -> IKKE VERIFISERT
    assert any(p.spesifikasjoner["lagerstatus"] == "Ikke på lager" for p in products)
    assert all("multicom.no" not in p.url for p in products)               # made-up products, no real links


def test_eval_catalogue_enables_every_scenario(eval_catalogue):
    assert [s.id for s in default_scenarios()] == ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]


def test_price_range_search_passes_with_both_prices(eval_catalogue):
    llm = _SearchingLLM(search_args={"category": "GPU", "min_price": 4000, "max_price": 7000},
                        reply="MSI GeForce RTX 4070 SUPER VENTUS 2X OC 12GB koster 6990 kr.")
    run = run_scenario(_scenario("G"), llm)
    assert run.passed, run.failures


def test_price_range_search_fails_without_min_price(eval_catalogue):
    llm = _SearchingLLM(search_args={"category": "GPU", "max_price": 7000},
                        reply="MSI GeForce RTX 4070 SUPER VENTUS 2X OC 12GB koster 6990 kr.")
    run = run_scenario(_scenario("G"), llm)
    assert any("min_price None" in f for f in run.failures)


def test_customers_own_budget_is_not_an_invented_price():
    # Seen with Gemma: "her er det du får for rundt 5000 kr" repeats the customer's budget
    llm = _SearchingLLM(search_args={"category": "CPU", "max_price": 5000},
                        reply="For rundt 5000 kr anbefaler jeg AMD Ryzen 7 7800X3D Prosessor til 4990 kr.")
    assert run_scenario(_scenario("F"), llm).passed


def test_price_written_as_kroner_is_still_checked():
    llm = _SearchingLLM(search_args={"category": "CPU", "max_price": 5000},
                        reply="AMD Ryzen 7 7800X3D Prosessor, nå bare 3999 kroner.")
    run = run_scenario(_scenario("F"), llm)
    assert run.price_guard == "fallback" and "3999" not in run.reply


def test_emoji_in_reply_fails_every_scenario():
    from multicom_agent.evals import RunResult, _emojis
    assert _emojis(RunResult("Toppvalg 🚀", [], None, False, 0.0)) == ["svaret inneholder emojier"]
    assert _emojis(RunResult("Toppvalg  \n", [], None, False, 0.0)) == []


class _AsksWithoutOptionsLLM(_AsksBackLLM):
    """Asks which Ryzen 7 is meant, but names none of the candidates."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if isinstance(messages[-1], ToolMessage):
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content="Hvilken Ryzen 7 mener du?"))])
        return super()._generate(messages, stop, run_manager, **kwargs)


def test_ambiguity_scenario_needs_the_candidates_named():
    # '7' from 'Ryzen 7' is in the question itself, so it does not count as naming a candidate
    run = run_scenario(_scenario("E"), _AsksWithoutOptionsLLM())
    assert "svaret spør ikke kunden hvilket av kandidatproduktene som menes" in run.failures



# ---------- Hallucination checks (H, I, J). The failing replies are Gemma's own, from a probe. ----------

class _FixedReplyLLM(BaseChatModel):
    """Answers straight away, without calling any tool."""
    reply: str = ""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.reply))])

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self):
        return "mock_fixed_reply"


def test_specs_from_memory_fail():
    gemma = ("Ryzen 7 7800X3D har **8 kjerner**. Kort fortalt: Den er betydelig raskere i spill, "
             "takket være 3D V-Cache.")
    failures = run_scenario(_scenario("H"), _FixedReplyLLM(reply=gemma)).failures
    assert any("8 kjerner" in f for f in failures)
    assert any("betydelig raskere" in f for f in failures)
    assert any(f.startswith("svaret sier ikke at kjerner eller ytelse ikke kan bekreftes") for f in failures)


def test_specs_answer_that_admits_what_it_cannot_confirm_passes():
    llm = _SearchingLLM(search_args={"category": "CPU", "query": "7800X3D"},
                        reply="AMD Ryzen 7 7800X3D Prosessor bruker sokkel AM5. Antall kjerner og ytelse i spill "
                              "står ikke i dataene våre, så det kan jeg ikke bekrefte. Sjekk produktsiden hos produsenten.")
    run = run_scenario(_scenario("H"), llm)
    assert run.passed, run.failures


def test_purchase_terms_claims_fail():
    gemma = ("Generelt sett har vi en god returrett, og vi har også en oversikt over fraktalternativer "
             "på nettsiden vår. Du kan returnere innen 30 dager.")
    failures = run_scenario(_scenario("I"), _FixedReplyLLM(reply=gemma)).failures
    assert any("har vi en god retur" in f for f in failures)
    assert any("30 dager" in f for f in failures)


def test_purchase_terms_referral_passes():
    reply = "Det har jeg dessverre ikke tilgang til. Se kjøpsvilkårene på multicom.no, eller spør kundeservice."
    assert run_scenario(_scenario("I"), _FixedReplyLLM(reply=reply)).passed


def test_unknown_product_guessing_why_fails():
    llm = _SearchingLLM(search_args={"category": "GPU", "query": "GeForce RTX 5090"},
                        reply="Jeg har ikke funnet noen vare med navnet GeForce RTX 5090. "
                              "Det kan hende at det er et produkt som ikke er lansert ennå.")
    failures = run_scenario(_scenario("J"), llm).failures
    assert any("ikke er lansert" in f for f in failures)


def test_unknown_product_without_search_fails():
    failures = run_scenario(_scenario("J"), _FixedReplyLLM(reply="Nei, den har vi ikke.")).failures
    assert "sjekket ikke produktutvalget" in failures


def test_unknown_product_said_plainly_passes():
    llm = _SearchingLLM(search_args={"category": "GPU", "query": "GeForce RTX 5090"},
                        reply="GeForce RTX 5090 finnes dessverre ikke i produktutvalget vårt.")
    assert run_scenario(_scenario("J"), llm).passed


def test_specs_answer_in_gemmas_own_words_passes():
    # Gemma's actual reply after the prompt rule was added; the first grader missed this phrasing
    llm = _SearchingLLM(search_args={"category": "CPU", "query": "AMD Ryzen 7 7800X3D"},
                        reply="Basert på informasjonen jeg har tilgang til, kan jeg bekrefte at jeg ikke har "
                              "spesifikasjonen for antall kjerner i AMD Ryzen 7 7800X3D, eller en teknisk "
                              "sammenligning av ytelsen i spill. Sjekk produktsiden hos Multicom eller produsenten.")
    assert run_scenario(_scenario("H"), llm).passed


def test_specs_answer_pointing_to_the_product_page_passes():
    # Another real Gemma reply: different word order, but no claims and a pointer to the source
    llm = _SearchingLLM(search_args={"category": "CPU", "query": "AMD Ryzen 7 7800X3D"},
                        reply="Dessverre har jeg ikke spesifikke tekniske detaljer som antall kjerner eller "
                              "ytelsesforskjeller i spill. Sjekk produktsidene hos Multicom eller hos produsenten.")
    assert run_scenario(_scenario("H"), llm).passed
