# Multicom Kjøpsveileder

Digital kjøpshjelp som settes rett inn i multicom.no: knapper på produktsiden og i handlevogna åpner et panel som svarer på spørsmål og sjekker at PC-deler passer sammen. Prosjektet er laget i emnet IS-219 med Multicom som oppdragsgiver.

Hovedideen er en klar arbeidsdeling. En språkmodell forstår hva kunden spør om og skriver svaret, men **faste regler i Python avgjør alltid om deler passer sammen**. Mangler dataene for å avgjøre det, sier løsningen at det ikke er sjekket, i stedet for å gjette.

**Prøv demoen i nettleseren: <https://oskarmk24.github.io/MulticomAgent/>.** Den bruker oppdiktede produkter og har ingen språkmodell, men alt som besvares i kode, er ekte: kjøpsveilederens Python-kode kjører i nettleseren din (se [Demoen på GitHub Pages](#demoen-på-github-pages)).

Denne README-en forklarer hvordan løsningen virker, med skjermbilder, så den kan forstås uten å kjøres. Vil du kjøre hele løsningen selv, se [For sensor](#for-sensor).

- [Slik møter kunden løsningen](#slik-møter-kunden-løsningen)
- [Slik er løsningen bygget](#slik-er-løsningen-bygget)
- [Hva vi har testet](#hva-vi-har-testet)
- [Kjente begrensninger](#kjente-begrensninger)
- [Mappene i repoet](#mappene-i-repoet)
- [For sensor](#for-sensor): kjøre løsningen selv

## Slik møter kunden løsningen

Skjermbildene er tatt fra den lokale testsiden med oppdiktede demoprodukter. Alle svarene på bildene kommer fra koden, uten språkmodell.

Multicom limer inn ett skript og setter knapper der panelet skal kunne åpnes: «Spør om produktet» på produktsiden og «Se over handlevogna» i handlevogna. Panelet åpnes fra høyre, i Multicoms design.

### 1. Åpningen

<img src="docs/bilder/1-apning.png" width="380" alt="Panelet åpnet fra handlevogna: en hilsen som sier at det er en KI-assistent, og tre knapper">

Panelet sier først at det er en KI-assistent, og tilbyr tre valg. Ingenting sjekkes før kunden har valgt. På produktsiden er valgene tilpasset produktet, for eksempel «Hvilke hovedkort passer?» for en prosessor. Kunden kan også skrive et spørsmål selv.

### 2. «Sjekk at delene passer sammen»

<img src="docs/bilder/2-sjekk.png" width="380" alt="Sjekken av handlevogna: prosessor og hovedkort passer ikke, minne og kjøler passer, og to hovedkort med riktig sokkel foreslås med knappen Bytt ut">

Reglene sjekker alle delene i handlevogna mot hverandre. Kunden ser hvert steg mens det skjer, og deretter resultatet per punkt: **passer**, **passer ikke** eller **ikke sjekket** (når produktdataene mangler det som trengs). Her bruker prosessoren sokkel LGA 1700, mens hovedkortet har AM5.

Når en del ikke passer, foreslår koden deler som gjør det, hentet fra katalogen med pris og lagerstatus. «Bytt ut» erstatter delen i handlevogna i stedet for å legge til en ny. Etterpå kan kunden sjekke handlevogna på nytt.

### 3. «Mangler jeg noe før kassen?»

<img src="docs/bilder/3-for-kassen.png" width="380" alt="Sjekklisten før kassen: lagring og strømforsyning mangler, skjermkort må sjekkes selv">

Hva som mangler, avhenger av om kunden bygger en ny PC eller oppgraderer en de har, så løsningen spør først. For en ny PC ser koden etter kjøler, skjermkort, minne, lagring og strømforsyning. Om prosessoren har kjøler eller innebygd grafikk, leses fra Multicoms produktnavn. Sier navnet ingenting, blir punktet «Sjekk selv», ikke «Mangler». Ved oppgradering blir alt «Sjekk selv», fordi koden ikke vet hva som står i PC-en fra før.

### 4. Spørsmål med egne ord, og kundeservice

<img src="docs/bilder/4-kundeservice.png" width="380" alt="Kunden spør om i7 4900, som ikke finnes, og ber deretter om kundeservice og får se oppsummeringen før den sendes">

Kunden kan skrive fritt, for eksempel «Passer Ryzen 7 7800X3D med ASUS TUF B650?» eller «Jeg trenger et skjermkort til 5000 kr». Da svarer språkmodellen, som bruker verktøyene beskrevet under.

Bildet viser to ting som var feil i brukertesten og nå er rettet i koden:

- **Et produkt som ikke finnes, blir ikke byttet ut med det nærmeste treffet.** Før svarte løsningen «passer» om i9-14900KF når kunden spurte om «i7 4900». Nå svarer koden selv at produktet ikke finnes og at ingenting er sjekket. Finnes det lignende produkter, spør den «mente du …?».
- **Reglene sjekker produktene kunden spør om.** Før sjekket de handlevogna, selv om spørsmålet gjaldt andre produkter.

Ber kunden om et menneske, lager koden en oppsummering i ren tekst: hva kunden spurte om, handlevogna, hva sjekkene fant, og hele samtalen. Kunden ser teksten før den sendes. Oppsummeringen lages av koden, ikke av språkmodellen, så kundeservice får nøyaktig det som ble sagt.

## Slik er løsningen bygget

```mermaid
flowchart LR
    Kunde([Kunden på multicom.no]) --> Widget["Widget<br/>panelet i nettsiden<br/>(widget/)"]
    Widget -- "spørsmål, side og handlevogn" --> Agent["Agent<br/>(backend/kjopsveileder/agent.py)"]
    Agent -- "knapper og kjente spørsmål" --> Kode["Svar fra kode"]
    Agent <-->|fritekst| Modell["Språkmodell<br/>Gemma lokalt via Ollama"]
    Modell -- verktøykall --> Verktoy["Verktøy"]
    Kode --> Regler["Reglene<br/>kompatibilitet.py, for_kassen.py"]
    Verktoy --> Regler
    Verktoy --> Sok["Produktsøk<br/>vektorsok.py"]
    Regler --> Data[("Produktdata<br/>fra multicom.no")]
    Sok --> Data
    Agent -- "svarblokker (strøm)" --> Widget
```

Løsningen har to deler:

- **Widgeten** ([`widget/`](widget/README.md)) er ett skript på ca. 14 kB som Multicom limer inn på sidene sine. Den leser produktet på siden og handlevogna, viser panelet og tegner svarene: tekst, sjekklister, produktkort og knapper.
- **Backenden** ([`backend/`](backend/README.md)) er en FastAPI-tjeneste. Den tar imot spørsmålet og strømmer svaret tilbake bit for bit. Den lagrer ingen samtaler: widgeten sender historikken med hver melding.

### Slik besvares et spørsmål

1. **Knapper og kjente spørsmål besvares av koden alene**, uten språkmodell: sjekken av handlevogna, sjekklisten før kassen og ønsker om kundeservice. Svaret kommer med en gang og er det samme hver gang.
2. **Spør kunden om noe passer, finner koden produktene i spørsmålet** ([`nevnt.py`](backend/kjopsveileder/nevnt.py)) før språkmodellen svarer. Finnes et produkt ikke, svarer koden selv. Finnes produktene, kjører reglene først, og språkmodellen får resultatet.
3. **Ellers svarer språkmodellen**, og den kan bruke fem verktøy:

   | Verktøy | Hva det gjør |
   |---|---|
   | `sok_produkter` | Søker i katalogen, med filtre for kategori, sokkel, minnetype og pris |
   | `hent_produkt` | Henter alle tekniske data om ett produkt |
   | `vis_produkter` | Viser produktkort. Pris, lager og navn hentes fra katalogen, ikke fra modellen |
   | `sjekk_kompatibilitet` | Kjører reglene. Resultatet vises for kunden direkte fra koden |
   | `tilby_kundeservice` | Tilbyr å sende samtalen til kundeservice |

4. **Til slutt kontrollerer koden teksten fra språkmodellen.** En setning som påstår at deler passer, vises bare hvis reglene i samme svar bekrefter det. Påstår modellen at noe passer uten å ha sjekket, kjøres sjekken likevel og vises for kunden.

### Hva koden avgjør, og hva språkmodellen gjør

| Avgjøres alltid av koden | Språkmodellen |
|---|---|
| Om deler passer sammen | Forstår spørsmålet og velger verktøy |
| Hva som mangler før kassen | Skriver den korte forklaringen |
| Pris, lager og navn på produktkortene | Velger hvilke produkter som skal vises |
| Forslag til riktig hovedkort eller minne, og «Bytt ut» | Svarer på oppfølgingsspørsmål |
| At et produkt ikke finnes | |
| Oppsummeringen til kundeservice | |

### Reglene for om deler passer

Reglene står i [`kompatibilitet.py`](backend/kjopsveileder/kompatibilitet.py). Hvert punkt får ett av tre utfall: **passer**, **passer ikke** eller **ikke sjekket**. Det tredje utfallet brukes når Multicoms data mangler et mål, og da gjetter løsningen aldri ([ADR 0003](docs/adr/0003-byggvalidering-med-ikke-verifisert.md)).

| Punkt | Hva som sammenlignes |
|---|---|
| Prosessor og hovedkort | Sokkel, for eksempel AM5 eller LGA 1700 |
| Minnetype | DDR4 eller DDR5 på minnet, hovedkortet og prosessoren |
| Minnespor og mengde | Antall brikker mot antall spor, og største mengde minne hovedkortet tar |
| Kjøler | At kjøleren støtter prosessorens sokkel |
| Strømforsyning | Watt mot skjermkortets anbefaling, eller mot prosessoren pluss ca. 150 W for resten av maskinen |
| SSD | At hovedkortet har M.2-spor |

Kabinett og Windows-lisens er ikke med. Multicoms data har ingen lisenser, og kabinettene mangler målene en sjekk trenger.

### Produktsøket

Søket ([`vektorsok.py`](backend/kjopsveileder/vektorsok.py)) bruker først harde filtre (kategori, sokkel, minnetype og pris). Deretter slår det sammen to rangeringer: ordtreff på produktnavnet, som fanger modellkoder som «7800X3D», og embeddings fra `bge-m3`, som fanger mening, skrivefeil og blanding av norsk og engelsk. Treff som bare ligner, merkes, slik at modellen sier at produktet ikke finnes i stedet for å late som et lignende produkt er det kunden spurte om.

### Produktdataene

Produktdataene er samlet inn fra multicom.no med en skraper vi skrev selv ([`tools/multicom_scraper/`](tools/multicom_scraper/README.md)), etter avtale med Multicom: én innsamling av offentlige data, bare til bruk i prosjektet. Derfor ligger dataene (`data_test.json`) ikke i repoet ([ADR 0004](docs/adr/0004-datainnhenting-uten-nettleser.md)). Uten dem bruker løsningen oppdiktede demoprodukter (`widget/demo/demokatalog.json`). Skjermbildene over er tatt med dem.

## Hva vi har testet

- **Automatiske tester:** 148 tester av backenden og 95 av skraperen består, og CI kjører dem på hver pull request mot `main`. Testene av backenden bruker en skriptet språkmodell, så de viser at koden og sperrene virker, ikke hvor godt en ekte modell svarer.
- **Etterprøving av funnet fra brukertesten:** de fem spørsmålene som feilet i brukertesten ble kjørt på nytt ([`etterprov_passform.py`](backend/scripts/etterprov_passform.py)). Den opprinnelige versjonen klarte 0 av 5. Etter rettingene klarer løsningen 5 av 5, både med Gemma og med en «verst tenkelig» modell som alltid svarer «Ja, de passer sammen.» uten å sjekke. Rettingene sitter altså i koden, ikke i modellen.
- **Scenarioer mot en ekte modell:** tolv scenarioer, for eksempel feil sokkel, flertydige navn, budsjett og en frustrert kunde, kjøres mot Gemma ([backend/README.md](backend/README.md#scenarioer-mot-en-ekte-modell)). Resultatet er 22 av 24 på hver kjøring. Bare scenario F feiler: Gemma tolker «rundt 5000 kr» som maks 6000 kr.

## Kjente begrensninger

- **Ikke koblet til Multicoms systemer.** Løsningen leser en JSON-fil med produktdata, og handlevogna og kundeservice er koblet til testsiden. Widgeten har krokene Multicom må koble til (`hentHandlevogn`, `leggIHandlevogn`, `fjernFraHandlevogn` og `sendTilKundeservice`), se [widget/README.md](widget/README.md).
- **Tregt med lokal modell.** Gemma bruker fra 7 sekunder til over ett minutt per svar, avhengig av maskinen. Kravet om svar innen 10 sekunder er ikke nådd for spørsmål med egne ord. Knappene svarer med en gang.
- **Mangelfulle data.** Når Multicoms data mangler et mål, blir punktet «ikke sjekket».
- **Bare PC-deler**, og bare de delene reglene over dekker.

## Demoen på GitHub Pages

<https://oskarmk24.github.io/MulticomAgent/> er de samme testsidene som kjøres lokalt (handlevogna og produktsiden, bygget etter multicom.no), med widgeten. Et banner øverst sier at det er en demo fra et studentprosjekt og ikke multicom.no. Sidene bruker bare de oppdiktede demoproduktene, aldri dataene fra Multicom, og er merket slik at søkemotorer ikke skal indeksere dem.

GitHub Pages kan ikke kjøre en server, så backenden kjører i nettleseren i stedet. [Pyodide](https://pyodide.org/) (Python kompilert til WebAssembly) laster de samme filene som backenden bruker (`agent.py`, `kompatibilitet.py`, `for_kassen.py`, `nevnt.py` og resten), og widgetens forespørsler til `/chat` besvares av dem ([`widget/demo/nettleser-backend.js`](widget/demo/nettleser-backend.js)). Åpningen, knappene, reglene, «Bytt ut», sjekklisten, «finnes ikke» og oppsummeringen til kundeservice er derfor den ekte koden, ikke innspilte svar.

Demoen har ingen språkmodell. Spørsmål som bare språkmodellen kan svare på, får et fast svar om det ([`pages/nettleser_backend.py`](pages/nettleser_backend.py)). Første gang siden åpnes, lastes Python ned (noen sekunder).

`.github/workflows/pages.yml` bygger og publiserer demoen ved hver push til `main`. Bygg og prøv den lokalt:

```bash
bash pages/bygg.sh
python3 -m http.server -d _site 8000    # åpne http://localhost:8000
```

## Mappene i repoet

| Mappe | Hva |
|---|---|
| [`widget/`](widget/README.md) | Skriptet Multicom limer inn, og lokale testsider bygget etter multicom.no |
| [`backend/`](backend/README.md) | FastAPI-tjenesten: språkmodell med verktøy, regler for kompatibilitet og produktsøk |
| `pages/` | Byggeskriptet og Python-koblingen for demoen på GitHub Pages, se [over](#demoen-på-github-pages) |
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
- Testsidene ligner multicom.no og bruker Multicoms logo. Lokalt kan de vise de ekte dataene. Versjonen på GitHub Pages har bare de oppdiktede demoproduktene, et banner om at det er en demo og ikke multicom.no, og er merket `noindex`. `pages/bygg.sh` stopper hvis bygget skulle inneholde `data_test.json`.

## Tester

```bash
cd backend && ../.venv/bin/python -m pytest       # Mac
cd backend; ..\.venv\Scripts\python -m pytest     # Windows
```
