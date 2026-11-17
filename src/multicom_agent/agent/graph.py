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

from multicom_agent.agent.dialog import DIALOG_SYSTEM_PROMPT, DIALOG_TOOLS
from multicom_agent.agent.specialist import specialist_search, specialist_validate_build
from multicom_agent.agent.llm import get_chat_model
from multicom_agent.agent.sentiment import analyze_sentiment

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    last_validation: Optional[dict[str, Any]]
    escalated: bool
    escalation_reason: Optional[str]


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

        response = model_with_tools.invoke(messages)

        return {
            "messages": [response],
            "escalated": escalated,
            "escalation_reason": escalation_reason,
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
