# Multicom Kjøpsveileder

Digital kjøpsveileder for Multicom basert på et multiagent-system for å veilede kunder og validere maskinvarekompatibilitet.

## Language

**Dialog-agent**:
Den kundenære KI-agenten som leder samtalen, avklarer behov og formidler tekniske svar på en pedagogisk måte.
_Avoid_: Chatbot, front-agent, salgsbot

**Spesialist-agent**:
Den interne valideringsagenten som utfører oppslag og maskinvarevalidering i bakgrunnen uten direkte kundekontakt.
_Avoid_: Backend-bot, kontrollør, tekniker-agent

**Kompatibilitet**:
Hvorvidt to eller flere maskinvarekomponenter fysisk og funksjonelt passer sammen, i MVP-en definert ved matchende socket-type.
_Avoid_: Støtte, match, kompatibilitetsgrad

**Socket-type**:
Den standardiserte fysiske sokkelen som definerer grensesnittet mellom prosessor (CPU) og hovedkort (f.eks. AM5, LGA 1700).
_Avoid_: CPU-plattform, prosessorsokkel, plugg

**Produktdatabase**:
Den lokale samlingen av strukturerte produktdata fra Multicom lagret som JSON (`produkter.json`).
_Avoid_: Varekatalog, database, SQL-tabell

**Eskalering**:
Handlingen der samtalen flagges for manuell oppfølging og kunden tilbys overføring til et menneske i kundeservice ved frustrasjon eller uløselige problemer.
_Avoid_: Avbrytelse, feilhåndtering, overføring

**Valideringsforespørsel**:
En intern henvendelse fra Dialog-agenten til Spesialist-agenten via et verktøykall for å sjekke om to spesifikke komponenter passer sammen.
_Avoid_: Kompatibilitetsordre, backend-kall, sjekk-request
