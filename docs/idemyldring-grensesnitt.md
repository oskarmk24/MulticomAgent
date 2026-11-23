# Idémyldring: kjøpsveileder som kan settes rett inn i multicom.no

Branch: `rewrite/multicom-grensesnitt`. Her gjelder ikke reglene, GLOSSARY eller ADR-ene fra `main`. Vi starter på nytt.

Ett unntak gjelder fortsatt: **avtalen med Multicom om datainnsamling** (maks ca. 10 000 produkter, én innsamling, ingen deling). Det er ikke en prosjektregel, men en avtale med kunden.

## Hva vi vet om multicom.no (sjekket 23.11.2026)

| Funn | Hva det betyr for oss |
|---|---|
| Egenutviklet plattform: ASP.NET WebForms (`.asmx`, `webforms.js`), jQuery, serverrendret HTML | Vi kan ikke bygge inn i koden deres. Løsningen må være **en egen tjeneste + ett skript de limer inn**. Intervjunotatet sier det samme: integrasjon er den største risikoen. |
| Clerk.io er lastet på alle sider (søk/anbefalinger) | Clerk har allerede produktfeed og «relaterte produkter». Kan være vår datakilde og løse «de som kjøpte dette» uten egen kjøpsdata. |
| Produktsider har JSON-LD (`schema.org/Product`) og varenummer i URL (`/cat-p/c/p1004273116`) | Widgeten kan lese hvilket produkt kunden ser på, rett fra siden, uten noe API fra Multicom. |
| Ingen chat-widget i dag | Ingen konkurrent å erstatte, men heller ingen kundevane med chat. |
| Design: mørk marineblå (`#1B273A`, `#111B2B`, `#343F56`), limegrønn aksent (`#CCEE3F`), font Lato, 4 px hjørner | Widgeten skal se ut som en del av butikken, ikke som en tredjeparts bot. |

Fra intervjunotatet: Multicom er redd for «dum bot». De vil ha korrekte svar, mennesket i loopen, handlekurvsjekk, relaterte produkter, og viser til **treningspartner.no** (produkt-FAQ der kunden spør selv).

## Spørsmål 1: Hvor møter kunden veilederen?

| # | Inngang | Fordel | Ulempe |
|---|---|---|---|
| A | Flytende chatboble nederst til høyre | Kjent, enkelt å bygge | Ser ut som alle andre «dumme boter». Kunden må forklare alt fra null. |
| B | **Kontekstuelle knapper på sider som finnes** | Veilederen vet allerede hva kunden ser på. Svarer på ett konkret spørsmål. Ligner treningspartner-eksempelet. | Flere innganger å designe |
| | – Produktside: «Spør om dette produktet» + «Passer dette med …?» | | |
| | – Handlevogn: «Sjekk at delene passer sammen» | | |
| | – Søkefeltet: «Beskriv hva du trenger» | | |
| C | Egen side «Bygg din PC» med chat til venstre og byggliste med live kompatibilitet til høyre | Viser hele verdien. Godt demo-utstillingsvindu. | Ny side må lages i deres CMS. Krever mer av kunden. |
| D | Naturlig-språk-søk som gir vanlige produktlister | Usynlig KI, ingen chat | Bygger på Clerk. Vanskelig å vise kompatibilitet. |

**Forslag:** B som hovedgrep, med ett felles skuffepanel (drawer) som åpnes fra høyre. C kan komme senere som en større visning av samme panel.

## Spørsmål 2: Hvordan svarer veilederen?

Ikke ren tekst. Agenten returnerer **strukturerte blokker** som widgeten tegner:

- **Produktkort** med bilde, pris, lagerstatus og «Legg i handlevogn» (Multicoms egen knapp/URL)
- **Kompatibilitetsliste**: hvert punkt grønt / rødt / grått («kunne ikke sjekke»), med begrunnelse
- **Byggoversikt**: delene, totalpris, hva som mangler
- **Sammenligning** av 2–3 alternativer
- **Overlevering til kundeservice** med samtalen vedlagt

Teksten fra språkmodellen blir da kort, og tallene (pris, sokkel, mål) kommer direkte fra dataene, ikke fra modellen. Det er det beste svaret på «dum bot».

## Spørsmål 3: Teknisk form

```
multicom.no (deres side)                        Vår tjeneste
┌──────────────────────────┐                  ┌──────────────────────────────┐
│ <script src=".../         │   HTTPS + SSE    │ API (FastAPI eller Node)      │
│   kjopsveileder.js">      │ ───────────────► │  /chat  (strømmer svar)       │
│                           │                  │  /products, /check-build      │
│ Web Component i Shadow DOM│ ◄─────────────── │ Agenter + verktøy             │
│ leser JSON-LD, varenr.,   │  blokker (JSON)  │ Produktdata (Clerk-feed /     │
│ handlevogn fra siden      │                  │   skraper / Multicom-feed)    │
└──────────────────────────┘                  └──────────────────────────────┘
```

| Del | Alternativer | Forslag |
|---|---|---|
| Widget | Lit / Preact / Svelte kompilert til én web component | **Preact + Vite**, bygget til ett skript (< 50 kB). Shadow DOM, så CSS fra multicom.no ikke ødelegger den og omvendt. |
| Integrasjon | Ett skript + `data-`-attributter, valgfritt `window.MulticomVeileder.open({ produktId, handlevogn })` | Fungerer uten noe fra Multicom (leser siden selv), men blir bedre hvis de sender inn handlevogn. |
| Backend | Beholde Python/LangGraph, eller ny | Python + FastAPI. Gjenbruk det som var bra (regelmotoren), skriv resten på nytt. |
| Språkmodell | Lokal Ollama (12–60 s) / hostet modell | Hostet modell med strømming. Ekte kunder venter ikke 30 sekunder. Ollama kan være igjen for lokal utvikling. |
| Svartid | Vent på hele svaret / strømme | Strømme (SSE). Vis «Sjekker sokkel …»-trinn mens agentene jobber. |
| Demo-miljø | Kopi av multicom.no lokalt / enkel testside | En **lokal testside** med samme oppsett som en Multicom-produktside og handlevogn, der skriptet limes inn akkurat slik Multicom ville gjort det. Publiseres ikke offentlig, siden den ligner Multicom. |

## Spørsmål 4: Hvor kommer dataene fra i en ekte løsning?

1. **Clerk.io** (de har det allerede): produktfeed + relaterte produkter. Krever API-nøkkel fra Multicom.
2. **Produktfeed** Multicom sannsynligvis sender til Google Shopping / Prisjakt: pris og lager, men få tekniske spesifikasjoner.
3. **Skraperen** vi har (innenfor avtalen på 10 000 produkter): spesifikasjoner, men bare et utvalg.

Forslag: lag ett grensesnitt `Produktkilde` i backend, start med skraperdata, og vis i dokumentasjonen at Clerk/feed kan kobles på uten å endre resten.

## Hva vi tar med fra gammel kode (forslag, ikke krav)

| Behold | Kast |
|---|---|
| Skraperen (`tools/multicom_scraper/`) og `data_test.json` | Streamlit-appen |
| Regelmotoren for kompatibilitet (logikken, ikke nødvendigvis strukturen) | Dialog/Spesialist-oppsettet som det er nå |
| Erfaringene: «ikke verifisert», ikke la modellen finne på priser | GLOSSARY-linter og ADR-er som binder |

## Mulig rekkefølge

1. ✅ Testside som ligner en Multicom-produktside + handlevogn (lokal, statisk HTML). Se [widget/](../widget/README.md).
2. ✅ Widget-skall: knapp på produktsiden, skuffepanel, Multicom-design, falske svar.
3. ✅ Backend `/chat` med strømming og strukturerte blokker. Se [backend/](../backend/README.md).
4. ✅ Kompatibilitetssjekk i handlevogna (ren kode, ingen modell).
5. «Beskriv hva du trenger» fra søkefeltet → byggforslag.
6. Overlevering til kundeservice.

## Besluttet (23.11.2026)

- **Inngang:** kontekstuelle knapper på sidene som finnes (produktside og handlevogn), med ett felles panel fra høyre i Multicom-design.
- **Backend:** Python + FastAPI.
- **Språkmodell:** byttbar. Ollama i utvikling, hostet modell med strømming i demo.

## Åpne spørsmål

- Widget: Preact + Vite som web component, eller noe annet?
- Hvilke svarblokker trengs i første versjon (produktkort, kompatibilitetsliste, byggoversikt)?
- Hvordan kobler «Legg i handlevogn» seg til Multicoms egen handlevogn i demoen?
- Skal vi spørre Multicom om Clerk-tilgang nå?
