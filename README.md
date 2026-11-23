# Multicom Kjøpsveileder

Digital kjøpshjelp som settes rett inn i multicom.no: knapper på produktsiden og i handlevogna åpner et panel som svarer på spørsmål og sjekker at PC-deler passer sammen.

| Mappe | Hva |
|---|---|
| [`widget/`](widget/README.md) | Skriptet Multicom limer inn, og lokale testsider bygget etter multicom.no |
| [`backend/`](backend/README.md) | FastAPI-tjenesten: språkmodell med verktøy, regler for kompatibilitet og produktsøk |
| [`slides/`](slides/README.md) | Presentasjoner i Slidev |
| `tools/multicom_scraper/` | Skraperen som hentet produktdataene (skal ikke kjøres igjen, se avtalen under) |

## Kom i gang

### 1. Installer dette én gang

| Program | Mac | Windows |
|---|---|---|
| Git | Ferdig installert, eller kjør `xcode-select --install` | [git-scm.com](https://git-scm.com/) |
| Python 3.10 eller nyere | [python.org](https://www.python.org/downloads/) | [python.org](https://www.python.org/downloads/), huk av for **Add python.exe to PATH** |
| Node.js 18 eller nyere | [nodejs.org](https://nodejs.org/) | [nodejs.org](https://nodejs.org/) |
| Ollama | [ollama.com](https://ollama.com/) | [ollama.com](https://ollama.com/) |

Last ned modellene (ca. 4 GB minne mens de kjører):

```bash
ollama pull gemma4:e4b
ollama pull bge-m3
```

### 2. Hent koden

```bash
git clone https://github.com/oskarmk24/MulticomAgent.git
cd MulticomAgent
git checkout rewrite/multicom-grensesnitt
```

### 3. Legg inn produktdataene

`data_test.json` er ekte produktdata fra multicom.no. Den ligger **ikke** i git. Få filen fra gruppen (Teams/OneDrive) og legg den i prosjektmappen, ved siden av denne README-en. Uten filen brukes oppdiktede demoprodukter, og alt virker likevel.

### 4. Start

**Mac** (i Terminal, fra prosjektmappen):

```bash
./start.sh
```

**Windows** (i PowerShell, fra prosjektmappen):

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Første gang lager skriptet Python-miljøet, installerer pakkene og lager `.env` fra `.env.example`. Deretter starter det backend (port 8787) og testsiden (port 5173), og åpner <http://localhost:5173/?api=http://localhost:8787> i nettleseren. Stopp med **Ctrl+C**.

Skriptet sier fra hvis Ollama ikke kjører, en modell mangler eller `data_test.json` ikke finnes.

## Raskere svar med Claude

Gemma lokalt bruker 30–90 sekunder per svar, lengre uten et godt grafikkort. Med Claude kommer svarene på sekunder, men det koster litt per samtale. Sett dette i `.env` (din egen nøkkel, den skal aldri i git):

```
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
```

Produktsøket bruker fortsatt `bge-m3` i Ollama. Uten Ollama, sett `SOK=ord` for vanlig ordsøk.

## Hvis noe går galt

| Problem | Løsning |
|---|---|
| «Port 8787/5173 er allerede i bruk» | Prosjektet kjører allerede i et annet vindu. Lukk det, eller bruk det som kjører |
| Windows: «running scripts is disabled» | Start med `powershell -ExecutionPolicy Bypass -File .\start.ps1` som vist over |
| Windows: `python` åpner Microsoft Store | Installer Python fra python.org med **Add to PATH**, og start PowerShell på nytt |
| Mac: «permission denied: ./start.sh» | Kjør `chmod +x start.sh` én gang |
| Svarene kommer aldri | Sjekk at Ollama-appen kjører og at `ollama list` viser begge modellene |
| Panelet svarer med testsvar | Backend kjører ikke, så testsiden bruker ferdige eksempelsvar. Banneret øverst sier det. Start med `./start.sh`, eller trykk «Bytt til backend» hvis backend kjører på en annen adresse |

## Avtalen med Multicom

Multicom har godkjent én innsamling av offentlige produktdata, bare til bruk i dette prosjektet. Derfor:

- `data_test.json` og `.cache/` deles bare i prosjektgruppen, aldri i git eller offentlig.
- Skraperen skal ikke kjøres igjen uten at Multicom har sagt ja.
- Testsidene ligner multicom.no og bruker Multicoms logo. De kjøres bare lokalt og publiseres ikke.

## Tester

```bash
cd backend && ../.venv/bin/python -m pytest       # Mac
cd backend; ..\.venv\Scripts\python -m pytest     # Windows
```
