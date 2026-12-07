import { useEffect, useState } from "preact/hooks";
import type { Blokk, Huskepunkt, Kontrollpunkt, Vare, VertConfig } from "../typer";

// "2026-11-20" -> "20.11.2026".
const dato = (iso: string) => iso.split("-").reverse().join(".");

export const kroner = (n: number) => `${n.toLocaleString("nb-NO").replace(/ /g, " ")},-`;

/** Renders **bold** without innerHTML, so text from the model can never inject markup. */
export function Tekst({ tekst }: { tekst: string }) {
  const deler = tekst.trim().split(/(\*\*[^*]+\*\*)/g);
  return (
    <p class="tekst">
      {deler.map((d, i) => (d.startsWith("**") && d.endsWith("**") ? <strong key={i}>{d.slice(2, -2)}</strong> : d))}
    </p>
  );
}

/** Sent when a card has replaced a part, so the other cards offered for the same part stop offering it. */
const BYTTET = "mc-veileder-byttet";

/** The cart button the backend answers in code (KNAPP_SJEKK_HANDLEVOGN in backend/kjopsveileder/agent.py). */
export const SJEKK_HANDLEVOGNA = "Sjekk at delene passer sammen";

export function Produktkort({
  vare,
  begrunnelse,
  erstatter,
  config,
  sporOm,
}: {
  vare: Vare;
  begrunnelse?: string;
  erstatter?: string;
  config: VertConfig;
  /** Given, a swapped card offers to check the cart again. */
  sporOm?: (s: string) => void;
}) {
  const [lagtTil, settLagtTil] = useState<"nei" | "jobber" | "ja" | "feil">("nei");
  const [alleredeByttet, settAlleredeByttet] = useState(false);
  // "Bytt ut" when this part would replace one in the cart and the shop lets the widget take items out.
  const bytter = Boolean(erstatter && config.fjernFraHandlevogn && !alleredeByttet);

  useEffect(() => {
    if (!erstatter) return;
    const vedBytte = (e: Event) => {
      const d = (e as CustomEvent<{ erstatter: string; varenr: string }>).detail;
      if (d.erstatter === erstatter && d.varenr !== vare.varenr) settAlleredeByttet(true);
    };
    window.addEventListener(BYTTET, vedBytte);
    return () => window.removeEventListener(BYTTET, vedBytte);
  }, [erstatter, vare.varenr]);

  const leggTil = async () => {
    if (!config.leggIHandlevogn) return;
    settLagtTil("jobber");
    try {
      // Add first, then remove: if adding fails, the customer still has the old part.
      await config.leggIHandlevogn(vare.varenr);
      if (bytter && erstatter) {
        await config.fjernFraHandlevogn!(erstatter);
        window.dispatchEvent(new CustomEvent(BYTTET, { detail: { erstatter, varenr: vare.varenr } }));
      }
      settLagtTil("ja");
    } catch {
      settLagtTil("feil");
    }
  };
  const knappetekst =
    lagtTil === "ja" ? (bytter ? "Byttet ut ✓" : "Lagt i handlevogn ✓") : lagtTil === "feil" ? "Prøv igjen" : bytter ? "Bytt ut" : "Legg i handlevogn";
  return (
    <article class="produktkort">
      <div class="produktkort-bilde" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="28" height="28"><rect x="4" y="4" width="16" height="16" rx="2" fill="none" stroke="currentColor" stroke-width="1.5" /><rect x="8" y="8" width="8" height="8" rx="1" fill="currentColor" opacity=".35" /></svg>
      </div>
      <div class="produktkort-innhold">
        <a class="produktkort-navn" href={vare.url} target="_top">{vare.navn}</a>
        {begrunnelse && <p class="produktkort-grunn">{begrunnelse}</p>}
        <div class="produktkort-rad">
          <span class="pris">{kroner(vare.pris)}</span>
          {vare.lagerstatus && <span class="lager"><span class="prikk" aria-hidden="true" />{vare.lagerstatus}</span>}
        </div>
        {vare.data_hentet && <p class="produktkort-dato">Pris og lager per {dato(vare.data_hentet)}</p>}
        {config.leggIHandlevogn ? (
          <button class="knapp knapp-lime knapp-liten" onClick={leggTil} disabled={lagtTil === "jobber" || lagtTil === "ja"}>
            {knappetekst}
          </button>
        ) : (
          <a class="knapp knapp-lime knapp-liten" href={vare.url} target="_top">Se produktet</a>
        )}
        {bytter && lagtTil === "ja" && sporOm && (
          <button class="lenkeknapp" onClick={() => sporOm(SJEKK_HANDLEVOGNA)}>Sjekk handlevogna på nytt</button>
        )}
      </div>
    </article>
  );
}

const statusTekst: Record<Kontrollpunkt["status"], string> = {
  ok: "Passer",
  feil: "Passer ikke",
  ikke_verifisert: "Ikke sjekket",
};

function StatusIkon({ status }: { status: Kontrollpunkt["status"] }) {
  const sti =
    status === "ok" ? "M7 12.5l3 3 7-7" : status === "feil" ? "M8 8l8 8M16 8l-8 8" : "M10 9.5a2 2 0 113 1.7c-.7.4-1 1-1 1.8M12 16.5v.01";
  return (
    <span class={`status-ikon status-${status}`} aria-hidden="true">
      <svg viewBox="0 0 24 24" width="16" height="16"><path d={sti} fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" /></svg>
    </span>
  );
}

export function Kompatibilitet({ tittel, punkter }: { tittel: string; punkter: Kontrollpunkt[] }) {
  return (
    <section class="kompatibilitet" aria-label="Kompatibilitetssjekk">
      <h3 class="kompatibilitet-tittel">{tittel}</h3>
      <ul>
        {punkter.map((p, i) => (
          <li key={i} class={`punkt punkt-${p.status}`} style={{ animationDelay: `${i * 140}ms` }}>
            <StatusIkon status={p.status} />
            <div>
              <div class="punkt-hode">
                <span class="punkt-tittel">{p.tittel}</span>
                <span class={`merke merke-${p.status}`}>{statusTekst[p.status]}</span>
              </div>
              <p class="punkt-forklaring">{p.forklaring}</p>
            </div>
          </li>
        ))}
      </ul>
      <p class="kompatibilitet-kilde">Sjekket mot produktdataene, ikke gjettet av KI.</p>
    </section>
  );
}

/** "6 ting mangler", "1 å sjekke", or both. */
function oppsummering(punkter: Huskepunkt[]): string {
  const mangler = punkter.filter((p) => p.alvor === "mangler").length;
  const usikre = punkter.length - mangler;
  const deler = [];
  if (mangler) deler.push(`${mangler} ting mangler`);
  if (usikre) deler.push(`${usikre} å sjekke`);
  return deler.join(", ");
}

/** The checklist before checkout: what the build still needs. Kept apart from the compatibility
 *  check, because a missing part is not a part that does not fit. Folded to one line naming the
 *  gaps unless the customer asked for it: the full list after the check was too much at once. */
export function Huskeliste({
  blokk,
  config,
  sporOm,
}: {
  blokk: Extract<Blokk, { type: "huskeliste" }>;
  config: VertConfig;
  sporOm: (s: string) => void;
}) {
  const { tittel, punkter, kort = [], sporsmal = [], apen = false } = blokk;
  const navn = punkter.map((p, i) => (i === 0 ? p.tittel : p.tittel.charAt(0).toLowerCase() + p.tittel.slice(1)));
  const harMangler = punkter.some((p) => p.alvor === "mangler");
  return (
    <details class="kompatibilitet huskeliste" open={apen}>
      <summary class="huskeliste-sammendrag">
        <span class={`status-ikon status-${harMangler ? "mangler" : "usikker"}`} aria-hidden="true">
          <svg viewBox="0 0 24 24" width="16" height="16">
            <path d={harMangler ? "M12 7v10M7 12h10" : "M10 9.5a2 2 0 113 1.7c-.7.4-1 1-1 1.8M12 16.5v.01"} fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" />
          </svg>
        </span>
        <span class="huskeliste-tekst">
          <span class="punkt-tittel">{tittel}: {oppsummering(punkter)}</span>
          <span class="punkt-forklaring">{navn.join(", ")}</span>
        </span>
        <svg class="huskeliste-pil" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
          <path d="M7 10l5 5 5-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </summary>
      <ul class="huskeliste-punkter">
        {punkter.map((p, i) => (
          <li key={i} class={`punkt punkt-${p.alvor}`} style={{ animationDelay: `${i * 140}ms` }}>
            <span class={`status-ikon status-${p.alvor}`} aria-hidden="true">
              <svg viewBox="0 0 24 24" width="16" height="16">
                <path
                  d={p.alvor === "mangler" ? "M12 7v10M7 12h10" : "M10 9.5a2 2 0 113 1.7c-.7.4-1 1-1 1.8M12 16.5v.01"}
                  fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"
                />
              </svg>
            </span>
            <div>
              <div class="punkt-hode">
                <span class="punkt-tittel">{p.tittel}</span>
                <span class={`merke merke-${p.alvor}`}>{p.alvor === "mangler" ? "Mangler" : "Sjekk selv"}</span>
              </div>
              <p class="punkt-forklaring">{p.forklaring}</p>
            </div>
          </li>
        ))}
      </ul>
      {kort.length > 0 && (
        <div class="huskeliste-kort">
          {kort.map((k) => (
            <Produktkort key={k.vare.varenr} vare={k.vare} begrunnelse={k.begrunnelse ?? undefined} config={config} />
          ))}
        </div>
      )}
      {sporsmal.length > 0 && (
        <div class="forslag" role="group" aria-label="Spør om delene som mangler">
          {sporsmal.map((s) => (
            <button key={s} class="forslag-knapp" onClick={() => sporOm(s)}>{s}</button>
          ))}
        </div>
      )}
      <p class="kompatibilitet-kilde">Basert på handlevogna og produktdataene, ikke gjettet av KI.</p>
    </details>
  );
}

export function Kundeservice({ tekst }: { tekst: string }) {
  const [sendt, settSendt] = useState(false);
  return (
    <section class="kundeservice">
      <p class="tekst">{tekst}</p>
      {sendt ? (
        <p class="kundeservice-kvittering" role="status">
          Demo: ingenting er sendt. I den ekte løsningen går samtalen til kundeservice her.
        </p>
      ) : (
        <button class="knapp knapp-omriss knapp-liten" onClick={() => settSendt(true)}>Send samtalen til kundeservice</button>
      )}
    </section>
  );
}

export function BlokkVisning({
  blokk,
  config,
  sisteMelding,
  sporOm,
}: {
  blokk: Blokk;
  config: VertConfig;
  sisteMelding: boolean;
  sporOm: (s: string) => void;
}) {
  switch (blokk.type) {
    case "tekst":
      return <Tekst tekst={blokk.tekst} />;
    case "produktkort":
      return <Produktkort vare={blokk.vare} begrunnelse={blokk.begrunnelse} erstatter={blokk.erstatter} config={config} sporOm={sporOm} />;
    case "kompatibilitet":
      return <Kompatibilitet tittel={blokk.tittel} punkter={blokk.punkter} />;
    case "huskeliste":
      return <Huskeliste blokk={blokk} config={config} sporOm={sporOm} />;
    case "kundeservice":
      return <Kundeservice tekst={blokk.tekst} />;
    case "forslag":
      if (!sisteMelding) return null;
      return (
        <div class="forslag" role="group" aria-label="Forslag til spørsmål">
          {blokk.sporsmal.map((s) => (
            <button key={s} class="forslag-knapp" onClick={() => sporOm(s)}>{s}</button>
          ))}
        </div>
      );
  }
}
