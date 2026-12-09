# Multicom Kjøpsveileder

Digital kjøpshjelp som settes rett inn i multicom.no: knapper på produktsiden og i handlevogna åpner et panel som svarer på spørsmål og sjekker at PC-deler passer sammen.

| Mappe | Hva |
|---|---|
| [`widget/`](widget/README.md) | Skriptet Multicom limer inn, og lokale testsider bygget etter multicom.no |
| [`backend/`](backend/README.md) | FastAPI-tjenesten: språkmodell med verktøy, regler for kompatibilitet og produktsøk |
| [`slides/`](slides/README.md) | Presentasjoner i Slidev |
| `tools/multicom_scraper/` | Skraperen som hentet produktdataene (skal ikke kjøres igjen, se avtalen under) |
| `Dockerfile`, `docker/` | Hele løsningen i ett Docker-bilde, se [Eller: start med Docker](#eller-start-med-docker) |

## For sensor

Alt kjører lokalt og gratis. Du trenger ingen API-nøkkel.

1. Installer [Python 3.10 eller nyere](https://www.python.org/downloads/) (Windows: huk av for **Add python.exe to PATH**), [Node.js 18 eller nyere](https://nodejs.org/) og [Ollama](https://ollama.com/). Start Ollama-appen, og last ned modellene (ca. 11 GB å laste ned):

   ```bash
   ollama pull gemma4:e4b
   ollama pull bge-m3
   ```

2. Hent koden:

   ```bash
   git clone https://github.com/oskarmk24/MulticomAgent.git
   cd MulticomAgent
   ```

3. Legg `data_test.json` fra innleveringen i prosjektmappen, ved siden av denne README-en. Filen er ekte produktdata fra multicom.no, samlet inn etter avtale med Multicom, og ligger derfor ikke i git. Den skal ikke deles videre. Uten filen brukes oppdiktede demoprodukter.
4. Start med `./start.sh` (Mac/Linux) eller `powershell -ExecutionPolicy Bypass -File .\start.ps1` (Windows). Første gang installeres pakkene, og det tar et par minutter. Første oppstart med de ekte dataene tar også litt tid, fordi produktene indekseres for søket. Deretter åpner <http://localhost:5173/?api=http://localhost:8787> seg i nettleseren.

Knappene i panelet besvares i kode og svarer med en gang. Spørsmål skrevet med egne ord besvares av språkmodellen Gemma på din egen maskin. Det tar fra 10 sekunder til over ett minutt, avhengig av maskinen.

**Uten Ollama:** hopp over Ollama i trinn 1, og skriv `SOK=ord` i `.env` (skriptet lager filen ved første start, eller du kan kopiere `.env.example` til `.env`). Da virker knappene («Sjekk at delene passer sammen», «Mangler jeg noe før kassen?» og «Se over handlevogna»), og noen spørsmål skrevet med egne ord, som «passer i7 4900?», besvares også i kode. De fleste spørsmål skrevet med egne ord krever Ollama. Skriptet melder at Ollama ikke svarer. Det kan du se bort fra.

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
```

### 3. Legg inn produktdataene

`data_test.json` er ekte produktdata fra multicom.no. Den ligger **ikke** i git. Få filen fra gruppen (Teams/OneDrive) eller fra innleveringen, og legg den i prosjektmappen, ved siden av denne README-en. Uten filen brukes oppdiktede demoprodukter, og alt virker likevel.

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

### Eller: start med Docker

Ett Docker-bilde inneholder alt: koden, Python, Node og produktdataene. Mottakeren trenger bare [Docker Desktop](https://www.docker.com/products/docker-desktop/), ikke Git, Python eller Node.

**Den som lager bildet** (fra prosjektmappen, med `data_test.json` på plass):

```bash
docker build --platform linux/amd64 -t multicom-kjopsveileder .
```

```bash
docker save multicom-kjopsveileder -o kjopsveileder.tar
```

Del `kjopsveileder.tar` i prosjektgruppen på samme måte som `data_test.json` (Teams/OneDrive). `linux/amd64` kjører på Windows, Linux og Intel-Mac, og på Mac med M-brikke gjennom Docker sin emulering. Bygger du uten `--platform` på en Mac med M-brikke, virker bildet bare på andre slike Macer.

**Mottakeren:**

```bash
docker load -i kjopsveileder.tar
```

Med Ollama på maskinen (start Ollama-appen og last ned `gemma4:e4b` og `bge-m3` først, se over):

```bash
docker run --rm -p 127.0.0.1:5173:5173 -p 127.0.0.1:8787:8787 multicom-kjopsveileder
```

Eller med Claude, uten Ollama (raskere svar, men koster litt per samtale):

```bash
docker run --rm -p 127.0.0.1:5173:5173 -p 127.0.0.1:8787:8787 -e ANTHROPIC_API_KEY=sk-ant-... multicom-kjopsveileder
```

Åpne <http://localhost:5173/?api=http://localhost:8787>. Stopp med **Ctrl+C**.

- Hver person bruker sin egen Anthropic-nøkkel. Den gis med `-e` og bygges aldri inn i bildet.
- Linux med Ollama: legg til `--add-host host.docker.internal:host-gateway`, og start Ollama med `OLLAMA_HOST=0.0.0.0`.
- Har du repoet, gjør `docker compose up --build` både bygg og start, med innstillingene fra `.env`.
- Bildet inneholder de ekte produktdataene og Multicoms logo. Del det bare i prosjektgruppen, aldri med `docker push` til et offentlig register, og slett det når prosjektet er ferdig.
- Docker og `./start.sh` bruker samme porter. Kjør bare én av dem om gangen.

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
| Panelet sier «Beklager, noe gikk galt» | Backend kjører ikke. Banneret øverst sier det. Start med `./start.sh` og last siden på nytt, eller legg til `?api=<adresse>` hvis backend kjører et annet sted |

## Avtalen med Multicom

Multicom har godkjent én innsamling av offentlige produktdata, bare til bruk i dette prosjektet. Derfor:

- `data_test.json`, `.cache/` og Docker-bilder bygget med dataene deles bare i prosjektgruppen, aldri i git eller offentlig.
- Skraperen skal ikke kjøres igjen uten at Multicom har sagt ja.
- Testsidene ligner multicom.no og bruker Multicoms logo. De kjøres bare lokalt og publiseres ikke.

## Tester

```bash
cd backend && ../.venv/bin/python -m pytest       # Mac
cd backend; ..\.venv\Scripts\python -m pytest     # Windows
```
