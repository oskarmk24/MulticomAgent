# Multicom Kjøpsveileder

Digital shopping assistant for Multicom: a widget on the product page and in the cart, and a backend where one
language model with tools runs the conversation while fixed Python rules decide whether parts fit.

## Layout

- `backend/` - FastAPI service: the agent loop, tools, compatibility rules, product search. See [backend/README.md](backend/README.md).
- `widget/` - TypeScript/Preact widget that Multicom embeds with one script tag. See [widget/README.md](widget/README.md).
- `tools/multicom_scraper/` - the only scraper: collects the real product data once. See [tools/multicom_scraper/README.md](tools/multicom_scraper/README.md).
- `start.sh`, `start.ps1`, `Dockerfile` - run the whole solution locally.
- `pages/` - the GitHub Pages demo: the demo pages in `widget/demo/` built with `vite build --mode pages` (`pages/bygg.sh`), where the backend's Python runs in the browser (Pyodide, `widget/demo/nettleser-backend.js` and `pages/nettleser_backend.py`), without a language model, on the made-up demo products only. `backend/tests/test_pages_demo.py` keeps it working; changes to `agent.py` that break it fail there.

## Navigation Pointers

- **Architectural Decisions**: [docs/adr/](docs/adr/)
  - [0001](docs/adr/0001-deterministic-socket-validation.md) - why hardware validation is 100% deterministic Python logic.
  - [0003](docs/adr/0003-byggvalidering-med-ikke-verifisert.md) - build validation across categories, and the third outcome "ikke verifisert" instead of guessing.
  - [0004](docs/adr/0004-datainnhenting-uten-nettleser.md) - why real product data is collected with one plain-HTTP scraper instead of Playwright, and the small-scale limits.
- **History**: [kravspesifikasjon_for_mvp.md](kravspesifikasjon_for_mvp.md) and [.scratch/](.scratch/) describe the first prototype (LangGraph and Streamlit), which has been removed; see the git history.

## Commands (from the repository root)

- Start the solution: `./start.sh` (Mac/Linux) or `powershell -ExecutionPolicy Bypass -File .\start.ps1` (Windows).
- Backend tests: `cd backend && pytest` (a scripted model and made-up catalogues: proves the wiring, not the model's behaviour).
- Widget type-check and build: `cd widget && npm ci && npm run build`.
- Scenario evals against a real model: `python backend/scripts/eval_scenarios.py --runs 3` (Ollama by default; `--provider anthropic` costs money). Not in CI.
- Re-test of user-test finding 3 on the scraped data: `python backend/scripts/etterprov_passform.py`.
- Collect real product data (small scale, all part types): `cd tools/multicom_scraper && python scraper.py && python export_produkter.py`.
- Scraper tests (offline): `cd tools/multicom_scraper && pytest`.

CI (`.github/workflows/ci.yml`) runs the backend tests, the scraper tests and the widget build. `.github/workflows/pages.yml` builds the demo with `bash pages/bygg.sh` and publishes it on every push to `main`.

## Product Data Files

- `backend/tests/fixtures/eval_katalog.json` and `widget/demo/demokatalog.json` - made-up products, committed. Tests use them.
- `data_test.json` - real product data from multicom.no, **gitignored and generated locally**. The backend uses it when it exists. Multicom has agreed by e-mail to one collection of about 10,000 products, for this project only (no sharing or commercial use), public data only, without overloading the shop. The scraper caps the total at 10,000. Never raise the cap, lower the delay or plan a second full run without asking Multicom. Terms: [tools/multicom_scraper/README.md](tools/multicom_scraper/README.md).
