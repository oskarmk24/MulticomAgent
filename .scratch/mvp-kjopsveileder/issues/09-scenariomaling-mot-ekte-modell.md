# 09: Scenariomåling mot ekte språkmodell

**What to build:** Et skript som kjører akseptansescenarioene mot den konfigurerte språkmodellen (standard: Gemma via Ollama) flere ganger og rapporterer hvor ofte hvert scenario består. Enhetstestene bruker falske modeller som alltid kaller riktig verktøy, så de kan ikke vise om den ekte modellen gjør det.

**Blocked by:** 07: Byggvalidering på tvers av produktkategorier

**Status:** done

- [x] Scenario A, B, C fra kravspesifikasjonen, D (flere deler) når produktdataene har minst tre kategorier, og E (flertydig navn: modellen skal spørre, ikke gjette).
- [x] Hvert scenario sjekker både verktøykall, valideringsresultat og svaret til kunden (totalpris, sokkelforklaring, alternativ, tilbud om kundeservice).
- [x] `python scripts/eval_scenarios.py --runs 3 [--provider ...] [--json fil]`, med valgfri `--min-pass-rate`.
- [x] Offline-tester i `tests/test_evals.py` sikrer at sjekkene består for en veloppført modell og feiler for en modell som hopper over valideringen.
- [x] Ikke en del av CI: krever en kjørende modell, og resultatene varierer mellom kjøringer.
