"""Score the rule-based answer readers on data/answers.jsonl.

The set was written without access to the parser. Lines are split into dev and test by a hash of
the text; parser changes may only be driven by dev failures (--show dev). Test is the number to report.

Outcomes per answer:
  right    the reader returned what the label says
  re-ask   the reader returned nothing where a value was expected: costs the visitor one more turn
  wrong    the reader returned a value that is not the label (or a value where the label is none or
           ambiguous): the agent would write a wrong answer. This is the number that must be ~0.

  python -X utf8 eval/run_answers.py [--show dev|test|all]
"""

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from survey import parse  # noqa: E402

READERS = {
    "consent": parse.parse_yes_no,
    "count": parse.parse_count,
    "item": parse.parse_item,
    "score": parse.parse_score,
    "time": parse.parse_time,
    "drink": parse.parse_drink,
}


def split_of(text: str) -> str:
    return "test" if hashlib.sha1(text.encode("utf-8")).digest()[0] % 2 else "dev"


def _norm(v):
    if isinstance(v, (list, tuple)):
        return tuple(_norm(x) for x in v)
    if isinstance(v, float) and v == int(v):
        return int(v)
    return v


def outcome(expected: dict, got: parse.Parsed) -> str:
    kind = expected["kind"]
    if got.kind == "none":
        return "right" if kind == "none" else "re-ask"
    if kind == "none":
        # "On mu dediniz?" where nothing was meant: the visitor says no, one more turn, no wrong value
        return "re-ask" if got.kind == "ambiguous" else "wrong"
    if kind != got.kind:
        # a confirmation question where a plain value was expected only costs a turn
        return "re-ask" if got.kind == "ambiguous" else "wrong"
    if _norm(expected.get("value")) != _norm(got.value):
        return "wrong"
    if kind == "range" and _norm(expected.get("high")) != _norm(got.high):
        return "wrong"
    return "right"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data" / "answers.jsonl"))
    ap.add_argument("--show", choices=["dev", "test", "all", "none"], default="dev")
    args = ap.parse_args()

    rows = [json.loads(line) for line in Path(args.data).read_text(encoding="utf-8").splitlines() if line.strip()]
    table: dict = defaultdict(Counter)
    failures = []
    for row in rows:
        split = split_of(row["text"])
        got = READERS[row["step"]](row["text"])
        res = outcome(row["expected"], got)
        table[(split, row["step"])][res] += 1
        if res != "right":
            failures.append((split, row["step"], res, row["text"], row["expected"], got))

    for split in ("dev", "test"):
        print(f"\n{split}")
        print(f"{'step':<9}{'n':>4}{'right':>7}{'re-ask':>8}{'wrong':>7}")
        total = Counter()
        for step in READERS:
            c = table[(split, step)]
            n = sum(c.values())
            total.update(c)
            print(f"{step:<9}{n:>4}{c['right']:>7}{c['re-ask']:>8}{c['wrong']:>7}")
        n = sum(total.values())
        print(f"{'all':<9}{n:>4}{total['right']:>7}{total['re-ask']:>8}{total['wrong']:>7}")

    if args.show != "none":
        print()
        for split, step, res, text, exp, got in failures:
            if args.show in (split, "all"):
                print(f"[{split}] {step:<8}{res:<7}{text!r}\n         expected {exp}\n         got      {got}")


if __name__ == "__main__":
    main()
