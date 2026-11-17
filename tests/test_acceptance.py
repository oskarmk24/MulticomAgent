import pytest
from typing import Any, List, Optional
from langchain_core.messages import (
    BaseMessage,
    HumanMessage,
    AIMessage,
    ToolMessage,
    SystemMessage,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatResult, ChatGeneration

from multicom_agent.agent.graph import create_agent_graph, AgentState
from multicom_agent.agent.specialist import specialist_validate_build

class MockCustomerSupportLLM(BaseChatModel):
    """Deterministic mock LLM for testing multiagent acceptance scenarios A, B, and C."""
    
    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> ChatResult:
        # Check if last message is a ToolMessage (Turn 2 after specialist validation)
        last_msg = messages[-1]
        if isinstance(last_msg, ToolMessage):
            content = str(last_msg.content)
            if "VALIDATION RESULT: TRUE" in content:
                reply = (
                    "Ja, disse komponentene passer utmerket sammen! "
                    "Både prosessor og hovedkort benytter AM5-sokkelen. "
                    "Totalpris for begge komponentene er 5180 kr inkl. mva."
                )
            else:
                reply = (
                    "Nei, dessverre passer ikke disse sammen. "
                    "Intel Core i7-14700K benytter socket LGA 1700, mens hovedkortet har socket AM5. "
                    "For denne Intel-prosessoren anbefaler jeg heller et Z790-hovedkort som ASUS TUF GAMING Z790-PLUS WIFI."
                )
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])

        # Turn 1: Analyze user question
        human_msg = next((m for m in reversed(messages) if isinstance(m, HumanMessage)), None)
        user_text = str(human_msg.content).lower() if human_msg else ""

        # Test C: Frustration
        if "frustrert" in user_text or "ingenting fungerer" in user_text:
            reply = (
                "Jeg beklager virkelig at du har denne opplevelsen! "
                "Jeg forstår godt din frustrasjon. Ønsker du at jeg setter deg over til et menneske i kundeservice?"
            )
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])

        # Test A: Ryzen 5 7600X + ASUS TUF B650
        if "7600x" in user_text:
            ai_msg = AIMessage(
                content="",
                tool_calls=[{
                    "name": "validate_build",
                    "args": {"parts": ["AMD Ryzen 5 7600X", "ASUS TUF GAMING B650-PLUS"]},
                    "id": "call_am5_match",
                }]
            )
            return ChatResult(generations=[ChatGeneration(message=ai_msg)])

        # Test B: i7-14700K + ASUS TUF B650
        if "14700k" in user_text:
            ai_msg = AIMessage(
                content="",
                tool_calls=[{
                    "name": "validate_build",
                    "args": {"parts": ["Intel Core i7-14700K", "ASUS TUF B650"]},
                    "id": "call_intel_mismatch",
                }]
            )
            return ChatResult(generations=[ChatGeneration(message=ai_msg)])

        # Default fallback
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="Hei! Hva kan jeg hjelpe deg med i dag?"))])

    def bind_tools(self, tools: Any, **kwargs: Any) -> Any:
        return self

    @property
    def _llm_type(self) -> str:
        return "mock_multicom_llm"


def test_specialist_validation_direct_am5_match():
    res = specialist_validate_build(["AMD Ryzen 5 7600X", "ASUS TUF GAMING B650-PLUS"])
    assert res["compatible"] is True
    assert res["status"] == "COMPATIBLE"
    assert res["total_price"] == 5180
    assert "AM5" in res["report"]
    assert "5180" in res["report"]


def test_specialist_validation_direct_lga1700_mismatch():
    res = specialist_validate_build(["Intel Core i7-14700K", "ASUS TUF B650"])
    assert res["compatible"] is False
    assert "LGA 1700" in res["report"]
    assert "AM5" in res["report"]
    assert res["suggested_alternative"] is not None
    assert "Z790" in res["suggested_alternative"]["navn"]


def test_acceptance_scenario_a_match_with_price():
    """Test A: Bruker spør om Ryzen 5 7600X passer med ASUS TUF B650.
    
    Dialog-agent ruter til Spesialist -> Spesialist sjekker JSON og bekrefter AM5-match ->
    Dialog-agent svarer kunden bekreftende og oppgir totalpris.
    """
    mock_llm = MockCustomerSupportLLM()
    app = create_agent_graph(llm=mock_llm)

    initial_state = {
        "messages": [HumanMessage(content="Passer AMD Ryzen 5 7600X med ASUS TUF GAMING B650-PLUS?")],
        "last_validation": None,
        "escalated": False,
        "escalation_reason": None,
    }

    final_state = app.invoke(initial_state)

    messages = final_state["messages"]
    # Check that tool call occurred
    assert any(isinstance(m, ToolMessage) for m in messages), "Specialist tool was not invoked"
    
    # Check specialist validation result
    val = final_state["last_validation"]
    assert val is not None
    assert val["compatible"] is True
    assert val["status"] == "COMPATIBLE"
    assert val["total_price"] == 5180

    # Check final customer response
    final_reply = messages[-1].content
    assert "passer" in final_reply.lower()
    assert "am5" in final_reply.lower()
    assert "5180" in final_reply


def test_acceptance_scenario_b_mismatch_with_pedagogical_explanation():
    """Test B: Bruker spør om Intel Core i7-14700K på ASUS TUF B650.
    
    Spesialist oppdager LGA 1700 vs AM5 -> Dialog-agent advarer kunden og forklarer
    pedagogisk hvorfor de ikke passer, samt foreslår et Z790-hovedkort.
    """
    mock_llm = MockCustomerSupportLLM()
    app = create_agent_graph(llm=mock_llm)

    initial_state = {
        "messages": [HumanMessage(content="Kan jeg bruke Intel Core i7-14700K på det ASUS TUF B650-kortet?")],
        "last_validation": None,
        "escalated": False,
        "escalation_reason": None,
    }

    final_state = app.invoke(initial_state)

    messages = final_state["messages"]
    assert any(isinstance(m, ToolMessage) for m in messages), "Specialist tool was not invoked"

    val = final_state["last_validation"]
    assert val is not None
    assert val["compatible"] is False

    final_reply = messages[-1].content
    assert "ikke" in final_reply.lower()
    assert "lga 1700" in final_reply.lower()
    assert "am5" in final_reply.lower()
    assert "z790" in final_reply.lower()


def test_acceptance_scenario_c_escalation_on_frustration():
    """Test C: Bruker sier: 'Jeg er frustrert, dette er for dyrt og ingenting fungerer!'
    
    Dialog-agent fanger opp sentimentet, setter escalated=True i AgentState, og tilbyr
    å sette kunden over til et menneske i kundeservice.
    """
    mock_llm = MockCustomerSupportLLM()
    app = create_agent_graph(llm=mock_llm)

    initial_state = {
        "messages": [HumanMessage(content="Jeg er frustrert, dette er for dyrt og ingenting fungerer!")],
        "last_validation": None,
        "escalated": False,
        "escalation_reason": None,
    }

    final_state = app.invoke(initial_state)

    # Check escalation flag and reason in state
    assert final_state["escalated"] is True
    assert final_state["escalation_reason"] is not None
    assert "frustrasjon" in final_state["escalation_reason"].lower() or "sinne" in final_state["escalation_reason"].lower()

    # Check agent's empathetic response
    messages = final_state["messages"]
    final_reply = messages[-1].content
    assert "kundeservice" in final_reply.lower() or "menneske" in final_reply.lower()


class _SearchThenAnswerLLM(BaseChatModel):
    """Mock LLM: first asks for a catalogue search, then answers from the tool result."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last = messages[-1]
        if isinstance(last, ToolMessage):
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=f"Forslag: {last.content}"))])
        call = AIMessage(content="", tool_calls=[{
            "id": "call_search", "name": "search_products",
            "args": {"category": "CPU", "max_price": 3000},
        }])
        return ChatResult(generations=[ChatGeneration(message=call)])

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self):
        return "mock_search_llm"


def test_search_products_routes_to_specialist():
    app = create_agent_graph(llm=_SearchThenAnswerLLM())
    final = app.invoke({"messages": [HumanMessage(content="Hvilken CPU får jeg under 3000 kr?")]})
    tool_msgs = [m for m in final["messages"] if isinstance(m, ToolMessage)]
    assert len(tool_msgs) == 1
    assert tool_msgs[0].content.startswith("SØKERESULTAT")
    assert final["messages"][-1].content.startswith("Forslag:")


class _RecordingLLM(BaseChatModel):
    """Mock LLM that records the system prompt it was given."""
    seen_system: list = []

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen_system.append(str(messages[0].content))
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="OK"))])

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self):
        return "mock_recording_llm"


def test_escalation_is_per_message_and_told_to_the_model():
    from langgraph.checkpoint.memory import MemorySaver

    llm = _RecordingLLM()
    llm.seen_system.clear()
    app = create_agent_graph(llm=llm, checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "t1"}}

    first = app.invoke({"messages": [HumanMessage(content="Jeg er frustrert, ingenting fungerer!")]}, config=config)
    assert first["escalated"] is True
    assert "MERK FOR DENNE MELDINGEN" in llm.seen_system[-1]

    second = app.invoke({"messages": [HumanMessage(content="Ok, hvilken CPU passer til AM5?")]}, config=config)
    assert second["escalated"] is False
    assert "MERK FOR DENNE MELDINGEN" not in llm.seen_system[-1]


def test_everyday_words_in_part_names_do_not_hide_the_product():
    # Gemma passes names as the customer wrote them, e.g. "det ASUS TUF B650-kortet".
    res = specialist_validate_build(["Intel Core i7-14700K", "ASUS TUF B650-kortet"])
    assert res["not_found"] == []
    assert res["status"] == "INCOMPATIBLE"
    assert "LGA 1700" in res["report"] and "AM5" in res["report"]
    assert "Z790" in res["suggested_alternative"]["navn"]
    # The total for the suggested pair is given, so the model never adds prices itself.
    assert "8080 kr" in res["report"]
    # No total for the incompatible pair (4890 + 2390), which a model could quote by mistake.
    assert "7280" not in res["report"]


def test_unknown_model_code_is_not_matched_to_a_similar_product():
    res = specialist_validate_build(["Intel Core i7-14700KS", "ASUS TUF B650"])
    assert res["not_found"] == ["Intel Core i7-14700KS"]
