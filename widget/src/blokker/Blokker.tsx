import { useState } from "preact/hooks";
import type { Blokk, Huskepunkt, Kontrollpunkt, Vare, VertConfig } from "../typer";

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

export function Produktkort({ vare, begrunnelse, config }: { vare: Vare; begrunnelse?: string; config: VertConfig }) {
  const [lagtTil, settLagtTil] = useState<"nei" | "jobber" | "ja" | "feil">("nei");
  const leggTil = async () => {
    if (!config.leggIHandlevogn) return;
    settLagtTil("jobber");
    try {
      await config.leggIHandlevogn(vare.varenr);
      settLagtTil("ja");
    } catch {
      settLagtTil("feil");
    }
  };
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
        {config.leggIHandlevogn ? (
          <button class="knapp knapp-lime knapp-liten" onClick={leggTil} disabled={lagtTil === "jobber" || lagtTil === "ja"}>
            {lagtTil === "ja" ? "Lagt i handlevogn ✓" : lagtTil === "feil" ? "Prøv igjen" : "Legg i handlevogn"}
          </button>
        ) : (
          <a class="knapp knapp-lime knapp-liten" href={vare.url} target="_top">Se produktet</a>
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
          <li key={i} class={`punkt punkt-${p.status}`}>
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

/** The checklist before checkout: what the build still needs. Kept apart from the compatibility
 *  check, because a missing part is not a part that does not fit. */
export function Huskeliste({ tittel, punkter }: { tittel: string; punkter: Huskepunkt[] }) {
  return (
    <section class="kompatibilitet huskeliste" aria-label="Sjekkliste før kassen">
      <h3 class="kompatibilitet-tittel">{tittel}</h3>
      <ul>
        {punkter.map((p, i) => (
          <li key={i} class={`punkt punkt-${p.alvor}`}>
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
      <p class="kompatibilitet-kilde">Basert på handlevogna og produktdataene, ikke gjettet av KI.</p>
    </section>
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
      return <Produktkort vare={blokk.vare} begrunnelse={blokk.begrunnelse} config={config} />;
    case "kompatibilitet":
      return <Kompatibilitet tittel={blokk.tittel} punkter={blokk.punkter} />;
    case "huskeliste":
      return <Huskeliste tittel={blokk.tittel} punkter={blokk.punkter} />;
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
