"""What the survey's answers are made of, as phrases for a recognizer that takes hints.

One list for every question, not tuned per clip. On 380 single words from 252 speakers,
chirp_3 with these read 29 clips right that it missed without them, and lost none (bench/mswc.py).
"""

HINTS = (
    "sıfır bir iki üç dört beş altı yedi sekiz dokuz on".split()
    + ["on bir", "on iki", "on beş", "yirmi", "otuz", "onu", "ona", "onda", "on puan", "on veririm",
       "onu veririm", "buçuk", "çeyrek", "geçe", "var", "evet", "hayır", "olur", "yok yok", "hiç"]
)
