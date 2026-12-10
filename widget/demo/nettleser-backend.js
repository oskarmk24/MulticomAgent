// The backend in the browser, for the GitHub Pages build of the demo pages (vite build --mode pages).
// The widget is unchanged: it posts to `${api}/chat` as always, and with api = API below that
// request is answered here, by the backend's own Python (backend/kjopsveileder) running in Pyodide,
// as the same event stream. Only demo.js loads this file, and only in the Pages build.

export const API = "nettleser";

const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.29.0/full/";
// The backend modules the agent needs (vite.config.ts writes them to python/kjopsveileder/).
const MODULER = ["__init__", "agent", "for_kassen", "katalog", "kompatibilitet", "kontrakt", "nevnt", "sprakmodell"];

let lasting;
// Set once by the page; a retry started by the widget reports to the same place.
let status = () => {};

/** A file next to the page, with two more tries: one dropped connection should not stop the demo. */
async function hent(sti) {
  for (let forsok = 1; ; forsok++) {
    try {
      const r = await fetch(sti);
      if (!r.ok) throw new Error(`Fant ikke ${sti} (${r.status})`);
      return await r.text();
    } catch (feil) {
      if (forsok >= 3) throw feil;
      await new Promise((ferdig) => setTimeout(ferdig, 500 * forsok));
    }
  }
}

/** Loads Python, pydantic and the backend once. Every request waits for the same promise. */
export function startBackend(melding) {
  if (melding) status = melding;
  lasting ??= (async () => {
    status("Laster Python i nettleseren …");
    const { loadPyodide } = await import(/* @vite-ignore */ `${PYODIDE}pyodide.mjs`);
    const py = await loadPyodide({ indexURL: PYODIDE });
    status("Laster pydantic …");
    await py.loadPackage("pydantic");
    status("Laster kjøpsveilederen …");
    py.FS.mkdirTree("/home/pyodide/kjopsveileder");
    const filer = await Promise.all(MODULER.map((m) => hent(`./python/kjopsveileder/${m}.py`)));
    MODULER.forEach((m, i) => py.FS.writeFile(`/home/pyodide/kjopsveileder/${m}.py`, filer[i]));
    // The same products the pages show, so the answers and the pages agree.
    const { produkter } = JSON.parse(await hent("./katalog.json"));
    py.FS.writeFile("/home/pyodide/demokatalog.json", JSON.stringify(produkter));
    py.FS.writeFile("/home/pyodide/nettleser_backend.py", await hent("./python/nettleser_backend.py"));
    const modul = py.pyimport("nettleser_backend");
    status("");
    return modul;
  })();
  // A failed load is tried again on the next question.
  lasting.catch((feil) => {
    console.error(feil);
    lasting = undefined;
    status("Kunne ikke laste Python i nettleseren. Sjekk nettforbindelsen og prøv igjen.");
  });
  return lasting;
}

const ekteFetch = window.fetch.bind(window);

window.fetch = async (url, init) => {
  if (url !== `${API}/chat`) return ekteFetch(url, init);
  const backend = await startBackend();
  const koder = new TextEncoder();
  const strom = new ReadableStream({
    async start(kontroll) {
      const send = (json) => kontroll.enqueue(koder.encode(`data: ${json}\n\n`));
      try {
        await backend.kjor(init.body, send);
      } catch (feil) {
        console.error(feil);
        send(JSON.stringify({ type: "blokk", blokk: { type: "tekst", tekst: "Beklager, noe gikk galt i demoen. Last siden på nytt og prøv igjen.", feil: true } }));
        send(JSON.stringify({ type: "ferdig" }));
      }
      kontroll.close();
    },
  });
  return new Response(strom, { headers: { "Content-Type": "text/event-stream" } });
};
