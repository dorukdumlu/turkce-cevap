# turkce-cevap

Write-up: [which recognizer for short answers](https://dorukdumlu.com/blog/short-answers-stt/)

Read short spoken Turkish answers from what a speech recognizer wrote: a number, a score, a clock
time, yes or no, one of the options that were read out. Rules, no model, no dependencies.

```python
from turkce_cevap import parse_number, parse_score, parse_time, parse_yes_no, parse_choice

parse_number("günde iki üç bardak")        # Parsed(kind='range', value=2, high=3)
parse_number("dört yok yok beş")           # 5: a self-correction
parse_number("yüz elli bin lira")          # 150000, and so are "150 bin" and "150.000"
parse_number("altı yedi yüz lira")         # Parsed(kind='range', value=600, high=700)
parse_number("bir dakika")                 # Parsed(kind='none'): the caller wants you to wait
parse_time("akşam yediye çeyrek var")      # (18, 45)
parse_time("Akşam 11.10 var.")             # (22, 50): the clock an STT writes for "on bire on var"
parse_score("ona dokuz veririm")           # 9: "ona" is the pronoun here
parse_score("onu veririm")                 # Parsed(kind='ambiguous', value=10): ask "On mu dediniz?"
parse_score("beş", 1, 5)                   # another scale
parse_yes_no("doğru değil")                # False
parse_yes_no("ulaştı", question="Kargonuz ulaştı mı?")       # True: answered with the verb
parse_yes_no("gelemem", question="Yarın gelebilir misiniz?")  # False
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
- hundreds to billions, decimals and prices ("iki buçuk milyon", "2.450,75", "dokuz nokta beş")
- what is not the answer: a bound ("en az beş", "altıdan sonra"), a duration ("üç gün sonra", "yarım saat"),
  two different things ("iki yetişkin bir çocuk"), a phone number
- yes and no said with the question's own verb, when you pass the question: "ulaştı", "ulaşmadı",
  "gelirim", "gelemeyeceğim", "müsaidim". "Gelirsem ararım" and an answer in another tense are neither
- "yok" that means yes ("sorun yok") and "değil" that does ("yanlış değil")

What they do not handle:

- Yes and no that take knowledge of the world: "Faturanızı ödediniz mi?" "Dün yatırdım." They come back `none`.
- Dates and days of the week, names, addresses, long digit strings.
- Two clauses that need understanding: "uçak on birde, bizi sekizde alsanız iyi olur".

`turkce_cevap.numbers` goes the other way, for an agent's own lines: `to_words(2450)`,
`clock_words(14, 45)`, ordinals and the locative suffix, so no digit reaches the TTS.

Install from a checkout: `python -m pip install .` (Python 3.10 or later). Not on PyPI.

## What is in this repository

- `turkce_cevap/`: the package.
- `survey/`: a tea and coffee survey built on it (cups a day, one of four drinks, a 0-10 score, a usual
  time). `survey/parse.py` adds the survey's own words to the general readers, `survey/script.py` holds
  every line an agent says, `survey/flow.py` is the state machine: one user turn in, one `Turn` out.
- `data/`: 720 written answers to those questions and 500 to other bots' questions, each labelled with what it
  means.
- `eval/`: how well the readers do on the written answers.
- `bench/`: the same after speech recognizers. `bench/out/` has every transcript, so the tables below can
  be recomputed without an account or audio.

```bash
python -m pip install -r requirements-dev.txt
python -X utf8 -m pytest -q
```

## Reading the written answers

All sets are in recognizer style and labelled by meaning. Separate model agents wrote them without seeing
the readers; none comes from real callers.

**Other bots' questions.** 240 answers to airline, school, vet, gym, telecom, real estate, restaurant and HR
questions. The code was committed (`093c1e8`) before the file was opened, and scored once. A second agent
labelled the answers without seeing the first labels: they agree on 239 of 240.

| `data/answers_r4.jsonl`, first run | n | right | re-ask | wrong value |
|---|---|---|---|---|
| `parse_yes_no`, with the question | 120 | 99 | 17 | 4 |
| `parse_number` | 50 | 48 | 2 | 0 |
| `parse_time` | 50 | 48 | 1 | 1 |
| `parse_choice` | 20 | 20 | 0 | 0 |
| **all** | **240** | **215 (89.6%)** | 20 | **5 (2.1%)** |

That is the number to quote (95% interval 85 to 93%). Without the question, `parse_yes_no` got 63 of the same
120 right, with 55 re-asks and 2 wrong. The question adds 36 right answers and 2 wrong ones.

An earlier set, `data/answers_r3.jsonl` (260 answers: bookings, banks, clinics, cargo, insurance), was used the
same way one version before, at `e2714fd` and without the question: 225 right (86.5%), 25 re-asks, 10 wrong. The
version before that, written for the survey alone, got 180 right and 42 wrong on it.

Some of the misses in both were fixed after the first run. Today's code gets 222 and 247 right, and that
measures nothing.

**Against Duckling.** [Duckling](https://github.com/facebook/duckling) has Turkish numbers and times, no yes/no and
no choices. The same 100 number and time answers of `answers_r4.jsonl`, new to both, ours at `093c1e8`:

| | right | re-ask | wrong value | best case |
|---|---|---|---|---|
| numbers (50), Duckling | 38 | 5 | 7 | 42 |
| numbers (50), `parse_number` | 48 | 2 | 0 | |
| times (50), Duckling | 24 | 19 | 7 | 24 |
| times (50), `parse_time` | 48 | 1 | 1 | |

Duckling finds numbers in a text and does not claim to know which one is the answer, so `bench/duckling.py` adds
the glue: one value is the answer, two rising neighbours are a range. "Best case" counts an answer as right when the
value is anywhere in its output, which no glue can beat. Its numbers are good ("iki buçuk milyon"). What it
misses is case endings ("üçte", "seksen bine"), "buçuk" and "çeyrek" in times, and a scale word shared by two
numbers ("beş altı bin"). The labels follow this package's contract, for example a bound is `none`, which
favours it; best case on the 78 answers that do hold a value is 35 of 39 numbers and 13 of 39 times.
Use Duckling when you need dates, durations or other languages: this package has none.

**The survey.** 720 answers in two sets, both used for development since:

| set | right | re-ask (one more turn) | wrong value |
|---|---|---|---|
| round 1, test half (216), first version | 173 (80.1%) | 27 | 16 (7.4%) |
| round 1, test half, after fixes driven by the other half | 200 (92.6%) | 11 | 5 (2.3%) |
| round 2 (300), first run | 263 (87.7%) | 28 | 9 (3.0%) |
| round 2 without the 92 answers that are also in round 1 (208), first run | 171 (82.2%) | 28 | 9 (4.3%) |

The two authors wrote 92 of the same answers ("evet", "on beş"), so the last row is the fair one for round 2.
Four round 1 labels were changed in an audit, each with the reason in its `note`.

```bash
python -X utf8 eval/run_domains.py --show all
python -X utf8 eval/run_domains.py --no-question
python -X utf8 eval/run_domains.py --data data/answers_r3.jsonl
python -X utf8 bench/duckling.py             # needs a local Duckling, see the file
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
| Whisper large-v3, local | 50.4% | 68 | 42 | 10 | 8/22 |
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
- With four synthetic voices (2,880 clips) Whisper turbo reached 2,559 right, 279 re-asks and 42 wrong:
  clean read speech is the easy case.

### Other voices: 380 single words from 252 speakers

The survey's words in the Turkish test split of the Multilingual Spoken Words Corpus:

| 380 clips | Right | Re-ask | Wrong value |
|---|---|---|---|
| Whisper large-v3-turbo, local | 99 | 271 | 10 |
| Google chirp_3 | 298 | 60 | 22 |
| Google chirp_3 + 31 adaptation phrases | 327 | 31 | 22 |

```bash
python -X utf8 bench/mswc.py report whisper-turbo google-chirp3 google-chirp3-hints
```

- The phrases made 29 clips right that plain chirp_3 missed and lost none.
- With the phrases, 10 of chirp_3's 22 wrong values are a hundred for a unit ("900" for "dokuz"). With the last 0.4 s of those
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
