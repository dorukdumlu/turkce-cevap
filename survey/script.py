"""Everything the agent says: fixed lines (Turkish + English gloss for the page) and templates.

Numbers are written in words here or rendered by numbers.py. tests/test_script.py fails if
any line the agent can say still holds a digit, '/', '%', or a '.'/',' between letters.
"""

from .numbers import amount_words, clock_words, locative, ordinal, to_words

LINES: dict[str, tuple[str, str]] = {
    # one opening turn that ends in the question
    "open": (
        "Merhaba! Ben bir anket asistanıyım. Bu bir demo, sesinizi kaydetmiyorum. "
        "Çayla kahve üzerine dört kısa soru sorabilir miyim?",
        "Hello! I'm a survey assistant. This is a demo, I'm not recording your voice. "
        "May I ask you four short questions about tea and coffee?",
    ),
    "declined": ("Peki, teşekkürler. İyi günler.", "All right, thank you. Have a nice day."),
    # the recognizer's daily quota is used up: the demo stops for the day instead of failing
    "resting": (
        "Demo bugünlük dinleniyor. Yarın tekrar deneyebilirsiniz, teşekkürler.",
        "The demo is resting for today. You can try again tomorrow, thank you.",
    ),
    "count": ("Günde kaç bardak çay içiyorsunuz?", "How many cups of tea do you drink a day?"),
    "count_confirm_ten": ("On bardak mı dediniz?", "Did you say ten cups?"),
    "item": (
        "Peki, en çok hangisini seversiniz: siyah çay mı, yeşil çay mı, bitki çayı mı, yoksa kahve mi?",
        "And which do you like most: black tea, green tea, herbal tea, or coffee?",
    ),
    "score_confirm_ten": ("On mu dediniz?", "Did you say ten?"),
    "time": (
        "Genelde günün hangi saatinde içersiniz? Sabah mı, öğlen mi, akşam mı?",
        "At what time of day do you usually drink it? Morning, noon, evening?",
    ),
    "close": (
        "Hepsi bu kadar, teşekkürler. Cevaplarınızın özeti ekranda.",
        "That's all, thank you. A summary of your answers is on the screen.",
    ),
    # A turn the reader could not use gets one line: the question again, said so that it shows
    # what kind of answer works. Not "I didn't understand" followed by the whole question.
    "consent_retry": (
        "Sizi tam duyamadım. Başlamak için evet, başlayalım diyebilir misiniz?",
        "I didn't quite catch that. To start, could you say 'evet, başlayalım' (yes, let's start)?",
    ),
    "count_retry": (
        "Ortalama bir sayı yeter: günde kaç bardak?",
        "A rough number is enough: how many cups a day?",
    ),
    "item_retry": (
        "Hangisi: siyah çay mı, yeşil çay mı, bitki çayı mı, kahve mi?",
        "Which one: black tea, green tea, herbal tea, coffee?",
    ),
    "score_retry": (
        "Sıfırla on arasında bir sayı söyler misiniz?",
        "Could you say a number between zero and ten?",
    ),
    "time_retry": (
        "Sabah, öğlen ya da akşam diyebilirsiniz; bir saat de olur.",
        "You can say morning, noon or evening; a clock time works too.",
    ),
    "offtopic": (
        "Bu demo sadece bu kısa anketi yapabiliyor.",
        "This demo can only run this short survey.",
    ),
    "give_up": (
        "Sizi anlayamadığım için burada bitiriyorum. Katıldığınız için teşekkürler.",
        "Since I couldn't understand you, I'll stop here. Thank you for taking part.",
    ),
    "time_up": (
        "Süremiz doldu, katıldığınız için teşekkürler.",
        "We're out of time, thank you for taking part.",
    ),
    "idle": ("Orada mısınız?", "Are you there?"),
}

ITEM_NAMES = {1: "siyah çay", 2: "yeşil çay", 3: "bitki çayı", 4: "kahve"}
ITEM_DATIVE = {1: "siyah çaya", 2: "yeşil çaya", 3: "bitki çayına", 4: "kahveye"}
ITEM_EN = {1: "black tea", 2: "green tea", 3: "herbal tea", 4: "coffee"}


def line(key: str) -> str:
    return LINES[key][0]


def _cups(value: float) -> str:
    return "1 cup" if value == 1 else f"{value:g} cups"


MAX_SPOKEN_CUPS = 20  # above this the agent says "more than twenty": every turn stays pre-rendered


def count_ack(value: float, high: float | None = None) -> tuple[str, str]:
    top = high if high is not None else value
    if top > MAX_SPOKEN_CUPS:
        if value >= MAX_SPOKEN_CUPS:
            return ("Günde yirmiden fazla bardak.", "More than twenty cups a day.")
        if value == 0:
            return ("Bazen hiç, bazen yirmiden fazla bardak.", "Sometimes none, sometimes more than twenty.")
        return (f"Günde en az {amount_words(value)} bardak.", f"At least {_cups(value)} a day.")
    if high is not None and value == 0:  # "bazen hiç bazen bir"
        return (f"Günde en çok {amount_words(high)} bardak.", f"At most {_cups(high)} a day.")
    if high is not None:
        return (
            f"Günde {amount_words(value)} ile {amount_words(high)} bardak arası.",
            f"Between {value:g} and {_cups(high)} a day.",
        )
    if value == 0:
        return ("Hiç çay içmiyorsunuz.", "You don't drink tea.")
    return (f"Günde {amount_words(value)} bardak.", f"{_cups(value).capitalize()} a day.")


def score_question(n: int) -> tuple[str, str]:
    """The score question names the choice, which also confirms it: no separate "option three"."""
    return (
        f"{ITEM_DATIVE[n].capitalize()} sıfırdan ona kaç puan verirsiniz?",
        f"From zero to ten, how many points would you give {ITEM_EN[n]}?",
    )


def score_ack(score: int) -> tuple[str, str]:
    return (f"{amount_words(score).capitalize()} puan, teşekkürler.", f"{score} points, thank you.")


def fixed_sentences() -> list[str]:
    """What the agent says word for word in every call: synthesized once and replayed."""
    return [tr for tr, _ in LINES.values()] + [score_question(n)[0] for n in ITEM_NAMES]


DAY_PART_ORDER = ("sabah", "öğle", "öğleden sonra", "akşam", "gece")  # the order the reader returns


def every_sentence(minute_step: int = 1) -> list[str]:
    """Every sentence the agent can say, each once. With minute_step=5 the clock confirmations are
    the ones people say ("sekiz buçukta", "yedi kırk beşte"): what is rendered ahead of time.
    A time off that grid is synthesized live."""
    from itertools import combinations

    out = fixed_sentences()
    out += [count_ack(x / 2)[0] for x in range(0, 41)]
    out += [count_ack(a, b)[0] for a in range(0, 10) for b in range(a + 1, 11)]
    out += [score_ack(s)[0] for s in range(11)]
    out += [day_parts_ack(list(c))[0] for n in range(1, 6) for c in combinations(DAY_PART_ORDER, n)]
    out += [time_confirm(h, m)[0] for h in range(24) for m in range(0, 60, minute_step)]
    return list(dict.fromkeys(out))


def _part_of_day(hour: int) -> str:
    if 5 <= hour <= 11:
        return "sabah"
    if hour in (12, 13):
        return "öğlen"
    if 14 <= hour <= 17:
        return "öğleden sonra"
    if 18 <= hour <= 21:
        return "akşam"
    return "gece"


HOUR_ACC = {1: "biri", 2: "ikiyi", 3: "üçü", 4: "dördü", 5: "beşi", 6: "altıyı", 7: "yediyi",
            8: "sekizi", 9: "dokuzu", 10: "onu", 11: "on biri", 12: "on ikiyi"}  # "üçü beş geçe"


def time_confirm(hour: int, minute: int) -> tuple[str, str]:
    """The way people say it: 20:00 -> 'akşam sekizde', 14:45 -> 'öğleden sonra iki kırk beşte'."""
    h12 = hour % 12 or 12
    said = None
    if h12 == 10 and minute not in (0, 30):
        # "on" before the minutes reads as one number: "on onda", "on yirmi birde" and "on
        # ellide" came back as 10:00, 10:11 or 11:30 in six takes each. People say ten past
        # the way below anyway: "onu yirmi bir geçe", "on bire dokuz var".
        said = f"onu {to_words(minute)} geçe" if minute < 30 else f"on bire {to_words(60 - minute)} var"
    elif 0 < minute < 10:
        # "üç sıfır dört" came back as 3-4; people say "üçü dört geçe"
        said = f"{HOUR_ACC[h12]} {to_words(minute)} geçe"
    if said:
        return (
            f"Genelde {_part_of_day(hour)} {said}, doğru mu?",
            f"Usually at {hour:02d}:{minute:02d}, right?",
        )
    if minute == 30:
        said = f"{clock_words(h12, 0)} buçuk"
    else:
        said = clock_words(h12, minute)
    return (
        f"Genelde {_part_of_day(hour)} {locative(said)}, doğru mu?",
        f"Usually at {hour:02d}:{minute:02d}, right?",
    )


PART_GLOSS = {"sabah": "morning", "öğle": "noon", "öğleden sonra": "afternoon",
              "akşam": "evening", "gece": "night"}
PART_SAID = {"öğle": "öğlen"}


def day_parts_ack(parts: list[str]) -> tuple[str, str]:
    said = [PART_SAID.get(p, p) for p in parts]
    tr = said[0] if len(said) == 1 else ", ".join(said[:-1]) + " ve " + said[-1]
    en = [PART_GLOSS[p] for p in parts]
    en_s = en[0] if len(en) == 1 else ", ".join(en[:-1]) + " and " + en[-1]
    return (f"{tr.capitalize()}, tamam.", f"{en_s.capitalize()}, all right.")
