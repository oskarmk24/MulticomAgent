# Datainnhenting av ekte produktdata uten nettleser

Kravspesifikasjonen sa at skraping skulle gjøres med Playwright for å håndtere dynamisk innhold. Det viste seg at Multicoms produktsider leverer produktdataene i selve HTML-en: et schema.org JSON-LD-blokk (navn, pris, lagerstatus) og en spesifikasjonstabell (sokkel, minnetype, mål, effekt). Vi besluttet derfor å hente ekte data med én skraper som bruker vanlige HTTP-forespørsler (`requests` + `BeautifulSoup` via kategorisider, i `tools/multicom_scraper/`). Det er raskere, lettere å teste offline mot lagrede HTML-filer og krever ingen nettleser. Playwright-skriptet fra MVP-en og en tidligere sitemap-basert skraper (som bare dekket CPU og Hovedkort og gjettet sokkel ut fra produktteksten) er fjernet, slik at det bare finnes én innsamlingsvei og ett format for sokkelnavn.

All innsamling skal være skånsom inntil Multicom har godkjent større innsamling: `robots.txt` respekteres, det ventes mellom forespørslene, standardkjøringer er små, og en full innsamling avvises uten flagget `--multicom-approved`. Agenten kaller aldri skraperen selv. Den leser bare den eksporterte JSON-filen (`data_test.json`, som ikke ligger i git).

## Consequences

- Hvis Multicom senere flytter produktdataene ut av HTML-en og laster dem med JavaScript, må vi tilbake til en nettleserbasert løsning.
- Sokkelnavn normaliseres ett sted i skraperen (`build_ai_file.py` / `export_produkter.py`). Valideringen sammenligner sokler uten mellomrom, så små formatforskjeller gir ikke feil resultat.
