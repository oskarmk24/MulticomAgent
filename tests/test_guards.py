"""The price check in the graph: a price the Spesialist never gave must not reach the customer."""
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from multicom_agent.agent.graph import create_agent_graph
from multicom_agent.agent.guards import PRICE_FALLBACK_REPLY, invented_prices


def test_invented_prices_finds_amounts_without_a_source():
    sources = ["- AMD Ryzen 5 7600X | 2 790 kr", "Jeg har 5000 kr"]
    assert invented_prices("Den koster 2790 kr, godt under 5 000 kr.", sources) == []
    assert invented_prices("Begge for 5180,-", sources) == [5180]
    assert invented_prices("Bare 1999 kroner", sources) == [1999]


class _PriceLLM(BaseChatModel):
    """Validates a CPU and board, then answers. Invents a total until told about it (if fixes=True)."""
    fixes: bool = True
    calls: int = 0

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls += 1
        if not isinstance(messages[-1], ToolMessage):
            call = AIMessage(content="", tool_calls=[{
                "id": "c1", "name": "validate_build", "args": {"parts": ["MC-CPU-001", "MC-MB-001"]}}])
            return ChatResult(generations=[ChatGeneration(message=call)])
        told = isinstance(messages[0], SystemMessage) and "forrige svaret ditt inneholdt priser" in messages[0].content
        reply = "De passer! Totalpris 5180 kr." if told and self.fixes else "De passer! Totalt ca. 5000 kr."
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self):
        return "mock_prices"


def _ask(llm, text="Passer Ryzen 5 7600X med TUF B650?"):
    graph = create_agent_graph(llm=llm)
    return graph.invoke({"messages": [HumanMessage(content=text)]}, config={"configurable": {"thread_id": "p"}})


def test_invented_total_is_retried_with_the_problem_explained():
    llm = _PriceLLM()
    state = _ask(llm)
    assert state["messages"][-1].content == "De passer! Totalpris 5180 kr."
    assert state["price_guard"] == "retried"
    # The retried reply replaces the bad one: the customer never sees "5000 kr"
    assert not any("5000 kr" in str(m.content) for m in state["messages"] if isinstance(m, AIMessage))


def test_model_that_keeps_inventing_gets_the_fallback():
    state = _ask(_PriceLLM(fixes=False))
    assert state["messages"][-1].content == PRICE_FALLBACK_REPLY
    assert state["price_guard"] == "fallback"


def test_customer_budget_is_not_an_invented_price():
    state = _ask(_PriceLLM(fixes=False), text="Passer Ryzen 5 7600X med TUF B650? Jeg har ca. 5000 kr.")
    assert state["messages"][-1].content == "De passer! Totalt ca. 5000 kr."
    assert state["price_guard"] is None
