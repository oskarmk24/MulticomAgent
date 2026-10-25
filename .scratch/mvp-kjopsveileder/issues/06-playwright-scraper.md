# 06: Isolert Playwright-skrapescript for Multicom

**What to build:** Et uavhengig kommandolinjeskript (`scripts/scrape_multicom.py`) som benytter Playwright til å besøke Multicoms kategorier for prosessorer og hovedkort, trekke ut produktinformasjon (navn, pris, socket_type, ID, URL), og oppdatere eller berike `produkter.json`.

**Blocked by:** 01: Prosjektmiljø, produkter.json seed-datasett og testrigg

**Status:** ready-for-agent

- [ ] Skriptet kan kjøres uavhengig fra CLI (`python scripts/scrape_multicom.py`).
- [ ] Navigerer til Multicoms CPU- og hovedkort-kategorier med Playwright headless browser.
- [ ] Ekstraherer ID (varenummer), navn, pris, URL og spesifikasjoner (inkludert `socket_type`).
- [ ] Validerer at uhentet data følger standardformatet før det skrives til eller flettes inn i `produkter.json`.
- [ ] Inkluderer feilhåndtering ved nettverksavbrudd eller manglende felter.
