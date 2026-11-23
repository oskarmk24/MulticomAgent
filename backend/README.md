# Kjøpsveileder-backend

FastAPI-tjenesten widgeten (`../widget`) snakker med. Én språkmodell med verktøy, og fast kode for alt som må være riktig.

## Kjør

```bash
pip install -r backend/requirements.txt          # fra repo-roten, i .venv
uvicorn kjopsveileder.api:app --app-dir backend --port 8787
```

Åpne testsiden med backend slått på: <http://localhost:5173/demo/produkt.html?api=http://localhost:8787>. Lenken i det gule banneret bytter mellom testsvar og backend.

Testene bruker en skriptet modell og beviser koblingene, ikke hvordan en ekte modell oppfører seg:

```bash
cd backend && ../.venv/bin/python -m pytest
```

## Innstillinger (`.env` i repo-roten)

| Variabel | Standard | Hva |
|---|---|---|
| `LLM_PROVIDER` | `ollama` | `ollama` (lokal, gratis, 30–90 s per svar) eller `anthropic` (hostet, raskt, koster per samtale) |
| `LLM_MODEL` | `gemma4:e4b` / `claude-haiku-5-5` | Modellnavn for valgt leverandør |
| `ANTHROPIC_API_KEY` | – | Kreves for `anthropic` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | |
| `PRODUKTDATA_PATH` | `widget/demo/demokatalog.json` | Katalogen. `data_test.json` gir ekte skrapte data, men da passer ikke demosidenes varenumre |
| `TILLATTE_OPPRINNELSER` | `http://localhost:5173` | Hvilke nettsider som får kalle API-et (CORS). I drift: `https://www.multicom.no` |

## API

`POST /chat` med `{ melding, kontekst: { inngang, produkt, handlevogn }, historikk }` svarer med en SSE-strøm av hendelser (`trinn`, `tekst_delta`, `blokk`, `ferdig`). Kontrakten står i [kjopsveileder/kontrakt.py](kjopsveileder/kontrakt.py) og speiles i `widget/src/typer.ts`. `melding: null` betyr at kunden nettopp åpnet panelet.

`GET /helse` viser modell og antall produkter.

Tjenesten lagrer ingen samtaler. Widgeten sender historikken med hver melding, så den kan kjøres i flere kopier uten delt tilstand.

## Hva som avgjøres av kode, og hva modellen gjør

| Avgjøres av kode | Modellen |
|---|---|
| Åpningssvar på produktsiden og i handlevogna (ingen modell, svarer straks) | Forstår spørsmålet og velger verktøy |
| Hele sjekken av handlevogna og forslag til riktig hovedkort | Skriver den korte forklaringen |
| Om deler passer (`kompatibilitet.py`): ok / feil / ikke sjekket, aldri gjetting | Velger hvilke produkter som skal vises |
| Pris, lager og navn på produktkortene, hentet fra katalogen | |
| Ønske om et menneske gir tilbud om kundeservice | |

Sperrer mot en modell som ikke følger reglene (`agent.py`):

- **Spør kunden om noe passer**, og det finnes minst to deler på siden eller i handlevogna, kjører reglene før modellen svarer, og modellen får resultatet.
- **Påstår modellen at noe passer** uten at reglene er spurt, kjøres sjekken etterpå og vises for kunden.
- **Skriver modellen et verktøykall som tekst** (som små lokale modeller gjør), skjules linjen og kallet utføres likevel.
- Samme sjekk vises bare én gang per svar.

## Filer

| Fil | Hva |
|---|---|
| `kjopsveileder/api.py` | FastAPI, CORS, SSE |
| `kjopsveileder/agent.py` | Åpningssvar, verktøy, sperrer og løkken mot modellen |
| `kjopsveileder/kompatibilitet.py` | Reglene for om deler passer |
| `kjopsveileder/katalog.py` | `Produktkilde`: JSON-fil i dag, Clerk eller Multicoms feed senere |
| `kjopsveileder/sprakmodell.py` | Ollama og Anthropic bak samme grensesnitt |
