#!/usr/bin/env python3
"""Run the acceptance scenarios against a real language model and report pass rates.

Examples (from the repository root):
    .venv/bin/python backend/scripts/eval_scenarios.py                      # Ollama gemma4:e4b, 3 runs each
    .venv/bin/python backend/scripts/eval_scenarios.py --runs 5 --scenario A,B
    .venv/bin/python backend/scripts/eval_scenarios.py --provider anthropic # needs ANTHROPIC_API_KEY, costs money
    .venv/bin/python backend/scripts/eval_scenarios.py --data data_test.json

The default catalogue is backend/tests/fixtures/eval_katalog.json: made-up products with every part type,
so all scenarios run. The scraped data_test.json lacks some of the named products, so some
scenarios make less sense on it.

Not part of CI: it needs a running model and the results vary from run to run.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from dotenv import load_dotenv  # noqa: E402

from kjopsveileder.evals import kjor_scenario, standard_scenarioer  # noqa: E402
from kjopsveileder.katalog import REPO, JsonKatalog  # noqa: E402
from kjopsveileder.vektorsok import HybridKatalog  # noqa: E402
from kjopsveileder.sprakmodell import lag_sprakmodell  # noqa: E402

EVALKATALOG = BACKEND / "tests" / "fixtures" / "eval_katalog.json"


def main(argv=None) -> int:
    load_dotenv(REPO / ".env")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--provider", help="ollama or anthropic (default: LLM_PROVIDER or ollama)")
    p.add_argument("--model", help="model name (default: the provider's default)")
    p.add_argument("--runs", type=int, default=3, help="runs per scenario (default: 3)")
    p.add_argument("--scenario", help="comma-separated scenario ids, e.g. A,B (default: all)")
    p.add_argument("--data", type=Path, default=EVALKATALOG, help="product catalogue (default: backend/tests/fixtures/eval_katalog.json)")
    p.add_argument("--sok", choices=["hybrid", "ord"], default="hybrid", help="hybrid (bge-m3 embeddings + word matches) or ord (word matches only)")
    p.add_argument("--json", type=Path, help="also write every run to this JSON file")
    p.add_argument("--min-pass-rate", type=float, default=0.0, help="exit 1 if any scenario passes less often than this (0-1)")
    a = p.parse_args(argv)

    katalog = HybridKatalog(a.data) if a.sok == "hybrid" else JsonKatalog(a.data)
    modell = lag_sprakmodell(a.provider, a.model)
    scenarioer = standard_scenarioer(katalog)
    if a.scenario:
        valgt = {s.strip().upper() for s in a.scenario.split(",")}
        scenarioer = [s for s in scenarioer if s.id in valgt]

    print(f"Modell: {modell.navn} | Produktdata: {katalog.kilde.name} | Søk: {getattr(katalog, 'beskrivelse', 'ordsøk')} | {a.runs} kjøringer per scenario\n")
    rapport, svakest = [], 1.0
    for s in scenarioer:
        kjoringer = []
        for i in range(a.runs):
            r = kjor_scenario(s, katalog, modell)
            kjoringer.append(r)
            detalj = r.unntak or "; ".join(r.feil)
            print(f"  {s.id}{i + 1} {'OK  ' if r.bestatt else 'FEIL'} {r.sekunder:5.1f}s {detalj}", flush=True)
        bestatt = sum(r.bestatt for r in kjoringer)
        andel = bestatt / len(kjoringer) if kjoringer else 0.0
        svakest = min(svakest, andel)
        grunner = Counter(f for r in kjoringer for f in (r.feil or ([r.unntak] if r.unntak else [])))
        print(f"{s.id} {s.tittel}: {bestatt}/{len(kjoringer)} bestått")
        for grunn, n in grunner.most_common(3):
            print(f"    {n}x {grunn}")
        print()
        rapport.append({
            "scenario": s.id, "tittel": s.tittel, "melding": s.melding, "bestatt": bestatt,
            "kjoringer": [
                {"bestatt": r.bestatt, "sekunder": round(r.sekunder, 1), "feil": r.feil, "unntak": r.unntak,
                 "verktoykall": r.verktoykall, "trinn": r.trinn, "tekst": r.tekst, "blokker": r.blokker}
                for r in kjoringer
            ],
        })

    total = sum(x["bestatt"] for x in rapport)
    print(f"Totalt: {total}/{a.runs * len(rapport)} kjøringer bestått")
    if a.json:
        a.json.write_text(json.dumps({"modell": modell.navn, "data": katalog.kilde.name, "resultater": rapport}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Skrev detaljer til {a.json}")
    return 1 if svakest < a.min_pass_rate else 0


if __name__ == "__main__":
    sys.exit(main())
