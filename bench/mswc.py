"""Other voices: single words of the survey's answers from the Multilingual Spoken Words Corpus.

MSWC (MLCommons, CC-BY 4.0) is one-second clips of single words, cut out of Common Voice
sentences by forced alignment. The Turkish test split has the digits from a few dozen speakers
each. It has no "on" (its shortest keyword is three letters), so this checks the number words
around it, not the word the recorded set is about.

  # unpack data/splits/tr/splits.tar.gz and data/wav/tr/test/audio/0.tar.gz from
  # huggingface.co/datasets/MLCommons/ml_spoken_words into bench/audio/mswc/splits and .../test
  python -X utf8 bench/mswc.py build                      # writes bench/audio/manifest-mswc.jsonl
  python -X utf8 bench/transcribe.py google-chirp3-hints --voices mswc
  python -X utf8 bench/mswc.py report google-chirp3-hints whisper-turbo

build takes at most 40 clips a word, one per speaker first, in file order.
report: per word, clips, speakers, and how many the reader got right, re-asked or got wrong.
"""

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
MSWC = ROOT / "bench" / "audio" / "mswc"
MANIFEST = ROOT / "bench" / "audio" / "manifest-mswc.jsonl"
CAP = 40

VALUE = {"sıfır": 0, "bir": 1, "iki": 2, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
         "yirmi": 20, "otuz": 30}
WORDS = {w: ("count", {"kind": "value", "value": v}) for w, v in VALUE.items()}
WORDS["evet"] = ("consent", {"kind": "value", "value": True})
WORDS["hayır"] = ("consent", {"kind": "value", "value": False})
WORDS["onu"] = ("score", {"kind": "ambiguous", "value": 10})
WORDS["ona"] = ("score", {"kind": "ambiguous", "value": 10})


def build() -> None:
    by_word = defaultdict(list)
    for r in csv.DictReader(open(MSWC / "splits" / "test.csv", encoding="utf-8")):
        wav = MSWC / "test" / r["LINK"].replace("/", "_").replace(".opus", ".wav")
        if r["WORD"] in WORDS and r["VALID"] == "True" and wav.exists():
            by_word[r["WORD"]].append((r["SPEAKER"], wav))
    rows = []
    for word, clips in by_word.items():
        seen, first, rest = set(), [], []
        for speaker, wav in clips:
            (rest if speaker in seen else first).append((speaker, wav))
            seen.add(speaker)
        step, expected = WORDS[word]
        for speaker, wav in (first + rest)[:CAP]:
            rows.append({"id": f"mswc-{wav.stem}", "step": step, "text": word, "expected": expected,
                         "speaker": speaker[:12], "voice": "mswc", "wav": str(wav.relative_to(ROOT))})
    MANIFEST.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(len(rows), "clips,", len({r["speaker"] for r in rows}), "speakers ->", MANIFEST)


def report(stts: list[str]) -> None:
    from run_answers import READERS, outcome

    ref = {r["id"]: r for r in map(json.loads, MANIFEST.read_text(encoding="utf-8").splitlines())}
    for stt in stts:
        got = defaultdict(Counter)
        said = defaultdict(Counter)
        for line in (ROOT / "bench" / "out" / f"{stt}.jsonl").read_text(encoding="utf-8").splitlines():
            j = json.loads(line)
            if j["voice"] != "mswc" or j["id"] not in ref:
                continue
            r = ref[j["id"]]
            o = outcome(r["expected"], READERS[r["step"]](j["hyp"]))
            got[r["text"]][o] += 1
            if o != "right":
                said[r["text"]][j["hyp"]] += 1
        total = Counter()
        print(f"\n{stt}\n{'word':8} {'clips':>5} {'spk':>4} {'right':>6} {'re-ask':>7} {'wrong':>6}  most common misses")
        for word in WORDS:
            c = got[word]
            n = sum(c.values())
            if not n:
                continue
            total.update(c)
            speakers = len({r["speaker"] for r in ref.values() if r["text"] == word})
            misses = ", ".join(f"{h or '(empty)'} x{k}" for h, k in said[word].most_common(3))
            print(f"{word:8} {n:5} {speakers:4} {c['right']:6} {c['re-ask']:7} {c['wrong']:6}  {misses}")
        n = sum(total.values())
        print(f"{'all':8} {n:5} {'':4} {total['right']:6} {total['re-ask']:7} {total['wrong']:6}")


if __name__ == "__main__":
    build() if sys.argv[1] == "build" else report(sys.argv[2:])
