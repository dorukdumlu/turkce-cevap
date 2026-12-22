"""Speak every labelled answer with Google Chirp 3 HD voices, for the STT benchmark.

Synthetic speech is clean read speech: STT does better on it than on a phone or a laptop
microphone. It answers "what does each STT write when it hears these words", not "how often it
mishears people". Real recordings (bench/record.py) answer the second.

  python -X utf8 bench/render.py [--voices Leda,Charon,Kore,Puck]

Writes bench/audio/<voice>/<id>.wav (16 kHz mono) and bench/audio/manifest.jsonl.
Uses Google default credentials. About 18,000 characters per voice; Chirp 3 HD is free up to
1M characters a month.
"""

import argparse
import json
import sys
from pathlib import Path

from google.cloud import texttospeech as tts

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "bench" / "audio"
SETS = {"r1": ROOT / "data" / "answers.jsonl", "r2": ROOT / "data" / "answers_r2.jsonl"}


def answers():
    for name, path in SETS.items():
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            if line.strip():
                row = json.loads(line)
                yield {"id": f"{name}-{i:03d}", **row}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--voices", default="Leda,Charon,Kore,Puck")
    args = ap.parse_args()
    client = tts.TextToSpeechClient()
    config = tts.AudioConfig(audio_encoding=tts.AudioEncoding.LINEAR16, sample_rate_hertz=16000)
    rows = list(answers())
    with open(OUT / "manifest.jsonl", "w", encoding="utf-8") if OUT.exists() else _mk() as man:
        for voice in args.voices.split(","):
            vdir = OUT / voice
            vdir.mkdir(parents=True, exist_ok=True)
            for n, row in enumerate(rows):
                wav = vdir / f"{row['id']}.wav"
                if not wav.exists():
                    r = client.synthesize_speech(
                        input=tts.SynthesisInput(text=row["text"]),
                        voice=tts.VoiceSelectionParams(language_code="tr-TR", name=f"tr-TR-Chirp3-HD-{voice}"),
                        audio_config=config,
                    )
                    wav.write_bytes(r.audio_content)
                man.write(json.dumps({**row, "voice": voice, "wav": str(wav.relative_to(ROOT))}, ensure_ascii=False) + "\n")
                if n % 100 == 0:
                    print(voice, n, file=sys.stderr, flush=True)


def _mk():
    OUT.mkdir(parents=True, exist_ok=True)
    return open(OUT / "manifest.jsonl", "w", encoding="utf-8")


if __name__ == "__main__":
    main()
