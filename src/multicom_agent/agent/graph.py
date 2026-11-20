import re
from typing import Annotated, Any, Literal, Optional
from typing_extensions import TypedDict

from langchain_core.messages import (
    BaseMessage,
    HumanMessage,
    AIMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver

from multicom_agent.agent.dialog import DIALOG_SYSTEM_PROMPT, DIALOG_TOOLS, remove_emojis_from_content
from multicom_agent.agent.guards import (
    PRICE_FALLBACK_REPLY,
    PRICE_RETRY_NOTE,
    invented_prices,
    price_sources,
    text_of,
)
from multicom_agent.agent.specialist import specialist_search, specialist_validate_build
from multicom_agent.agent.llm import get_chat_model
from multicom_agent.agent.sentiment import analyze_sentiment

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    last_validation: Optional[dict[str, Any]]
    escalated: bool
    escalation_reason: Optional[str]
    # Set when the price check had to act on the latest reply: "retried" or "fallback"
    price_guard: Optional[str]


def create_agent_graph(
    llm: Optional[BaseChatModel] = None,
    checkpointer: Optional[Any] = None,
):
    """Build and compile the multiagent LangGraph state graph."""
    model = llm or get_chat_model()
    if hasattr(model, "bind_tools"):
        try:
            model_with_tools = model.bind_tools(DIALOG_TOOLS)
        except NotImplementedError:
            model_with_tools = model
    else:
        model_with_tools = model

    def dialog_node(state: AgentState) -> dict[str, Any]:
        messages = list(state.get("messages", []))
        
        # Ensure system prompt is present
        if not messages or not isinstance(messages[0], SystemMessage):
            messages = [SystemMessage(content=DIALOG_SYSTEM_PROMPT)] + messages

        # Escalation is decided for the latest customer message only, so one frustrated
        # message does not mark the rest of the conversation. The UI keeps its own banner.
        escalated = False
        escalation_reason = None
        last_human_msg = next((m for m in reversed(messages) if isinstance(m, HumanMessage)), None)
        if last_human_msg:
            sentiment_analysis = analyze_sentiment(str(last_human_msg.content))
            if sentiment_analysis.should_escalate:
                escalated = True
                escalation_reason = sentiment_analysis.reason
                # Tell the model what the deterministic check found, so it offers the handover
                # instead of relying on noticing the frustration itself. Kept in the first system
                # message because some providers reject system messages later in the list.
                messages[0] = SystemMessage(content=(
                    f"{messages[0].content}\n\nMERK FOR DENNE MELDINGEN: {sentiment_analysis.reason}. "
                    "Følg regel 6: vis empati og tilby å sette kunden over til et menneske i kundeservice."
                ))

        def ask_model(prompt_messages: list[BaseMessage]) -> BaseMessage:
            reply = model_with_tools.invoke(prompt_messages)
            # The prompt says no emojis; this makes sure, whatever the model writes.
            if isinstance(reply, AIMessage):
                reply = reply.model_copy(update={"content": remove_emojis_from_content(reply.content)})
            return reply

        def invented(reply: BaseMessage) -> list[int]:
            """Prices in a final reply that neither the Spesialist nor the customer gave."""
            if not isinstance(reply, AIMessage) or reply.tool_calls:
                return []
            return invented_prices(text_of(reply.content), price_sources(messages))

        response = ask_model(messages)
        price_guard = None
        prices = invented(response)
        if prices:
            # One retry with the problem spelled out, then a safe fallback instead of a wrong price.
            retry_note = PRICE_RETRY_NOTE.format(prices=", ".join(str(p) for p in prices))
            retry_messages = [SystemMessage(content=f"{messages[0].content}\n\n{retry_note}")] + messages[1:]
            response = ask_model(retry_messages)
            price_guard = "retried"
            if invented(response):
                response = AIMessage(content=PRICE_FALLBACK_REPLY)
                price_guard = "fallback"

        return {
            "messages": [response],
            "escalated": escalated,
            "escalation_reason": escalation_reason,
            "price_guard": price_guard,
        }

    def specialist_node(state: AgentState) -> dict[str, Any]:
        messages = state["messages"]
        last_message = messages[-1]

        tool_messages: list[ToolMessage] = []
        validation_data = None

        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            for tool_call in last_message.tool_calls:
                args = tool_call.get("args", {}) or {}
                if tool_call["name"] == "validate_build":
                    parts_arg = args.get("parts") or []
                    validation_data = specialist_validate_build(parts_arg)
                    content = validation_data["report"]
                elif tool_call["name"] == "search_products":
                    content = specialist_search(**args)
                else:
                    # Every tool call needs an answer, or the model API rejects the next turn
                    content = f"Ukjent verktøy: {tool_call['name']}"
                tool_messages.append(ToolMessage(content=content, tool_call_id=tool_call["id"]))

        return {
            "messages": tool_messages,
            "last_validation": validation_data,
        }

    def router_edge(state: AgentState) -> Literal["specialist", "__end__"]:
        messages = state["messages"]
        if not messages:
            return END

        last_message = messages[-1]
        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            return "specialist"

        return END

    workflow = StateGraph(AgentState)
    workflow.add_node("dialog", dialog_node)
    workflow.add_node("specialist", specialist_node)

    workflow.add_edge(START, "dialog")
    workflow.add_conditional_edges("dialog", router_edge, {
        "specialist": "specialist",
        "__end__": END,
    })
    workflow.add_edge("specialist", "dialog")

    return workflow.compile(checkpointer=checkpointer)
