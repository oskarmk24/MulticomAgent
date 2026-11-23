import { defineConfig } from "vite";
import preact from "@preact/preset-vite";

// `npm run dev` serves the demo pages in demo/ with the widget source loaded as a module.
// `npm run build` makes one self-contained file, dist/kjopsveileder.js, which is what
// Multicom would paste into their pages with a single <script> tag.
export default defineConfig({
  plugins: [preact()],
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
