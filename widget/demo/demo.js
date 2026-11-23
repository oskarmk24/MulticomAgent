// Stands in for multicom.no's own cart, so the widget's integration hooks can be tried.
// On the real site, Multicom would wire these two functions to their existing cart.
import "./topp.js";
import { demokatalog, finnVare, settKatalog } from "/src/mock/demokatalog.ts";

const NOKKEL = "mc-demo-handlevogn-v2";
const ANTALL_NOKKEL = "mc-demo-antall-v1";
let START = [];

function les() {
  try {
    const lagret = JSON.parse(localStorage.getItem(NOKKEL) ?? "null");
    // Items no longer in the catalogue (e.g. after switching data file) are dropped.
    return Array.isArray(lagret) ? lagret.filter((nr) => finnVare(nr)) : [...START];
  } catch {
    return [...START];
  }
}
function lesAntall() {
  try { return JSON.parse(localStorage.getItem(ANTALL_NOKKEL) ?? "{}") || {}; } catch { return {}; }
}
function lagre(varer, antall = lesAntall()) {
  try {
    localStorage.setItem(NOKKEL, JSON.stringify(varer));
    localStorage.setItem(ANTALL_NOKKEL, JSON.stringify(Object.fromEntries(varer.map((nr) => [nr, antall[nr] ?? 1]))));
  } catch { /* demo only */ }
  oppdaterTeller();
  document.dispatchEvent(new Event("handlevogn-endret"));
}

export const handlevogn = {
  varer: () => {
    const antall = lesAntall();
    return les().map(finnVare).filter(Boolean).map((v) => ({ ...v, antall: antall[v.varenr] ?? 1 }));
  },
  leggTil: (varenr, mengde = 1) => {
    const v = les(), antall = lesAntall();
    if (v.includes(varenr)) antall[varenr] = (antall[varenr] ?? 1) + mengde;
    else { v.push(varenr); antall[varenr] = mengde; }
    lagre(v, antall);
  },
  settAntall: (varenr, mengde) => {
    if (mengde < 1) return handlevogn.fjern(varenr);
    const antall = lesAntall();
    antall[varenr] = Math.min(99, mengde);
    lagre(les(), antall);
  },
  fjern: (varenr) => lagre(les().filter((v) => v !== varenr)),
  tilbakestill: () => lagre([...START], {}),
};

// Test answers or the real backend. Without a choice the page uses the backend on localhost:8787
// when it answers, else test answers. ?api=<url> picks a backend, ?api= picks test answers.
// The choice is kept for the browser tab, so links between the demo pages keep it.
const API_NOKKEL = "mc-demo-api";
const STANDARD_API = "http://localhost:8787";
const parametre = new URLSearchParams(location.search);
try {
  if (parametre.has("api")) sessionStorage.setItem(API_NOKKEL, parametre.get("api") ?? "");
} catch { /* demo only */ }
let valg = null; // null: no choice, "": test answers, else a backend URL
try { valg = sessionStorage.getItem(API_NOKKEL); } catch { valg = null; }
let api = valg || undefined;

// The integration contract: set before the widget script loads (and before the await below).
// The widget reads `api` on every message, so setting it after the backend check still counts.
window.MulticomVeilederConfig = {
  hentHandlevogn: () => handlevogn.varer(),
  leggIHandlevogn: async (varenr) => handlevogn.leggTil(varenr),
  api,
};

/** True when the backend answers at all. /openapi.json is FastAPI's own page and loads no models. */
async function backendSvarer(url) {
  try {
    const r = await fetch(`${url}/openapi.json`, { signal: AbortSignal.timeout(1500) });
    return r.ok;
  } catch {
    return false;
  }
}
const backendSjekk = valg === null ? backendSvarer(STANDARD_API) : Promise.resolve(false);

// The catalogue: scraped multicom.no data when it exists locally, else made-up products (see vite.config.ts).
const [svar, fantBackend] = await Promise.all([fetch("/demo/katalog.json").then((r) => r.json()), backendSjekk]);
if (fantBackend) {
  api = STANDARD_API;
  window.MulticomVeilederConfig.api = api;
}
settKatalog(svar.produkter);
export const datakilde = svar.kilde;
export const ekteData = svar.kilde === "data_test.json";

/** A deliberately wrong build on first visit: a CPU with a motherboard of another socket. */
function feilBygg() {
  const cpu = demokatalog.find((v) => v.kategori === "CPU" && v.spes.socket && demokatalog.some((h) => h.kategori === "Hovedkort" && h.spes.socket && h.spes.socket !== v.spes.socket));
  const kort = cpu && demokatalog.find((v) => v.kategori === "Hovedkort" && v.spes.socket && v.spes.socket !== cpu.spes.socket);
  const ram = kort && demokatalog.find((v) => v.kategori === "RAM" && v.spes.minnetype === kort.spes.minnetype);
  const kjoler = cpu && demokatalog.find((v) => v.kategori === "Kjøler" && v.spes.sockets?.includes(cpu.spes.socket));
  return [cpu, kort, ram, kjoler].filter(Boolean).map((v) => v.varenr);
}
START = feilBygg();

const bryter = document.querySelector("[data-svarkilde]");
if (bryter) {
  const lenke = document.createElement("a");
  const ny = new URLSearchParams(location.search);
  ny.set("api", api ? "" : STANDARD_API);
  lenke.href = `${location.pathname}?${ny}`;
  lenke.textContent = api ? "Bytt til testsvar" : "Bytt til backend";
  const data = ekteData ? `${demokatalog.length} produkter hentet fra multicom.no` : "oppdiktede demoprodukter";
  const kilde = api
    ? `backend (${api})`
    : valg === null
      ? `testsvar, fordi backend ikke svarer på ${STANDARD_API}. Start alt med ./start.sh`
      : "testsvar";
  bryter.append(`Data: ${data}. Svar: ${kilde}. `, lenke);
}

/** Total and VAT the way multicom.no shows them: prices include 25 % VAT, so VAT is a fifth of the total. */
export const totalt = (varer) => varer.reduce((s, v) => s + v.pris * (v.antall ?? 1), 0);
export const mva = (sum) => (sum * 0.2).toLocaleString("nb-NO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** multicom.no shows "Intel Core i9-14900KF, 36MB SmartCache" as the title and the rest of the name below it. */
export function delNavn(navn) {
  const ren = navn.replace(/^([^-,]+?) - /, "$1 ");
  const deler = ren.split(/,\s*/);
  if (deler.length <= 2) return { tittel: ren, beskrivelse: "" };
  return { tittel: deler.slice(0, 2).join(", "), beskrivelse: deler.slice(2).join(", ") };
}

export const ikonVogn = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 4h2.6l2.4 11h11l2-8H6.3" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="9" cy="19" r="1.7" fill="currentColor"/><circle cx="17" cy="19" r="1.7" fill="currentColor"/></svg>';

const KATEGORINAVN = { CPU: "Prosessor", Hovedkort: "Hovedkort", RAM: "Minne", GPU: "Skjermkort", PSU: "Strømforsyning", Kabinett: "Kabinett", Kjøler: "Kjøling", SSD: "SSD", HDD: "Harddisk" };
export const kategoriNavn = (k) => KATEGORINAVN[k] ?? k;

// Line icons per category for the image placeholders (the scraped data has no product images).
const S = 'fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"';
const IKONER = {
  CPU: `<rect x="6" y="6" width="12" height="12" rx="1.5" ${S}/><rect x="9" y="9" width="6" height="6" rx=".5" ${S}/><path d="M9 6V3M12 6V3M15 6V3M9 21v-3M12 21v-3M15 21v-3M6 9H3M6 12H3M6 15H3M21 9h-3M21 12h-3M21 15h-3" ${S}/>`,
  Hovedkort: `<rect x="3" y="3" width="18" height="18" rx="1.5" ${S}/><rect x="6" y="6" width="6" height="6" rx=".5" ${S}/><path d="M15 5.5v8M18 5.5v8M6 16h12M6 18.5h8" ${S}/>`,
  RAM: `<path d="M2 8h20v7H2z" ${S}/><rect x="4.5" y="10" width="3" height="3" ${S}/><rect x="10.5" y="10" width="3" height="3" ${S}/><rect x="16.5" y="10" width="3" height="3" ${S}/><path d="M4 15v2M7 15v2M10 15v2M14 15v2M17 15v2M20 15v2" ${S}/>`,
  GPU: `<rect x="2" y="6" width="20" height="11" rx="1.5" ${S}/><circle cx="8.5" cy="11.5" r="3.2" ${S}/><circle cx="15.5" cy="11.5" r="3.2" ${S}/><path d="M5 17v2.5M9 17v1.5M13 17v1.5" ${S}/>`,
  PSU: `<rect x="3" y="5" width="18" height="14" rx="1.5" ${S}/><circle cx="10" cy="12" r="4" ${S}/><path d="M10 8v8M6 12h8" ${S}/><rect x="16" y="9" width="2.5" height="6" rx=".5" ${S}/>`,
  Kabinett: `<rect x="7" y="2" width="10" height="20" rx="1.5" ${S}/><path d="M9.5 5h5M9.5 7.5h5" ${S}/><circle cx="12" cy="15" r="3" ${S}/><circle cx="12" cy="15" r=".6" ${S}/>`,
  Kjøler: `<circle cx="12" cy="12" r="9" ${S}/><circle cx="12" cy="12" r="1.8" ${S}/><path d="M12 10.2c-1-3 .5-5.5 3-6M13.6 12.9c3 .7 4.5 3.2 3.5 5.8M10.4 12.9c-2.1 2.3-5 2.4-6.8.5" ${S}/>`,
  SSD: `<rect x="2" y="8" width="20" height="8" rx="1" ${S}/><rect x="5" y="10" width="4" height="4" ${S}/><rect x="11" y="10" width="4" height="4" ${S}/><path d="M18 10v4M20 10v4" ${S}/>`,
  HDD: `<rect x="4" y="2.5" width="16" height="19" rx="1.5" ${S}/><circle cx="12" cy="10" r="4.5" ${S}/><circle cx="12" cy="10" r=".8" ${S}/><path d="M16 17.5l-3.4-6.6M7 18.5h3" ${S}/>`,
};
const IKON_UKJENT = `<rect x="3" y="5" width="18" height="14" rx="1.5" ${S}/><circle cx="8.5" cy="10" r="1.5" ${S}/><path d="M21 16l-5-5-8 8" ${S}/>`;

/** Fills an image placeholder with the category's icon and name. */
export function bildePlassholder(el, kategori) {
  el.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${IKONER[kategori] ?? IKON_UKJENT}</svg>`;
  const navn = document.createElement("span");
  navn.textContent = kategoriNavn(kategori);
  el.append(navn);
  el.classList.add("plassholder");
}

// Norwegian labels for the scraper's fields, in the order multicom.no's specification tables use.
const SPESNAVN = [
  ["socket_type", "Prosessorstøpsel"], ["minnetype", "Minnetype"], ["max_ram_gb", "Maks minne", " GB"],
  ["ram_slots", "Minnespor"], ["ram_gb", "Kapasitet", " GB"], ["ram_modules", "Antall moduler"], ["ram_speed_mts", "Hastighet", " MT/s"],
  ["form_factor", "Formfaktor"], ["m2_slots", "M.2-spor"], ["cpu_power_w", "Prosessor grunnkraft", " W"], ["cpu_max_power_w", "Maksimal turbokraft", " W"],
  ["cooler_type", "Kjølertype"], ["cooler_height_mm", "Høyde", " mm"], ["watt", "Effekt", " W"], ["length_mm", "Lengde", " mm"],
  ["min_psu_w", "Anbefalt strømforsyning", " W"], ["interface", "Grensesnitt"], ["m2_size", "M.2-størrelse"], ["drive_size", "Størrelse"],
  ["lagerstatus", "Lagerstatus"],
];
export function spesifikasjoner(raa = {}) {
  return SPESNAVN.filter(([k]) => raa[k] !== undefined && raa[k] !== null && raa[k] !== "").map(([k, navn, enhet = ""]) => [navn, `${raa[k]}${enhet}`]);
}

export const kroner = (n) => `${Number(n).toLocaleString("nb-NO").replace(/ /g, " ")},-`;
export { demokatalog, finnVare };

function oppdaterTeller() {
  const varer = handlevogn.varer();
  const antall = varer.reduce((s, v) => s + v.antall, 0);
  const el = document.querySelector("[data-vogn-antall]");
  if (el) el.textContent = antall ? String(antall) : "";
  const sum = document.querySelector("[data-vogn-sum]");
  if (sum) sum.textContent = antall ? kroner(totalt(varer)) : "";
}
oppdaterTeller();
