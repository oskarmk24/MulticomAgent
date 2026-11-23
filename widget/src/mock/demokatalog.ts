import type { Vare } from "../typer";

// The catalogue the test answers talk about. It is not bundled: the demo pages fetch it from
// /demo/katalog.json (the scraped multicom.no data when it exists locally, else made-up products)
// and hand it over with settKatalog, so test answers and backend answers use the same products.
// Without it, the test answers have no product data.

/** One product as the scraper writes it (and as backend/kjopsveileder/katalog.py reads it). */
export type Raa = {
  id: string;
  navn: string;
  kategori: string;
  pris: number | string;
  url?: string;
  spesifikasjoner: Record<string, unknown>;
};

export type DemoVare = Vare & {
  kategori: string;
  /** The scraped specifications as they are, for the demo product page's specification table. */
  raa: Record<string, unknown>;
  spes: {
    socket?: string;
    sockets?: string[];
    minnetype?: string;
    hoyde_mm?: number;
    watt?: number;
  };
};

const tekst = (v: unknown) => (typeof v === "string" && v.trim() ? v.trim() : undefined);
const tall = (v: unknown) => (v === undefined || v === null || v === "" || Number.isNaN(Number(v)) ? undefined : Number(v));

export const tilVare = (r: Raa): DemoVare => {
  const s = r.spesifikasjoner ?? {};
  const sokkel = tekst(s.socket_type);
  const erKjoler = r.kategori === "Kjøler";
  return {
    varenr: r.id,
    navn: r.navn,
    pris: Number(r.pris) || 0,
    kategori: r.kategori,
    url: r.url,
    lagerstatus: tekst(s.lagerstatus),
    raa: s,
    spes: {
      socket: erKjoler ? undefined : sokkel,
      sockets: erKjoler && sokkel ? sokkel.split(",").map((x) => x.trim()) : undefined,
      minnetype: tekst(s.minnetype),
      hoyde_mm: tall(s.cooler_height_mm),
      watt: tall(s.cpu_max_power_w),
    },
  };
};

/** Filled in place by settKatalog, so every importer sees the same array. */
export const demokatalog: DemoVare[] = [];

export function settKatalog(rader: Raa[]) {
  demokatalog.splice(0, demokatalog.length, ...rader.map(tilVare));
}

export const finnVare = (varenr: string) => demokatalog.find((v) => v.varenr === varenr);
