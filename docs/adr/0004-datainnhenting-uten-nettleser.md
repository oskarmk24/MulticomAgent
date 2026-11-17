# Datainnhenting av ekte produktdata uten nettleser

Kravspesifikasjonen sa at skraping skulle gjøres med Playwright for å håndtere dynamisk innhold. Det viste seg at Multicoms produktsider leverer produktdataene i selve HTML-en: et schema.org JSON-LD-blokk (navn, pris, lagerstatus) og en spesifikasjonstabell (sokkel, minnetype, mål, effekt). Vi besluttet derfor å hente ekte data med vanlige HTTP-forespørsler (`urllib` via sitemap i `src/multicom_agent/scraper/sitemap.py`, og `requests` + `BeautifulSoup` via kategorisider i `tools/multicom_scraper/`). Det er raskere, lettere å teste offline mot lagrede HTML-filer og krever ingen nettleser. Playwright-skriptet fra MVP-en (`scripts/scrape_multicom.py`) beholdes, men brukes ikke for de nye kategoriene.

All innsamling skal være skånsom inntil Multicom har godkjent større innsamling: `robots.txt` respekteres, det ventes mellom forespørslene, standardkjøringer er små, og en full innsamling avvises uten flagget `--multicom-approved`. Agenten kaller aldri skraperen selv. Den leser bare den eksporterte JSON-filen (`data_test.json`, som ikke ligger i git).

## Consequences

- Hvis Multicom senere flytter produktdataene ut av HTML-en og laster dem med JavaScript, må vi tilbake til en nettleserbasert løsning.
- Det finnes nå to HTTP-baserte innsamlingsveier som hver har sin egen normalisering av sokkelnavn. Formatet de skriver til produktdatabasen må holdes likt, og bør samles på ett sted.
