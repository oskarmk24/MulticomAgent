import type { Inngang, Kontekst, Vare, VertConfig } from "./typer";

/**
 * Reads the product the customer is looking at straight from the page.
 * multicom.no product pages carry schema.org/Product JSON-LD, and the item number is
 * in the URL (`/cat-p/c/p1004273116`), so this works without anything from Multicom.
 */
export function lesProduktFraSiden(doc: Document = document): Vare | undefined {
  for (const script of doc.querySelectorAll('script[type="application/ld+json"]')) {
    let data: unknown;
    try {
      data = JSON.parse(script.textContent ?? "");
    } catch {
      continue;
    }
    const produkt = finnProdukt(data);
    if (!produkt) continue;
    const tilbud = Array.isArray(produkt.offers) ? produkt.offers[0] : produkt.offers;
    const varenr = produkt.sku ?? produkt.productID ?? varenrFraUrl(doc.location?.pathname ?? "");
    if (!varenr || !produkt.name) continue;
    return {
      varenr: String(varenr),
      navn: String(produkt.name),
      pris: Number(tilbud?.price ?? 0),
      url: doc.location?.href,
      lagerstatus: lagerstatusFra(tilbud?.availability),
    };
  }
  return undefined;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function finnProdukt(data: any): any | undefined {
  if (!data || typeof data !== "object") return undefined;
  if (Array.isArray(data)) return data.map(finnProdukt).find(Boolean);
  if (data["@type"] === "Product") return data;
  if (Array.isArray(data["@graph"])) return finnProdukt(data["@graph"]);
  return undefined;
}

export function varenrFraUrl(sti: string): string | undefined {
  return sti.match(/\/p(\d+)\/?$/)?.[1];
}

function lagerstatusFra(availability: unknown): string | undefined {
  if (typeof availability !== "string") return undefined;
  if (availability.endsWith("InStock")) return "På lager";
  if (availability.endsWith("OutOfStock")) return "Ikke på lager";
  return undefined;
}

export async function byggKontekst(inngang: Inngang, config: VertConfig): Promise<Kontekst> {
  const handlevogn = config.hentHandlevogn ? await config.hentHandlevogn() : [];
  return { inngang, produkt: lesProduktFraSiden(), handlevogn };
}
