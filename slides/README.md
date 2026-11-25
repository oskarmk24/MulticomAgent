# Presentasjoner med Slidev

Presentasjoner skrives i Markdown i `slides.md` og vises med [Slidev](https://sli.dev). Multicoms farger ligger i `styles/index.css` og brukes automatisk.

## Kjør

```bash
cd slides
npm install
npm run dev        # http://localhost:3030, oppdateres når du lagrer
```

| Kommando | Hva |
|---|---|
| `npm run dev` | Viser presentasjonen. `P` gir presentasjonsvisning med talenotater, `O` gir oversikt |
| `npm run build` | Lager en statisk nettside i `dist/` |
| `npm run export` | Lager PDF. Første gang må du kjøre `npm install -D playwright-chromium` |

## Presentasjonene

| Fil | Kjør | Innhold |
|---|---|---|
| `slides.md` | `npm run dev` | Kort oversikt over prosjektet |
| `presentasjon.md` | `npm run presentasjon` | Løsningen med demo, verdi for kunder og Multicom, og vekstplan. Talenotatene (`P`) har manus for demoen |

Flere presentasjoner: lag en ny fil, f.eks. `demo.md`, og kjør `npx slidev demo.md`.

## Det viktigste i syntaksen

```md
---
layout: two-cols        # cover, center, section, two-cols, image-right ...
---

# Tittel

- Punkt med **utheving** (vises i Multicom-grønt)

::right::

Innhold i høyre kolonne

<!-- Talenotater: vises bare i presentasjonsvisningen -->
```

- `---` skiller slides. Rett etter kan du ha innstillinger for den sliden mellom to `---`.
- `<v-clicks>` rundt en liste viser ett punkt per klikk.
- Kodeblokker med ` ```mermaid ` blir diagrammer.
- Bilder legges i `public/` og brukes som `![](/bilde.png)`.

Mer i [dokumentasjonen til Slidev](https://sli.dev/guide/syntax).
