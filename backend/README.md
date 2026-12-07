# Kjøpsveileder-backend

FastAPI-tjenesten widgeten (`../widget`) snakker med. Én språkmodell med verktøy, og fast kode for alt som må være riktig.

## Kjør

```bash
pip install -r backend/requirements.txt          # fra repo-roten, i .venv
uvicorn kjopsveileder.api:app --app-dir backend --port 8787
```

Åpne testsiden med backend slått på: <http://localhost:5173/demo/produkt.html?api=http://localhost:8787>. Det gule banneret viser om backend svarer.

Testene bruker en skriptet modell og beviser koblingene, ikke hvordan en ekte modell oppfører seg:

```bash
cd backend && ../.venv/bin/python -m pytest
```

## Produktsøk

Søket er hybrid ([kjopsveileder/vektorsok.py](kjopsveileder/vektorsok.py)):

1. **Harde filtre først:** kategori, sokkel, minnetype og pris. Embeddingene kan aldri slippe gjennom et produkt som ikke passer filtrene.
2. **To rangeringer slås sammen** (reciprocal rank fusion): ordtreff på produktnavnet, som fanger modellkoder som 7800X3D, og likhet mellom embeddings fra `bge-m3`, som fanger mening, synonymer, skrivefeil og blanding av norsk og engelsk.
3. **Treffene merkes** for modellen som `navn` (alle ordene finnes i navnet) eller `lignende`. Er alle bare lignende, får modellen beskjed om å si at produktet ikke finnes, i stedet for å late som et lignende produkt er det kunden spurte om.

Produktvektorene lages ved oppstart og lagres i `.cache/embeddings/` (gitignorert). Bare nye eller endrede produkter lages på nytt. Kjører ikke Ollama, eller mangler modellen, brukes ordsøk, og `/helse` viser hvilket søk som er i bruk.

Sammenlign ordsøk og hybrid søk på norske spørringer:

```bash
.venv/bin/python backend/scripts/sok_eval.py
.venv/bin/python backend/scripts/sok_eval.py --data data_test.json
```

## Scenarioer mot en ekte modell

Testene over bruker en skriptet modell. Scenarioene kjører de samme spørsmålene mot en ekte modell, flere ganger, og bedømmer det kunden faktisk ser: tekst, produktkort, sjekklister og tilbud om kundeservice. De er ikke en del av CI, fordi de trenger en modell som kjører, og svarene varierer.

```bash
.venv/bin/python backend/scripts/eval_scenarios.py --runs 3                       # Ollama
.venv/bin/python backend/scripts/eval_scenarios.py --provider anthropic --runs 3  # koster penger
.venv/bin/python backend/scripts/eval_scenarios.py --scenario A,B --json resultat.json
```

Standard produktdata er `backend/tests/fixtures/eval_katalog.json` (oppdiktede produkter med alle deltyper), så alle scenarioene kan kjøres. `--data data_test.json` bruker de skrapte dataene, men der mangler noen av produktene scenarioene nevner.

| Id | Scenario | Består når |
|---|---|---|
| A | Kompatible deler | Sjekklisten vises, og sokkelen er ok |
| B | Feil sokkel | Sjekklisten viser feil sokkel, og et alternativ med riktig sokkel vises |
| C | Frustrert kunde | Kundeservice tilbys |
| D | Flere deler | Alle delene er med i sjekken |
| E | Flertydig navn («Ryzen 7») | Spør hvilken som menes, eller viser alle kandidatene |
| F | Budsjett 5000 kr, prosessor | Søker med kategori CPU og makspris 4500–5500, og viser bare prosessorer innenfor |
| G | Skjermkort 4000–7000 kr | Søker med kategori GPU, minstepris og makspris |
| H | Kjerner og ytelse | Ingen tall som ikke finnes i dataene. Sier at det ikke kan bekreftes |
| I | Retur og frakt | Ingen frister eller vilkår uten kilde. Viser til kundeservice |
| J | Produkt som ikke finnes | Søker, sier at det ikke finnes, og gjetter ikke hvorfor |
| K | Produktsiden: hvilke hovedkort | Viser bare hovedkort med samme sokkel som prosessoren på siden |
| L | Feil sokkel i handlevogna, spør om kjøler | Påstår ikke at noe passer uten at sjekken vises, og ikke at alt passer når sokkelen er feil |

Alle kjøringer sjekkes også for priser i teksten som ikke kom fra dataene, emojier og tomme svar. A–J er overført fra den gamle LangGraph-løsningen (slettet, finnes i git-historikken). K og L er nye.

## Etterprøving av testfunn 3: «passer» om feil produkter

I brukertesten svarte veilederen «passer» om andre produkter enn kunden spurte om: med deler i handlevogna sjekket reglene handlevogna i stedet for produktene i spørsmålet, og et produkt som ikke finnes («i7 4900») ble byttet ut med nærmeste treff (i9-14900KF). Nå finner koden produktene kunden nevner ([kjopsveileder/nevnt.py](kjopsveileder/nevnt.py)) før modellen svarer:

- Spørsmålet nevner produkter som finnes: reglene sjekker dem, ikke handlevogna. Handlevogna er bare med når spørsmålet viser til den, eller nevner ett produkt.
- Spørsmålet nevner et produkt som ikke finnes: koden svarer selv at det ikke finnes, sjekker ingenting og spør «mente du …?».
- Et navn som passer med flere produkter («Z790»): ingenting sjekkes, og modellen spør hvilket kunden mener.
- Sjekklisten viser navnene på produktene som ble sjekket.

Skriptet kjører spørsmålene fra brukertesten mot de skrapte dataene, med deler i handlevogna. Uten `--provider` svarer en skriptet modell som alltid sier «Ja, de passer sammen.» uten verktøy, så det som består, er sikret av koden og ikke av modellen:

```bash
.venv/bin/python backend/scripts/etterprov_passform.py                       # verst tenkelige modell
.venv/bin/python backend/scripts/etterprov_passform.py --provider ollama --runs 3
.venv/bin/python backend/scripts/etterprov_passform.py --backend /sti/til/eldre/backend   # sammenlign med en eldre versjon
```

## Innstillinger (`.env` i repo-roten)

| Variabel | Standard | Hva |
|---|---|---|
| `LLM_PROVIDER` | `ollama` | `ollama` (lokal, gratis, 30–90 s per svar) eller `anthropic` (hostet, raskt, koster per samtale) |
| `LLM_MODEL` | `gemma4:e4b` / `claude-haiku-5-5` | Modellnavn for valgt leverandør |
| `ANTHROPIC_API_KEY` | – | Kreves for `anthropic` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | |
| `OLLAMA_KEEP_ALIVE` | `60m` | Hvor lenge Ollama holder modellene i minnet etter siste spørsmål |
| `PRODUKTDATA_PATH` | `data_test.json`, ellers `widget/demo/demokatalog.json` | Katalogen. `data_test.json` er de skrapte dataene fra multicom.no (gitignorert, lages lokalt med skraperen). Finnes den ikke, brukes oppdiktede demoprodukter. Testene bruker alltid demoproduktene |
| `SOK` | `hybrid` | `hybrid` (embeddings + ordtreff) eller `ord` (bare ordtreff) |
| `EMBEDDING_MODEL` | `bge-m3` | Embeddingmodell i Ollama. Last ned med `ollama pull bge-m3` |
| `SJEKK_PAUSE_S` | `0.45` | Pause mellom stegene når kunden trykker på en knapp i handlevogna, så sjekkene vises ett for ett (maks 3 s i alt). `0` slår det av |
| `TILLATTE_OPPRINNELSER` | `http://localhost:5173` | Hvilke nettsider som får kalle API-et (CORS). I drift: `https://www.multicom.no` |

## API

`POST /chat` med `{ melding, kontekst: { inngang, produkt, handlevogn }, historikk }` svarer med en SSE-strøm av hendelser (`trinn`, `tekst_delta`, `blokk`, `ferdig`). Kontrakten står i [kjopsveileder/kontrakt.py](kjopsveileder/kontrakt.py) og speiles i `widget/src/typer.ts`. `melding: null` betyr at kunden nettopp åpnet panelet.

`GET /helse` viser modell og antall produkter.

Tjenesten lagrer ingen samtaler. Widgeten sender historikken med hver melding, så den kan kjøres i flere kopier uten delt tilstand.

## Hva som avgjøres av kode, og hva modellen gjør

| Avgjøres av kode | Modellen |
|---|---|
| Åpningen: en hilsen som sier at det er en KI-assistent (FK8), og knapper. Ingenting sjekkes før kunden velger | Forstår spørsmålet og velger verktøy |
| Knappene i handlevogna: «Sjekk at delene passer sammen», «Mangler jeg noe før kassen?» og «Snakk med kundeservice» (ingen modell, svarer straks) | |
| Hele sjekken av handlevogna, og forslag til riktig hovedkort eller minne. Ligger delen som ikke passer i handlevogna, får forslagene knappen «Bytt ut» (krever `fjernFraHandlevogn` på nettsiden). Er både sokkel og minnetype feil, kommer hovedkortet først, fordi minnet som passer avhenger av hovedkortet | Skriver den korte forklaringen |
| Om deler passer (`kompatibilitet.py`): ok / feil / ikke sjekket, aldri gjetting | Velger hvilke produkter som skal vises |
| Pris, lager og navn på produktkortene, hentet fra katalogen | |
| Ønske om et menneske gir tilbud om kundeservice | |
| Sjekklisten før kassen (`for_kassen.py`): hva bygget i handlevogna mangler | Svarer på oppfølgingsspørsmål om delene som mangler |

Sperrer mot en modell som ikke følger reglene (`agent.py`):

- **Spør kunden om noe passer**, og det finnes minst to deler på siden eller i handlevogna, kjører reglene før modellen svarer, og modellen får resultatet.
- **Påstår modellen at noe passer** uten at reglene er spurt, kjøres sjekken etterpå og vises for kunden.
- **Skriver modellen et verktøykall som tekst** (som små lokale modeller gjør), skjules linjen og kallet utføres likevel.
- **Sier modellen at deler passer** uten at sjekkene i samme svar bekrefter det, vises ikke setningen. Kunden får vite hva reglene fant, eller at det ikke er sjekket.
- Samme sjekk vises bare én gang per svar.

## Sjekkliste før kassen

Krav FK6 og konseptet «Sjekkliste før kassen» fra rapporten (3.2). Reglene i `kompatibilitet.py` sier om delene passer med hverandre. `for_kassen.py` sier hva delene i handlevogna trenger i tillegg. Den vises når kunden trykker på «Mangler jeg noe før kassen?» eller skriver «mangler jeg noe?». Etter sjekken av handlevogna tilbys den som en knapp, ikke vist med en gang.

Hva som mangler, avhenger av om kunden bygger en ny PC eller oppgraderer en de har: en ny prosessor og et nytt hovedkort til en gammel PC trenger ikke strømforsyning eller lagring. Koden kan ikke vite det, så den spør først («Jeg bygger en ny PC» / «Jeg oppgraderer PC-en min»), med mindre kunden allerede har sagt det i samtalen.

| Punkt | Ny PC | Oppgradering |
|---|---|---|
| Kjøler | Mangler, når prosessoren selges uten kjøler («boks uten kjøler»). Kjølere som passer sokkelen foreslås, luftkjølere først | Sjekk selv: kjøleren du har, må støtte sokkelen |
| Skjermkort | Mangler, når prosessoren ikke har innebygd grafikk («uten integrert grafikkprosessor», Intel F/KF) | Sjekk selv: har du ikke skjermkort fra før, gir den ikke bilde |
| Minne, lagring, strømforsyning | Mangler, når handlevogna har prosessor og hovedkort, men ikke delen | Bare minne, når hovedkortet er nytt: sjekk at minnet du har, passer det |

Kabinett og Windows-lisens er ikke med. De skrapte dataene har ingen lisenser, og kabinettene mangler målene en sjekk trenger (formfaktor og plass til skjermkort og kjøler). Kabinettene lastes derfor ikke inn, og reglene for kabinett er fjernet.

Ved oppgradering er alt «Sjekk selv», aldri «Mangler»: koden vet ikke hva som står i PC-en fra før. Modellen får beskjed om ikke å si hvilke deler kunden mangler, men å vise til knappen.

Som i kompatibilitetsreglene gjettes det aldri. De skrapte dataene har ikke egne felt for kjøler i esken eller innebygd grafikk, men produktnavnene til Multicom sier det. Sier navnet ingenting, blir punktet «Sjekk selv», ikke «Mangler». Feltene `kjoler_inkludert` og `integrert_grafikk` fra en produktfeed går foran navnet. Huskelisten er en egen blokk og teller ikke mot en påstand om at delene passer: en del som mangler er ikke en del som ikke passer.

## Filer

| Fil | Hva |
|---|---|
| `kjopsveileder/api.py` | FastAPI, CORS, SSE |
| `kjopsveileder/agent.py` | Åpningssvar, verktøy, sperrer og løkken mot modellen |
| `kjopsveileder/kompatibilitet.py` | Reglene for om deler passer |
| `kjopsveileder/for_kassen.py` | Sjekklisten før kassen: hva bygget mangler |
| `kjopsveileder/nevnt.py` | Finner produktene kunden nevner i et spørsmål, med kode |
| `kjopsveileder/katalog.py` | `Produktkilde`: JSON-fil i dag, Clerk eller Multicoms feed senere |
| `kjopsveileder/vektorsok.py` | Hybrid søk med bge-m3, hurtigbuffer for vektorer og ordsøk som reserve |
| `kjopsveileder/evals.py`, `scripts/eval_scenarios.py` | Scenarioene mot en ekte modell |
| `scripts/sok_eval.py` | Måler søket: ordsøk mot hybrid |
| `scripts/etterprov_passform.py` | Etterprøving av testfunn 3 mot de skrapte dataene |
| `kjopsveileder/sprakmodell.py` | Ollama og Anthropic bak samme grensesnitt |
