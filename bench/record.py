"""Record real voices for the STT benchmark: shows an answer, you say it, it saves a WAV.

  python -X utf8 bench/record.py --speaker doruk [--n 120]

Say each answer the way you would on a call, not the way it is written: "14:45" can be
"üçe çeyrek var". Enter starts, Enter stops; r then Enter redoes the last one; q quits.
Resumes where you stopped. The chosen answers are the same for every speaker: every answer with
"onu", "on" or a correction, then a fixed random pick of the rest.

Writes bench/audio/human-<speaker>/<id>.wav (16 kHz mono) and adds the lines to
bench/audio/manifest-human.jsonl. The WAVs stay on this machine: git ignores them.
"""

import argparse
import json
import random
import queue
import re
import sys
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import OUT, answers  # noqa: E402

RATE = 16000
HARD = re.compile(r"\b(onu|ona|on|yok yok|pardon|aslında|hayır)\b", re.IGNORECASE)


def pick(n: int) -> list[dict]:
    rows = list(answers())
    hard = [r for r in rows if HARD.search(r["text"])]
    rest = [r for r in rows if not HARD.search(r["text"])]
    random.Random(17).shuffle(rest)
    return (hard + rest)[: max(n, len(hard))] if n > len(hard) else hard[:n]


def record_one() -> np.ndarray:
    q: queue.Queue = queue.Queue()
    with sd.InputStream(samplerate=RATE, channels=1, dtype="int16", callback=lambda d, *_: q.put(d.copy())):
        input("   recording... Enter to stop ")
    chunks = []
    while not q.empty():
        chunks.append(q.get())
    return np.concatenate(chunks) if chunks else np.zeros((0, 1), dtype="int16")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", required=True)
    ap.add_argument("--n", type=int, default=120)
    args = ap.parse_args()
    voice = f"human-{args.speaker}"
    vdir = OUT / voice
    vdir.mkdir(parents=True, exist_ok=True)
    rows = pick(args.n)
    print(f"{len(rows)} answers. Enter starts, Enter stops, r redoes, q quits.\n")
    i = 0
    while i < len(rows):
        row = rows[i]
        wav = vdir / f"{row['id']}.wav"
        if wav.exists():
            i += 1
            continue
        cmd = input(f"[{i + 1}/{len(rows)}] ({row['step']})  {row['text']}\n   Enter to record ").strip().lower()
        if cmd == "q":
            break
        if cmd == "r" and i > 0:
            prev = vdir / f"{rows[i - 1]['id']}.wav"
            prev.unlink(missing_ok=True)
            i -= 1
            continue
        audio = record_one()
        if len(audio) < RATE // 4:
            print("   too short, again")
            continue
        sf.write(wav, audio, RATE, subtype="PCM_16")
        with open(OUT / "manifest-human.jsonl", "a", encoding="utf-8") as man:
            man.write(json.dumps({**row, "voice": voice, "wav": str(wav.relative_to(OUT.parent.parent))},
                                 ensure_ascii=False) + "\n")
        i += 1
    print("done:", len(list(vdir.glob("*.wav"))), "recordings in", vdir)


if __name__ == "__main__":
    main()
