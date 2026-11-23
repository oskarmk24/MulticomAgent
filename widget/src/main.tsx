import { render } from "preact";
import stil from "./stil.css?inline";
import { Panel, type ApneDetalj } from "./Panel";
import type { Inngang, VertConfig } from "./typer";

// Integration on multicom.no is two things:
//   1. <script src="https://<vår-tjeneste>/kjopsveileder.js" defer></script> once per page
//   2. <mc-veileder-knapp inngang="produkt"></mc-veileder-knapp> where the button should be
// Optionally, window.MulticomVeilederConfig (set before the script) hands over the cart.
// Everything renders in Shadow DOM, so the shop's CSS and ours never touch each other.

declare global {
  interface Window {
    MulticomVeilederConfig?: VertConfig;
    MulticomVeileder?: { open: (valg?: Partial<ApneDetalj>) => void; close: () => void };
  }
}

const config: VertConfig = window.MulticomVeilederConfig ?? {};
const buss = new EventTarget();
let panelMontert = false;

function lagStil(): HTMLStyleElement {
  const s = document.createElement("style");
  s.textContent = stil;
  return s;
}

function monterPanel() {
  if (panelMontert) return;
  panelMontert = true;
  const vert = document.createElement("div");
  vert.id = "mc-kjopsveileder";
  document.body.appendChild(vert);
  const rot = vert.attachShadow({ mode: "open" });
  rot.appendChild(lagStil());
  const mount = document.createElement("div");
  rot.appendChild(mount);
  render(<Panel buss={buss} config={config} />, mount);
}

// Preact attaches the panel's listeners after its first paint, so opens that arrive
// before the panel says "klar" wait in a queue.
let panelKlar = false;
const ventende: ApneDetalj[] = [];
const send = (detail: ApneDetalj) => buss.dispatchEvent(new CustomEvent("apne", { detail }));
buss.addEventListener("klar", () => {
  panelKlar = true;
  ventende.splice(0).forEach(send);
});

function open(valg: Partial<ApneDetalj> = {}) {
  const detail: ApneDetalj = { inngang: valg.inngang ?? "generell" };
  if (panelKlar) return send(detail);
  ventende.push(detail);
  monterPanel();
}

window.MulticomVeileder = { open, close: () => buss.dispatchEvent(new Event("lukk")) };

const standardTekst: Record<Inngang, string> = {
  produkt: "Spør om produktet",
  handlevogn: "Sjekk at delene passer sammen",
  generell: "Få hjelp til å velge",
};

class VeilederKnapp extends HTMLElement {
  connectedCallback() {
    if (this.shadowRoot) return;
    const rot = this.attachShadow({ mode: "open" });
    rot.appendChild(lagStil());
    const inngang = (this.getAttribute("inngang") as Inngang) || "generell";
    const tekst = this.getAttribute("tekst") || standardTekst[inngang];
    const knapp = document.createElement("button");
    knapp.className = "inngang-knapp";
    knapp.type = "button";
    knapp.innerHTML =
      '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M12 3l1.8 4.6L18.5 9l-4.7 1.6L12 15l-1.8-4.4L5.5 9l4.7-1.4z" fill="currentColor"/><path d="M18 14l.9 2.1L21 17l-2.1.9L18 20l-.9-2.1L15 17l2.1-.9z" fill="currentColor" opacity=".7"/></svg>';
    knapp.append(document.createTextNode(tekst));
    knapp.addEventListener("click", () => open({ inngang }));
    rot.appendChild(knapp);
  }
}

if (!customElements.get("mc-veileder-knapp")) customElements.define("mc-veileder-knapp", VeilederKnapp);
