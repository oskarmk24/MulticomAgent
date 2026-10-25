# 02: Deterministisk kompatibilitetsmotor og produktverktøy

**What to build:** Verktøyfunksjonene som agentene benytter for oppslag og validering. `get_product_info` finner produkter basert på naturlig brukertekst (token/delstrengmatching) eller ID, og `check_compatibility` utfører 100 % deterministisk sokkelsammenligning mellom en CPU og et hovedkort.

**Blocked by:** 01: Prosjektmiljø, produkter.json seed-datasett og testrigg

**Status:** ready-for-agent

- [ ] `get_product_info(query: str)` finner riktig produkt basert på delvise navn (f.eks. "Ryzen 5 7600X", "ASUS TUF B650") samt eksakt ID, og returnerer full produktinfo.
- [ ] `check_compatibility(cpu_id: str, motherboard_id: str)` henter spesifikasjoner for begge komponenter og sammenligner normalisert `socket_type` deterministisk i Python.
- [ ] Returnerer et strukturert resultat: `compatible: bool`, `reason: str`, `cpu_name: str`, `motherboard_name: str`, `total_price: int`.
- [ ] Omfattende enhetstester i `tests/test_tools.py` verifiserer match (f.eks. AM5 med AM5), mismatch (LGA 1700 med AM5) og feilhåndtering ved ugyldige ID-er.
