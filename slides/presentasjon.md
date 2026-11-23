---
theme: default
title: Kjøpsveileder for Multicom
info: Løsningen, verdien for kunder og bedrift, og vekstplanen
colorSchema: dark
fonts:
  sans: Lato
  mono: JetBrains Mono
transition: slide-left
mdc: true
---

# Kjøpsveileder for Multicom

Riktige deler, første gang

<div class="mt-12 opacity-70">
Digital kjøpshjelp som settes rett inn i multicom.no
</div>

<!--
Åpning (30 sek): Vi har laget en kjøpshjelp som sørger for at kunden kjøper deler som passer sammen, rett på sidene kunden allerede bruker. Resten av presentasjonen viser løsningen i bruk, og hva den gir kundene og Multicom.
-->

---

# «Passer dette sammen?»

En kunde har en Intel-prosessor og et AMD-hovedkort i handlevogna. Hva gjør kunden i dag?

<div class="grid grid-cols-4 gap-4 mt-8">
  <div class="boks"><div class="ikon">🔎</div>Leser spesifikasjoner på flere produktsider</div>
  <div class="boks"><div class="ikon">💬</div>Spør i forum eller venter på kundeservice</div>
  <div class="boks"><div class="ikon">🤞</div>Kjøper og håper det passer</div>
  <div class="boks"><div class="ikon">↩️</div>Oppdager feilen hjemme og må returnere</div>
</div>

<div class="kilde mt-8">Multicom har nesten 1,5 millioner produkter. Kundene er i hovedsak private, uten fagkunnskap.</div>

<!--
Fortell historien: dette er kjøpet som går galt. Prosessoren bruker LGA 1700, hovedkortet AM5. Det står i spesifikasjonene, men kunden ser det ikke før delene ligger på bordet.
-->

---

# Løsningen

Kjøpshjelp **der kunden allerede er**: på produktsiden og i handlevogna

<div class="grid grid-cols-3 gap-6 mt-10">
  <div class="verdi"><h3>Riktig</h3>Om delene passer, avgjøres av faste regler i kode, ikke av KI som gjetter</div>
  <div class="verdi"><h3>Rask</h3>Svaret kommer mens kunden handler, uten å forlate siden</div>
  <div class="verdi"><h3>Ærlig</h3>Mangler dataene, sier den det, og tilbyr kundeservice</div>
</div>

<div class="mt-10">To knapper på nettsiden: <code>Spør om produktet</code> og <code>Sjekk at delene passer sammen</code></div>

---
layout: two-cols
---

<div class="demo-merke">Demo 1</div>

# Handlevogna stopper feilkjøpet

Kunden trykker «Sjekk at delene passer sammen»

- Hver del sjekkes mot de andre: **sokkel, minne, kjøler**
- Feil vises med forklaring kunden forstår
- Et **hovedkort som passer** foreslås med en gang
- Ett klikk legger det i handlevogna

<div class="gevinst"><b>Kunden:</b> slipper feilkjøp og retur<br><b>Multicom:</b> én retur mindre, salget berges</div>

::right::

<div class="panel-skisse">
  <div class="hode">Sjekk handlevogna</div>
  <div class="punkt feil">✕ Prosessor og hovedkort<br><span>Prosessoren bruker LGA 1700, men hovedkortet har AM5</span></div>
  <div class="punkt ok">✓ Minnetype<br><span>Hovedkortet bruker DDR5, og minnet er DDR5</span></div>
  <div class="punkt ok">✓ Kjøler og prosessor<br><span>Kjøleren støtter sokkel LGA 1700</span></div>
  <div class="kort">ASUS PRIME B760-PLUS · sokkel LGA 1700 <span class="knapp">Legg i handlevogn</span></div>
</div>

<!--
DEMO (1 min), svarer på sekunder fordi sjekken er ren kode:
1. Åpne http://localhost:5173/demo/handlevogn.html?api=http://localhost:8787
2. Vis handlevogna: i9-14900KF og ROG STRIX X870E-E (AM5).
3. Trykk «Sjekk at delene passer sammen». Pek på det røde punktet og forklaringen.
4. Trykk «Legg i handlevogn» på ASUS PRIME B760-PLUS, fjern X870E-E, sjekk igjen: nå passer alt.
Si tydelig at dette er en lokal testside med ekte produktdata fra multicom.no, ikke multicom.no.
-->

---
layout: two-cols
---

<div class="demo-merke">Demo 2</div>

# Produktsiden svarer på spørsmålet

Kunden ser på en prosessor og spør: «Hvilke hovedkort passer?»

- Svarer ut fra **produktet kunden ser på**
- Viser bare produkter som **faktisk passer**, med pris og lagerstatus fra Multicoms data
- Rett i handlevogna med ett klikk

<div class="gevinst"><b>Kunden:</b> finner riktig del uten å lete<br><b>Multicom:</b> mersalg av delene som hører til</div>

::right::

<div class="panel-skisse">
  <div class="hode">Spør om produktet</div>
  <div class="boble">Hvilke hovedkort passer?</div>
  <div class="trinn">✓ Søker etter hovedkort med sokkel LGA 1700</div>
  <div class="svartekst">Prosessoren bruker sokkel LGA 1700. Disse hovedkortene passer:</div>
  <div class="kort">ASUS PRIME B760-PLUS · 1 519,- <span class="knapp">Legg i handlevogn</span></div>
  <div class="kort">ASUS ROG STRIX Z690-A · 5 120,- <span class="knapp">Legg i handlevogn</span></div>
</div>

<!--
DEMO (1–2 min):
1. Åpne http://localhost:5173/demo/produkt.html, prosessoren i9-14900KF.
2. Trykk «Spør om produktet». Panelet åpner blankt. Skriv «Hvilke hovedkort passer?».
3. Vis stegene som vises mens den jobber, og produktkortene.
Viktig: med lokal modell (Gemma) tar svaret 30–90 sekunder. Bruk hostet modell (LLM_PROVIDER=anthropic) til demoen, eller kjør spørsmålet én gang før presentasjonen og vis svaret derfra. Ikke vis testsvar som om de var ekte.
-->

---

<div class="demo-merke">Demo 3</div>

# Ærlig når den ikke vet

<div class="grid grid-cols-3 gap-6 mt-6">
  <div class="verdi"><h3>Produkt som ikke finnes</h3>«Har dere RTX 5090?»<br><span class="dempet">Sier at den ikke finnes i sortimentet nå, og tilbyr lignende. Gjetter ikke hvorfor.</span></div>
  <div class="verdi"><h3>Data som mangler</h3>Kjøleren har ingen oppgitt høyde<br><span class="dempet">Vises som «ikke sjekket», ikke som «passer».</span></div>
  <div class="verdi"><h3>Når et menneske trengs</h3>«Kan jeg snakke med noen?»<br><span class="dempet">Samtalen sendes til kundeservice, så kunden slipper å forklare på nytt.</span></div>
</div>

<div class="gevinst mt-8"><b>Kunden:</b> kan stole på svarene &nbsp;·&nbsp; <b>Multicom:</b> ingen «dum bot» som skader merkevaren</div>

<!--
Dette svarer direkte på det Multicom sa i kartleggingssamtalen: tidligere chatboter har gitt KI-assistenter et dårlig rykte.
Vise «ikke sjekket» live: i handlevogna fra demo 1, fjern be quiet!-kjøleren og legg i «Noctua - NH-D15 G2 chromax.black» fra «Flere produkter». Multicom har ikke oppgitt sokkel for den, så sjekken viser «Kjøler og prosessor: ikke sjekket».
Produkt som ikke finnes: på produktsiden, spør «Har dere RTX 5090?». Med lokal modell tar svaret tid, se notatet i demo 2.
-->

---

# Verdi for kundene

| Smertepunkt i dag | Med kjøpsveilederen |
|---|---|
| Usikker på om delene passer | Sjekkliste med svar på sekunder |
| Leter i spesifikasjoner og forum | Spør på siden, med vanlige ord og skrivefeil |
| Feilkjøp oppdages hjemme | Feilen stoppes før kassen, med et alternativ som passer |
| Venter på kundeservice for enkle spørsmål | Får svar med en gang, og et menneske når det trengs |
| Chatboter som gjetter | Sier fra når den ikke vet |

---

# Verdi for Multicom

<div class="grid grid-cols-2 gap-x-10 gap-y-6 mt-6">
  <div><h3>Færre returer</h3>Feilkjøp av deler som ikke passer stoppes før bestilling</div>
  <div><h3>Avlaster kundeservice</h3>Spørsmål om kompatibilitet besvares direkte. Saker som må til et menneske kommer med samtalen vedlagt</div>
  <div><h3>Høyere konvertering og mersalg</h3>Kunden som ellers ville gitt opp, får et alternativ som passer, og tilbehør som hører til</div>
  <div><h3>Lav integrasjonskostnad</h3>Ett skript på siden. Ingen endring i Multicoms egenutviklede plattform</div>
  <div><h3>Kontroll</h3>Reglene ligger i kode Multicom kan se og endre. Mennesket er med der det trengs</div>
  <div><h3>Innsikt</h3>Hva kundene lurer på, og hvor produktdataene mangler, blir synlig</div>
</div>

<div class="kilde">Gevinstene er forventet, ikke målt ennå. De skal måles i en pilot (se vekstplanen).</div>

---

# Enkel å ta i bruk

Multicom legger til to linjer per side:

```html
<script src="https://<vår-tjeneste>/kjopsveileder.js" defer></script>

<mc-veileder-knapp inngang="produkt"></mc-veileder-knapp>
```

- Produktet leses fra siden. Handlevogna kobles på med to små funksjoner
- Ser ut som resten av butikken, uten å påvirke nettsidens kode
- Svarene kan komme fra en lokal eller en hostet språkmodell, etter hva Multicom ønsker

---

# Korrekte svar, målt

<div class="grid grid-cols-2 gap-10 mt-4">
<div>

### Faste regler der det betyr noe

- Om delene passer avgjøres av **kode**
- Pris og lager kommer fra **dataene**
- Sperrer stopper påstander som ikke er sjekket

</div>
<div>

### Målt på testscenarioer

- **12 scenarioer** fra kravene, kjørt mot en ekte modell
- Riktig produkt øverst i søket: **11 av 12** løse norske søk, mot 8 av 12 før
- Lokal modell, få kjøringer: en pekepinn, ikke en garanti

</div>
</div>

---

# Vekstplan

<div class="tidslinje">
  <div class="fase"><div class="nr">1</div><h3>Pilot</h3>PC-komponenter på multicom.no. Produktside og handlevogn. Halvparten av kundene får veilederen (A/B-test)</div>
  <div class="fase"><div class="nr">2</div><h3>Full drift</h3>Hele komponentsortimentet via Multicoms produktdata eller Clerk. Hostet modell, logging og kostnadskontroll</div>
  <div class="fase"><div class="nr">3</div><h3>Flere områder</h3>Skjermer, nettverk, gaming-utstyr. Svar om retur, frakt og garanti fra Multicoms egne tekster</div>
  <div class="fase"><div class="nr">4</div><h3>Flere butikker</h3>Multicoms fire nettbutikker, og andre nettbutikker med samme behov</div>
</div>

<!--
Fase 4: i kartleggingen ble JDD og Elefun nevnt som bedrifter med samme behov for å koble sammen kompatible produkter. En norsk kjøpshjelp som er rimeligere enn utenlandske verktøy kan bli et tilbud flere SMB-er har råd til.
-->

---

# Slik måler vi gevinsten i piloten

<div class="grid grid-cols-2 gap-x-10 gap-y-6 mt-6">
  <div><h3>Returer</h3>Andel returer av komponenter fordi delene ikke passet, med og uten veileder</div>
  <div><h3>Konvertering</h3>Andel økter som ender med kjøp, med og uten veileder</div>
  <div><h3>Kundeservice</h3>Antall henvendelser om kompatibilitet</div>
  <div><h3>Datakvalitet</h3>Hvor ofte svaret blir «ikke sjekket», og for hvilke produkter</div>
</div>

---
layout: center
class: text-center
---

# Riktige deler, første gang

<div class="mt-6 opacity-80">Tryggere for kunden · færre returer for Multicom · enkel å ta i bruk</div>

<div class="mt-12 opacity-60">Spørsmål?</div>
