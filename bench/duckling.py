"""Facebook's Duckling on the number and time answers of data/answers_r3.jsonl and answers_r4.jsonl.

  docker run -d -p 127.0.0.1:8017:8000 rasa/duckling
  python -X utf8 bench/duckling.py [--show]

latent is off: with it on, Duckling gets 58 of the 120 times right instead of 57, and 44 wrong instead of 19.

Duckling finds the numbers and times in a text; it does not say which one is the answer. Two scores:

- glue: one value found is the answer, two rising numbers side by side are a range, anything else is a
  re-ask. A time without a day part counts in either half of the day, as Duckling must pick one.
- best case: right when the expected value (or both ends of the range) is anywhere in what it found, so
  no glue code could do better on those answers. An answer that holds no value is right when it found
  nothing or more than one thing.
"""

import argparse
import json
import sys
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "eval")]

from run_domains import outcome, read  # noqa: E402

from turkce_cevap import NONE, Parsed  # noqa: E402

DAY_PARTS = ("sabah", "öğle", "ikindi", "akşam", "gece")


def ask(url: str, text: str, dim: str) -> list[dict]:
    form = {
        "locale": "tr_TR", "text": text, "dims": json.dumps([dim]), "tz": "UTC",
        "reftime": 1767571200000, "latent": "false",
    }
    body = urllib.parse.urlencode(form, encoding="utf-8").encode()
    with urllib.request.urlopen(url + "/parse", body, timeout=20) as r:
        found = json.loads(r.read().decode("utf-8"))
    return sorted((e for e in found if e["dim"] == dim), key=lambda e: e["start"])


def values(row: dict, found: list[dict]) -> list:
    """The numbers, or the clock times as (hour, minute), that Duckling found."""
    out = []
    for e in found:
        v = e["value"]
        if row["reader"] == "number":
            out.append(v["value"])
        elif v.get("type") == "value" and v.get("grain") in ("hour", "minute"):
            out.append((int(v["value"][11:13]), int(v["value"][14:16])))
    return list(dict.fromkeys(out))


def same_time(row: dict, got: tuple) -> tuple:
    """got, moved by twelve hours when the caller gave no day part and that makes it the expected time."""
    want = row["expected"].get("value")
    if want and not any(p in row["text"].lower() for p in DAY_PARTS):
        if got[1] == want[1] and (got[0] - want[0]) % 12 == 0:
            return tuple(want)
    return got


def glue(row: dict, found: list[dict]) -> Parsed:
    got = values(row, found)
    if len(got) == 1:
        return Parsed("value", got[0] if row["reader"] == "number" else same_time(row, got[0]))
    if row["reader"] == "number" and len(got) == 2 and got[0] < got[1]:
        a, b = found[0], found[-1]
        if not row["text"][a["end"] : b["start"]].strip(" -"):
            return Parsed("range", got[0], got[1])
    return NONE


def best_case(row: dict, found: list[dict]) -> bool:
    got, want = values(row, found), row["expected"]
    if want["kind"] == "none":
        return len(got) != 1
    if row["reader"] == "time":
        return tuple(want["value"]) in [same_time(row, g) for g in got]
    return want["value"] in got and (want["kind"] == "value" or want["high"] in got)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8017")
    ap.add_argument("--show", action="store_true", help="print the answers where the two differ")
    args = ap.parse_args()
    for name in ("answers_r3", "answers_r4"):
        lines = (ROOT / f"data/{name}.jsonl").read_text(encoding="utf-8").splitlines()
        rows = [r for r in map(json.loads, lines) if r["reader"] in ("number", "time")]
        with ThreadPoolExecutor(8) as pool:
            found = list(pool.map(lambda r: ask(args.url, r["text"], r["reader"]), rows))
        counts: Counter = Counter()
        for r, f in zip(rows, found):
            theirs, ours = outcome(r["expected"], glue(r, f)), outcome(r["expected"], read(r))
            counts[r["reader"], "duckling", theirs] += 1
            counts[r["reader"], "turkce-cevap", ours] += 1
            counts[r["reader"], "best"] += best_case(r, f)
            if args.show and theirs != ours:
                print(f"{r['reader']:6} duckling {theirs:6} ours {ours:6} | {r['text']} | {values(r, f)}")
        for reader in ("number", "time"):
            for who in ("duckling", "turkce-cevap"):
                n = [counts[reader, who, o] for o in ("right", "re-ask", "wrong")]
                best = f"  best case {counts[reader, 'best']}" if who == "duckling" else ""
                print(f"{name} {reader:6} {who:13} right {n[0]:3} re-ask {n[1]:3} wrong {n[2]:3} of {sum(n)}{best}")


if __name__ == "__main__":
    main()
