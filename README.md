# turkce-cevap

Read short spoken Turkish answers from what a speech recognizer wrote: a number, a score, a clock
time, yes or no, one of the options that were read out. Rules, no model, no dependencies.

```python
from turkce_cevap import parse_number, parse_score, parse_time, parse_yes_no, parse_choice

parse_number("günde iki üç bardak")        # Parsed(kind='range', value=2, high=3)
parse_number("dört yok yok beş")           # 5: a self-correction
parse_time("akşam yediye çeyrek var")      # (18, 45)
parse_time("Akşam 11.10 var.")             # (22, 50): the clock an STT writes for "on bire on var"
parse_score("ona dokuz veririm")           # 9: "ona" is the pronoun here
parse_score("onu veririm")                 # Parsed(kind='ambiguous', value=10): ask "On mu dediniz?"
parse_score("beş", 1, 5)                   # another scale
parse_yes_no("doğru değil")                # False
parse_choice("sonuncusu", {"vadeli": 2}, 3)  # 3
```

Every reader returns a `Parsed` with one of four kinds: `value`, `range`, `ambiguous` (a value the
caller should confirm before using) or `none` (ask again). The comments above show only the value where
the kind is `value`. The readers prefer `none` to a guess: a re-ask costs one turn, a wrong value is a
bad record.

What they handle, because a recognizer's transcript of a real answer has it:

- self-corrections ("üç, hayır pardon dört"), fillers, a question back instead of an answer
- "buçuk", "çeyrek geçe", "çeyrek var", "yarım", "gece yarısı", day parts ("akşam yedi" is 19:00)
- digits and clocks where words were spoken ("7 buçuk", "Akşam 6.30", "Haftada 2-3")
- "on" against the pronoun: "onu", "ona", "onun" are forms of "ten" and of "it"
- bounds that are not a value ("ondan az", "en fazla beş")

`turkce_cevap.numbers` goes the other way, for an agent's own lines: `to_words(2450)`,
`clock_words(14, 45)`, ordinals and the locative suffix, so no digit reaches the TTS.

Install from a checkout: `python -m pip install .` (Python 3.10 or later). Not on PyPI.

## What is in this repository

- `turkce_cevap/`: the package.
- `survey/`: a tea and coffee survey built on it (cups a day, one of four drinks, a 0-10 score, a usual
  time). `survey/parse.py` adds the survey's own words to the general readers, `survey/script.py` holds
  every line an agent says, `survey/flow.py` is the state machine: one user turn in, one `Turn` out.
- `data/`: 720 written answers to those questions, each labelled with what it means.
- `eval/`: how well the readers do on the written answers.
- `bench/`: the same after speech recognizers. `bench/out/` has every transcript, so the tables below can
  be recomputed without an account or audio.

```bash
python -m pip install -r requirements-dev.txt
python -X utf8 -m pytest -q
```

## Reading the written answers

Two sets in recognizer style (no punctuation, digits, self-corrections, fillers, slang, English,
off-topic), labelled by meaning. Each was written by a separate model agent that never saw the parser or
the other set; neither comes from survey respondents.

| set | right | re-ask (one more turn) | wrong value |
|---|---|---|---|
| round 1, test half (216), first version | 173 (80.1%) | 27 | 16 (7.4%) |
| round 1, test half, after fixes driven by the other half | 200 (92.6%) | 11 | 5 (2.3%) |
| **round 2 (300), held out, first run** | **263 (87.7%)** | 28 | **9 (3.0%)** |

The round 2 row is the number to quote: the parser had never been changed with those answers in view.
Both sets were used for development after it, so today's code does better on them (420 of 420, and 270 of
300 with 3 wrong) and that measures nothing. Four round 1 labels were changed in an audit, each with the
reason in its `note`.

```bash
python -X utf8 eval/run_answers.py --show none
python -X utf8 eval/run_answers.py --data data/answers_r2.jsonl --show none
```

## Reading them after a speech recognizer

One speaker (the author, a laptop microphone) said 120 of the answers: every one with "on", "onu" or a
correction, then a random pick. This is the hard part of the set.

| 120 recorded answers | WER | Right | Re-ask | Wrong value | "onu" kept |
|---|---|---|---|---|---|
| The text, no recognizer | | 113 | 5 | 2 | |
| Whisper large-v3-turbo, local | 47.3% | 69 | 36 | 15 | 9/22 |
| Whisper large-v3, local | 50.4% | 67 | 43 | 10 | 8/22 |
| ElevenLabs Scribe v1 | 38.0% | 77 | 36 | 7 | 12/22 |
| ElevenLabs Scribe v2 | 29.5% | 78 | 33 | 9 | 13/22 |
| Google chirp_3 | 25.6% | 92 | 22 | 6 | 9/22 |
| Google chirp_3 + 31 adaptation phrases | 23.3% | 97 | 16 | 7 | 12/22 |

```bash
python -X utf8 bench/score.py whisper-turbo whisper-large-v3-human elevenlabs-scribe-v1 \
  elevenlabs-scribe-v2 google-chirp3 google-chirp3-hints --voice human-doruk
```

- One speaker, one microphone, 120 clips: 97 right is 81%, with a 95% interval of 73 to 87%.
- The readers were changed after seeing these transcripts ("11.10 var", "7 buçuk"), so these clips are
  development data.
- Scribe ran without keyterms; compare it with plain chirp_3, not with the row that has phrases.
- StreamingRecognize gave the same transcript as batch on 119 of the 120 clips.
- With four synthetic voices (2,880 clips) Whisper turbo reached 2,553 right, 283 re-asks and 44 wrong:
  clean read speech is the easy case.

### Other voices: 380 single words from 252 speakers

The survey's words in the Turkish test split of the Multilingual Spoken Words Corpus:

| 380 clips | Right | Re-ask | Wrong value |
|---|---|---|---|
| Whisper large-v3-turbo, local | 101 | 270 | 9 |
| Google chirp_3 | 298 | 58 | 24 |
| Google chirp_3 + 31 adaptation phrases | 327 | 29 | 24 |

```bash
python -X utf8 bench/mswc.py report whisper-turbo google-chirp3 google-chirp3-hints
```

- The phrases made 29 clips right that plain chirp_3 missed and lost none.
- 10 of chirp_3's 24 wrong values are a hundred for a unit ("900" for "dokuz"). With the last 0.4 s of those
  clips silenced, 8 came back as the unit: the word was cut from a sentence that went on with "yüz".
- The set has no "on" (its shortest keyword is three letters) and 6 clips of "onu" and "ona". A word cut from a
  sentence is not a word said as an answer.

### Run it on your own voice

The author's recordings are not in the repository; their transcripts are.

```bash
python -m pip install numpy soundfile sounddevice google-cloud-speech google-cloud-texttospeech requests faster-whisper
python -X utf8 bench/record.py --speaker <name> --n 120
python -X utf8 bench/transcribe.py google-chirp3-hints --voices human-<name>
python -X utf8 bench/score.py google-chirp3-hints --voice human-<name> --show 20
```

Google runs use your default credentials and are billed to your project; ElevenLabs reads
`ELEVENLABS_API_KEY`. The first lines of each script in `bench/` say what it needs.

## License

MIT for the code, the labelled answers and the transcripts of the recorded and synthetic voices.
`bench/audio/manifest-mswc.jsonl` lists clips of the
[Multilingual Spoken Words Corpus](https://huggingface.co/datasets/MLCommons/ml_spoken_words)
(MLCommons, CC-BY 4.0), with speaker ids replaced by numbers; its audio is not included.
