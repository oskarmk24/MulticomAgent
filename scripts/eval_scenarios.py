#!/usr/bin/env python3
"""Run the acceptance scenarios against a real language model and report pass rates.

Examples (from the repository root):
    python scripts/eval_scenarios.py                      # Ollama gemma4:e4b, 3 runs each
    python scripts/eval_scenarios.py --runs 5 --scenario A,B
    python scripts/eval_scenarios.py --provider anthropic # needs ANTHROPIC_API_KEY, costs money

Not part of CI: it needs a running model and the results vary from run to run.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

from multicom_agent.agent.llm import get_chat_model  # noqa: E402
from multicom_agent.db.products import configured_data_path  # noqa: E402
from multicom_agent.evals import default_scenarios, run_scenario  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--provider", help="ollama, openai or anthropic (default: LLM_PROVIDER or ollama)")
    parser.add_argument("--model", help="model name (default: the provider's default)")
    parser.add_argument("--runs", type=int, default=3, help="runs per scenario (default: 3)")
    parser.add_argument("--scenario", help="comma-separated scenario ids, e.g. A,B (default: all)")
    parser.add_argument("--json", type=Path, help="also write every run to this JSON file")
    parser.add_argument("--min-pass-rate", type=float, default=0.0,
                        help="exit with code 1 if any scenario passes less often than this (0-1)")
    args = parser.parse_args(argv)

    scenarios = default_scenarios()
    if args.scenario:
        wanted = {s.strip().upper() for s in args.scenario.split(",")}
        scenarios = [s for s in scenarios if s.id in wanted]

    llm = get_chat_model(provider=args.provider, model=args.model)
    model_name = getattr(llm, "model", None) or getattr(llm, "model_name", "?")
    print(f"Modell: {model_name} | Produktdata: {configured_data_path().name} | {args.runs} kjøringer per scenario\n")

    report = []
    worst = 1.0
    for scenario in scenarios:
        runs = []
        for i in range(args.runs):
            run = run_scenario(scenario, llm)
            runs.append(run)
            mark = "OK  " if run.passed else "FEIL"
            detail = run.error or "; ".join(run.failures)
            if run.price_guard:
                detail = f"[priskontroll: {run.price_guard}] {detail}"
            print(f"  {scenario.id}{i + 1} {mark} {run.seconds:5.1f}s {detail}")
        passed = sum(r.passed for r in runs)
        rate = passed / len(runs) if runs else 0.0
        worst = min(worst, rate)
        reasons = Counter(f for r in runs for f in (r.failures or ([r.error] if r.error else [])))
        print(f"{scenario.id} {scenario.title}: {passed}/{len(runs)} bestått")
        for reason, count in reasons.most_common(3):
            print(f"    {count}x {reason}")
        print()
        report.append({
            "scenario": scenario.id,
            "title": scenario.title,
            "prompt": scenario.prompt,
            "passed": passed,
            "runs": [
                {"passed": r.passed, "seconds": round(r.seconds, 1), "failures": r.failures, "error": r.error,
                 "tool_calls": r.tool_calls, "reply": r.reply,
                 "status": (r.validation or {}).get("status"), "escalated": r.escalated,
                 "price_guard": r.price_guard}
                for r in runs
            ],
        })

    if args.json:
        args.json.write_text(json.dumps({"model": str(model_name), "results": report}, ensure_ascii=False, indent=2),
                             encoding="utf-8")
        print(f"Skrev detaljer til {args.json}")

    return 1 if worst < args.min_pass_rate else 0


if __name__ == "__main__":
    sys.exit(main())
