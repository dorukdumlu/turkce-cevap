"""The readers on answers to other questions than the survey's: bookings, banks, clinics, orders.

  python -X utf8 eval/run_domains.py [--data data/answers_r3.jsonl] [--show wrong|all|none]

Each line names its reader. A choice line also has the keywords and the number of options.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from turkce_cevap import Parsed, parse_choice, parse_number, parse_time, parse_yes_no  # noqa: E402

READERS = {"number": parse_number, "time": parse_time, "yes_no": parse_yes_no}


def read(row: dict, no_question: bool = False) -> Parsed:
    if row["reader"] == "choice":
        return parse_choice(row["text"], row["keywords"], row["n"])
    if row["reader"] == "yes_no" and not no_question:
        return parse_yes_no(row["text"], question=row["question"])
    return READERS[row["reader"]](row["text"])


def outcome(expected: dict, got: Parsed) -> str:
    """right, re-ask (nothing usable came back, or it asks to confirm) or wrong (a value nobody said)."""
    value = list(got.value) if isinstance(got.value, tuple) else got.value
    if got.kind == expected["kind"] and value == expected.get("value") and got.high == expected.get("high"):
        return "right"
    return "re-ask" if got.kind in ("none", "ambiguous") else "wrong"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data/answers_r3.jsonl"))
    ap.add_argument("--show", choices=("wrong", "all", "none"), default="none")
    ap.add_argument("--no-question", action="store_true", help="read yes and no without the question")
    args = ap.parse_args()
    rows = [json.loads(x) for x in Path(args.data).read_text(encoding="utf-8").splitlines() if x.strip()]
    counts: Counter = Counter()
    for r in rows:
        got = read(r, args.no_question)
        o = outcome(r["expected"], got)
        counts[r["reader"], o] += 1
        counts["all", o] += 1
        if o != "right" and (args.show == "all" or args.show == o):
            print(f"{o:6} {r['reader']:6} {r['question']} | {r['text']}\n       want {r['expected']} got {got}")
    print(f"{'reader':8} {'n':>4} {'right':>6} {'re-ask':>7} {'wrong':>6}")
    for reader in (*READERS, "choice", "all"):
        n = [counts[reader, o] for o in ("right", "re-ask", "wrong")]
        print(f"{reader:8} {sum(n):4} {n[0]:6} {n[1]:7} {n[2]:6}")


if __name__ == "__main__":
    main()
