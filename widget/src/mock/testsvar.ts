import type { Blokk, Hendelse, Kontekst, Kontrollpunkt, Vare } from "../typer";
import { demokatalog, finnVare, type DemoVare } from "./demokatalog";

// Made-up answers so the widget can be designed and tested before the backend exists.
// They follow the same event contract (src/typer.ts) as the backend will.

const vent = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((ok, feil) => {
    const t = setTimeout(ok, ms);
    signal?.addEventListener("abort", () => {
      clearTimeout(t);
      feil(new DOMException("Avbrutt", "AbortError"));
    });
  });

export async function* testsvar(
  melding: string | null,
  kontekst: Kontekst,
  signal?: AbortSignal,
): AsyncGenerator<Hendelse> {
  const plan = melding === null ? apning(kontekst) : svarPa(melding, kontekst);
  for (const steg of plan) {
    await vent(steg.type === "trinn" ? 550 : 180, signal);
    yield steg;
  }
  yield { type: "ferdig" };
}

const trinn = (tekst: string): Hendelse => ({ type: "trinn", tekst });
const blokk = (b: Blokk): Hendelse => ({ type: "blokk", blokk: b });
const tekst = (t: string) => blokk({ type: "tekst", tekst: t });

function apning(k: Kontekst): Hendelse[] {
  if (k.inngang === "handlevogn") return sjekkHandlevogn(k.handlevogn);
  if (k.inngang === "produkt" && k.produkt) {
    return [
      tekst(`Hei! Spør meg om **${k.produkt.navn}**, eller om den passer med deler du allerede har.`),
      blokk({
        type: "forslag",
        sporsmal: ["Følger det med kjøler?", "Hvilke hovedkort passer?", "Passer den med handlevogna mi?"],
      }),
    ];
  }
  return [
    tekst("Hei! Jeg hjelper deg å finne deler som passer sammen. Hva skal PC-en brukes til?"),
    blokk({ type: "forslag", sporsmal: ["Gaming i 1440p", "Redigering av video", "Kontor og skole"] }),
  ];
}

function svarPa(melding: string, k: Kontekst): Hendelse[] {
  const m = melding.toLowerCase();
  const produkt = k.produkt ? finnVare(k.produkt.varenr) : undefined;

  if (/menneske|kundeservice|snakke med|ringe/.test(m)) {
    return [
      blokk({
        type: "kundeservice",
        tekst: "Jeg kan sende samtalen videre til kundeservice, så slipper du å forklare alt på nytt.",
      }),
    ];
  }
  if (/handlevogn|passer.*(min|mine|sammen)/.test(m)) return sjekkHandlevogn(k.handlevogn);

  if (/kjøler|kjøling|vifte/.test(m) && produkt?.kategori === "CPU") {
    const kjolere = demokatalog.filter((v) => v.kategori === "Kjøler" && v.spes.sockets?.includes(produkt.spes.socket!));
    return [
      trinn("Leser produktdata"),
      trinn(`Finner kjølere for ${produkt.spes.socket}`),
      tekst(
        `Nei, ${kortNavn(produkt)} leveres **uten kjøler**. Den kan trekke opptil ${produkt.spes.watt} W, så velg en kraftig kjøler. Disse passer sokkelen ${produkt.spes.socket}:`,
      ),
      ...kjolere.map((v) => blokk({ type: "produktkort", vare: v, begrunnelse: `Støtter ${produkt.spes.socket}` })),
    ];
  }

  if (/hovedkort/.test(m) && produkt?.kategori === "CPU") {
    const kort = demokatalog.filter((v) => v.kategori === "Hovedkort" && v.spes.socket === produkt.spes.socket);
    return [
      trinn("Leser produktdata"),
      trinn(`Søker etter hovedkort med sokkel ${produkt.spes.socket}`),
      tekst(`${kortNavn(produkt)} bruker sokkel **${produkt.spes.socket}**. Hovedkortet må ha samme sokkel. Disse passer:`),
      ...kort.map((v) => blokk({ type: "produktkort", vare: v, begrunnelse: `Sokkel ${v.spes.socket}, ${v.spes.minnetype}` })),
    ];
  }

  if (/^\s*(hei|hallo|heisann|hey|hi|god (morgen|dag|kveld)|morn)\b/.test(m)) {
    const hvor = produkt ? `Spør meg gjerne om **${kortNavn(produkt)}**` : "Spør meg gjerne om delene i handlevogna";
    return [
      tekst(`Hei! Jeg er kjøpsveilederen. Jeg hjelper deg å finne PC-deler som passer sammen. ${hvor}.`),
      blokk({ type: "forslag", sporsmal: forslagSomVirker(produkt) }),
    ];
  }

  return [
    tekst(
      "Det kan jeg ikke svare på ennå. Nå kjører jeg med **testsvar**, fordi jeg ikke er koblet til den ekte veilederen. " +
        "Da kan jeg bare vise noen få ferdige eksempler: sjekke handlevogna, finne kjøler og hovedkort til en prosessor, " +
        "og sende deg videre til kundeservice.\n\n" +
        "For ekte svar på alle spørsmål må backend kjøre. Start alt med **./start.sh** (Mac) eller **start.ps1** (Windows).",
    ),
    blokk({ type: "forslag", sporsmal: forslagSomVirker(produkt) }),
  ];
}

/** Suggestions the test answers can actually answer on this page. */
function forslagSomVirker(produkt?: DemoVare): string[] {
  const forslag = ["Passer delene i handlevogna mi sammen?"];
  if (produkt?.kategori === "CPU") forslag.unshift("Følger det med kjøler?", "Hvilke hovedkort passer?");
  return [...forslag, "Jeg vil snakke med et menneske"];
}

const kortNavn = (v: Vare) => v.navn.replace(/ Prosessor$| Hovedkort$/, "");

function sjekkHandlevogn(handlevogn: Vare[]): Hendelse[] {
  if (handlevogn.length === 0) {
    return [tekst("Handlevogna er tom. Legg i delene du vurderer, så sjekker jeg at de passer sammen.")];
  }

  const varer = handlevogn.map((v) => finnVare(v.varenr) ?? v);
  const kjente = varer.filter((v): v is DemoVare => "spes" in v);
  const cpu = kjente.find((v) => v.kategori === "CPU");
  const hovedkort = kjente.find((v) => v.kategori === "Hovedkort");
  const ram = kjente.find((v) => v.kategori === "RAM");
  const kjoler = kjente.find((v) => v.kategori === "Kjøler");

  const punkter: Kontrollpunkt[] = [];
  if (cpu && hovedkort) {
    const ok = cpu.spes.socket === hovedkort.spes.socket;
    punkter.push({
      status: ok ? "ok" : "feil",
      tittel: "Prosessor og hovedkort",
      forklaring: ok
        ? `Begge bruker sokkel ${cpu.spes.socket}.`
        : `Prosessoren bruker ${cpu.spes.socket}, men hovedkortet har ${hovedkort.spes.socket}. De passer ikke sammen.`,
    });
  } else {
    punkter.push({
      status: "ikke_verifisert",
      tittel: "Prosessor og hovedkort",
      forklaring: `Fant ${cpu ? "ikke noe hovedkort" : "ingen prosessor"} i handlevogna, så sokkelen kunne ikke sjekkes.`,
    });
  }
  if (ram && hovedkort) {
    const ok = ram.spes.minnetype === hovedkort.spes.minnetype;
    punkter.push({
      status: ok ? "ok" : "feil",
      tittel: "Minne og hovedkort",
      forklaring: ok
        ? `Hovedkortet bruker ${hovedkort.spes.minnetype}, og minnet er ${ram.spes.minnetype}.`
        : `Hovedkortet bruker ${hovedkort.spes.minnetype}, men minnet er ${ram.spes.minnetype}.`,
    });
  }
  if (kjoler && cpu) {
    const passer = kjoler.spes.sockets?.includes(cpu.spes.socket!);
    punkter.push({
      status: passer ? "ok" : "feil",
      tittel: "Kjøler og prosessor",
      forklaring: passer
        ? `Kjøleren støtter ${cpu.spes.socket}.`
        : `Kjøleren støtter ikke ${cpu.spes.socket}.`,
    });
    if (passer && kjoler.spes.hoyde_mm === undefined) {
      punkter.push({
        status: "ikke_verifisert",
        tittel: "Kjølerhøyde og kabinett",
        forklaring: "Produsenten har ikke oppgitt høyden på kjøleren, så jeg kan ikke si om den får plass i kabinettet.",
      });
    }
  }
  for (const v of varer.filter((v) => !("spes" in v))) {
    punkter.push({ status: "ikke_verifisert", tittel: v.navn, forklaring: "Mangler tekniske data for denne varen." });
  }

  const feil = punkter.filter((p) => p.status === "feil").length;
  const usikre = punkter.filter((p) => p.status === "ikke_verifisert").length;
  const hendelser: Hendelse[] = [
    trinn("Henter delene i handlevogna"),
    trinn("Sjekker sokkel og minne"),
    trinn("Sjekker kjøler"),
    blokk({ type: "kompatibilitet", tittel: `${varer.length} varer sjekket`, punkter }),
  ];

  if (feil > 0 && cpu && hovedkort && cpu.spes.socket !== hovedkort.spes.socket) {
    const alternativ = demokatalog
      .filter((v) => v.kategori === "Hovedkort" && v.spes.socket === cpu.spes.socket)
      .sort((a, b) => a.pris - b.pris)[0];
    hendelser.push(tekst(`**${hovedkort.navn}** passer ikke med prosessoren. Dette hovedkortet passer:`));
    if (alternativ) hendelser.push(blokk({ type: "produktkort", vare: alternativ, begrunnelse: `Sokkel ${alternativ.spes.socket}` }));
  } else if (feil > 0) {
    hendelser.push(tekst(`${feil} av punktene passer ikke. Se forklaringen over.`));
  } else if (usikre > 0) {
    hendelser.push(tekst("Ingenting jeg kunne sjekke er feil, men noen punkter kunne jeg ikke sjekke. Se de grå punktene."));
  } else {
    hendelser.push(tekst("Alt jeg sjekket passer sammen."));
  }
  return hendelser;
}
