"""Score STT transcripts of the labelled answers.

  python -X utf8 bench/score.py whisper-turbo [google-chirp3 ...] [--voice human-doruk] [--show N]

Per STT:
  WER        word error rate after lowercasing (Turkish rules) and dropping punctuation; digits in
             the transcript are spelled out first, so "10" for "on" is not counted as an error here
  digits     share of answers spoken with no digit in the text where the transcript has a digit
  onu kept   answers whose text has "onu": share where the transcript still has "onu"
             ("onu veririm" -> "10 veririm" loses the question the agent should ask)
  right / re-ask / wrong
             the answer readers run on the transcript, scored against the label, as in
             eval/run_answers.py. "clean" is the same readers on the written text.
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from run_answers import READERS, outcome  # noqa: E402
from survey.numbers import to_words  # noqa: E402
from survey.parse import tr_lower  # noqa: E402

AUDIO = ROOT / "bench" / "audio"


def manifest() -> list[dict]:
    """Synthetic (manifest.jsonl) and recorded (manifest-human.jsonl) lines; a re-recording wins."""
    rows = {}
    for path in sorted(AUDIO.glob("manifest*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            rows[(r["voice"], r["id"])] = r
    return list(rows.values())


def words(text: str) -> list[str]:
    low = tr_lower(text)
    low = re.sub(r"(\d+)[.,:](\d+)", r"\1 \2", low)
    low = re.sub(r"\d+", lambda m: f" {to_words(int(m.group()))} ", low)
    return re.findall(r"[a-zçğıöşüâîû]+", low)


def edits(a: list[str], b: list[str]) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stts", nargs="+")
    ap.add_argument("--show", type=int, default=0, help="print N wrong answers per STT")
    ap.add_argument("--voice", help="only this voice, e.g. human-doruk or mswc")
    args = ap.parse_args()
    ref = {}
    for r in manifest():
        if args.voice and r["voice"] != args.voice:
            continue
        ref[(r["voice"], r["id"])] = r

    clean = Counter(outcome(r["expected"], READERS[r["step"]](r["text"])) for r in ref.values())
    n = len(ref)
    print(f"{'':18} {'n':>5} {'WER':>6} {'digits':>7} {'onu kept':>9} {'right':>6} {'re-ask':>7} {'wrong':>6}")
    print(f"{'clean text':18} {n:5} {'':>6} {'':>7} {'':>9} {clean['right']/n:6.1%} {clean['re-ask']/n:7.1%} {clean['wrong']/n:6.1%}")
    for stt in args.stts:
        rows = [json.loads(x) for x in (ROOT / "bench" / "out" / f"{stt}.jsonl").read_text(encoding="utf-8").splitlines()]
        rows = [h for h in rows if (h["voice"], h["id"]) in ref]
        if not rows:
            print(f"{stt:18} no clips of this voice")
            continue
        err = tot = dig = nodig = onu = onu_kept = 0
        res = Counter()
        by_voice = defaultdict(Counter)
        wrong = []
        for h in rows:
            r = ref[(h["voice"], h["id"])]
            rw, hw = words(r["text"]), words(h["hyp"])
            err += edits(rw, hw)
            tot += len(rw)
            if not re.search(r"\d", r["text"]):
                nodig += 1
                dig += bool(re.search(r"\d", h["hyp"]))
            if "onu" in rw:
                onu += 1
                onu_kept += "onu" in words(re.sub(r"\d+", "", h["hyp"]))
            o = outcome(r["expected"], READERS[r["step"]](h["hyp"]))
            clean_o = outcome(r["expected"], READERS[r["step"]](r["text"]))
            res[o] += 1
            by_voice[h["voice"]][o] += 1
            if o == "wrong" and clean_o != "wrong":
                wrong.append((r["step"], r["text"], h["hyp"], h["voice"]))
        m = len(rows)
        print(f"{stt:18} {m:5} {err/tot:6.1%} {dig/max(nodig,1):7.1%} {f'{onu_kept}/{onu}':>9} "
              f"{res['right']/m:6.1%} {res['re-ask']/m:7.1%} {res['wrong']/m:6.1%}")
        for v, c in sorted(by_voice.items()):
            k = sum(c.values())
            print(f"  {v:16} {k:5} {'':6} {'':7} {'':9} {c['right']/k:6.1%} {c['re-ask']/k:7.1%} {c['wrong']/k:6.1%}")
        print(f"  wrong because of the STT (reader right on clean text): {len(wrong)}")
        for w in wrong[: args.show]:
            print("   ", w)


if __name__ == "__main__":
    main()
