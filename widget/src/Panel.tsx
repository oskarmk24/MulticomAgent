import { useEffect, useRef, useState } from "preact/hooks";
import type { Blokk, Inngang, Kontekst, Melding, Tidligere, VertConfig } from "./typer";
import { byggKontekst } from "./kontekst";
import { brukerTestsvar, hentSvar } from "./svarkilde";
import { BlokkVisning } from "./blokker/Blokker";

export type ApneDetalj = { inngang: Inngang };

/** Streamed text continues the last text block, or starts a new one after a card or checklist. */
function leggTilTekst(blokker: Blokk[], biter: string): Blokk[] {
  const siste = blokker[blokker.length - 1];
  if (siste?.type === "tekst") return [...blokker.slice(0, -1), { type: "tekst", tekst: siste.tekst + biter }];
  return [...blokker, { type: "tekst", tekst: biter }];
}

function somHistorikk(meldinger: Melding[]): Tidligere[] {
  return meldinger
    .map((m): Tidligere =>
      m.rolle === "kunde"
        ? { rolle: "kunde", tekst: m.tekst }
        : {
            rolle: "veileder",
            tekst: m.blokker
              .map((b) => (b.type === "tekst" ? b.tekst : b.type === "produktkort" ? `[Viste ${b.vare.navn} (${b.vare.varenr})]` : ""))
              .filter(Boolean)
              .join("\n"),
          },
    )
    .filter((t) => t.tekst.trim());
}

const titler: Record<Inngang, string> = {
  produkt: "Spør om produktet",
  handlevogn: "Sjekk handlevogna",
  generell: "Kjøpsveileder",
};

export function Panel({ buss, config }: { buss: EventTarget; config: VertConfig }) {
  const [apen, settApen] = useState(false);
  const [inngang, settInngang] = useState<Inngang>("generell");
  const [meldinger, settMeldinger] = useState<Melding[]>([]);
  const [jobber, settJobber] = useState(false);
  const [utkast, settUtkast] = useState("");
  const avbryt = useRef<AbortController | null>(null);
  const kontekst = useRef<Kontekst | null>(null);
  const forrigeFokus = useRef<HTMLElement | null>(null);
  const inndata = useRef<HTMLTextAreaElement>(null);
  const logg = useRef<HTMLDivElement>(null);

  const kjor = async (melding: string | null, k: Kontekst, historikk: Tidligere[] = []) => {
    avbryt.current?.abort();
    const kontroll = new AbortController();
    avbryt.current = kontroll;
    settJobber(true);
    settMeldinger((m) => [
      ...m,
      ...(melding ? [{ rolle: "kunde", tekst: melding } as Melding] : []),
      { rolle: "veileder", blokker: [], trinn: [], ferdig: false },
    ]);
    const oppdaterSiste = (f: (m: Extract<Melding, { rolle: "veileder" }>) => Melding) =>
      settMeldinger((alle) => {
        const siste = alle[alle.length - 1];
        return siste?.rolle === "veileder" ? [...alle.slice(0, -1), f(siste)] : alle;
      });
    try {
      for await (const h of hentSvar(melding, k, historikk, config, kontroll.signal)) {
        if (h.type === "trinn") oppdaterSiste((s) => ({ ...s, trinn: [...s.trinn, h.tekst] }));
        else if (h.type === "blokk") oppdaterSiste((s) => ({ ...s, blokker: [...s.blokker, h.blokk] }));
        else if (h.type === "tekst_delta") oppdaterSiste((s) => ({ ...s, blokker: leggTilTekst(s.blokker, h.tekst) }));
      }
      oppdaterSiste((s) => ({ ...s, ferdig: true }));
    } catch (e) {
      if ((e as Error).name === "AbortError") return;
      oppdaterSiste((s) => ({
        ...s,
        ferdig: true,
        blokker: [...s.blokker, { type: "tekst", tekst: "Beklager, noe gikk galt. Prøv igjen, eller kontakt kundeservice." }],
      }));
    } finally {
      if (avbryt.current === kontroll) settJobber(false);
    }
  };

  useEffect(() => {
    const vedApne = async (e: Event) => {
      const ny = (e as CustomEvent<ApneDetalj>).detail.inngang;
      forrigeFokus.current = (document.activeElement as HTMLElement) ?? null;
      settApen(true);
      // The panel opens blank and waits for the customer. The exception is the cart button,
      // whose label ("Sjekk at delene passer sammen") asks for the check, so it runs straight away
      // and starts fresh each time, because the cart may have changed.
      // Reopening from the same product keeps the conversation.
      if (ny === "handlevogn" || ny !== inngang) {
        settInngang(ny);
        settMeldinger([]);
      }
      if (ny === "handlevogn") {
        const k = await byggKontekst(ny, config);
        kontekst.current = k;
        kjor(null, k);
      }
    };
    const vedLukk = () => settApen(false);
    buss.addEventListener("apne", vedApne);
    buss.addEventListener("lukk", vedLukk);
    buss.dispatchEvent(new Event("klar"));
    return () => {
      buss.removeEventListener("apne", vedApne);
      buss.removeEventListener("lukk", vedLukk);
    };
  }, [inngang, meldinger.length]);

  useEffect(() => {
    if (apen) setTimeout(() => inndata.current?.focus(), 220);
    else forrigeFokus.current?.focus?.();
  }, [apen]);

  useEffect(() => {
    logg.current?.scrollTo({ top: logg.current.scrollHeight, behavior: "smooth" });
  }, [meldinger]);

  const send = async (tekst: string) => {
    const t = tekst.trim();
    if (!t || jobber) return;
    settUtkast("");
    const k = await byggKontekst(inngang, config);
    kontekst.current = k;
    kjor(t, k, somHistorikk(meldinger));
  };

  const sisteVeileder = meldinger.map((m) => m.rolle).lastIndexOf("veileder");

  return (
    <div class={`rot ${apen ? "apen" : ""}`} onKeyDown={(e) => e.key === "Escape" && settApen(false)}>
      <div class="bakteppe" onClick={() => settApen(false)} aria-hidden="true" />
      <aside class="panel" role="dialog" aria-modal="false" aria-labelledby="mc-tittel" aria-hidden={!apen} inert={!apen}>
        <header class="panel-hode">
          <div>
            <div class="panel-overtittel">
              Multicom Kjøpsveileder <span class="beta">Beta</span>
            </div>
            <h2 id="mc-tittel" class="panel-tittel">{titler[inngang]}</h2>
          </div>
          <button class="lukk" onClick={() => settApen(false)} aria-label="Lukk kjøpsveilederen">
            <svg viewBox="0 0 24 24" width="20" height="20"><path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round" /></svg>
          </button>
        </header>

        <div class="logg" ref={logg} aria-live="polite">
          {meldinger.map((m, i) =>
            m.rolle === "kunde" ? (
              <div key={i} class="boble-kunde">{m.tekst}</div>
            ) : (
              <div key={i} class="svar">
                {m.trinn.length > 0 && (
                  <ol class={`trinn ${m.ferdig ? "trinn-ferdig" : ""}`} aria-label="Hva veilederen gjør">
                    {m.trinn.map((t, j) => {
                      const aktiv = !m.ferdig && j === m.trinn.length - 1 && m.blokker.length === 0;
                      return (
                        <li key={j} class={aktiv ? "aktiv" : ""}>
                          <span class="trinn-ikon" aria-hidden="true">{aktiv ? <span class="spinner" /> : "✓"}</span>
                          {t}
                        </li>
                      );
                    })}
                  </ol>
                )}
                {!m.ferdig && m.trinn.length === 0 && m.blokker.length === 0 && (
                  <div class="skriver" aria-label="Veilederen skriver"><span /><span /><span /></div>
                )}
                {m.blokker.map((b, j) => (
                  <BlokkVisning key={j} blokk={b} config={config} sisteMelding={i === sisteVeileder && m.ferdig} sporOm={send} />
                ))}
              </div>
            ),
          )}
        </div>

        <form
          class="skriv"
          onSubmit={(e) => {
            e.preventDefault();
            send(utkast);
          }}
        >
          <label class="skjult" for="mc-inndata">Skriv et spørsmål</label>
          <textarea
            id="mc-inndata"
            ref={inndata}
            rows={1}
            placeholder="Skriv et spørsmål …"
            value={utkast}
            onInput={(e) => settUtkast((e.target as HTMLTextAreaElement).value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(utkast);
              }
            }}
          />
          <button class="send" type="submit" disabled={jobber || !utkast.trim()} aria-label="Send">
            <svg viewBox="0 0 24 24" width="20" height="20"><path d="M4 12h14M13 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" /></svg>
          </button>
        </form>
        <p class="fot">
          {brukerTestsvar(config) ? "Testsvar: ikke koblet til produktdata ennå. " : ""}
          Svarene bygger på Multicoms produktdata. Er du usikker, spør kundeservice.
        </p>
      </aside>
    </div>
  );
}
