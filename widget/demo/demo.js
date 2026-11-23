// Stands in for multicom.no's own cart, so the widget's integration hooks can be tried.
// On the real site, Multicom would wire these two functions to their existing cart.
import { demokatalog, finnVare, settKatalog } from "/src/mock/demokatalog.ts";

const NOKKEL = "mc-demo-handlevogn-v2";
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
function lagre(varer) {
  try { localStorage.setItem(NOKKEL, JSON.stringify(varer)); } catch { /* demo only */ }
  oppdaterTeller();
  document.dispatchEvent(new Event("handlevogn-endret"));
}

export const handlevogn = {
  varer: () => les().map(finnVare).filter(Boolean),
  leggTil: (varenr) => { const v = les(); if (!v.includes(varenr)) v.push(varenr); lagre(v); },
  fjern: (varenr) => lagre(les().filter((v) => v !== varenr)),
  tilbakestill: () => lagre([...START]),
};

// Test answers or the real backend: ?api=http://localhost:8787 turns the backend on, ?api= turns it off.
// The choice is kept for the browser tab, so links between the demo pages keep it.
const API_NOKKEL = "mc-demo-api";
const STANDARD_API = "http://localhost:8787";
const parametre = new URLSearchParams(location.search);
try {
  if (parametre.has("api")) {
    const valgt = parametre.get("api");
    valgt ? sessionStorage.setItem(API_NOKKEL, valgt) : sessionStorage.removeItem(API_NOKKEL);
  }
} catch { /* demo only */ }
let api;
try { api = sessionStorage.getItem(API_NOKKEL) || undefined; } catch { api = undefined; }

// The integration contract: set before the widget script loads (and before the await below).
window.MulticomVeilederConfig = {
  hentHandlevogn: () => handlevogn.varer(),
  leggIHandlevogn: async (varenr) => handlevogn.leggTil(varenr),
  api,
};

// The catalogue: scraped multicom.no data when it exists locally, else made-up products (see vite.config.ts).
const svar = await fetch("/demo/katalog.json").then((r) => r.json());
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
  bryter.append(`Data: ${data}. Svar: ${api ? `backend (${api})` : "testsvar"}. `, lenke);
}

export const kroner = (n) => `${Number(n).toLocaleString("nb-NO").replace(/ /g, " ")},-`;
export { demokatalog, finnVare };

function oppdaterTeller() {
  const el = document.querySelector("[data-vogn-antall]");
  if (el) el.textContent = String(les().length);
}
oppdaterTeller();
