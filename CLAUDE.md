# CLAUDE.md: Multicom Kjøpsveileder

@AGENTS.md

Course project for IS-219 (client: Multicom). The group handed in a report and got feedback from the course
lead; the next hand-in needs an improved solution and a rewritten report.

## Working rules for this repo

- Work on a branch, **ask before every push**, and open PRs against `main`. Code comments and commit messages in
  English; READMEs, PR texts and everything the customer sees in Norwegian bokmål.
- Commits must use the GitHub noreply address `179851652+oskarmk24@users.noreply.github.com`: GitHub rejects pushes
  with the private address. Set it per clone: `git config user.email 179851652+oskarmk24@users.noreply.github.com`.
- **Never commit** `data_test.json` (real Multicom data, see AGENTS.md), the report (`MAIN IS-219 Oppgave
  Multicom.md`/`.pdf`, `UiA IS-219 Rapportmal*.pdf`) or `Tilbakemelding MulticomProsjekt.md` (the feedback). All are
  gitignored; the report and the feedback hold the group's names and university addresses. Keep a copy of
  `data_test.json` outside the repo: it exists only locally.
- The repo is public since 2026-12-10, so the examiner can open it. The two saved multicom.no pages in
  `tools/multicom_scraper/tests/fixtures` were left in on purpose (public pages, project use). Never add Multicom
  data beyond them.
- Do not run the scraper again without Multicom's approval.
- Write helper scripts to the scratchpad with a file tool, not as Python heredocs in Bash: heredocs turned `\b` and
  `\n` in regexes and strings into control characters.

## Running it on Windows

- Ollama: the tray app alone does not answer; start the server with
  `"C:\Users\oskar\AppData\Local\Programs\Ollama\ollama.exe" serve`. Models: `gemma4:e4b` (chat), `bge-m3` (search).
- App: `powershell -ExecutionPolicy Bypass -File .\start.ps1` (needs `C:\Program Files\nodejs` on PATH), then
  http://localhost:5173/?api=http://localhost:8787. The backend does not reload code: restart after changes.
  Vite listens on IPv6 only (`[::1]:5173`) when probing with curl.
- `SJEKK_PAUSE_S=0` turns off the paced steps (useful for headless screenshots, where Edge's virtual time does
  not wait for real-time pauses). Tests set it to 0 in `backend/tests/conftest.py`.
- Gemma answers take 7–27 s on this machine; code-answered buttons come at once (plus the pacing).

## What the course lead's feedback asked for

The rules gave the right answer when they got the right products; the flow around them was the problem (the
report's own finding 3): the cart was checked instead of the products the customer asked about, and the search
silently swapped an unknown product for the nearest one ("i7 4900" → i9-14900KF). Fix it in code, re-test with the
same questions, and write the result into the report. Also shorten the report (move glossary, tech stack, tool
table and flow steps to appendices) and fill in or remove the template row in the AI declaration.

## Done in the sessions of 2026-12-05 to 2026-12-07

All three PRs were merged into `main` on 2026-12-07 (merge commits, CI green on `main`):

| PR | Content |
|---|---|
| #6 | Finding 3 fixed: checks the products the customer names, "finnes ikke, mente du …?" instead of "passer", the answer says what was checked. Re-test script `backend/scripts/etterprov_passform.py`. New CI (backend, scraper, widget). Old LangGraph/Streamlit prototype deleted. Report and feedback gitignored. Scenario D fixed (every part the customer lists is checked) |
| #7 | `Pastandsfilter` in `agent.py`: a sentence claiming parts fit is shown only when the rules back it |
| #8 | Checklist before checkout and the new panel opening, see below |

CI runs only on pushes to `main` and on PRs that target `main`: a PR stacked on another branch gets no checks.

#8 (`feat/sjekkliste-for-kassen`), all decided with the user:

- **Opening:** the panel opens with a greeting that says it is an AI assistant (FK8), and three buttons:
  «Sjekk at delene passer sammen», «Mangler jeg noe før kassen?», «Snakk med kundeservice». Nothing runs until the
  customer picks one. The cart entry button is called «Se over handlevogna». Buttons are answered in code.
- **Paced check:** the cart check shows one real step per check (~0.45 s each, max 3 s in total), and the
  checklist points come in one at a time.
- **Checklist before checkout** (`backend/kjopsveileder/for_kassen.py`, FK6): asks first whether the customer
  builds a new PC or upgrades (remembered for the rest of the conversation). New PC: cooler and graphics (read from
  Multicom's product names, never guessed: "usikker" when the name says nothing), memory, storage, PSU. Upgrade:
  only "Sjekk selv" points. Folded to one line (`<details>`) after the cart check; open when asked for directly.
  The model is told not to say what is missing.
- **«Bytt ut»:** when the motherboard in the cart does not fit the CPU, the suggested boards replace it instead of
  being added (`erstatter` on the product card; needs the new optional host hook `fjernFraHandlevogn`), followed by
  «Sjekk handlevogna på nytt».
- **No cases and no Windows licence:** the real data has 4 cases without the measurements a check needs, and no
  licences. Cases are not loaded (backend and demo shop), the case rules are gone, scenario D uses an SSD.

Results: 144 backend tests pass. Re-test of finding 3: `main` 0/5, PR #6 2/5, PR #7 5/5, Gemma 5/5. Scenarios
with Gemma: 22/24 on every run, also on 2026-12-07 after cases were removed; only F fails (Gemma reads "rundt
5000 kr" as max 6000).

PR #10 (`fix/små-forbedringer`, merged 2026-12-07): the demo banner now sees the real data on Windows
(`basename` in `widget/vite.config.ts`); product cards say «Pris og lager per …» from `data_hentet`; error
messages are marked `feil` on the text block and left out of the history sent to the model; «Bytt ut» also for
memory of the wrong type (`_riktig_minne` in `agent.py`; with a wrong socket too, only boards are offered).

Branch `feat/oppsummering-til-kundeservice` (FK7), decided with the user: «Send samtalen til kundeservice» first
shows a plain-text summary the customer confirms (what they asked, the cart, what the checks found, then the whole
conversation), built in code by `widget/src/oppsummering.ts`, never by the model. New optional host hook
`sendTilKundeservice(oppsummering)`, which may return a receipt (e.g. a case number); without it the customer gets
«Kopier samtalen». The demo shop's hook sends nothing and says so.

## Next

1. Ideas not started yet: let the code turn "rundt X kr" into a price range (fixes scenario F); privacy notice
   (IFK4: what text, and where?); log tool calls in production; budget question at the start (FK1: clashes with
   the opening where nothing runs until the customer picks a button; maybe a fourth button); share the build with
   a friend.
2. New user test with the questions that failed («i7 4900», AMD CPU with an Intel board, cart with other parts),
   with tool calls logged, at least one beginner.
3. Rewrite the report: 6.2, 6.3, table 7 and chapter 8 with the new results; remove cases and the Windows licence
   (FK6) from the rules and requirements; move technical detail to appendices; fix "Ryzen 7 98003XD" (9800X3D), the
   two findings both titled «Presentasjon og stabilitet», and "ikke verifisert" vs "ikke sjekket"; IFK1 (answers
   within 10 s) is not met with the local model.
