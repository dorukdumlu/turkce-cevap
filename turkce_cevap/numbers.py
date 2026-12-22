"""Turkish number words for an agent's own lines.

The agent never hands digits to the TTS. Every value it says back is written here, so the
reading is decided by this file and tested, not left to a normalizer or a voice model.
"""

UNITS = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]

BACK_VOWELS = set("aıou")
FRONT_VOWELS = set("eiöü")
VOICELESS = set("çfhkpsşt")


def to_words(n: int) -> str:
    """0..9999 as words: 14 -> 'on dört', 1000 -> 'bin', 2450 -> 'iki bin dört yüz elli'."""
    if not 0 <= n <= 9999:
        raise ValueError(f"out of range: {n}")
    if n == 0:
        return UNITS[0]
    parts = []
    thousands, rest = divmod(n, 1000)
    if thousands:
        parts.append("bin" if thousands == 1 else f"{UNITS[thousands]} bin")
    hundreds, rest = divmod(rest, 100)
    if hundreds:
        parts.append("yüz" if hundreds == 1 else f"{UNITS[hundreds]} yüz")
    tens, units = divmod(rest, 10)
    if tens:
        parts.append(TENS[tens])
    if units:
        parts.append(UNITS[units])
    return " ".join(parts)


def amount_words(x: float) -> str:
    """A count with an optional half: 2 -> 'iki', 1.5 -> 'bir buçuk', 0.5 -> 'yarım'."""
    whole = int(x)
    half = x - whole
    if half not in (0, 0.5):
        raise ValueError(f"only whole numbers and halves: {x}")
    if half == 0:
        return to_words(whole)
    if whole == 0:
        return "yarım"
    return f"{to_words(whole)} buçuk"


def _last_vowel(word: str) -> str:
    for ch in reversed(word):
        if ch in BACK_VOWELS or ch in FRONT_VOWELS:
            return ch
    raise ValueError(f"no vowel: {word}")


def ordinal(n: int) -> str:
    """1 -> 'birinci', 3 -> 'üçüncü', 4 -> 'dördüncü', 10 -> 'onuncu'."""
    words = to_words(n).split(" ")
    last = words[-1]
    if last == "dört":
        last = "dörd"
    v = _last_vowel(last)
    high = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[v]
    stem = last if last[-1] in BACK_VOWELS | FRONT_VOWELS else last + high
    words[-1] = f"{stem}nc{high}"
    return " ".join(words)


def locative(phrase: str) -> str:
    """Add -de/-da/-te/-ta to the last word: 'dokuz' -> 'dokuzda', 'kırk beş' -> 'kırk beşte'."""
    last = phrase.split(" ")[-1]
    vowel = "a" if _last_vowel(last) in BACK_VOWELS else "e"
    consonant = "t" if last[-1] in VOICELESS else "d"
    return phrase + consonant + vowel


def clock_words(hour: int, minute: int) -> str:
    """14:45 -> 'on dört kırk beş', 9:00 -> 'dokuz', 8:05 -> 'sekiz sıfır beş'."""
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"not a time: {hour}:{minute}")
    h = to_words(hour)
    if minute == 0:
        return h
    if minute < 10:
        return f"{h} sıfır {to_words(minute)}"
    return f"{h} {to_words(minute)}"
