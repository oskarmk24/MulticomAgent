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
Hvorvidt to eller flere maskinvarekomponenter fysisk og funksjonelt passer sammen, avgjort av faste regler som socket-type, minnetype, mål og effekt.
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
En intern henvendelse fra Dialog-agenten til Spesialist-agenten via et verktøykall for å sjekke om to eller flere spesifikke komponenter passer sammen.
_Avoid_: Kompatibilitetsordre, backend-kall, sjekk-request

**Bygg**:
Et sett komponenter fra ulike produktkategorier som kunden vurderer å kjøpe sammen til én PC.
_Avoid_: PC-pakke, oppsett, sammensetning

**Byggvalidering**:
Validering av kompatibilitet mellom alle komponentene i et bygg, ikke bare CPU og hovedkort.
_Avoid_: Helhetssjekk, systemsjekk

**Kontrollpunkt**:
Én kompatibilitetsregel brukt på to komponenter i et bygg, med utfallet OK, FEIL eller ikke verifisert.
_Avoid_: Sjekkpunkt, delsjekk

**Ikke verifisert**:
Utfallet når ingen regel feiler, men kompatibiliteten ikke kan bekreftes fordi en spesifikasjon mangler eller et produkt ikke kan identifiseres entydig.
_Avoid_: Delvis kompatibel, antatt kompatibel, sannsynligvis OK

**FAQ-agent**:
Den interne oppslagsagenten som besvarer spørsmål om frakt, retur og kjøpsbetingelser basert på et isolert vilkårsdokument.
_Avoid_: Hjelpebot, kundeservicebot, supportagent

**Kjøpsvilkår**:
De formelle betingelsene og retningslinjene for handel, frakt, retur og garanti hos Multicom.
_Avoid_: Brukeravtale, forretningsbetingelser, avtaledokument

**Vilkårsoppslag**:
En intern henvendelse til en vektorbasert kunnskapskilde for å finne relevante utdrag fra kjøpsvilkårene.
_Avoid_: FAQ-søk, dokumentsøk, RAG-kall
