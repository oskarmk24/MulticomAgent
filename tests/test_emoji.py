"""The no-emoji rule is enforced in code: the Dialog-agent's replies are cleaned in the graph."""
import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from multicom_agent.agent.dialog import contains_emojis, remove_emojis, remove_emojis_from_content
from multicom_agent.agent.graph import create_agent_graph


@pytest.mark.parametrize("raw, expected", [
    ("### 🚀 Toppnivå", "### Toppnivå"),                       # seen from Gemma in the budget eval
    ("Bra valg! 👍", "Bra valg!"),
    ("✅ Passer sammen", "Passer sammen"),
    ("Laget i 🇳🇴", "Laget i"),                                  # flag (two code points)
    ("Utvikler 👨‍💻 her", "Utvikler her"),                      # joined emoji
    ("Toppvalg ⭐️", "Toppvalg"),                                # emoji presentation selector
])
def test_emojis_are_removed(raw, expected):
    assert remove_emojis(raw) == expected
    assert contains_emojis(raw) and not contains_emojis(expected)


def test_ordinary_text_is_kept():
    text = "DDR4 → DDR5, 12 V, 65 °C, æøå ÆØÅ, Corsair® – 4990 kr."
    assert remove_emojis(text) == text
    assert not contains_emojis(text)


def test_content_blocks_keep_their_shape():
    blocks = [{"type": "thinking", "thinking": "🤔"}, {"type": "text", "text": "Hei 👋"}]
    assert remove_emojis_from_content(blocks) == [{"type": "thinking", "thinking": "🤔"}, {"type": "text", "text": "Hei"}]


class _EmojiLLM(BaseChatModel):
    """Calls validate_build (with an emoji in the call's text), then answers full of emojis."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if isinstance(messages[-1], ToolMessage):
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content="🎉 Ja, de passer! 🚀"))])
        call = AIMessage(content="Sjekker 🔍", tool_calls=[{
            "id": "c1", "name": "validate_build", "args": {"parts": ["MC-CPU-001", "MC-MB-001"]},
        }])
        return ChatResult(generations=[ChatGeneration(message=call)])

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self):
        return "mock_emoji"


def test_graph_removes_emojis_but_keeps_tool_calls():
    graph = create_agent_graph(llm=_EmojiLLM())
    state = graph.invoke({"messages": [HumanMessage(content="Passer de?")]},
                         config={"configurable": {"thread_id": "emoji"}})
    ai = [m for m in state["messages"] if isinstance(m, AIMessage)]
    assert ai[0].content == "Sjekker" and ai[0].tool_calls[0]["name"] == "validate_build"
    assert ai[-1].content == "Ja, de passer!"
    assert state["last_validation"]["status"] == "COMPATIBLE"     # the tool still ran
