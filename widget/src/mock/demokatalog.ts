import type { Vare } from "../typer";
import raadata from "../../demo/demokatalog.json";

// The demo catalogue is shared with the backend (backend reads demo/demokatalog.json by default),
// so test answers and real answers talk about the same products. The CPUs and motherboards come
// from the hand-made seed data in produkter.json; RAM and coolers are invented. No real Multicom data.

type Raa = {
  id: string;
  navn: string;
  kategori: string;
  pris: number;
  url: string;
  spesifikasjoner: Record<string, string | number | boolean | undefined>;
};

export type DemoVare = Vare & {
  kategori: "CPU" | "Hovedkort" | "RAM" | "Kjøler";
  spes: {
    socket?: string;
    sockets?: string[];
    minnetype?: string;
    hoyde_mm?: number;
    watt?: number;
  };
};

const tilVare = (r: Raa): DemoVare => {
  const s = r.spesifikasjoner;
  const sokler = typeof s.socket_type === "string" ? s.socket_type.split(",").map((x) => x.trim()) : undefined;
  const erKjoler = r.kategori === "Kjøler";
  return {
    varenr: r.id,
    navn: r.navn,
    pris: r.pris,
    kategori: r.kategori as DemoVare["kategori"],
    url: r.url,
    lagerstatus: typeof s.lagerstatus === "string" ? s.lagerstatus : undefined,
    spes: {
      socket: erKjoler ? undefined : (s.socket_type as string | undefined),
      sockets: erKjoler ? sokler : undefined,
      minnetype: s.minnetype as string | undefined,
      hoyde_mm: s.cooler_height_mm as number | undefined,
      watt: s.cpu_max_power_w as number | undefined,
    },
  };
};

export const demokatalog: DemoVare[] = (raadata as Raa[]).map(tilVare);

export const finnVare = (varenr: string) => demokatalog.find((v) => v.varenr === varenr);
