# Byggvalidering på tvers av kategorier med tredje utfall «ikke verifisert»

Etter MVP-en skal Spesialist-agenten validere et helt bygg (CPU, Hovedkort, RAM, GPU, PSU, Kabinett, Kjøler, SSD), ikke bare én CPU mot ett hovedkort. Ekte produktdata fra Multicom mangler ofte enkelte mål (f.eks. kabinettets maks GPU-lengde), så et rent TRUE/FALSE-svar ville tvinge oss til enten å gjette «passer» eller å avvise gyldige bygg. Vi besluttet derfor å utvide prinsippet i ADR 0001 til alle byggregler: hver regel er ren, deterministisk Python, og hvert kontrollpunkt får ett av tre utfall: OK, FEIL eller IKKE VERIFISERT. Bygget som helhet blir COMPATIBLE bare når alle kontrollpunkter er OK.

Det samme gjelder identifisering av produkter: et navn som passer med flere produkter i produktdatabasen gir IKKE VERIFISERT med en liste over kandidater, slik at Dialog-agenten spør kunden i stedet for at Spesialisten velger ett selv.

## Consequences

- Dialog-agenten må kunne formidle tre utfall. Ved IKKE VERIFISERT skal den si ærlig hvilket mål som mangler, og be kunden dobbeltsjekke hos produsenten.
- Strømforsyningsregelen uten GPU bruker et fast tillegg for resten av maskinen (`SYSTEM_BASE_POWER_W`). Dette er et bevisst, synlig anslag, ikke et beregnet effektbudsjett.
- Det opprinnelige `check_compatibility` (CPU mot Hovedkort, TRUE/FALSE) ble først beholdt for Test A og B, men er fjernet. Agenten bruker bare byggvalideringen, som kjører samme sokkelregel, så det fantes to veier til samme svar.
