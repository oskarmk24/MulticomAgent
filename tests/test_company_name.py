"""The shop is called Multicom: gemma4 sometimes takes the prompt's genitive ("Multicoms") as the name."""
import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from multicom_agent.agent.dialog import correct_company_name
from multicom_agent.agent.graph import create_agent_graph


@pytest.mark.parametrize("raw, expected", [
    ("Hei! Velkommen til Multicoms. Jeg er", "Hei! Velkommen til Multicom. Jeg er"),   # seen from gemma4
    ("Velkommen til Multicoms!", "Velkommen til Multicom!"),
    ("Hei fra Multicoms, hva trenger du?", "Hei fra Multicom, hva trenger du?"),
    ("Velkommen til **Multicoms**!", "Velkommen til **Multicom**!"),
    ("Velkommen til Multicoms\nHva trenger du?", "Velkommen til Multicom\nHva trenger du?"),
    ("Velkommen til Multicoms", "Velkommen til Multicom"),
])
def test_genitive_used_as_the_name_is_corrected(raw, expected):
    assert correct_company_name(raw) == expected


@pytest.mark.parametrize("text", [
    "Kontakt Multicoms kundeservice.",
    "Se Multicoms kjøpsvilkår på multicom.no.",
    "Velkommen til Multicom!",
])
def test_real_genitive_is_kept(text):
    assert correct_company_name(text) == text


class GreetingModel(BaseChatModel):
    content: object

    @property
    def _llm_type(self):
        return "greeting"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.content))])


@pytest.mark.parametrize("content, expected", [
    ("Velkommen til Multicoms. Hei!", "Velkommen til Multicom. Hei!"),
    ([{"type": "text", "text": "Velkommen til Multicoms!"}], [{"type": "text", "text": "Velkommen til Multicom!"}]),
])
def test_reply_is_corrected_in_the_graph(content, expected):
    graph = create_agent_graph(GreetingModel(content=content))
    result = graph.invoke({"messages": [HumanMessage("hello")]}, {"configurable": {"thread_id": "t"}})
    assert result["messages"][-1].content == expected
