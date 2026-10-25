# 01: Prosjektmiljø, produkter.json seed-datasett og testrigg

**What to build:** Et kjørbart Python-utviklingsmiljø med spesifiserte avhengigheter, et kuratert seed-datasett i `produkter.json` som inneholder ekte Multicom CPU- og hovedkort-komponenter (AM5, AM4, LGA 1700), samt et automatisert testoppsett med `pytest` som bekrefter at produktdataene lastes og overholder påkrevd datastruktur.

**Blocked by:** None (can start immediately)

**Status:** done

- [x] `requirements.txt` definerer nødvendige avhengigheter (langchain, langgraph, pydantic, streamlit, playwright, pytest, python-dotenv).
- [x] `produkter.json` opprettes med gyldig struktur (`id`, `navn`, `kategori`, `pris`, `spesifikasjoner` med `socket_type`, `url`) for minst 15-20 representative CPU-er og hovedkort for soklene AM5, AM4 og LGA 1700.
- [x] Grunnleggende `pytest`-test under `tests/test_data_schema.py` bekrefter at alle elementer i `produkter.json` inneholder påkrevde felter og gyldig `socket_type`.
