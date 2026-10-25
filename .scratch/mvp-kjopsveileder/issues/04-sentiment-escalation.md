# 04: Sentimentgjenkjenning og eskalering til kundeservice (Test C)

**What to build:** Mekanisme for å fange opp frustrasjon, misnøye eller forespørsler om menneskelig hjelp. Dialog-agenten oppdager negativt sentiment, oppdaterer tilstanden med et aktivt eskaleringsflagg, og svarer kunden empatisk med tilbud om kontakt med kundeservice.

**Blocked by:** 03: LangGraph multiagent-flyt med Dialog- og Spesialist-agenter (Test A & B)

**Status:** ready-for-agent

- [ ] `AgentState` utvides med `escalated: bool` og `escalation_reason: Optional[str]`.
- [ ] Dialog-agentens instruks og ruting håndterer frustrerte henvendelser (f.eks. "Jeg er frustrert, dette er for dyrt og ingenting fungerer!").
- [ ] Agenten svarer empatisk og tilbyr å sette kunden i kontakt med et menneske i kundeservice.
- [ ] Automatisert test i `tests/test_acceptance.py` bekrefter Test C (Eskalering).
