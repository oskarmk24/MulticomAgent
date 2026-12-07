import { existsSync, readFileSync } from "node:fs";
import { basename, isAbsolute, resolve } from "node:path";
import { defineConfig, type Plugin } from "vite";
import preact from "@preact/preset-vite";

const REPO = resolve(__dirname, "..");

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
    return existsSync(skrapt) ? skrapt : resolve(__dirname, "demo/demokatalog.json");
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
        // Cases are left out, as in the backend: the data has no measurements to check them by.
        const produkter = JSON.parse(readFileSync(sti, "utf-8")).filter((p: { kategori: string }) => p.kategori !== "Kabinett");
        // basename, not split("/"): on Windows the path uses backslashes.
        res.end(JSON.stringify({ kilde: basename(sti), produkter }));
      });
    },
  };
}

// `npm run dev` serves the demo pages in demo/ with the widget source loaded as a module.
// `npm run build` makes one self-contained file, dist/kjopsveileder.js, which is what
// Multicom would paste into their pages with a single <script> tag.
export default defineConfig({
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
});
