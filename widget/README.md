# Kjøpsveileder-widget

Kjøpsveilederen som et skript Multicom kan lime inn på multicom.no. Den åpner et panel fra høyre i Multicoms eget design, og svarene kommer fra [backend](../backend/README.md). Testsidene bruker backend på `localhost:8787`, eller en annen med `?api=<adresse>`. Det gule banneret sier fra hvis backend ikke svarer.

## Kjør

```bash
cd widget
npm install
npm run dev
```

Åpne <http://localhost:5173>. Den sender deg til handlevogna (<http://localhost:5173/demo/handlevogn.html>), der demoen starter med et bygg som ikke passer sammen. Produktsiden er <http://localhost:5173/demo/produkt.html>. Sidene er en etterligning av en Multicom-produktside og handlevogn. `npm run build:pages` bygger dem for GitHub Pages, med de oppdiktede demoproduktene og backenden kjørt i nettleseren (`demo/nettleser-backend.js`), se [README](../README.md#demoen-på-github-pages).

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
     fjernFraHandlevogn: async (varenr) => { /* gir «Bytt ut» når en del ikke passer */ },
     sendTilKundeservice: async (oppsummering) => { /* til kundeservice; kan returnere en kvittering, f.eks. saksnummer */ },
     api: "https://<vår-tjeneste>",                      // backend; uten denne kan panelet ikke svare
   };
   ```

Uten noe av punkt 3 fungerer produktsiden likevel. Widgeten leser produktet fra JSON-LD-en som multicom.no allerede har på produktsidene.

**Kundeservice (FK7).** Når kunden vil snakke med kundeservice, lager widgeten en oppsummering i ren tekst: hva kunden spurte om, handlevogna, hva sjekkene fant, og hele samtalen. Oppsummeringen bygges av koden, ikke av språkmodellen. Kunden ser den og bekrefter før noe sendes. Med `sendTilKundeservice` går den dit Multicom kobler funksjonen, for eksempel en sak eller en chat. Uten funksjonen kan kunden kopiere teksten og lime den inn selv.

Alt tegnes i Shadow DOM, så CSS-en til nettbutikken og widgeten påvirker ikke hverandre. `window.MulticomVeileder.open({ inngang })` åpner panelet fra egen kode.

## Oppbygning

| Fil | Hva |
|---|---|
| `src/typer.ts` | Kontrakten: svarblokker (`tekst`, `produktkort`, `kompatibilitet`, `forslag`, `kundeservice`) og hendelser (`trinn`, `blokk`, `ferdig`) |
| `src/svarkilde.ts` | Eneste sted svar hentes: SSE fra `POST {api}/chat` |
| `src/kontekst.ts` | Leser produkt fra siden og handlevogn fra vertssiden |
| `src/oppsummering.ts` | Samtalen som tekst til kundeservice (FK7) |
| `src/Panel.tsx`, `src/blokker/` | Panelet og visningen av hver blokk |
| `demo/` | Lokale testsider. `demo/produkter.ts` gjør produktdataene om til varer for sidene |
