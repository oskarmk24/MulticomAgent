# 05: Streamlit chat-grensesnitt med flertrinnsminne og eskaleringsvisning

**What to build:** En Streamlit-applikasjon (`app.py`) som gir brukeren et rent, intuitivt chat-grensesnitt for kjøpsveilederen. Appen kobles mot LangGraph-grafen med `MemorySaver` for å opprettholde samtalehistorikk på tvers av brukerens meldinger, og viser en interaktiv handlingsknapp ved eskalering.

**Blocked by:** 04: Sentimentgjenkjenning og eskalering til kundeservice (Test C)

**Status:** ready-for-agent

- [ ] Chat-grensesnitt i `app.py` bygget med `st.chat_message` og `st.chat_input`.
- [ ] Sesjonshåndtering med `thread_id` i `st.session_state` koblet mot LangGraphs `MemorySaver`.
- [ ] Viser agentens svar med totalpris og begrunnelse.
- [ ] Dersom `escalated` er satt til True i tilstanden, rendres en tydelig visuell boks/knapp: "Overfør til kundeservice / Kontakt support".
- [ ] Sidebar med enkel oversikt over konfigurasjon (valgt LLM-provider, antall tilgjengelige produkter i katalogen).
