# 08: Innsamling av ekte produktdata uten nettleser

**What to build:** Små, skånsomme innsamlinger av ekte produktdata fra multicom.no for alle kategorier, eksportert til agentens format i `data_test.json` (ADR 0004).

**Blocked by:** 01: Prosjektmiljø, produkter.json seed-datasett og testrigg

**Status:** done

- [x] Kategoribasert innsamling med full spesifikasjonstabell (`tools/multicom_scraper/`) og eksport til agentformat med `mangler`-felt. Dette er den eneste skraperen. Playwright-skriptet og den tidligere sitemap-skraperen er fjernet.
- [x] `robots.txt` respekteres, det ventes mellom forespørsler, standardkjøringer er små.
- [x] Full innsamling (`--all`) krever `--multicom-approved`.
- [x] Avtalen med Multicom håndheves: høyst 10 000 produkter totalt, venting og nye forsøk ved 429/5xx, stopp etter fem feil på rad.
- [x] `produkter.json` overskrives aldri. Ekte data går til `data_test.json`, som ikke ligger i git.
- [x] Offline-tester mot lagrede HTML-filer.
