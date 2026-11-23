# Multicom Kjøpsveileder: prosjektet og kravene fra møtet

Grunnlaget er intervjunotatet fra kartleggingssamtalen med Multicom 22. juni 2026. Notatet har ingen nummerert kravliste, så kravene under er hentet fra teksten. Status gjelder per 22. november 2026.

## Kort oppsummert

Notatet peker ut **digital kjøpshjelp og produktveileder** som hovedsporet. Prosjektet er en prototype av denne løsningen, avgrenset til PC-deler.

- **Oppfylt:** prototypen kontrollerer om deler passer sammen, og sier fra når den ikke vet.
- **Delvis oppfylt:** produktsøk, korrekte svar, produktspørsmål, multiagent-system og mennesket i loopen.
- **Ikke oppfylt:** handlekurv, «de som kjøpte dette» og integrasjon mot Multicoms plattform.

Prototypen viser at kjernen er gjennomførbar. Den er ikke klar for kunder.

## Hva prosjektet er

Kunden skriver på vanlig norsk i et chattevindu og får hjelp til å velge PC-deler som passer sammen.

```
Kunde → Dialog-agent (språkmodell) ⇄ Spesialist-agent (faste regler i Python) → Produktdatabase (JSON)
```

- **Dialog-agenten** snakker med kunden og velger når den trenger et søk eller en byggvalidering.
- **Spesialist-agenten** slår opp produkter og avgjør kompatibilitet. Den bruker ikke språkmodell, så selve avgjørelsen er ikke KI-generert ([ADR 0001](adr/0001-deterministic-socket-validation.md)). Dialog-agenten formulerer svaret, og appen viser resultatet og kontrollpunktene direkte fra Spesialist-agenten ved siden av.
- **Teknologi:** LangGraph, Streamlit og en lokal språkmodell (Gemma via Ollama). OpenAI og Anthropic kan velges i stedet.

## Hovedsporet: digital kjøpshjelp

| Krav i notatet | Status | Hva prosjektet gjør | Hva som mangler |
|---|---|---|---|
| Sikre at ting passer sammen | **Oppfylt** for PC-deler | Kontrollerer sokkel, minne, formfaktor, GPU-lengde, kjøler, strømforsyning og M.2 på tvers av et helt bygg | Andre varegrupper. Mange ekte produkter mangler mål |
| Hjelpe kunden å finne riktig produkt i et enormt sortiment | **Delvis** | Søker på kategori, pris, sokkel, lagerstatus og navn. Anbefaler bare produkter fra søket | Prøvd med 57 ekte produkter. Sortimentet er på over 1,2 millioner |
| Gi korrekte svar, ikke oppleves som en «dum bot» | **Delvis** | Regler og kontroller i kode, se neste avsnitt | Ingen dokumentert test med ekte kunder. Svarene tar 12–60 sekunder med lokal modell |
| Produktspørsmål der kunden kan spørre selv | **Delvis** | Kunden kan spørre fritt. Svarene skal bygge på produktdataene | Ikke på produktsidene. FAQ-agenten for kjøpsvilkår er besluttet ([ADR 0002](adr/0002-isolated-faq-agent-rag.md)), men ikke bygget |
| Multiagent-system med spesialiserte agenter per produktområde | **Delvis** | To agenter med adskilte roller: Dialog-agent og Spesialist-agent | Én Spesialist-agent dekker alle kategoriene. Det er ikke én agent per produktområde |
| Mennesket i loopen, KI ikke som fasit | **Delvis** | Frustrasjon, eller et ønske om et menneske, gir tilbud om kundeservice. Usikre punkter merkes «ikke verifisert» | Ikke koblet til kundeservice. Svarene vises uten at et menneske har kontrollert dem |
| Foreslå relaterte produkter («de som kjøpte dette») | **Ikke oppfylt** | Foreslår et annet hovedkort når sokkelen er feil | Forslag basert på kjøpsdata |
| Sjekke handlekurven | **Ikke oppfylt** | Kunden kan skrive inn delene og få dem kontrollert samlet | Kobling til den faktiske handlekurven |

## Hvordan vi sikrer korrekte svar

Multicom la vekt på at tidligere løsninger har gitt KI-assistenter et dårlig rykte. Derfor ligger de viktigste reglene i kode, ikke bare i instruksen til språkmodellen.

| Risiko | Tiltak |
|---|---|
| KI gjetter at deler passer | Faste regler avgjør. Hvert kontrollpunkt blir OK, FEIL eller IKKE VERIFISERT ([ADR 0003](adr/0003-byggvalidering-med-ikke-verifisert.md)). At modellen faktisk ber om kontrollen, styres av instruksen og måles i scenarioene |
| Data mangler | Svaret blir «ikke verifisert», og kunden bes kontrollere hos produsenten |
| Produktnavnet er flertydig | Agenten spør hvilket produkt kunden mener |
| KI finner på en pris | Svaret skrives på nytt én gang, og erstattes ellers med en fast beskjed |
| KI finner på fakta, vilkår eller produkter | Forbudt i instruksen og målt i egne scenarioer, men ikke sperret i kode |

### Hva vi har målt

- **124 automatiske tester** av agenten og **95** av datainnsamlingen består. Testene av agenten bruker falske modeller og viser at koblingene virker.
- **10 av 10 scenarioer** besto med den ekte lokale modellen, med én kjøring hver. De ble kjørt på en **oppdiktet katalog** med 43 produkter, ikke på Multicoms data.
- **Ekte data:** 60 produkter er hentet og 57 eksportert. 21 av de 57 mangler minst ett felt som kontrollene trenger. Alle fire kabinettene mangler mål.

Multicom har godkjent én innsamling på omtrent 10 000 produkter til bruk i prosjektet ([ADR 0004](adr/0004-datainnhenting-uten-nettleser.md)). Den fulle innsamlingen er ikke kjørt.

## Resten av notatet

| Punkt i notatet | Status | Kommentar |
|---|---|---|
| Produktinformasjon i stor skala | Utenfor omfanget | Prosjektet lager ingen produkttekster. Innsamlingen viser hvilke felt som mangler per produkt, og det kan brukes i det arbeidet |
| Integrasjon mot egenutviklet plattform (viktigste risiko) | **Ikke løst** | Agenten leser en JSON-fil og er ikke koblet til butikken. Prosjektet har ingen dokumentert kartlegging av integrasjonsmulighetene |
| Felles behov hos flere bedrifter | Delvis | Oppdelingen i samtale, regler og data kan gjenbrukes. Reglene er laget for PC-deler og må skrives på nytt for andre bransjer |
| Akse 1: prosessoptimalisering | Utenfor omfanget | Verken produkttekster eller rapportering inngår |
| Akse 2: kundeopplevelse og konvertering | Delvis | Retter seg mot feilkjøp, men effekt på feilkjøp og konvertering er ikke målt |
| Akse 3: nye produkter og tjenester | Delvis | Lokal modell gir ingen pris per spørsmål, men driftskostnad er ikke beregnet. Kunde- og kjøpsdata brukes ikke |
| Utredning av kunde- og kjøpsdata | Ikke gjort | Forutsetter tilgang til data fra Multicom |
| Gjennomførbart for studentene | Vist for kjernen | Samtale, søk og byggvalidering virker i prototypen. Integrasjonen gjenstår |

## Viktigste begrensninger

1. **Ingen integrasjon.** Handlekurv, live lagerstatus, kjøpsdata og kundeservice krever tilgang til Multicoms systemer.
2. **Datakvalitet.** Når Multicom ikke har målene, kan ikke agenten bekrefte at delene passer.
3. **Språkmodellen er følsom.** En liten endring i instruksen fikk et scenario til å gå fra 5 av 5 til 0 av 5. Scenarioene må kjøres på nytt etter hver endring.
4. **Kjente feil i visningen.** Et produkt som ikke finnes, vises som «Inkompatibilitet oppdaget». Appen kan vise en totalpris før alle produktene er valgt.
5. **Omfang.** Bare PC-deler, og få ekte produkter.

## Forslag til neste steg

1. Kartlegge integrasjon med Multicom: produktdata, handlekurv og kundeservice.
2. Kjøre den avtalte innsamlingen, og måle scenarioene på ekte data.
3. Teste med ekte kunder under tilsyn av kundeservice.
4. Rette de kjente feilene i visningen.
5. Bygge FAQ-agenten når kjøpsvilkårene er tilgjengelige som kilde.

## Om grunnlaget

Utgaven av notatet som er brukt, går fra punkt 3B til punkt 5. Punkt 4 mangler, så eventuelle krav der er ikke vurdert. Avtalen om datainnsamling er beskrevet slik prosjektet har dokumentert den i ADR 0004.
