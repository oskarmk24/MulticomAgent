// Stands in for multicom.no's own cart, so the widget's integration hooks can be tried.
// On the real site, Multicom would wire these two functions to their existing cart.
import { demokatalog, finnVare } from "/src/mock/demokatalog.ts";

const NOKKEL = "mc-demo-handlevogn";
// A deliberately wrong build on first visit: an Intel CPU with an AMD motherboard.
const START = ["MC-CPU-008", "MC-MB-001", "DEMO-RAM-01", "DEMO-KJ-01"];

function les() {
  try {
    const lagret = JSON.parse(localStorage.getItem(NOKKEL) ?? "null");
    return Array.isArray(lagret) ? lagret : [...START];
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

// The integration contract: set before the widget script loads.
window.MulticomVeilederConfig = {
  hentHandlevogn: () => handlevogn.varer(),
  leggIHandlevogn: async (varenr) => handlevogn.leggTil(varenr),
  api,
};

const bryter = document.querySelector("[data-svarkilde]");
if (bryter) {
  const lenke = document.createElement("a");
  const ny = new URLSearchParams(location.search);
  ny.set("api", api ? "" : STANDARD_API);
  lenke.href = `${location.pathname}?${ny}`;
  lenke.textContent = api ? "Bytt til testsvar" : "Bytt til backend";
  bryter.append(`Svar: ${api ? `backend (${api})` : "testsvar"}. `, lenke);
}

export const kroner = (n) => `${n.toLocaleString("nb-NO").replace(/ /g, " ")},-`;
export { demokatalog, finnVare };

function oppdaterTeller() {
  const el = document.querySelector("[data-vogn-antall]");
  if (el) el.textContent = String(les().length);
}
oppdaterTeller();
