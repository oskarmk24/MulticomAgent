# Multicom Kjøpsveileder

Digital shopping assistant for Multicom powered by a multiagent system (LangGraph).

## Navigation Pointers

- **Requirements & MVP Scope**: [kravspesifikasjon_for_mvp.md](kravspesifikasjon_for_mvp.md) - defines architecture, categories (CPU, Motherboard), and acceptance tests A, B, and C.
- **Domain Language & Banned Terms**: [GLOSSARY.md](GLOSSARY.md) - canonical domain terms. Avoid terms are enforced by `python scripts/check_glossary.py`.
- **Architectural Decisions**: [docs/adr/](docs/adr/)
  - [0001](docs/adr/0001-deterministic-socket-validation.md) - why hardware validation is 100% deterministic Python logic.
  - [0003](docs/adr/0003-byggvalidering-med-ikke-verifisert.md) - build validation across categories, and the third outcome "ikke verifisert" instead of guessing.
  - [0004](docs/adr/0004-datainnhenting-uten-nettleser.md) - why real product data is collected with one plain-HTTP scraper instead of Playwright, and the small-scale limits.
- **Issues & Backlog**: [.scratch/mvp-kjopsveileder/issues/](.scratch/mvp-kjopsveileder/issues/) - tracer-bullet tickets.

## Commands

- Run UI: `streamlit run app.py`
- Run Tests: `pytest tests/` (uses fake models; proves the wiring, not the model's behaviour)
- Run Scenario Evals against a real model: `python scripts/eval_scenarios.py --runs 3` (Ollama by default; `--provider anthropic` costs money). Not in CI.
- Run every scenario (incl. multi-part build D and price range G) before real data exists: `PRODUKTDATA_PATH=tests/fixtures/eval_katalog.json python scripts/eval_scenarios.py --runs 3`. The catalogue is made-up products shaped like the scraper's output; it keeps the `produkter.json` products unchanged.
- Run Glossary Linter: `python scripts/check_glossary.py`
- Collect real product data (small scale, all part types): `cd tools/multicom_scraper && python scraper.py && python export_produkter.py`. This is the only scraper; see [tools/multicom_scraper/README.md](tools/multicom_scraper/README.md).
- Run Scraper Tests (offline): `cd tools/multicom_scraper && pytest`
- Run UI with real product data: `PRODUKTDATA_PATH=data_test.json streamlit run app.py`

## Product Data Files

- `produkter.json` - hand-made seed data, committed. Tests depend on it; do not overwrite.
- `data_test.json` - real product data from multicom.no, **gitignored and generated locally**. Every developer must create it with the scraper command above before using `PRODUKTDATA_PATH=data_test.json`. Multicom has agreed by e-mail to one collection of about 10,000 products, for this project only (no sharing or commercial use), public data only, without overloading the shop. The scraper caps the total at 10,000. Never raise the cap, lower the delay or plan a second full run without asking Multicom. Terms: [tools/multicom_scraper/README.md](tools/multicom_scraper/README.md).
