# 03: LangGraph multiagent-flyt med Dialog- og Spesialist-agenter (Test A & B)

**What to build:** En multiagent-graf bygget med LangGraph som orkestrerer samtalen mellom brukeren, Dialog-agenten og den interne Spesialist-agenten. Dialog-agenten tar imot brukerens henvendelser, kaller Spesialist-agenten for validering, og gir kunden bekreftende svar med totalpris (Test A) eller pedagogisk advarsel med alternativt forslag (Test B).

**Blocked by:** 02: Deterministisk kompatibilitetsmotor og produktverktøy

**Status:** ready-for-agent

- [ ] Modellagnostisk LLM-initialisering med støtte for Ollama, OpenAI og Anthropic via `.env`.
- [ ] Typet `AgentState` som ivaretar meldingshistorikk, valideringsflagg og strukturerte resultater.
- [ ] Dialog-agent med systemprompt som spesifisert i kravspesifikasjonen, som kaller Spesialist-agenten når kompatibilitet skal sjekkes.
- [ ] Spesialist-agent som kaller `check_compatibility` og returnerer et formelt valideringsresultat tilbake til Dialog-agenten.
- [ ] Automatisert testsuite i `tests/test_acceptance.py` som verifiserer Test A (Match: Ryzen 5 7600X + ASUS TUF B650) og Test B (Mismatch: i7-14700K + B650).
