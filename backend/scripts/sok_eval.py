#!/usr/bin/env python3
"""Compare word search and hybrid search (bge-m3) on loosely phrased Norwegian queries.

Each query lists the product(s) a good search should return. Reports hit@1 and hit@3.
Free text only, no category filter, since the model does not always set one.

    .venv/bin/python backend/scripts/sok_eval.py                    # eval catalogue
    .venv/bin/python backend/scripts/sok_eval.py --data data_test.json
"""

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from kjopsveileder.katalog import REPO, JsonKatalog  # noqa: E402
from kjopsveileder.vektorsok import HybridKatalog  # noqa: E402

SPORRINGER = {
    "eval_katalog.json": [
        ("Rizen 7 7800X3D", {"MC-CPU-002"}),
        ("det TUF B650-kortet", {"MC-MB-001"}),
        ("skjermkort fra nvidia med 12GB", {"MC-GPU-004"}),
        ("vannkjøling 360 mm", {"MC-COOL-003"}),
        ("strømforsyning på 750 watt", {"MC-PSU-002"}),
        ("64 GB DDR5 minne", {"MC-RAM-002"}),
        ("lite kabinett til micro-ATX", {"MC-CASE-003"}),
        ("NVMe SSD 2 TB", {"MC-SSD-001"}),
        ("harddisk til lagring", {"MC-HDD-001"}),
        ("grafikkort fra AMD med 16 GB", {"MC-GPU-003"}),
        ("Intel i9 prosessor", {"MC-CPU-008"}),
        ("billig hovedkort til AM4", {"MC-MB-005", "MC-MB-006"}),
    ],
    "data_test.json": [
        ("Noktua NH-D15", {"MC-7319484", "MC-1006394388"}),
        ("be quiet vannkjøler 240 mm", {"MC-1005612561", "MC-1004175884"}),
        ("i9 14900KF", {"MC-1004273116"}),
        ("lite AM5 hovedkort mini-ITX", {"MC-1006765844"}),
        ("Ryzen 7 9700X", {"MC-1004925112"}),
        ("Arctic vannkjøling 360", {"MC-1005911619"}),
        ("Kingston DDR5 64GB", {"MC-1004656136", "MC-1003470433"}),
        ("billig DDR4 minne 8 GB", {"MC-1002078264", "MC-1000038617"}),
        ("prosessorkjøler fra AMD", {"MC-1500014144"}),
        ("ASUS hovedkort for Intel", {"MC-1004136323", "MC-1002564408"}),
    ],
}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, default=REPO / "backend" / "tests" / "fixtures" / "eval_katalog.json")
    a = p.parse_args(argv)

    sporringer = SPORRINGER.get(a.data.name)
    if not sporringer:
        print(f"Ingen spørringer for {a.data.name}. Legg dem til i SPORRINGER.")
        return 1
    ord_ = JsonKatalog(a.data)
    hybrid = HybridKatalog(a.data)
    hybrid.produktvektorer()
    print(f"Data: {a.data.name} | Hybrid: {hybrid.beskrivelse}\n")
    print(f"{'Spørring':34} {'Ord':>9} {'Hybrid':>9}  Hybridens førstevalg")

    poeng = {"ord": [0, 0], "hybrid": [0, 0]}
    for sporring, riktige in sporringer:
        rad = []
        for navn, katalog in (("ord", ord_), ("hybrid", hybrid)):
            ids = [x.id for x in katalog.sok(sporring, antall=3)]
            topp1, topp3 = bool(ids[:1] and ids[0] in riktige), bool(riktige & set(ids))
            poeng[navn][0] += topp1
            poeng[navn][1] += topp3
            rad.append("1" if topp1 else ("3" if topp3 else "-"))
        forste = hybrid.sok(sporring, antall=1)
        print(f"{sporring:34} {rad[0]:>9} {rad[1]:>9}  {forste[0].navn[:48] if forste else '(ingen)'}")

    n = len(sporringer)
    print(f"\n{'':34} {'Ord':>9} {'Hybrid':>9}")
    print(f"{'Riktig som nr. 1':34} {poeng['ord'][0]:>7}/{n} {poeng['hybrid'][0]:>7}/{n}")
    print(f"{'Riktig blant de 3 første':34} {poeng['ord'][1]:>7}/{n} {poeng['hybrid'][1]:>7}/{n}")
    print("\n1 = riktig som nr. 1, 3 = blant de 3 første, - = ikke funnet")
    return 0


if __name__ == "__main__":
    sys.exit(main())
