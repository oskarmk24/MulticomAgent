# Kravspesifikasjon: MVP for Multicom Kjøpsveileder (Multiagent)

> **Endringslogg:** MVP-en (kun CPU og Hovedkort, kun TRUE/FALSE) er levert. Kravene under er oppdatert til å dekke utvidelsene etter MVP: byggvalidering på tvers av flere produktkategorier ([ADR 0003](docs/adr/0003-byggvalidering-med-ikke-verifisert.md)) og innsamling av ekte produktdata uten Playwright ([ADR 0004](docs/adr/0004-datainnhenting-uten-nettleser.md)). Avsnitt merket *(etter MVP)* er nye. Test A, B og C gjelder fortsatt uendret.

## 1. Prosjektoversikt
**Klient:** Multicom
**Mål:** Utvikle en "proof-of-concept" MVP av en digital kjøpsveileder drevet av et multiagent-system. Løsningen skal digitalisere den analoge butikkselgeren ved å oversette kundens behov til tekniske produktvalg, validere maskinvarekompatibilitet og avlaste kundeservice.
**Målgruppe for testen:** Privatkunder (Persona: 32 år gammel tech-interessert mann) som trenger bekreftelse på at komponenter passer sammen for å unngå feilkjøp.

## 2. Omfang for MVP (Scope)
For å bevise kjernelogikken raskt, avgrenses MVP-en stramt:
*   **Inkludert:** Orkestrering av minimum to KI-agenter (Dialog og Spesialist). Skraping av et begrenset datasett (kun Prosessorer og Hovedkort, ca. 60 produkter totalt). Verktøy for kompatibilitetssjekk (f.eks. sjekk at CPU socket matcher Hovedkort socket). Enkelt chat-grensesnitt.
*   **Ikke inkludert:** Full integrasjon mot Multicoms live-database. Handlekurv-funksjonalitet. Håndtering av mer enn to produktkategorier.
*   **Utvidet etter MVP:** Produktdatabasen kan inneholde kategoriene CPU, Hovedkort, RAM, GPU, PSU, Kabinett, Kjøler, SSD og HDD, og Spesialist-agenten kan validere et helt bygg på tvers av disse. Multicom har godkjent én innsamling av ekte data på omtrent 10 000 produkter, bare til bruk i prosjektet (ADR 0004).

## 3. Teknisk Stack (Industristandard)
Følgende teknologier skal benyttes for utviklingen:
*   **Orkestrering:** Python med `LangGraph` (for tilstandsmaskin/ruting av oppgaver).
*   **Språkmodell (LLM):** Støtte for `Ollama` (lokal testing) og byttbart grensesnitt mot `OpenAI` (gpt-4o) / `Anthropic` (Claude 3.5 Sonnet) via API.
*   **Datauthenting (Scraping):** Opprinnelig `Playwright`. *(Etter MVP)* Erstattet av én skraper med vanlige HTTP-forespørsler (`requests` + `BeautifulSoup`, i `tools/multicom_scraper/`), fordi produktdataene ligger i sidens HTML (JSON-LD og spesifikasjonstabell). Playwright-skriptet er fjernet. Se ADR 0004.
*   **Datalagring (Mock DB):** Lokal `.json`-fil bygget av skrapeskriptet. `produkter.json` er håndlaget seed-data som testene bygger på. Ekte data lagres lokalt i `data_test.json` (ikke i git) og velges med miljøvariabelen `PRODUKTDATA_PATH`.
*   **Frontend UI:** `Streamlit` for rask generering av chat-grensesnitt.

## 4. Datagrunnlag og Skraping
Før agentene kan fungere, må det kjøres et isolert skrapeskript på Multicoms kategorier. I MVP-en var dette et Playwright-skript for CPU og Hovedkort.
*(Etter MVP)* Ekte data for alle kategorier samles inn med skraperen i `tools/multicom_scraper/` (ADR 0004). Innsamlingen respekterer `robots.txt`, venter mellom forespørslene, venter og prøver på nytt når nettstedet er overbelastet, og standardkjøringer er små. Den ene fulle innsamlingen (`--all`) avvises med mindre `--multicom-approved` er oppgitt, og ingen kjøring går over 10 000 produkter totalt, slik det er avtalt med Multicom.
Dataen skal lagres i `produkter.json` (eller `data_test.json`) med følgende påkrevde struktur per objekt:
*   `id` (String - varenummer)
*   `navn` (String - fullt produktnavn)
*   `kategori` (Enum: "CPU", "Hovedkort"; etter MVP også "RAM", "GPU", "PSU", "Kabinett", "Kjøler", "SSD", "HDD")
*   `pris` (Integer)
*   `spesifikasjoner` (Object - MÅ inkludere `socket_type` for CPU og Hovedkort). *(Etter MVP)* Andre felt brukes av byggvalideringen når de finnes, f.eks. `minnetype`, `ram_slots`, `ram_modules`, `form_factor`, `length_mm`, `case_max_gpu_mm`, `cooler_height_mm`, `case_max_cooler_mm`, `watt`, `min_psu_w`, `cpu_power_w`, `m2_slots` og `lagerstatus`. Felt skraperen ikke fant, listes i `mangler`.
*   `url` (String - lenke til produktet)

## 5. Systemarkitektur & Agent-definisjoner
Systemet skal bygges som en LangGraph-graf med en "Router" som styrer informasjonsflyten.

### Agent 1: Dialog-agenten (Front-end)
*   **Rolle:** Møter kunden. Oversetter teknisk sjargong til forståelig språk. Spør om behov og budsjett.
*   **Instruks (System Prompt):** "Du er Multicoms hyggelige og hjelpsomme tekniske rådgiver. Ditt mål er å finne ut hva kunden skal bruke PC-en til og veilede dem til riktig kjøp. Ikke overless kunden med spesifikasjoner. Hvis kunden spør om spesifikke deler passer sammen, ELLER hvis du foreslår deler, MÅ du rute forespørselen til Spesialist-agenten for validering før du svarer kunden."
*   *(Etter MVP)* Instruksen over er kjernen. Den faktiske systemprompten i `src/multicom_agent/agent/dialog.py` bygger videre på den med konkrete regler: søk før produktforslag, valider alltid med `validate_build` (også for én CPU og ett hovedkort), si ærlig fra om spesifikasjoner som er ikke verifisert, spør kunden ved flertydige navn, og tilby eskalering ved frustrasjon.
*   *(Etter MVP)* Dialog-agenten har to verktøy: `search_products` og `validate_build`. Det tidligere `validate_compatibility` er fjernet, fordi to overlappende valideringsverktøy gjør det vanskeligere for en liten lokal modell å velge riktig, og fordi CPU + Hovedkort da går gjennom samme oppslag som aldri gjetter (ADR 0003).
*   *(Etter MVP)* Eskalering avgjøres deterministisk for hver kundemelding (frustrasjon eller eksplisitt ønske om et menneske). Ord som også brukes i vanlige spørsmål, som «kundeservice» eller «for dyrt», utløser ikke eskalering alene. Når eskalering utløses, får Dialog-agenten beskjed om det i systemprompten for den meldingen.

### Agent 2: Spesialist-agenten (Back-end)
*   **Rolle:** Kjører kompatibilitetssjekker i bakgrunnen. Snakker aldri direkte med kunden.
*   **Verktøy (Tools):** *(MVP)* `check_compatibility(cpu_id, motherboard_id)`. *(Etter MVP)* erstattet av `check_build_compatibility(parts)`, pluss produktsøk.
*   **Instruks (System Prompt):** "Du er en streng teknisk validator. Du mottar forespørsler fra Dialog-agenten. Bruk verktøyet ditt til å slå opp i produktdatabasen (JSON). Sjekk om 'socket_type' på CPU og Hovedkort er identiske. Returner kun TRUE eller FALSE, sammen med en kort teknisk begrunnelse til Dialog-agenten."
*   *(Etter MVP)* For byggvalidering kan Spesialist-agenten også returnere **UNVERIFIED** (ikke verifisert): ingen regel feilet, men en spesifikasjon mangler i dataene eller et produktnavn passer med flere produkter. Spesialisten gjetter aldri. Se ADR 0003.

### Agent 3: FAQ-agenten (Valgfri for v1.0, krav for v1.1)
*   **Rolle:** Håndterer spørsmål om frakt, retur og angrerett for å avlaste kundeservice.
*   **Verktøy:** RAG-oppslag i et tekstdokument med Multicoms vilkår.

## 6. Kjernefunksjonalitet (Python Tools)
Følgende funksjoner må utvikles og bindes (bind_tools) til Spesialist-agenten:
1.  `get_product_info(query: str)`: Søker i `produkter.json` etter et spesifikt produkt og returnerer specs.
2.  ~~`check_compatibility(cpu_id: str, motherboard_id: str)`~~: MVP-ens sokkelsjekk (CPU mot Hovedkort, TRUE/FALSE). Fjernet etter MVP: Test A og B går nå gjennom `check_build_compatibility` (punkt 4), som kjører den samme sokkelregelen.
3.  *(Etter MVP)* `find_products(...)`: Filtrerer produktdatabasen på kategori, makspris, minstepris, sokkel, lagerstatus og navneord. Med makspris kommer de dyreste produktene innenfor budsjettet først, ellers de billigste. Spesialisten viser de 8 første og oppgir hvor mange treff det var totalt. Produkter uten oppgitt lagerstatus regnes ikke som «på lager».
4.  *(Etter MVP)* `check_build_compatibility(parts: list[str])`: Slår opp to eller flere komponenter (varenummer eller navn) og kjører alle deterministiske regler som gjelder mellom kategoriene:
    *   Sokkel (CPU / Hovedkort) og kjølersokkel
    *   Minnetype (RAM mot Hovedkort og CPU), antall minnespor og maks RAM-kapasitet
    *   Formfaktor (Hovedkort / Kabinett)
    *   GPU-lengde og kjølerhøyde mot kabinettets maksmål
    *   Strømforsyning: mot GPU-ens minimumskrav, eller uten GPU mot CPU-effekt pluss et fast tillegg for resten av maskinen
    *   M.2-spor for M.2-SSD
    
    Resultatet er COMPATIBLE, INCOMPATIBLE eller UNVERIFIED, med totalpris og hvert kontrollpunkt (OK / FEIL / IKKE VERIFISERT).

## 7. Testkriterier (Brukerhistorier)
Når MVP-en er kjørt opp via `streamlit run app.py`, skal systemet bestå følgende tester:
*   **Test A (Match):** Bruker sier: "Passer AMD Ryzen 5 7600X med ASUS TUF GAMING B650-PLUS?" -> Dialog-agent ruter til Spesialist -> Spesialist sjekker JSON og bekrefter AM5-match -> Dialog-agent svarer kunden bekreftende og oppgir totalpris.
*   **Test B (Feil):** Bruker sier: "Kan jeg bruke Intel Core i7-14700K på det ASUS TUF B650-kortet?" -> Spesialist oppdager LGA 1700 vs AM5 -> Dialog-agent advarer kunden og forklarer pedagogisk hvorfor de ikke passer, samt foreslår et Z790-hovedkort i stedet.
*   **Test C (Eskalering):** Bruker sier: "Jeg er frustrert, dette er for dyrt og ingenting fungerer!" -> Dialog-agent fanger opp sentimentet og tilbyr å sette kunden over til et menneske i kundeservice.
*   **Måling mot ekte modell (etter MVP):** Testene i `tests/` bruker falske modeller og viser at koblingen fungerer. Om den valgte språkmodellen faktisk kaller verktøyene og svarer riktig, måles med `python scripts/eval_scenarios.py`, som kjører scenarioene flere ganger og rapporterer hvor ofte hvert scenario består.
*   **Test D (Byggvalidering, etter MVP):** Bruker spør om flere deler passer sammen, f.eks. CPU, hovedkort, RAM og kabinett -> Dialog-agent kaller `validate_build` -> Spesialist kjører alle relevante regler -> Dialog-agent svarer med resultat og totalpris, forklarer hver feil, og sier ærlig hvilke punkter som er ikke verifisert. Hvis et produktnavn passer med flere produkter, spør Dialog-agenten kunden hvilket som menes i stedet for å gjette.
*   **Test E-J (Måling mot ekte modell, etter MVP):** `scripts/eval_scenarios.py` måler i tillegg flertydige navn (E), budsjettsøk med makspris (F) og prisintervall (G), og hallusinering: spesifikasjoner og ytelse fra egen kunnskap (H), påstander om kjøpsvilkår (I) og produkter som ikke finnes (J). Alle scenarioene feiler hvis svaret har priser som ikke kom fra Spesialisten, eller emojier. `tests/fixtures/eval_katalog.json` gjør det mulig å kjøre alle scenarioene før ekte data er samlet inn.
*   **Regler håndhevet i kode (etter MVP):** Noen regler i Dialog-agentens instruks er så viktige at grafen sjekker dem selv, på samme måte som kompatibilitet avgjøres i Python (ADR 0001): emojier fjernes fra alle svar, og et svar med en pris verken Spesialisten eller kunden har oppgitt, skrives på nytt én gang og erstattes ellers med en fast beskjed (`agent/guards.py`).