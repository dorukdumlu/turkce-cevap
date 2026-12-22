"""The survey's own readers: turkce_cevap's general readers with this survey's words.

The questions are cups of tea a day, one of four drinks, a score, and a usual time. What is specific to them lives here: "içmem" is zero cups, a "demlik" is not cups,
"başlayalım" is a yes to "shall we start?".
"""

import re

from turkce_cevap.readers import (  # noqa: F401  (re-exported for the flow, the tests and bench/)
    DAY_PARTS,
    NONE,
    Parsed,
    _squeeze,
    after_correction,
    number_hits,
    parse_choice,
    parse_day_parts,
    parse_number,
    parse_score,
    parse_time,
    tokenize,
    tr_lower,
)
from turkce_cevap.readers import parse_yes_no as _parse_yes_no

CONSENT_YES = frozenset({"başlayalım", "başla", "hadi", "haydi"})
CONSENT_NO = frozenset({"sonra", "vazgeçtim", "başlama", "sayılmaz", "later"})


def parse_yes_no(text: str) -> Parsed:
    """Yes or no to "shall we start?" and to the confirm questions."""
    tokens = tokenize(text)
    if "sorun" in tokens and "yok" in tokens:  # "sorun yok": no problem, a yes to "may I ask?"
        return Parsed("value", True)
    # "sor", "sorabilirsiniz", "başlayalım": a yes to "may I ask four questions?"
    extra = frozenset(t for t in tokens if t.startswith(("başlayalım", "sorabilir")) or t in ("sor", "sorun"))
    return _parse_yes_no(text, yes=CONSENT_YES | extra, no=CONSENT_NO)


def parse_count(text: str) -> Parsed:
    """Cups per day: 'on beş' -> 15, 'iki üç bardak' -> 2..3, 'hiç' -> 0, 'bir buçuk' -> 1.5."""
    kwargs = dict(
        zero_stems=("içmem", "içmiyor", "içmez"),
        reject_stems=("hafta", "ayda", "yılda", "çaydanlık", "demlik", "termos", "sürahi"),
    )
    tokens = tokenize(after_correction(text))  # "hiç, yok yok dört" is four, not zero to four
    if "hiç" in tokens and not any(t.startswith(kwargs["zero_stems"]) for t in tokens):
        # "bazen hiç bazen bir", "hiç ya da bir": none on some days, so zero to that number
        rest = parse_number(" ".join(t for t in tokens if t != "hiç"), **kwargs)
        if rest.kind == "value" and rest.value > 0:
            return Parsed("range", 0, rest.value)
        if rest.kind == "range":
            return Parsed("range", 0, rest.high)
    count = parse_number(text, **kwargs)
    if count.kind == "value" and count.value * 2 != int(count.value * 2):
        return NONE  # "9.3" is a recognizer's mistake: cups come whole or half
    return count


ITEMS = {1: "siyah çay", 2: "yeşil çay", 3: "bitki çayı", 4: "kahve"}
# Names people use for the four options, not only the words the agent read out.
ITEM_KEYWORDS = {
    "siyah": 1, "demli": 1, "normal": 1, "rize": 1,
    "yeşil": 2,
    "bitki": 3, "ıhlamur": 3, "papatya": 3, "adaçay": 3, "ada": 3, "nane": 3, "kuşburnu": 3,
    "rezene": 3, "melisa": 3,
    "black": 1, "green": 2, "herbal": 3, "coffee": 4, "baştaki": 1, "baştakini": 1,
    "kahve": 4, "nescafe": 4, "neskafe": 4, "espresso": 4, "latte": 4, "filtre": 4,
}


def parse_item(text: str) -> Parsed:
    """Which of the 4 items: 'üçüncüsü' -> 3, 'sonuncusu' -> 4, 'bitki çayı' -> 3, 'üç' -> 3."""
    return parse_choice(text, ITEM_KEYWORDS, 4)


DRINK_WORDS = {
    "çay": "çay", "tea": "çay",
    "kahve": "kahve", "nescafe": "kahve", "neskafe": "kahve", "espresso": "kahve", "latte": "kahve",
    "coffee": "kahve",
}


OTHER_DRINKS = ("su", "suyu", "ayran", "süt", "kola", "soda", "maden", "meyve", "kakao", "sıcak")


def parse_drink(text: str) -> Parsed:
    """'çay', 'kahve', 'ikisi' (both) or 'hiçbiri' (neither)."""
    low = after_correction(text)
    tokens = tokenize(low)
    tokens += [_squeeze(t) for t in tokens if _squeeze(t) != t]
    if any(t.startswith("ikisinden") for t in tokens):
        return NONE  # "ikisinden biri": one of the two
    negated = any(
        t.startswith(("olmaz", "değil")) or t.endswith(("mem", "mam", "miyorum", "mıyorum"))
        for t in tokens
    )
    if any(t.startswith("ikisi") for t in tokens):
        if "arası" in tokens:
            return NONE
        return Parsed("value", "hiçbiri" if negated else "ikisi")
    if any(t.startswith("hiçbiri") for t in tokens) or ("hiç" in tokens and len(tokens) <= 2):
        return Parsed("value", "hiçbiri")
    mentioned = []
    for t in tokens:
        for stem, drink in DRINK_WORDS.items():
            if t.startswith(stem) and drink not in mentioned:
                mentioned.append(drink)
    if not mentioned and any(t in OTHER_DRINKS for t in tokens):
        return Parsed("value", "hiçbiri")
    if len(mentioned) == 1:
        return Parsed("value", mentioned[0])
    if len(mentioned) == 2:
        if "hem" in tokens:
            return Parsed("value", "ikisi")
        if tokens.count("ne") >= 2:
            return Parsed("value", "hiçbiri")
        if "ama" in tokens or "bazen" in tokens:
            return Parsed("value", mentioned[0])
        if len([t for t in tokens if t.startswith(DAY_PARTS)]) >= 2:
            return Parsed("value", "ikisi")
    return NONE
