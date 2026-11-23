---
theme: default
title: Multicom Kjøpsveileder
info: Digital kjøpshjelp som kan settes rett inn i multicom.no
colorSchema: dark
fonts:
  sans: Lato
  mono: JetBrains Mono
transition: slide-left
mdc: true
---

# Multicom Kjøpsveileder

Digital kjøpshjelp som kan settes rett inn i multicom.no

<div class="mt-12 opacity-70">
Prototype · Branch <code>rewrite/multicom-grensesnitt</code>
</div>

<!--
Talenotater skrives i en HTML-kommentar nederst på hver slide. De vises i presentasjonsvisningen (trykk P).
-->

---
layout: default
---

# Utfordringen

- Multicom har **over 1,2 millioner produkter**, og de fleste kundene er private
- Kunden må vite at delene **passer sammen**, ellers blir det feilkjøp og retur
- Tidligere chatboter har gitt KI-assistenter et dårlig rykte: løsningen må gi **korrekte svar** og ikke oppleves som en «dum bot»
- Plattformen er **egenutviklet**: integrasjonen er den største risikoen

<div class="kilde">Kilde: kartleggingssamtale med Multicom, 22. juni 2026</div>

---
layout: two-cols
---

# Løsningen

Kjøpshjelpen møter kunden **der kunden allerede er**:

- **Produktsiden:** «Spør om produktet»
- **Handlevogna:** «Sjekk at delene passer sammen»

Et panel åpnes fra høyre i Multicoms eget design. Svarene er produktkort og sjekklister, ikke bare tekst.

::right::

<div class="panel-skisse">
  <div class="hode">Sjekk handlevogna</div>
  <div class="punkt feil">✕ Prosessor og hovedkort<br><span>LGA 1700 mot AM5</span></div>
  <div class="punkt ok">✓ Minnetype<br><span>DDR5 og DDR5</span></div>
  <div class="punkt usikker">? Kjølerhøyde<br><span>Ikke oppgitt av produsenten</span></div>
  <div class="kort">ASUS PRIME B760-PLUS · riktig sokkel</div>
</div>

---

# Slik er den bygget

```mermaid {scale: 0.7}
flowchart LR
  K[Kunde] --> W[Widget<br/>på multicom.no]
  W <-- "/chat, svar strømmes" --> B[Backend<br/>FastAPI]
  B --> A[Agent<br/>modell + verktøy]
  A --> R[Regler<br/>i kode]
  A --> S[Søk<br/>filtre + bge-m3]
  R --> D[(Produkt-<br/>data)]
  S --> D
```

- **Widget:** Preact + Vite, bygget til én fil på ca. 15 kB
- **Backend:** Python + FastAPI, lagrer ingen samtaler, kan kjøres i flere kopier
- **Språkmodell:** Ollama lokalt eller Claude, byttes med én innstilling

---

# Hvem bestemmer hva

| Avgjøres av kode | Språkmodellen |
|---|---|
| Om deler passer sammen | Forstår spørsmålet |
| Pris, lager og navn på produktkortene | Velger verktøy og produkter |
| Hele sjekken av handlevogna | Skriver den korte forklaringen |
| Alternativ når sokkelen er feil | |
| Tilbud om kundeservice når kunden ber om et menneske | |

<div class="kilde">Kompatibilitet avgjøres aldri av KI. Mangler data, står det «ikke sjekket», ikke en gjetning.</div>

---

# Sperrer mot «dum bot»

Regler i kode, ikke bare i instruksen til modellen:

<v-clicks>

- Spør kunden om noe **passer**, kjører reglene **før** modellen svarer
- Påstår modellen at noe passer **uten å ha sjekket alt**, kjøres sjekken og vises
- Navn som passer med **flere produkter** («Ryzen 7»): modellen får beskjed om å spørre
- Søketreff merkes som **eksakte** eller **lignende**, så et lignende produkt ikke utgis for det kunden spurte om
- Verktøykall skrevet som tekst, og tekst som gjentar seg, **holdes tilbake**

</v-clicks>

---

# Hva vi har målt

<div class="grid grid-cols-2 gap-8">
<div>

### Scenarioer mot lokal modell (Gemma)

12 scenarioer, bedømt på det kunden ser

- **9 av 12** besto etter forbedret instruks
- B og L rettet i kode: **4 av 4**
- Én kjøring per scenario: en pekepinn

</div>
<div>

### Produktsøk på norske spørringer

| | Ordsøk | Hybrid |
|---|---|---|
| Riktig øverst | 8/12 | **11/12** |
| Blant 3 første | 12/12 | 12/12 |

Evalkatalog, 12 løse spørringer

</div>
</div>

---

# Integrasjon i nettbutikken

To linjer per side:

```html
<script src="https://<vår-tjeneste>/kjopsveileder.js" defer></script>

<mc-veileder-knapp inngang="produkt"></mc-veileder-knapp>
```

Valgfritt, for handlevogna:

```js
window.MulticomVeilederConfig = {
  hentHandlevogn: () => [{ varenr, navn, pris }],
  leggIHandlevogn: async (varenr) => { /* Multicoms egen handlevogn */ },
  api: "https://<vår-tjeneste>",
};
```

Produktet leses fra siden (JSON-LD), så produktsiden virker uten noe mer.

---

# Neste steg

- **Hostet modell:** kjøre scenarioene mot Claude. Gemma bruker 30–90 sekunder per svar
- **Søk som tåler hele sortimentet:** Clerk eller en vektordatabase i stedet for en fil i minnet
- **Drift:** grenser for bruk, logging og overvåking før ekte kunder
- **Flere scenarioer:** løse søk, flere produktområder, ekte kundespørsmål
- **Kjøpsvilkår og vanlige spørsmål:** svar fra Multicoms egne tekster, med kilde

---
layout: center
class: text-center
---

# Spørsmål?

<div class="opacity-70 mt-4">Multicom Kjøpsveileder</div>
