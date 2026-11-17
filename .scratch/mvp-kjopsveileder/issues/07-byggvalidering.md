# 07: Byggvalidering på tvers av produktkategorier (Test D)

**What to build:** Spesialist-agenten validerer et helt bygg, ikke bare CPU mot hovedkort. Dialog-agenten får verktøyet `validate_build`, og Spesialisten kjører alle deterministiske kontrollpunkter som gjelder mellom komponentene. Manglende data gir «ikke verifisert», aldri en gjetning (ADR 0003).

**Blocked by:** 02: Deterministisk kompatibilitetsmotor og produktverktøy, 03: LangGraph multiagent-flyt

**Status:** done

- [x] `check_build_compatibility(parts)` med kontrollpunkter for sokkel, kjølersokkel, minnetype, minnespor, maks RAM, formfaktor, GPU-lengde, kjølerhøyde, strømforsyning og M.2-spor.
- [x] Tre utfall per kontrollpunkt (OK / FEIL / IKKE VERIFISERT) og for bygget (COMPATIBLE / INCOMPATIBLE / UNVERIFIED), med totalpris.
- [x] Et produktnavn som passer med flere produkter gir kandidatliste i stedet for et valg.
- [x] Ved sokkelfeil foreslås et hovedkort med riktig sokkel.
- [x] `validate_build` rutes til Spesialisten i grafen, og UI-et viser hvert kontrollpunkt.
- [x] Tester i `tests/test_build_validation.py`.
- [x] `validate_build` er Dialog-agentens eneste valideringsverktøy, også for én CPU og ett hovedkort (Test A og B).
