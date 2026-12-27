"""Transcribe the benchmark audio with one STT and write bench/out/<stt>.jsonl.

  python -X utf8 bench/transcribe.py whisper-turbo
  python -X utf8 bench/transcribe.py whisper-large-v3
  python -X utf8 bench/transcribe.py google-chirp3      # Google Speech-to-Text v2, paid per minute
  python -X utf8 bench/transcribe.py elevenlabs-scribe  # ELEVENLABS_API_KEY, paid per minute

Every request asks for Turkish and nothing else: no prompt, no vocabulary hints, no number
formatting options, so each service shows its default behaviour. Resumable: lines already in the
output file are skipped.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "bench" / "audio"
sys.path.insert(0, str(ROOT))

from survey.hints import HINTS  # noqa: E402


def manifest() -> list[dict]:
    """Synthetic (manifest.jsonl) and recorded (manifest-human.jsonl) lines; a re-recording wins."""
    rows = {}
    for path in sorted(AUDIO.glob("manifest*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            rows[(r["voice"], r["id"])] = r
    return list(rows.values())


OUT = ROOT / "bench" / "out"


def whisper(model: str):
    from faster_whisper import WhisperModel

    m = WhisperModel(model, device="cuda", compute_type="float16")

    def run(wav: Path) -> str:
        import soundfile as sf  # faster-whisper's own decoder breaks on the installed PyAV

        audio, rate = sf.read(wav, dtype="float32")
        assert rate == 16000, rate
        segments, _ = m.transcribe(audio, language="tr", beam_size=5, vad_filter=False)
        return " ".join(s.text.strip() for s in segments).strip()

    return run


def google_chirp3(hints: bool = False):
    from google.api_core.client_options import ClientOptions
    from google.cloud.speech_v2 import SpeechClient
    from google.cloud.speech_v2.types import cloud_speech as cs
    import google.auth

    _, project = google.auth.default()
    region = os.getenv("GOOGLE_STT_REGION", "eu")
    client = SpeechClient(client_options=ClientOptions(api_endpoint=f"{region}-speech.googleapis.com"))
    config = cs.RecognitionConfig(
        auto_decoding_config=cs.AutoDetectDecodingConfig(), language_codes=["tr-TR"], model="chirp_3"
    )
    if hints:
        phrases = [cs.PhraseSet.Phrase(value=h) for h in HINTS]
        config.adaptation = cs.SpeechAdaptation(
            phrase_sets=[cs.SpeechAdaptation.AdaptationPhraseSet(inline_phrase_set=cs.PhraseSet(phrases=phrases))]
        )
    recognizer = f"projects/{project}/locations/{region}/recognizers/_"

    def run(wav: Path) -> str:
        r = client.recognize(cs.RecognizeRequest(recognizer=recognizer, config=config, content=wav.read_bytes()))
        return " ".join(res.alternatives[0].transcript for res in r.results if res.alternatives).strip()

    return run


def google_chirp3_stream():
    """chirp_3 as the agent would call it: StreamingRecognize, 100 ms chunks sent in real time,
    the same adaptation phrases. The transcript is the final results joined."""
    import time

    import soundfile as sf
    from google.api_core.client_options import ClientOptions
    from google.cloud.speech_v2 import SpeechClient
    from google.cloud.speech_v2.types import cloud_speech as cs
    import google.auth

    _, project = google.auth.default()
    region = os.getenv("GOOGLE_STT_REGION", "eu")
    client = SpeechClient(client_options=ClientOptions(api_endpoint=f"{region}-speech.googleapis.com"))
    phrases = [cs.PhraseSet.Phrase(value=h) for h in HINTS]
    config = cs.RecognitionConfig(
        explicit_decoding_config=cs.ExplicitDecodingConfig(
            encoding=cs.ExplicitDecodingConfig.AudioEncoding.LINEAR16, sample_rate_hertz=16000, audio_channel_count=1
        ),
        language_codes=["tr-TR"],
        model="chirp_3",
        adaptation=cs.SpeechAdaptation(
            phrase_sets=[cs.SpeechAdaptation.AdaptationPhraseSet(inline_phrase_set=cs.PhraseSet(phrases=phrases))]
        ),
    )
    recognizer = f"projects/{project}/locations/{region}/recognizers/_"

    def run(wav: Path) -> str:
        audio, rate = sf.read(wav, dtype="int16")
        assert rate == 16000, rate
        pcm = audio.tobytes()

        def requests():
            yield cs.StreamingRecognizeRequest(
                recognizer=recognizer, streaming_config=cs.StreamingRecognitionConfig(config=config)
            )
            for i in range(0, len(pcm), 3200):
                yield cs.StreamingRecognizeRequest(audio=pcm[i : i + 3200])
                time.sleep(0.1)

        out = []
        for resp in client.streaming_recognize(requests=requests()):
            for res in resp.results:
                if res.is_final and res.alternatives:
                    out.append(res.alternatives[0].transcript)
        return " ".join(out).strip()

    return run


def elevenlabs_scribe():
    import requests

    key = os.environ["ELEVENLABS_API_KEY"]

    def run(wav: Path) -> str:
        with open(wav, "rb") as f:
            r = requests.post(
                "https://api.elevenlabs.io/v1/speech-to-text",
                headers={"xi-api-key": key},
                data={"model_id": os.getenv("SCRIBE_MODEL", "scribe_v1"), "language_code": "tur",
                      "tag_audio_events": "true"},
                files={"file": (wav.name, f, "audio/wav")},
                timeout=60,
            )
        r.raise_for_status()
        return r.json()["text"].strip()

    return run


BACKENDS = {
    "whisper-turbo": lambda: whisper("mobiuslabsgmbh/faster-whisper-large-v3-turbo"),
    "whisper-large-v3": lambda: whisper("large-v3"),
    "google-chirp3": google_chirp3,
    "google-chirp3-hints": lambda: google_chirp3(hints=True),
    "google-chirp3-stream": google_chirp3_stream,
    "elevenlabs-scribe": elevenlabs_scribe,
}


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("stt", choices=BACKENDS)
    ap.add_argument("--voices", help="comma list, e.g. human-doruk; default all")
    args = ap.parse_args()
    name = args.stt
    run = BACKENDS[name]()
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{name}.jsonl"
    done = set()
    if out.exists():
        done = {(r["voice"], r["id"]) for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())}
    rows = manifest()
    if args.voices:
        rows = [r for r in rows if r["voice"] in args.voices.split(",")]
    with open(out, "a", encoding="utf-8") as f:
        for n, row in enumerate(rows):
            if (row["voice"], row["id"]) in done:
                continue
            hyp = run(ROOT / row["wav"])
            f.write(json.dumps({"id": row["id"], "voice": row["voice"], "hyp": hyp}, ensure_ascii=False) + "\n")
            f.flush()
            if n % 200 == 0:
                print(name, n, len(rows), file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
