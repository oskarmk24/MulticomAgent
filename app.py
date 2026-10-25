import os
import sys
import uuid
from pathlib import Path

# Ensure src/ is always on sys.path regardless of how streamlit is launched
ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR / "src"))

import streamlit as st
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.checkpoint.memory import MemorySaver

from multicom_agent.agent.graph import create_agent_graph
from multicom_agent.agent.llm import get_chat_model
from multicom_agent.db.products import get_all_products
from multicom_agent.tools.compatibility import get_product_info

st.set_page_config(
    page_title="Multicom Kjøpsveileder",
    page_icon="💻",
    layout="wide",
)

# Initialize Session State
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "Hei! 👋 Jeg er Multicoms digitale kjøpsveileder.\n\n"
                "Jeg hjelper deg med å finne riktige komponenter til PC-en din og sjekker "
                "at delene passer 100 % sammen før du handler. "
                "Hva skal du bruke maskinen til, eller har du noen deler du vurderer?"
            ),
            "validation": None,
        }
    ]

if "escalated" not in st.session_state:
    st.session_state.escalated = False

if "escalation_handled" not in st.session_state:
    st.session_state.escalation_handled = False

# Sidebar Configuration & Help
with st.sidebar:
    st.title("💻 Multicom Agent")
    st.caption("Proof of Concept - Multiagent Kjøpsveileder")
    
    st.divider()
    st.subheader("⚙️ Konfigurasjon")
    
    provider_option = st.selectbox(
        "LLM-kilde:",
        options=["Auto (Miljøvariabler)", "Ollama (Lokal)", "OpenAI", "Anthropic", "Simulert / Demo"],
        index=0,
    )
    
    provider_map = {
        "Auto (Miljøvariabler)": None,
        "Ollama (Lokal)": "ollama",
        "OpenAI": "openai",
        "Anthropic": "anthropic",
        "Simulert / Demo": "mock",
    }
    selected_provider = provider_map[provider_option]

    # Display product catalog statistics
    products = get_all_products()
    cpus = [p for p in products if p.kategori == "CPU"]
    mbs = [p for p in products if p.kategori == "Hovedkort"]
    
    st.metric("Tilgjengelige produkter", len(products))
    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**CPU-er:** {len(cpus)}")
    with col2:
        st.write(f"**Hovedkort:** {len(mbs)}")

    st.divider()
    st.subheader("🧪 Hurtigtester (Akseptansekrav)")
    if st.button("Test A: Kompatibilitet (Ryzen 5 7600X + B650)", use_container_width=True):
        st.session_state.prefill_prompt = "Passer AMD Ryzen 5 7600X med ASUS TUF GAMING B650-PLUS?"
        st.rerun()

    if st.button("Test B: Feil sokkel (i7-14700K + B650)", use_container_width=True):
        st.session_state.prefill_prompt = "Kan jeg bruke Intel Core i7-14700K på det ASUS TUF B650-kortet?"
        st.rerun()

    if st.button("Test C: Eskalering (Kundefrustrasjon)", use_container_width=True):
        st.session_state.prefill_prompt = "Jeg er frustrert, dette er for dyrt og ingenting fungerer!"
        st.rerun()

    st.divider()
    if st.button("🔄 Nullstill samtale", use_container_width=True):
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "Hei! 👋 Samtalen er nullstilt. Hvilke komponenter kan jeg hjelpe deg med å validere?",
                "validation": None,
            }
        ]
        st.session_state.escalated = False
        st.session_state.escalation_handled = False
        st.rerun()


# Agent Graph caching with MemorySaver
@st.cache_resource
def get_graph(provider: str | None = None):
    # If simulated demo selected or if testing, use mock
    if provider == "mock":
        from tests.test_acceptance import MockCustomerSupportLLM
        llm = MockCustomerSupportLLM()
    else:
        try:
            llm = get_chat_model(provider=provider)
        except Exception:
            # Fallback gracefully to demo mock if keys/Ollama are not reachable
            from tests.test_acceptance import MockCustomerSupportLLM
            llm = MockCustomerSupportLLM()

    checkpointer = MemorySaver()
    return create_agent_graph(llm=llm, checkpointer=checkpointer)

agent_graph = get_graph(selected_provider)

# Main UI Header
st.title("🛒 Multicom Kjøpsveileder")
st.markdown("Digital rådgiver drevet av et **multiagent-system** (Dialog-agent + Spesialist-agent) for maskinvarevalidering.")

# Display Chat History
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        
        # Display technical validation card if present
        if msg.get("validation"):
            val = msg["validation"]
            if val.get("compatible"):
                st.success(f"✅ **Maskinvare validert:** Socket {val.get('socket_type')} er kompatibel! Totalpris: {val.get('total_price')} kr")
            else:
                st.error("❌ **Inkompatibilitet oppdaget:** Soklene er ikke kompatible.")

# Escalation Banner if triggered
if st.session_state.escalated and not st.session_state.escalation_handled:
    st.warning("⚠️ **Trenger du personlig hjelp?** Vi har registrert henvendelsen din og kan sette deg direkte over til en rådgiver.")
    if st.button("👨‍💼 Eskaler til kundeservice (Åpne sak)"):
        st.session_state.escalation_handled = True
        st.success("Takk! Sak #MC-88291 er opprettet. En kundebehandler fra Multicom vil kontakte deg på e-post/telefon snarest.")
        st.rerun()
elif st.session_state.escalation_handled:
    st.info("ℹ️ Sak #MC-88291 er registrert hos kundeservice.")

# Handle prefilled prompts from quick buttons
prefill = st.session_state.pop("prefill_prompt", None)

user_input = st.chat_input("Still et spørsmål om PC-deler...") or prefill

if user_input:
    # 1. Add user message
    st.session_state.messages.append({"role": "user", "content": user_input, "validation": None})
    with st.chat_message("user"):
        st.markdown(user_input)

    # 2. Invoke multiagent graph with checkpointer thread_id
    config = {"configurable": {"thread_id": st.session_state.thread_id}}
    
    with st.spinner("Kjøpsveileder og teknisk spesialist analyserer..."):
        try:
            result_state = agent_graph.invoke(
                {"messages": [HumanMessage(content=user_input)]},
                config=config,
            )
        except Exception as e:
            # Fallback gracefully to demo mock if Ollama/API connection fails
            from tests.test_acceptance import MockCustomerSupportLLM
            fallback_graph = create_agent_graph(llm=MockCustomerSupportLLM(), checkpointer=MemorySaver())
            result_state = fallback_graph.invoke(
                {"messages": [HumanMessage(content=user_input)]},
                config=config,
            )
            st.info("ℹ️ Kjører i offline/demo-modus (lokal LLM-tjeneste ikke tilkoblet).")

    # 3. Retrieve final assistant message and state updates
    messages = result_state["messages"]
    last_assistant_msg = next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)
    response_text = last_assistant_msg.content if last_assistant_msg else "Beklager, jeg kunne ikke behandle forespørselen."
    last_validation = result_state.get("last_validation")

    if result_state.get("escalated"):
        st.session_state.escalated = True

    # 4. Save and display assistant message
    st.session_state.messages.append({
        "role": "assistant",
        "content": response_text,
        "validation": last_validation,
    })
    
    st.rerun()
