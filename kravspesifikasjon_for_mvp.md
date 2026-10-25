# Kravspesifikasjon: MVP for Multicom Kjøpsveileder (Multiagent)

## 1. Prosjektoversikt
**Klient:** Multicom
**Mål:** Utvikle en "proof-of-concept" MVP av en digital kjøpsveileder drevet av et multiagent-system. Løsningen skal digitalisere den analoge butikkselgeren ved å oversette kundens behov til tekniske produktvalg, validere maskinvarekompatibilitet og avlaste kundeservice.
**Målgruppe for testen:** Privatkunder (Persona: 32 år gammel tech-interessert mann) som trenger bekreftelse på at komponenter passer sammen for å unngå feilkjøp.

## 2. Omfang for MVP (Scope)
For å bevise kjernelogikken raskt, avgrenses MVP-en stramt:
*   **Inkludert:** Orkestrering av minimum to KI-agenter (Dialog og Spesialist). Skraping av et begrenset datasett (kun Prosessorer og Hovedkort, ca. 60 produkter totalt). Verktøy for kompatibilitetssjekk (f.eks. sjekk at CPU socket matcher Hovedkort socket). Enkelt chat-grensesnitt.
*   **Ikke inkludert:** Full integrasjon mot Multicoms live-database. Handlekurv-funksjonalitet. Håndtering av mer enn to produktkategorier.

## 3. Teknisk Stack (Industristandard)
Følgende teknologier skal benyttes for utviklingen:
*   **Orkestrering:** Python med `LangGraph` (for tilstandsmaskin/ruting av oppgaver).
*   **Språkmodell (LLM):** Støtte for `Ollama` (lokal testing) og byttbart grensesnitt mot `OpenAI` (gpt-4o) / `Anthropic` (Claude 3.5 Sonnet) via API.
*   **Datauthenting (Scraping):** `Playwright` (for å håndtere dynamisk innhold på Multicoms nettsider).
*   **Datalagring (Mock DB):** Lokal `.json`-fil bygget av skrapeskriptet.
*   **Frontend UI:** `Streamlit` for rask generering av chat-grensesnitt.

## 4. Datagrunnlag og Skraping
Før agentene kan fungere, må det kjøres et isolert skrapeskript med Playwright på Multicoms kategori for CPU og Hovedkort.
Dataen skal lagres i `produkter.json` med følgende påkrevde struktur per objekt:
*   `id` (String - varenummer)
*   `navn` (String - fullt produktnavn)
*   `kategori` (Enum: "CPU", "Hovedkort")
*   `pris` (Integer)
*   `spesifikasjoner` (Object - MÅ inkludere `socket_type` for kompatibilitetssjekk)
*   `url` (String - lenke til produktet)

## 5. Systemarkitektur & Agent-definisjoner
Systemet skal bygges som en LangGraph-graf med en "Router" som styrer informasjonsflyten.

### Agent 1: Dialog-agenten (Front-end)
*   **Rolle:** Møter kunden. Oversetter teknisk sjargong til forståelig språk. Spør om behov og budsjett.
*   **Instruks (System Prompt):** "Du er Multicoms hyggelige og hjelpsomme tekniske rådgiver. Ditt mål er å finne ut hva kunden skal bruke PC-en til og veilede dem til riktig kjøp. Ikke overless kunden med spesifikasjoner. Hvis kunden spør om spesifikke deler passer sammen, ELLER hvis du foreslår deler, MÅ du rute forespørselen til Spesialist-agenten for validering før du svarer kunden."

### Agent 2: Spesialist-agenten (Back-end)
*   **Rolle:** Kjører kompatibilitetssjekker i bakgrunnen. Snakker aldri direkte med kunden.
*   **Verktøy (Tools):** `check_compatibility(cpu_id, motherboard_id)`
*   **Instruks (System Prompt):** "Du er en streng teknisk validator. Du mottar forespørsler fra Dialog-agenten. Bruk verktøyet ditt til å slå opp i produktdatabasen (JSON). Sjekk om 'socket_type' på CPU og Hovedkort er identiske. Returner kun TRUE eller FALSE, sammen med en kort teknisk begrunnelse til Dialog-agenten."

### Agent 3: FAQ-agenten (Valgfri for v1.0, krav for v1.1)
*   **Rolle:** Håndterer spørsmål om frakt, retur og angrerett for å avlaste kundeservice.
*   **Verktøy:** RAG-oppslag i et tekstdokument med Multicoms vilkår.

## 6. Kjernefunksjonalitet (Python Tools)
Følgende funksjoner må utvikles og bindes (bind_tools) til Spesialist-agenten:
1.  `get_product_info(query: str)`: Søker i `produkter.json` etter et spesifikt produkt og returnerer specs.
2.  `check_compatibility(cpu_id: str, motherboard_id: str)`: Henter specs for begge ID-er, sammenligner `socket_type` (f.eks. AM5 mot AM5), og returnerer et boolean-resultat.

## 7. Testkriterier (Brukerhistorier)
Når MVP-en er kjørt opp via `streamlit run app.py`, skal systemet bestå følgende tester:
*   **Test A (Match):** Bruker sier: "Passer AMD Ryzen 5 7600X med ASUS TUF GAMING B650-PLUS?" -> Dialog-agent ruter til Spesialist -> Spesialist sjekker JSON og bekrefter AM5-match -> Dialog-agent svarer kunden bekreftende og oppgir totalpris.
*   **Test B (Feil):** Bruker sier: "Kan jeg bruke Intel Core i7-14700K på det ASUS TUF B650-kortet?" -> Spesialist oppdager LGA 1700 vs AM5 -> Dialog-agent advarer kunden og forklarer pedagogisk hvorfor de ikke passer, samt foreslår et Z790-hovedkort i stedet.
*   **Test C (Eskalering):** Bruker sier: "Jeg er frustrert, dette er for dyrt og ingenting fungerer!" -> Dialog-agent fanger opp sentimentet og tilbyr å sette kunden over til et menneske i kundeservice.