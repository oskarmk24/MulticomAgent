# 06: Isolert Playwright-skrapescript for Multicom

**What to build:** Et uavhengig kommandolinjeskript (`scripts/scrape_multicom.py`) som benytter Playwright til å besøke Multicoms kategorier for prosessorer og hovedkort, trekke ut produktinformasjon (navn, pris, socket_type, ID, URL), og oppdatere eller berike `produkter.json`.

**Blocked by:** 01: Prosjektmiljø, produkter.json seed-datasett og testrigg

**Status:** done

- [x] Skriptet kan kjøres uavhengig fra CLI (`python scripts/scrape_multicom.py`).
- [x] Navigerer til Multicoms CPU- og hovedkort-kategorier med Playwright headless browser.
- [x] Ekstraherer ID (varenummer), navn, pris, URL og spesifikasjoner (inkludert `socket_type`).
- [x] Validerer at uhentet data følger standardformatet før det skrives til eller flettes inn i `produkter.json`.
- [x] Inkluderer feilhåndtering ved nettverksavbrudd eller manglende felter.

> **Merk:** Ekte data for alle kategorier hentes nå uten Playwright, se 08 og ADR 0004. Dette skriptet beholdes for CPU og Hovedkort.
