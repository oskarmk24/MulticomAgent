import { existsSync, readFileSync } from "node:fs";
import { basename, isAbsolute, resolve } from "node:path";
import { defineConfig, type Plugin } from "vite";
import preact from "@preact/preset-vite";

const REPO = resolve(__dirname, "..");
const DEMOKATALOG = resolve(__dirname, "demo/demokatalog.json");

/** Cases are left out, as in the backend: the data has no measurements to check them by. */
const utenKabinett = (rader: { kategori: string }[]) => rader.filter((p) => p.kategori !== "Kabinett");

/**
 * Serves the product catalogue to the demo pages at /demo/katalog.json, from the same file the
 * backend reads: PRODUKTDATA_PATH, else the scraped data_test.json, else the made-up demo catalogue.
 * The scraped data is gitignored and never bundled into the widget (Multicom's agreement:
 * for this project only, no sharing), so it is read from disk on each request in dev only.
 */
function katalog(): Plugin {
  const fil = () => {
    const valgt = process.env.PRODUKTDATA_PATH;
    if (valgt) return isAbsolute(valgt) ? valgt : resolve(REPO, valgt);
    const skrapt = resolve(REPO, "data_test.json");
    return existsSync(skrapt) ? skrapt : DEMOKATALOG;
  };
  return {
    name: "demo-katalog",
    configureServer(server) {
      // Multicom's logo and other brand files live in the repo's assets/ folder.
      server.middlewares.use("/demo/merkevare", (req, res, neste) => {
        const navn = decodeURIComponent((req.url ?? "").split("?")[0]).replace(/^\/+/, "");
        const sti = resolve(REPO, "assets", navn);
        if (!navn || navn.includes("..") || !existsSync(sti)) return neste();
        res.setHeader("Content-Type", sti.endsWith(".svg") ? "image/svg+xml" : "application/octet-stream");
        res.end(readFileSync(sti));
      });
      server.middlewares.use("/demo/katalog.json", (_req, res) => {
        const sti = fil();
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.setHeader("Cache-Control", "no-store");
        const produkter = utenKabinett(JSON.parse(readFileSync(sti, "utf-8")));
        // basename, not split("/"): on Windows the path uses backslashes.
        res.end(JSON.stringify({ kilde: basename(sti), produkter }));
      });
    },
  };
}

// The backend modules the agent needs; widget/demo/nettleser-backend.js loads the same list.
const PYTHON_MODULER = ["__init__", "agent", "for_kassen", "katalog", "kompatibilitet", "kontrakt", "nevnt", "sprakmodell"];

/**
 * The GitHub Pages build (`vite build --mode pages`): the demo pages as static files, with what the
 * dev server makes on the fly written out as files: the catalogue, the logo and the backend's Python,
 * which runs in the browser (nettleser-backend.js). Always the made-up demo products, never
 * data_test.json, whatever lies on the machine that builds it.
 */
function pagesFiler(): Plugin {
  return {
    name: "pages-filer",
    apply: "build",
    transformIndexHtml: (html) =>
      html.replace("<head>", '<head>\n    <meta name="robots" content="noindex" />'),
    generateBundle() {
      const fil = (fileName: string, source: string) => this.emitFile({ type: "asset", fileName, source });
      const produkter = utenKabinett(JSON.parse(readFileSync(DEMOKATALOG, "utf-8"))).map((p: { id: string }) => ({
        ...p,
        // The demo products link to /demo/produkt.html; on Pages the site lives under a sub-path.
        url: `./produkt.html?vare=${encodeURIComponent(p.id)}`,
      }));
      fil("demo/katalog.json", JSON.stringify({ kilde: "demokatalog.json", produkter }));
      fil("demo/merkevare/multicomLOGO.svg", readFileSync(resolve(REPO, "assets/multicomLOGO.svg"), "utf-8"));
      for (const modul of PYTHON_MODULER) {
        fil(`demo/python/kjopsveileder/${modul}.py`, readFileSync(resolve(REPO, `backend/kjopsveileder/${modul}.py`), "utf-8"));
      }
      fil("demo/python/nettleser_backend.py", readFileSync(resolve(REPO, "pages/nettleser_backend.py"), "utf-8"));
      fil(".nojekyll", "");
    },
  };
}

// `npm run dev` serves the demo pages in demo/ with the widget source loaded as a module.
// `npm run build` makes one self-contained file, dist/kjopsveileder.js, which is what
// Multicom would paste into their pages with a single <script> tag.
// `vite build --mode pages` builds the demo pages for GitHub Pages (see pages/bygg.sh).
export default defineConfig(({ mode }) =>
  mode === "pages"
    ? {
        base: "./",
        plugins: [preact(), pagesFiler()],
        build: {
          // demo.js uses top-level await, as the dev server allows.
          target: "es2022",
          outDir: resolve(REPO, "_site"),
          emptyOutDir: true,
          rollupOptions: {
            input: {
              index: resolve(__dirname, "index.html"),
              handlevogn: resolve(__dirname, "demo/handlevogn.html"),
              produkt: resolve(__dirname, "demo/produkt.html"),
            },
          },
        },
      }
    : {
        plugins: [preact(), katalog()],
        build: {
          lib: {
            entry: "src/main.tsx",
            name: "MulticomKjopsveileder",
            formats: ["iife"],
            fileName: () => "kjopsveileder.js",
          },
          cssCodeSplit: false,
          target: "es2019",
        },
      },
);
