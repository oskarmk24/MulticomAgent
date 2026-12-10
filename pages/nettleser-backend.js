// The backend in the browser, for the GitHub Pages demo. The widget is unchanged: it posts to
// `${api}/chat` as always, and with api = API below that request is answered here, by the
// backend's own Python (backend/kjopsveileder) running in Pyodide, as the same event stream.

export const API = "nettleser";

const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.29.0/full/";
// The backend modules the agent needs (bygg.sh copies them to python/kjopsveileder/).
const MODULER = ["__init__", "agent", "for_kassen", "katalog", "kompatibilitet", "kontrakt", "nevnt", "sprakmodell"];

let lasting;

/** Loads Python, pydantic and the backend once. Every request waits for the same promise. */
export function startBackend(status = () => {}) {
  lasting ??= (async () => {
    status("Laster Python i nettleseren …");
    const { loadPyodide } = await import(`${PYODIDE}pyodide.mjs`);
    const py = await loadPyodide({ indexURL: PYODIDE });
    status("Laster pydantic …");
    await py.loadPackage("pydantic");
    status("Laster kjøpsveilederen …");
    const hent = async (sti) => {
      const r = await fetch(sti);
      if (!r.ok) throw new Error(`Fant ikke ${sti} (${r.status})`);
      return r.text();
    };
    py.FS.mkdirTree("/home/pyodide/kjopsveileder");
    const filer = await Promise.all(MODULER.map((m) => hent(`python/kjopsveileder/${m}.py`)));
    MODULER.forEach((m, i) => py.FS.writeFile(`/home/pyodide/kjopsveileder/${m}.py`, filer[i]));
    py.FS.writeFile("/home/pyodide/demokatalog.json", await hent("demokatalog.json"));
    py.FS.writeFile("/home/pyodide/nettleser_backend.py", await hent("python/nettleser_backend.py"));
    const modul = py.pyimport("nettleser_backend");
    status("");
    return modul;
  })();
  lasting.catch(() => { lasting = undefined; });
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
