// A plain demo shop for GitHub Pages: a cart and a product list, wired to the widget's
// integration hooks the way Multicom would wire them to their own cart. The answers come from
// nettleser-backend.js, which runs the backend's Python in the browser.
import { API, startBackend } from "./nettleser-backend.js";

const NOKKEL = "kjopsveileder-demo-handlevogn";
const KATEGORINAVN = { CPU: "Prosessor", Hovedkort: "Hovedkort", RAM: "Minne", GPU: "Skjermkort", PSU: "Strømforsyning", Kjøler: "Kjøling", SSD: "SSD", HDD: "Harddisk" };
const kroner = (n) => `${Number(n).toLocaleString("nb-NO")},-`;

const katalog = (await fetch("demokatalog.json").then((r) => r.json())).filter((p) => p.kategori !== "Kabinett");
const finn = (id) => katalog.find((p) => p.id === id);
const tilVare = (p) => ({ varenr: p.id, navn: p.navn, pris: Number(p.pris) || 0, kategori: p.kategori, url: p.url, lagerstatus: p.spesifikasjoner?.lagerstatus });

/** The same start as the local demo: a CPU with a motherboard of another socket, memory and a cooler. */
function feilBygg() {
  const sokkel = (p) => p.spesifikasjoner?.socket_type;
  const cpu = katalog.find((p) => p.kategori === "CPU" && katalog.some((h) => h.kategori === "Hovedkort" && sokkel(h) && sokkel(h) !== sokkel(p)));
  const kort = cpu && katalog.find((h) => h.kategori === "Hovedkort" && sokkel(h) && sokkel(h) !== sokkel(cpu));
  const ram = kort && katalog.find((p) => p.kategori === "RAM" && p.spesifikasjoner?.minnetype === kort.spesifikasjoner?.minnetype);
  const kjoler = cpu && katalog.find((p) => p.kategori === "Kjøler" && String(sokkel(p) ?? "").includes(sokkel(cpu)));
  return [cpu, kort, ram, kjoler].filter(Boolean).map((p) => p.id);
}
const START = feilBygg();

function les() {
  try {
    const lagret = JSON.parse(localStorage.getItem(NOKKEL) ?? "null");
    return Array.isArray(lagret) ? lagret.filter(finn) : [...START];
  } catch {
    return [...START];
  }
}
function lagre(ider) {
  try { localStorage.setItem(NOKKEL, JSON.stringify(ider)); } catch { /* the demo works without storage */ }
  tegn();
}
const vogn = {
  varer: () => les().map(finn).map(tilVare),
  leggTil: (id) => { const v = les(); if (!v.includes(id)) lagre([...v, id]); },
  fjern: (id) => lagre(les().filter((x) => x !== id)),
  tilbakestill: () => lagre([...START]),
};

// The integration contract, set before the widget script loads.
window.MulticomVeilederConfig = {
  api: API,
  hentHandlevogn: () => vogn.varer(),
  leggIHandlevogn: async (varenr) => vogn.leggTil(varenr),
  fjernFraHandlevogn: async (varenr) => vogn.fjern(varenr),
  sendTilKundeservice: async () => "Demo: ingenting er sendt. I den ekte løsningen får Multicoms kundeservice teksten over.",
};

function element(tag, klasse, tekst) {
  const el = document.createElement(tag);
  if (klasse) el.className = klasse;
  if (tekst !== undefined) el.textContent = tekst;
  return el;
}

function tegn() {
  const ider = les();
  const liste = document.querySelector("[data-vogn]");
  liste.replaceChildren(...ider.map(finn).map((p) => {
    const li = element("li", "vogn-rad");
    const tekst = element("div");
    tekst.append(element("span", "kategori", KATEGORINAVN[p.kategori] ?? p.kategori), element("span", "navn", p.navn));
    const fjern = element("button", "lenkeknapp", "Fjern");
    fjern.type = "button";
    fjern.setAttribute("aria-label", `Fjern ${p.navn}`);
    fjern.addEventListener("click", () => vogn.fjern(p.id));
    li.append(tekst, element("span", "pris", kroner(p.pris)), fjern);
    return li;
  }));
  document.querySelector("[data-tom]").hidden = ider.length > 0;
  document.querySelector("[data-sum]").textContent = kroner(ider.map(finn).reduce((s, p) => s + Number(p.pris), 0));

  const produkter = document.querySelector("[data-produkter]");
  produkter.replaceChildren(...katalog.map((p) => {
    const li = element("li", "produkt");
    li.id = `vare-${p.id}`;
    const knapp = element("button", "knapp", ider.includes(p.id) ? "I handlevogna" : "Legg i handlevogna");
    knapp.type = "button";
    knapp.disabled = ider.includes(p.id);
    knapp.addEventListener("click", () => vogn.leggTil(p.id));
    li.append(element("span", "kategori", KATEGORINAVN[p.kategori] ?? p.kategori), element("span", "navn", p.navn), element("span", "pris", kroner(p.pris)), knapp);
    return li;
  }));
}

document.querySelector("[data-tilbakestill]").addEventListener("click", () => vogn.tilbakestill());
tegn();

// The widget reads its config when it loads, so it is added only now.
const widget = document.createElement("script");
widget.src = "kjopsveileder.js";
document.body.append(widget);

// Python takes a few seconds to load: start at once, and say what is happening.
const status = document.querySelector("[data-status]");
startBackend((tekst) => { status.textContent = tekst; })
  .then(() => { status.textContent = "Klar. Svarene kommer fra kjøpsveilederens Python-kode i nettleseren."; })
  .catch((feil) => {
    console.error(feil);
    status.textContent = "Kunne ikke laste Python i nettleseren. Sjekk nettforbindelsen og last siden på nytt.";
  });
