import type { Blokk, Kontekst, Kontrollpunkt, Melding, Vare } from "./typer";

/**
 * The conversation as plain text for customer service (FK7), so the customer does not have to
 * explain it all again. Built from what the panel showed, never by the language model: what the
 * checks found is copied from the rules' own points, so nothing in it can be made up.
 *
 * A short summary first (what the customer asked, the cart, what the checks found), then the
 * whole conversation.
 */
export function lagOppsummering(meldinger: Melding[], kontekst: Kontekst | null, naa: Date): string {
  const linjer: string[] = ["Oppsummering fra Multicoms kjøpsveileder", `Tidspunkt: ${tidspunkt(naa)}`];
  if (kontekst?.inngang === "produkt" && kontekst.produkt) linjer.push(`Produktsiden: ${vare(kontekst.produkt)}`);

  const sporsmal = [...new Set(meldinger.flatMap((m) => (m.rolle === "kunde" ? [m.tekst.trim()] : [])).filter(Boolean))];
  linjer.push("", "Kunden spurte om:");
  linjer.push(...(sporsmal.length ? sporsmal.slice(-5).map((s) => `- ${s}`) : ["- (ingenting skrevet)"]));

  if (kontekst?.handlevogn.length) {
    linjer.push("", "Handlevogna:", ...kontekst.handlevogn.map((v) => `- ${v.antall && v.antall > 1 ? `${v.antall} x ` : ""}${vare(v)}`));
  }

  const funn = sjekkenesFunn(meldinger);
  if (funn.length) linjer.push("", "Sjekkene fant:", ...funn.map((f) => `- ${f}`));

  linjer.push("", "--- Samtalen ---");
  for (const m of meldinger) {
    if (m.rolle === "kunde") {
      linjer.push(`Kunde: ${m.tekst.trim()}`);
      continue;
    }
    const svar = m.blokker.flatMap(blokkSomTekst);
    if (svar.length) linjer.push(`Veileder: ${svar.join("\n  ")}`);
  }
  return linjer.join("\n");
}

const statusTekst: Record<Kontrollpunkt["status"], string> = { ok: "Passer", feil: "Passer ikke", ikke_verifisert: "Ikke sjekket" };

/** What the rules found that customer service should know: what does not fit, what could not be
 *  checked, and what a new PC lacks. The latest check of a point wins, since the cart may have changed. */
function sjekkenesFunn(meldinger: Melding[]): string[] {
  const punkter = new Map<string, Kontrollpunkt>();
  const mangler = new Map<string, string>();
  for (const m of meldinger) {
    if (m.rolle !== "veileder") continue;
    for (const b of m.blokker) {
      if (b.type === "kompatibilitet") for (const p of b.punkter) punkter.set(p.tittel, p);
      if (b.type === "huskeliste") for (const p of b.punkter) mangler.set(p.tittel, `${p.alvor === "mangler" ? "Mangler" : "Usikkert"}: ${p.tittel}`);
    }
  }
  const alle = [...punkter.values()];
  const problemer = alle.filter((p) => p.status !== "ok").map((p) => `${statusTekst[p.status]}: ${p.tittel}. ${p.forklaring}`);
  if (alle.length && !problemer.length) problemer.push("Alt som ble sjekket, passer.");
  return [...problemer, ...mangler.values()];
}

function blokkSomTekst(b: Blokk): string[] {
  switch (b.type) {
    case "tekst":
      return [b.feil ? `(Feilmelding: ${b.tekst.trim()})` : utenFet(b.tekst.trim())];
    case "produktkort":
      return [`[Viste ${vare(b.vare)}${b.erstatter ? `, foreslått i stedet for ${b.erstatter}` : ""}]`];
    case "kompatibilitet":
      return [`[Sjekk: ${b.tittel}]`, ...b.punkter.map((p) => `  ${statusTekst[p.status]}: ${p.tittel}. ${p.forklaring}`)];
    case "huskeliste":
      return [`[${b.tittel}]`, ...b.punkter.map((p) => `  ${p.alvor === "mangler" ? "Mangler" : "Usikkert"}: ${p.tittel}. ${p.forklaring}`)];
    case "forslag":
    case "kundeservice":
      return []; // buttons, not content
  }
}

const utenFet = (tekst: string) => tekst.replace(/\*\*([^*]+)\*\*/g, "$1");

function vare(v: Vare): string {
  const pris = v.pris ? `, ${Math.round(v.pris).toLocaleString("nb-NO")} kr` : "";
  return `${v.navn} (${v.varenr}${pris})`;
}

function tidspunkt(d: Date): string {
  const to = (n: number) => String(n).padStart(2, "0");
  return `${to(d.getDate())}.${to(d.getMonth() + 1)}.${d.getFullYear()} ${to(d.getHours())}:${to(d.getMinutes())}`;
}
