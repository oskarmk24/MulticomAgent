// The contract between the widget and whatever produces the answers.
// That is the FastAPI backend (backend/), streaming these events over SSE.

export type Vare = {
  varenr: string;
  navn: string;
  pris: number;
  kategori?: string;
  url?: string;
  lagerstatus?: string;
  antall?: number;
  /** The day price and stock status were collected (YYYY-MM-DD), for scraped data that is not live. */
  data_hentet?: string;
};

export type Status = "ok" | "feil" | "ikke_verifisert";

export type Kontrollpunkt = {
  status: Status;
  tittel: string;
  forklaring: string;
};

/** Something a PC build in the cart lacks (FK6). "usikker" when the product data does not say. */
export type Huskepunkt = {
  alvor: "mangler" | "usikker";
  tittel: string;
  forklaring: string;
  kategori?: string | null;
};

export type Blokk =
  /** `feil`: an error message, shown but left out of the history sent back to the backend. */
  | { type: "tekst"; tekst: string; feil?: boolean }
  /** `erstatter`: the item number of a part in the cart this one would replace ("Bytt ut"). */
  | { type: "produktkort"; vare: Vare; begrunnelse?: string; erstatter?: string }
  | { type: "kompatibilitet"; tittel: string; punkter: Kontrollpunkt[] }
  | {
      type: "huskeliste";
      tittel: string;
      punkter: Huskepunkt[];
      /** Parts that would fill a gap, e.g. coolers for the socket. */
      kort?: { vare: Vare; begrunnelse?: string | null }[];
      sporsmal?: string[];
      /** Unfolded from the start: the customer asked what is missing. */
      apen?: boolean;
    }
  | { type: "forslag"; sporsmal: string[] }
  | { type: "kundeservice"; tekst: string };

/** One event in an answer stream. `trinn` shows what the agents are doing while the customer waits. */
export type Hendelse =
  | { type: "trinn"; tekst: string }
  /** A piece of the model's text as it is written; appended to the current text block. */
  | { type: "tekst_delta"; tekst: string }
  | { type: "blokk"; blokk: Blokk }
  | { type: "ferdig" };

/** Earlier turns as plain text. The backend keeps no sessions, so the widget sends them. */
export type Tidligere = { rolle: "kunde" | "veileder"; tekst: string };

/** Where the customer opened the assistant from. */
export type Inngang = "produkt" | "handlevogn" | "generell";

/** What the widget knows about the page the customer is on. */
export type Kontekst = {
  inngang: Inngang;
  produkt?: Vare;
  handlevogn: Vare[];
};

/** What the host shop (multicom.no) can hand the widget. Every field is optional. */
export type VertConfig = {
  /** Returns the items in the customer's cart. Without it the cart check has nothing to check. */
  hentHandlevogn?: () => Vare[] | Promise<Vare[]>;
  /** Puts an item in the shop's own cart. Without it, product cards link to the product page. */
  leggIHandlevogn?: (varenr: string) => void | Promise<void>;
  /** Takes an item out of the shop's cart. With it, a part that fits can replace one that does not
   *  ("Bytt ut"); without it, such cards offer "Legg i handlevogn" like any other. */
  fjernFraHandlevogn?: (varenr: string) => void | Promise<void>;
  /** Hands the conversation to customer service (FK7): a plain-text summary the customer has seen
   *  and confirmed. May return a receipt to show, e.g. a case number. Without it, the customer can
   *  copy the summary and paste it into the shop's contact form or chat. */
  sendTilKundeservice?: (oppsummering: string) => void | string | Promise<void | string>;
  /** Base URL of the backend. Without it the widget cannot answer. */
  api?: string;
};

export type Melding =
  | { rolle: "kunde"; tekst: string }
  | { rolle: "veileder"; blokker: Blokk[]; trinn: string[]; ferdig: boolean };
