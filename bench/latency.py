"""How long chirp_3 streaming takes to give the final transcript after the audio ends.

  python -X utf8 bench/latency.py [--n 40]

Each recorded clip is sent in 100 ms chunks in real time, then the stream is closed (the agent's
VAD decides the end of the turn, so closing is what it would do). Printed: seconds from the last
chunk to the final result, and from the first chunk to the first response of any kind.
"""

import argparse
import json
import os
import statistics
import time
from pathlib import Path

import google.auth
import soundfile as sf
from google.api_core.client_options import ClientOptions
from google.cloud.speech_v2 import SpeechClient
from google.cloud.speech_v2.types import cloud_speech as cs

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    args = ap.parse_args()
    rows = [json.loads(x) for x in (ROOT / "bench/audio/manifest-human.jsonl").read_text(encoding="utf-8").splitlines()]
    rows = rows[:: max(1, len(rows) // args.n)][: args.n]
    _, project = google.auth.default()
    region = os.getenv("GOOGLE_STT_REGION", "eu")
    client = SpeechClient(client_options=ClientOptions(api_endpoint=f"{region}-speech.googleapis.com"))
    config = cs.RecognitionConfig(
        explicit_decoding_config=cs.ExplicitDecodingConfig(
            encoding=cs.ExplicitDecodingConfig.AudioEncoding.LINEAR16, sample_rate_hertz=16000, audio_channel_count=1
        ),
        language_codes=["tr-TR"],
        model="chirp_3",
    )
    recognizer = f"projects/{project}/locations/{region}/recognizers/_"
    tails, firsts = [], []
    for row in rows:
        audio, _ = sf.read(ROOT / row["wav"], dtype="int16")
        pcm = audio.tobytes()
        mark = {}

        def requests():
            yield cs.StreamingRecognizeRequest(
                recognizer=recognizer, streaming_config=cs.StreamingRecognitionConfig(config=config)
            )
            mark["start"] = time.perf_counter()
            for i in range(0, len(pcm), 3200):
                yield cs.StreamingRecognizeRequest(audio=pcm[i : i + 3200])
                time.sleep(0.1)
            mark["end"] = time.perf_counter()

        final = first = None
        for resp in client.streaming_recognize(requests=requests()):
            now = time.perf_counter()
            first = first or now
            if any(r.is_final for r in resp.results):
                final = now
        if final and "end" in mark:
            tails.append(final - mark["end"])
            firsts.append(first - mark["start"])
            print(f"{row['id']}  audio {len(pcm) / 32000:4.1f}s  final {tails[-1]:+.2f}s after the end")
    q = statistics.quantiles(tails, n=10)
    print(f"n={len(tails)}  final after the end: median {statistics.median(tails):.2f}s  p90 {q[8]:.2f}s  max {max(tails):.2f}s")
    print(f"first response after the start: median {statistics.median(firsts):.2f}s")


if __name__ == "__main__":
    main()
