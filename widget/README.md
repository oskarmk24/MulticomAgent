# Kjøpsveileder-widget

Kjøpsveilederen som et skript Multicom kan lime inn på multicom.no. Den åpner et panel fra høyre i Multicoms eget design. Uten `api` svarer den med **testsvar** (`src/mock/`); med `api` snakker den med [backend](../backend/README.md). På testsidene bytter lenken i det gule banneret mellom de to.

## Kjør

```bash
cd widget
npm install
npm run dev
```

Åpne <http://localhost:5173>. Den sender deg til handlevogna (<http://localhost:5173/demo/handlevogn.html>), der demoen starter med et bygg som ikke passer sammen. Produktsiden er <http://localhost:5173/demo/produkt.html>. Sidene er en lokal etterligning av en Multicom-produktside og handlevogn. De skal ikke publiseres.

Produktene kommer fra samme fil som backend leser, servert av Vite på `/demo/katalog.json`: `PRODUKTDATA_PATH`, ellers de skrapte dataene i `data_test.json`, ellers de oppdiktede produktene i `demo/demokatalog.json`. De skrapte dataene bygges aldri inn i `dist/`, i tråd med avtalen med Multicom. Banneret viser hvilken kilde som brukes.

`npm run build` lager `dist/kjopsveileder.js` (ca. 14 kB gzip), som er hele løsningen i én fil. `demo/bygget.html` laster bare den filen.

## Slik kobles den til multicom.no

1. Ett skript per side:
   ```html
   <script src="https://<vår-tjeneste>/kjopsveileder.js" defer></script>
   ```
2. En knapp der den skal stå:
   ```html
   <mc-veileder-knapp inngang="produkt"></mc-veileder-knapp>      <!-- produktsiden -->
   <mc-veileder-knapp inngang="handlevogn"></mc-veileder-knapp>   <!-- handlevogna -->
   ```
3. Valgfritt, før skriptet: gi widgeten tilgang til handlevogna.
   ```js
   window.MulticomVeilederConfig = {
     hentHandlevogn: () => [{ varenr, navn, pris }],   // det som ligger i handlevogna
     leggIHandlevogn: async (varenr) => { /* Multicoms egen handlevogn */ },
     api: "https://<vår-tjeneste>",                      // uten denne: testsvar
   };
   ```

Uten noe av punkt 3 fungerer produktsiden likevel. Widgeten leser produktet fra JSON-LD-en som multicom.no allerede har på produktsidene.

Alt tegnes i Shadow DOM, så CSS-en til nettbutikken og widgeten påvirker ikke hverandre. `window.MulticomVeileder.open({ inngang })` åpner panelet fra egen kode.

## Oppbygning

| Fil | Hva |
|---|---|
| `src/typer.ts` | Kontrakten: svarblokker (`tekst`, `produktkort`, `kompatibilitet`, `forslag`, `kundeservice`) og hendelser (`trinn`, `blokk`, `ferdig`) |
| `src/svarkilde.ts` | Eneste sted svar hentes. Testsvar nå, SSE fra `POST {api}/chat` når `api` er satt |
| `src/kontekst.ts` | Leser produkt fra siden og handlevogn fra vertssiden |
| `src/Panel.tsx`, `src/blokker/` | Panelet og visningen av hver blokk |
| `src/mock/` | Testsvar og demokatalog. Slettes når backend er på plass |
| `demo/` | Lokale testsider |
