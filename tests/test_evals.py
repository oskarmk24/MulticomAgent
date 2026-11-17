"""The eval graders must pass a well-behaved model and fail a model that skips the tools."""
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from multicom_agent.evals import default_scenarios, run_scenario
from test_acceptance import MockCustomerSupportLLM


def _scenario(sid):
    return next(s for s in default_scenarios() if s.id == sid)


def test_seed_data_gives_scenarios_a_b_c_e_without_d():
    assert [s.id for s in default_scenarios()] == ["A", "B", "C", "E"]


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


def test_invented_price_fails_the_scenario():
    run = run_scenario(_scenario("B"), _InventsTotalLLM())
    assert any("7999" in f for f in run.failures), run.failures
