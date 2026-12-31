"""Rule-based readers for short spoken Turkish answers, as a speech recognizer writes them.

No model decides a value here. Each reader returns a Parsed result: a value, a range, nothing,
or "ambiguous". The ambiguity is "on" (ten) with a pronoun-like suffix ("onu", "ona", "onun"),
which is also a form of the pronoun "o". The reader does not guess: the caller asks
"On mu dediniz?" instead of writing 10, unless another number in the same answer is the value
("ona dokuz veririm": "ona" is the pronoun, the score is 9).
"""

import re
from dataclasses import dataclass

from .numbers import TENS, UNITS
from .echo import UNDECIDED, echoed_answer

UNIT_VALUES = {w: i for i, w in enumerate(UNITS)}
TEN_VALUES = {w: i * 10 for i, w in enumerate(TENS) if w}
WORD_VALUES = {**UNIT_VALUES, **TEN_VALUES}
SCALES = {"yüz": 100, "bin": 1000, "milyon": 10**6, "milyar": 10**9}

# Case endings a number word takes in these answers: "beşi", "dokuza", "üçte", "ikiden".
# Possessive "-si" is left out on purpose: "ikisi" is "the two of them", not 2.
NUMBER_SUFFIXES = {
    "", "i", "ı", "u", "ü", "yi", "yı", "yu", "yü", "e", "a", "ye", "ya",
    "de", "da", "te", "ta", "den", "dan", "ten", "tan",
    "deki", "daki", "teki", "taki", "le", "la", "yle", "yla", "lik", "lık", "luk", "lük",
}
ABLATIVE = ("den", "dan", "ten", "tan")
# "ikimiz", "üçümüz": the two, three of us
OF_US = ("miz", "mız", "imiz", "ımız", "umuz", "ümüz")
# "bir" before these is not 1: "bir dakika" (wait), "bir daha", "bir şey", "bir bakayım"
AFTER_ARTICLE = ("şey", "dakika", "saniye", "sn", "dk", "sürü", "miktar", "türlü", "süre")
AFTER_ARTICLE_EXACT = ("daha", "de", "da", "an", "ara")
# "on" + one of these is also the pronoun "o": onu, ona, onun, onda, ondan, onlar, onları...
PRONOUN_ON_SUFFIXES = {"u", "a", "un", "da", "dan", "la", "lar", "ları", "lara", "ların", "unla", "nu"}

YES_WORDS = frozenset({
    "evet", "evt", "he", "hı", "hıhı", "hıhım", "hım", "tamam", "olur", "peki", "aynen",
    "doğru", "tabii", "tabi", "elbette", "onaylıyorum", "olabilir",
    "kesinlikle", "tamamdır", "doğrudur", "olurum", "sevinirim", "isterim",
    "isteriz", "kabul", "uygun", "uygundur", "müsaitim", "müsaidim", "hazırım",
    "benim", "ok", "okay", "okey", "yes", "yeah", "yep", "sure",
})
NO_WORDS = frozenset({
    "hayır", "hayir", "yok", "yanlış", "istemiyorum", "istemem", "değil", "olmaz", "yo",
    "sanmam", "gerekmez", "kalsın", "vazgeçtim", "cık", "no", "nope",
})
# A yes only when nothing else was said: "yok, sonra yapalım" stays a no
WEAK_YES = frozenset({"yapalım", "alalım", "alayım", "olsun"})
WANT = ("istiyorum", "istiyoruz")  # a yes in a short answer; "bir operatörle görüşmek istiyorum" is not
YES_PHRASES = ("neden olmasın", "niye olmasın", "olmaz mı", "olmaz olur mu", "yanlış değil", "why not")
# "sorun yok", "bence sakıncası yok": no objection
NO_OBJECTION_RE = re.compile(r"\b(?:sorun|sıkıntı|problem|mahsur|sakınca|itiraz|engel)\w* yok\b|\b(?:sorun|problem) değil\b")
UNDECIDED_RE = re.compile(r"\b(?:fikrim|bilgim|haberim) yok\b|\bemin değil")
# "almayayım", "istemiyoruz", "aramayın"; not every "-miyorum": "ben çay içmiyorum" answers something else
NEGATED_VERB_RE = re.compile(
    r"(?:^(?:iste|et|onayla|san|düşün|yap|kullan|gerek|ihtiyaç)m[ıiuü]yor(?:um|uz)?|m[ae]y[ae]y[ıi]m|m[ae]y[ae]l[ıi]m|m[ae]y[ıi]n|m[ae]s[ıi]n(?:lar|ler)?)$"
)
NOT_A_NO = ("bil", "hatırla", "anla", "duy", "emin", "çıkara")
PERMISSION_RE = re.compile(r"[ae]bilirsin(?:iz)?$")

# "dört yok yok beş", "üç, hayır pardon dört", "bir iki bardak, yok aslında üç": the value
# is what comes after the last correction marker.
CORRECTION_RE = re.compile(
    r"\b(?:yok yok|yok aslında|hayır|pardon|aslında|yanlış söyledim|düzeltiyorum|daha doğrusu|"
    r"özür dilerim|yok|değil|şimdi)\b"
)

DAY_PARTS = ("sabah", "öğle", "öğlen", "ikindi", "akşam", "gece")

TOKEN_RE = re.compile(r"\d+(?:[:.,]\d+)*|[a-zçğıöşüâîû]+")


def tr_lower(text: str) -> str:
    """Turkish-aware lowercase: 'IŞIK' -> 'ışık', 'İKİ' -> 'iki' (str.lower gives 'işik', 'i̇ki')."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(tr_lower(text))


def after_correction(text: str) -> str:
    """The part after the last self-correction, if something follows it; else the whole text."""
    low = tr_lower(text)
    last = None
    for m in CORRECTION_RE.finditer(low):
        last = m
    if last is None:
        return low
    rest = low[last.end():]
    return rest if TOKEN_RE.search(rest) else low


@dataclass(frozen=True)
class Parsed:
    """kind: 'value', 'range' (value..high), 'ambiguous' (value needs a confirmation) or 'none'."""

    kind: str
    value: float | int | str | tuple | None = None
    high: float | int | None = None

    @property
    def ok(self) -> bool:
        return self.kind in ("value", "range")


NONE = Parsed("none")


@dataclass
class _Hit:
    value: float
    ambiguous: bool
    first: int
    last: int
    scales: tuple[int, ...] = ()  # "altı yüz bin" -> (100, 1000)
    lead: float = 0  # the number before the first scale word: 6


def _split_number_word(tok: str) -> tuple[str, bool] | None:
    """(number word, closed) for a number token, None otherwise.

    closed = the word had a suffix, so it ends the number ("onu" cannot be followed by "beş").
    """
    if tok in WORD_VALUES or tok in SCALES:
        return tok, False
    if tok.startswith("dörd") and (tok[4:] in NUMBER_SUFFIXES or tok[4:] in OF_US):
        return "dört", True
    for stem in _STEMS:
        if tok.startswith(stem):
            rest = tok[len(stem):]
            if (
                rest in NUMBER_SUFFIXES
                or (stem == "on" and rest in PRONOUN_ON_SUFFIXES)
                or (stem in UNIT_VALUES and rest in OF_US)
            ):
                return stem, True
    return None


_STEMS = sorted([*WORD_VALUES, *SCALES], key=len, reverse=True)


def _digits(tok: str) -> float | None:
    """'1.500' -> 1500, '2.450,75' -> 2450.75, '3,5' -> 3.5; None for a clock or a phone number."""
    if ":" in tok or not tok[0].isdigit():
        return None
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", tok):
        return float(tok.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", tok):
        return float(tok.replace(",", ""))
    clock = re.fullmatch(r"(\d{1,2})\.([0-5]\d)", tok)
    if clock and int(clock[1]) <= 24:
        return None  # "15.20": a clock, or "on beş yirmi"
    if re.fullmatch(r"\d+[.,]\d{1,2}", tok):
        return float(tok.replace(",", "."))
    if re.fullmatch(r"\d{1,9}", tok):
        return float(tok)
    return None


def _is_pronoun_on(tok: str, onda_is_ten: bool) -> bool:
    if not tok.startswith("on") or tok == "on":
        return False
    rest = tok[2:]
    if onda_is_ten and rest in ("da", "a"):
        return False
    return rest in PRONOUN_ON_SUFFIXES


def _is_article(tokens: list[str], i: int, onda_is_ten: bool = False) -> bool:
    """'bir' that does not count anything: 'bir dakika', 'bir daha', 'bir bakayım', 'bir beş yüz'."""
    if tokens[i] != "bir" or i + 1 == len(tokens):
        return False
    nxt = tokens[i + 1]
    if nxt in ("de", "da") and (onda_is_ten or i + 2 == len(tokens)):
        return False  # a recognizer's "birde"
    if nxt.startswith(AFTER_ARTICLE) or nxt in AFTER_ARTICLE_EXACT:
        return True
    if re.search(r"(?:[ae]y[ıi]m|[ae]l[ıi]m)$", nxt):
        return True
    word = _split_number_word(nxt)  # "bir beş altı kişi": "about"; "bir iki" is a range
    return word is not None and word[0] not in ("iki", *SCALES)


def number_hits(tokens: list[str], onda_is_ten: bool = False) -> list[_Hit]:
    """The numbers in a token list: 'on beş' = 15, 'iki bin beş yüz' = 2500, '150 bin' = 150000,
    'iki buçuk milyon' = 2500000, 'dokuz nokta beş' = 9.5. 'altı yedi yüz' is 600 and 700."""
    hits: list[_Hit] = []
    i = 0
    while i < len(tokens):
        hit = None if _is_article(tokens, i, onda_is_ten) else _read_number(tokens, i, onda_is_ten)
        if hit is None:
            i += 1
            continue
        hits.append(hit)
        i = hit.last + 1
    for a, b in zip(hits, hits[1:]):
        # "altı yedi yüz", "yirmi otuz bin": the scale word belongs to both
        if a.last + 1 == b.first and not a.ambiguous and 0 < a.value < b.value:
            factor = 1
            for scale in reversed(b.scales):
                if a.value * factor * scale < b.value:
                    factor *= scale
            if a.value >= 100 or (not a.scales and a.value < b.lead):
                a.value *= factor
    return hits


def _read_number(tokens: list[str], i: int, onda_is_ten: bool) -> _Hit | None:
    """The number that starts at token i, as long as it goes on; None if none starts there."""
    if tokens[i] == "yüzde":
        return None  # "yüzde yirmi": the number is 20
    if i and tokens[i].startswith("yüz") and tokens[i - 1] in ("o", "bu", "şu"):
        return None  # "o yüzden": therefore
    total = 0.0  # finished groups: the "iki bin" of "iki bin beş yüz"
    group = 0.0  # the group being read, below 1000 or with a half
    free = 1000  # the next word in the group must be worth less than this
    ceiling = 10**12  # the next scale word must be worth less than this
    scales: list[int] = []
    lead = 0.0
    ambiguous = False
    j = i
    while j < len(tokens):
        tok = tokens[j]
        digits = _digits(tok)
        closed = False
        if digits is not None:
            if j > i and (free < 1000 or digits >= ceiling or digits != int(digits)):
                break
            group, free = digits, 0
        elif tok == "yarım" and j == i:
            group, free = 0.5, 0
        elif tok.startswith("buçu") and j > i and group and group == int(group):
            group, free = group + 0.5, 0
            closed = tok != "buçuk"
        elif tok == "düzine" and j > i and not total:
            group, free, closed = group * 12, 0, True
        elif tok in ("nokta", "virgül") and j > i and group == int(group):
            after = _read_number(tokens, j + 1, onda_is_ten) if j + 1 < len(tokens) else None
            if after is None or not 0 < after.value < 100 or after.value != int(after.value):
                break
            group += after.value / (10 if after.value < 10 else 100)
            free, j = 0, after.last
        else:
            word = _split_number_word(tok)
            if word is None:
                break
            stem, closed = word
            if stem == "yüz":
                if group not in range(10) or (j > i and group == 0 and free < 1000):
                    break
                if not scales:
                    lead = group or 1
                group, free = (group or 1) * 100, 100
                scales.append(100)
            elif stem in SCALES:
                scale = SCALES[stem]
                if scale >= ceiling or (not group and stem != "bin" and j > i):
                    break
                if not scales:
                    lead = group or 1
                total, group, free, ceiling = total + (group or 1) * scale, 0.0, 1000, scale
                scales.append(scale)
            else:
                value = WORD_VALUES[stem]
                if j > i and value == 0:
                    break
                size = 10 if value < 10 else 100
                ahead = SCALES.get(tokens[j + 1]) if j + 1 < len(tokens) else None
                if j > i and total and ahead and ahead >= ceiling:
                    break  # "bin iki bin": 1000 to 2000
                if size > free:
                    break
                if j > i and value < 10 and group >= 100 and tokens[j + 1 : j + 2] == ["yüz"]:
                    break  # "yüz elli iki yüz": 150 to 200
                ambiguous = _is_pronoun_on(tok, onda_is_ten) and j == i
                group, free = group + value, (10 if value >= 10 else 0)
                if value == 0:
                    closed = True
        j += 1
        if closed:
            break
    if j == i:
        return None
    value = round(total + group, 2)
    return _Hit(value, ambiguous, i, j - 1, tuple(scales), lead)


def _resolve(hits: list[_Hit]) -> list[_Hit] | None:
    """Drop pronoun-like 'onu/ona' when another number carries the value; None if only those remain."""
    plain = [h for h in hits if not h.ambiguous]
    if len(plain) < len(hits):
        # next to "onu/ona", a lone "bir" is the article ("ona yakın bir değer"), not the value
        plain = [h for h in plain if h.value != 1 or h.last > h.first]
    if plain:
        return plain
    return None


def _whole(x: float) -> float | int:
    return int(x) if x == int(x) else x


# Words that may stand between the two ends of a range: "iki ya da üç", "beş belki altı"
RANGE_LINKS = frozenset({
    "ile", "ila", "ya", "yada", "veya", "da", "de", "belki", "bazen", "bilemedin", "bilemediniz", "hadi",
    "en", "olmadı", "mi", "mı", "mu", "mü", "falan", "filan", "yani", "hatta", "ve", "ıı", "ııı", "şey", "civarı", "gibi",
})
BOUND_WORDS = (
    "fazla", "fazlası", "üstü", "üzeri", "geçmez", "geçmesin", "aşmaz", "aşmasın", "geçti", "aştı", "minimum", "maksimum",
    "altında", "üstünde", "üzerinde",
)
DONT_KNOW = ("bilmiyor", "bilmem", "bilemem", "bilemiyor", "bilmedi", "hatırlamıyor", "düşünmedi", "fikrim")


def _with_number(text: str) -> str:
    """after_correction, unless the correction has no number: 'dört kişi, yok bebek gelmiyor'."""
    low = tr_lower(text)
    rest = after_correction(text)
    if rest == low or number_hits(tokenize(rest)) or "hiç" in rest:
        return rest
    before = low[: len(low) - len(rest)]
    marker = tokenize(before)[-1]
    if marker == "değil" or before.rstrip(" ,.").endswith("yok yok") or any(t.startswith(DONT_KNOW) for t in tokenize(rest)):
        return rest
    return before if number_hits(tokenize(before)) else rest


def _is_bound(tokens: list[str], hits: list[_Hit]) -> bool:
    """'en az beş', 'beşten fazla', 'yüze kadar': a limit, not the amount."""
    if any(t in BOUND_WORDS and tokens[max(k - 1, 0)] != "çok" for k, t in enumerate(tokens)):
        return True  # but "çok fazla" is a complaint
    for a, b in zip(tokens, tokens[1:]):
        if a == "en" and b in ("az", "çok", "azından", "azı"):
            return True
        if a.endswith(ABLATIVE) and b in ("az", "çok"):
            return True
        if b == "kadar" and a in ("e", "a", "ye", "ya"):  # "5'e kadar"
            return True
    for h in hits:
        end = tokens[h.last]
        word = _split_number_word(end)
        if tokens[h.last + 1 : h.last + 2] == ["kadar"] and word and end != word[0] and end[-1] in "ae":
            return True
    return False


def _is_range(tokens: list[str], first: _Hit, last: _Hit) -> bool:
    """Two numbers of the same thing: 'iki üç kişi', 'iki kişi üç kişi', not 'bir oda iki kişi'."""
    if any(t.startswith("aras") for t in tokens):
        return True
    between = [t for t in tokens[first.last + 1 : last.first] if t not in RANGE_LINKS and _digits(t) is None]
    between = [t for t in between if _split_number_word(t) is None]
    after = tokens[last.last + 1 :]
    return not between or not after or between[0] == after[0]


def parse_number(text: str, zero_stems: tuple[str, ...] = (), reject_stems: tuple[str, ...] = ()) -> Parsed:
    """An amount: 'on beş' -> 15, 'iki bin beş yüz' -> 2500, '150 bin' -> 150000, 'bir buçuk' -> 1.5,
    'iki üç bardak' -> 2..3, 'altı yedi yüz lira' -> 600..700, 'hiç' -> 0. A bound ('en az beş'),
    two different things ('iki oda beş kişi') and a phone number are none.

    zero_stems: word starts that mean none without a number, for the question asked
    ("içmem" when the question is cups a day). reject_stems: word starts that make the answer
    a different unit than the one asked for ("hafta" when the question is per day).
    """
    low = _with_number(text)
    negated = any(t.startswith(zero_stems) for t in tokenize(low)) if zero_stems else False
    if re.search(r"\bbazen\b", low) and re.search(r"\bhiç\b", low):
        return NONE  # "bazen hiç içmiyorum": some days none, so no daily number
    low = re.sub(r"(\d+)\s*[-–]\s*(\d+)", r"\1 \2", low)
    tokens = tokenize(low)
    if "üzerinden" in tokens[1:-1]:
        tokens = tokens[tokens.index("üzerinden") + 1 :]  # "on üzerinden yedi"
    if reject_stems and any(t.startswith(reject_stems) for t in tokens):
        return NONE  # another unit than the one asked for
    hits = number_hits(tokens)
    if _is_bound(tokens, hits):
        return NONE
    if any(re.fullmatch(r"0\d+|\d{10,}", t) for t in tokens):
        return NONE  # a phone or customer number
    if any(t.startswith("hiç") for t in tokens) or ("bile" in tokens and negated):
        if re.search(r"\bhiç (?:olmazsa|değilse|yoktan)\b", low):
            return NONE  # "at least"
        if any(t.startswith(DONT_KNOW) for t in tokens):
            return NONE  # "hiç bilmiyorum"
        return Parsed("value", 0)
    if not hits:
        if "tek" in tokens:
            return Parsed("value", 1)
        if negated:
            return Parsed("value", 0)
        return NONE
    resolved = _resolve(hits)
    if resolved is None:
        if any(t.startswith(("bilmiyorum", "bilmem")) for t in tokens):
            return NONE  # "onu bilmiyorum": the pronoun
        return Parsed("ambiguous", 10)
    hits = resolved
    if "toplam" in tokens:
        after = [h for h in hits if h.first > tokens.index("toplam")]
        if after:
            return Parsed("value", _whole(after[0].value))
    parts = [t for t in tokens if t.startswith(DAY_PARTS)]
    if len(parts) >= 2 and len(hits) == len(parts):
        return Parsed("value", _whole(sum(h.value for h in hits)))
    if len(hits) > 3 or (len(hits) >= 2 and hits[0].value == 0 and hits[1].value > 1):
        return NONE  # digits read out one after another
    if len(hits) >= 2 and hits[-1].value > hits[0].value and _is_range(tokens, hits[0], hits[-1]):
        return Parsed("range", _whole(hits[0].value), _whole(hits[-1].value))
    if len({h.value for h in hits}) >= 2:
        return NONE
    if hits[0].first and tokens[hits[0].first - 1] == "eksi":
        return Parsed("value", _whole(-hits[0].value))
    return Parsed("value", _whole(hits[0].value))


def parse_score(text: str, low_score: int = 0, high_score: int = 10) -> Parsed:
    """A score on a scale, 0..10 unless told otherwise: 'dokuz' -> 9, 'tam puan' -> the top,
    'onu veririm' -> ambiguous 10, 'on bir' -> none."""
    low = after_correction(text)
    tokens = tokenize(low)
    if "tam" in tokens and any(t.startswith(("puan", "not")) for t in tokens):
        return Parsed("value", high_score)
    if "üzerinden" in tokens:  # "on üzerinden dokuz": the number before it is the scale
        k = tokens.index("üzerinden")
        tokens = tokens[k + 1:]
    if "eksi" in tokens:
        return NONE
    if "bile" in tokens and any(t.startswith(("vermem", "vermiyorum", "vermez")) for t in tokens):
        return Parsed("value", low_score)
    hits = number_hits(tokens)
    if not hits:
        return NONE
    resolved = _resolve(hits)
    if resolved is None:
        if any(t.startswith(("vermem", "vermiyorum", "bilmiyorum", "bilmem")) for t in tokens):
            return NONE  # "ona puan vermem": the pronoun
        return Parsed("ambiguous", 10) if low_score <= 10 <= high_score else NONE
    values = {h.value for h in resolved}
    if len(values) != 1:
        return NONE
    value = resolved[0].value
    if value != int(value) or not low_score <= value <= high_score:
        return NONE
    return Parsed("value", int(value))


ORDINALS = ("birinci", "ikinci", "üçüncü", "dördüncü", "beşinci", "altıncı", "yedinci", "sekizinci", "dokuzuncu")
NEGATORS = ("değil", "olmasın", "istemem", "sevmem")


def parse_choice(text: str, keywords: dict[str, int], n: int) -> Parsed:
    """Which of n options that were read out, as 1..n: 'üçüncüsü' -> 3, 'sonuncusu' -> n,
    'üç' -> 3, or a word for the option itself. keywords maps a word start to its option,
    and should hold the names people use, not only the ones that were read out."""
    tokens = tokenize(after_correction(text))
    ordinal_stems = {stem: k for k, stem in enumerate(ORDINALS[:n], 1)}
    ordinal_stems["sonuncu"] = n
    if any(t.startswith(("neydi", "hangisiydi", "hangileri", "demiştiniz")) for t in tokens):
        return NONE  # a question back, not a choice
    found: set[int] = set()
    for i, tok in enumerate(tokens):
        if i + 1 < len(tokens) and tokens[i + 1].startswith(NEGATORS):
            continue  # "kahve değil"
        for stem, k in ordinal_stems.items():
            if tok.startswith(stem):
                found.add(k)
        if re.fullmatch(r"ilk(i|ini)?", tok):
            found.add(1)
        if re.fullmatch(r"son(u|unu|daki|dakini|dakı)?", tok):
            found.add(n)
        for stem, k in keywords.items():
            if tok.startswith(stem) or _squeeze(tok).startswith(stem):
                found.add(k)
    if not found and any(t in ("de", "da") for t in tokens):
        return NONE  # "dördü de": all four
    numbered = any(t.startswith("numara") for t in tokens)
    if not found and (len(tokens) <= 3 or numbered):  # "üç", "bence üç", "iki numaralı olan olsun"
        for hit in number_hits(tokens):
            if hit.value in range(1, n + 1) and not hit.ambiguous:
                found.add(int(hit.value))
    if len(found) == 1:
        return Parsed("value", found.pop())
    return NONE


def _hour_minute_from_relative(tokens: list[str], hits: list[_Hit]) -> tuple[int, int] | None:
    """'üçü çeyrek geçe' = 3:15, 'dörde çeyrek var' = 3:45, 'altıya on var' = 5:50."""
    past = any(t in ("geçe", "geçiyor", "geçerken") for t in tokens)
    to = any(t in ("var", "vardı", "kala") for t in tokens)
    if not (past or to) or not hits:
        return None
    hour = int(hits[0].value)
    if "çeyrek" in tokens:
        minutes = 15
    elif len(hits) > 1:
        minutes = int(hits[1].value)
    else:
        return None
    if not 0 < minutes < 60:
        return None
    if past:
        return hour, minutes
    return (hour - 1) % 24, 60 - minutes


DAY_PART_WORDS = (
    # (slot value, spoken form, how people say it)
    ("sabah", "sabah", ("sabah", "uyan", "kahvaltı")),
    ("öğle", "öğlen", ("öğle", "öğlen", "öğleyin", "öğlende")),
    ("öğleden sonra", "öğleden sonra", ("ikindi",)),
    ("akşam", "akşam", ("akşam",)),
    ("gece", "gece", ("gece", "yatmadan", "yatarken")),
)


# "bir de" is "also", and it is what a recognizer writes for "birde" (at one): chirp_3 wrote "Öğlen bir de,"
# for "öğlen birde". People write "birde" for "also" too. The words around it decide.
ALSO_RE = re.compile(r"\bbir( ?)de\b")
ALSO = "ayrıca"
BEFORE_ONE = ("saat", "öğle", "gece", "yarın", "bugün", "genel")  # "öğlen bir de": at one
AFTER_ONE_RE = re.compile(r"iç\w*|gibi|falan|filan|işte|yani|genel\w*|herhalde|galiba|sanırım|olur|oluyor|olsun")


def _names_clock(tokens: list[str]) -> bool:
    """A part of the day or an hour said as one: "akşam", "sekizde", "14:45". Not "iki kişi"."""
    for t in tokens:
        word = _split_number_word(t)
        if t.startswith(DAY_PARTS) or re.match(r"\d+[:.]\d\d", t) or (
            word is not None and t != word[0] and t.endswith(("de", "da", "te", "ta"))
        ):
            return True
    return False


def _means_also(before: list[str], together: bool, after: list[str]) -> bool:
    last = before[-1] if before else ""
    if last in TEN_VALUES or last in SCALES:
        return False  # "on bir de": eleven
    at_one = last.startswith(BEFORE_ONE) or last == "sonra"
    if together:
        return not at_one and _names_clock(after[:1])
    if _names_clock(after):
        return True
    if at_one:
        return False
    if not after:  # "akşam sekizde bir de": the caller is going on
        if number_hits(before, onda_is_ten=True):
            return True
        # "öğle tatilinde bir de" is at one; there is no one o'clock in the evening
        return not any(t.startswith(BEFORE_ONE) for t in before) and any(t.startswith(DAY_PARTS) for t in before)
    return not all(AFTER_ONE_RE.fullmatch(t) for t in after)


def _mark_also(low: str) -> str:
    """The text with ALSO in place of every "bir de" that is not one o'clock."""
    return ALSO_RE.sub(
        lambda m: ALSO if _means_also(tokenize(low[: m.start()]), not m[1], tokenize(low[m.end():])) else m[0],
        low,
    )


def _joins_two_times(low: str) -> bool:
    """"sekizde bir de onda", "sabah sekizde bir de akşam"."""
    before, also, after = low.partition(ALSO)
    return bool(also) and _names_clock(tokenize(before)) and _names_clock(tokenize(after))


def parse_day_parts(text: str) -> Parsed:
    """Parts of the day with no clock time: 'sabah, öğlen' -> ['sabah', 'öğle'];
    'saat olarak bilmiyorum ama sabah uyanınca' -> ['sabah']. With a number it is a clock
    time and parse_time reads it."""
    low = _mark_also(after_correction(text))
    tokens = tokenize(low)
    if re.search(r"\d", low) or any(not h.ambiguous for h in number_hits(tokens, onda_is_ten=True)):
        return NONE
    found = []
    for i, t in enumerate(tokens):
        if t.startswith("öğleden") and i + 1 < len(tokens) and tokens[i + 1] == "sonra":
            key = "öğleden sonra"
        else:
            key = next((k for k, _, stems in DAY_PART_WORDS if t.startswith(stems)), None)
            if key == "öğle" and t.startswith("öğleden"):
                key = None
        if key and key not in found:
            found.append(key)
    if not found:
        return NONE
    order = [k for k, _, _ in DAY_PART_WORDS]
    return Parsed("value", sorted(found, key=order.index))


MONTHS = (
    "ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık",
)
POSSESSIVE_RE = re.compile(r"(?:s?[iıuü])(?:n?[dt][ea])?$")


def _drop_durations_and_dates(tokens: list[str]) -> list[str]:
    """Tokens without the numbers that are not hours: 'üç gün sonra', 'yarım saat', 'on beş mart',
    'ayın yirmisi'. 'sabahın yedisinde' becomes 'sabah yedi'."""
    out = list(tokens)
    for k in range(1, len(out)):
        if out[k - 1].endswith(("ın", "in", "un", "ün")) and _split_number_word(out[k]) is None:
            stem = POSSESSIVE_RE.sub("", out[k])
            stem = "dört" if stem == "dörd" else stem
            if stem in WORD_VALUES:
                out[k] = stem
    relative = any(t in ("var", "vardı", "kala", "geçe", "geçiyor", "geçerken") for t in out)
    drop: set[int] = set()
    for h in number_hits(out, onda_is_ten=True):
        span = range(h.first, h.last + 1)
        nxt = out[h.last + 1] if h.last + 1 < len(out) else ""
        before = out[h.first - 1] if h.first else ""
        if nxt.startswith(("gün", "hafta", *MONTHS)) or nxt in ("ay", "aya", "ayda", "yıl", "kişi", "kişilik"):
            drop.update(span)
        elif nxt.startswith(("dakika", "dk")) and not relative:
            drop.update(span)
        elif re.fullmatch(r"saat(?:e|te|tir|lik|liğine|i)?", nxt) and before != "saat":
            following = out[h.last + 2] if h.last + 2 < len(out) else ""
            if _split_number_word(following) is None and not following[:1].isdigit():
                drop.update(span)
        elif before == "ayın" or before.startswith(MONTHS):
            drop.update(span)
    return [t for k, t in enumerate(out) if k not in drop]


def _is_time_bound(tokens: list[str]) -> bool:
    """'altıdan sonra', "5'ten önce", 'beşe kadar', 'üçle beş arası': a limit or a window."""
    if any(t.startswith("aras") for t in tokens):
        return True
    for a, b in zip(tokens, tokens[1:]):
        word = _split_number_word(a)
        suffixed = a in (*ABLATIVE, "e", "a", "ye", "ya") or (word is not None and a != word[0])
        if a == "yüzden":
            continue  # "o yüzden erken olsun"
        if a.endswith(ABLATIVE) and suffixed and b.startswith(("sonra", "önce", "itibaren", "beri", "erken", "geç")):
            return True
        if suffixed and a[-1] in "ae" and not a.endswith(("de", "da", "te", "ta")) and b == "kadar":
            return True
        if a == "en" and b in ("geç", "erken"):
            return True
    return False


def parse_time(text: str) -> Parsed:
    """A clock time as (hour, minute): 'öğleden sonra üçte' -> (15, 0), '14:45' -> (14, 45).
    A duration ('iki saat sonra'), a window and a bound ('altıdan sonra') are none."""
    low = _mark_also(_with_number(text))
    if _joins_two_times(low) or _is_time_bound(tokenize(low)):
        return NONE
    low = re.sub(r"(?<![\d.:])([01]\d|2[0-3])([0-5]\d)(?![\d.:])", r"\1:\2", low)  # "1430"
    clock = None
    m = re.search(r"\b(\d{1,2})[:.](\d{2})\b", low)
    if len(re.findall(r"\b\d{1,2}[:.]\d{2}\b", low)) > 1:
        return NONE  # "9.30 ya da 10.00"
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        if not (0 <= h <= 24 and 0 <= mi <= 59):
            return NONE
        clock = (h, mi)
        low = low[: m.start()] + " " + low[m.end():]
    tokens = _drop_durations_and_dates(tokenize(low))
    parts = {t for t in tokens if t.startswith(DAY_PARTS)}
    hits = [h for h in number_hits(tokens, onda_is_ten=True) if not h.ambiguous]
    if len({p[:4] for p in parts}) >= 2 and len(hits) >= 2:
        return NONE  # "sabah yedi akşam yedi": two times
    for k, h in enumerate(hits):  # "yarın iki kişi, saat sekizde": the number after "saat"
        if not clock and k and tokens[h.first - 1] in ("saat", "saati", "saatte"):
            hits = hits[k:]
            break
    at = [h for h in hits if tokens[h.last].endswith(("de", "da", "te", "ta"))]
    if len(at) == 1 and at[0] is hits[0] and len(hits) == 2 and not clock:
        hits = at  # "dokuzda yedi": ate at nine
    while len(hits) >= 2 and hits[0].value == 0 and hits[1].first == hits[0].last + 1:
        hits = hits[1:]  # "sıfır sekiz otuz"
    if len(hits) >= 2 and any(t in ("veya", "ya", "yada", "yoksa", "olmazsa") for t in tokens):
        return NONE  # "dokuz buçuk ya da on": two candidates
    later = any(t.startswith(("akşam", "ikindi")) or t == "pm" for t in tokens) or (
        any(t.startswith("öğleden") for t in tokens) and "sonra" in tokens
    )
    noon = any(t in ("öğle", "öğlen", "öğleyin") for t in tokens)
    night = any(t.startswith("gece") for t in tokens)
    if clock:
        if hits:
            return NONE  # "9.30 ya da 10": two candidates
        hour, minute = clock
        if hour < 12 and (later or (night and hour >= 6) or (noon and 1 <= hour <= 5)):
            hour += 12
        if "var" in tokens and 0 < minute <= 30:  # "on bire on var" written as "11.10 var" is 10:50;
            # "6:50 var" is the same answer already worked out by the STT
            hour, minute = hour - 1, 60 - minute
        return Parsed("value", (hour % 24, minute))
    if not hits:
        if "gece" in tokens and "yarısı" in tokens:
            return Parsed("value", (0, 0))
        if any(t.startswith("yarım") for t in tokens):  # "yarımda" is half past twelve
            return Parsed("value", (0, 30) if night else (12, 30))
        if noon:
            return Parsed("value", (12, 0))
        return NONE
    relative = _hour_minute_from_relative(tokens, hits)
    if not relative and "çeyrek" in tokens:
        return NONE  # quarter past or to? the direction word was lost
    if relative:
        hour, minute = relative
    else:
        first = hits[0]
        hour = int(first.value)
        minute = 30 if first.value != hour else 0
        if not 0 <= hour <= 24:
            return NONE
        zero = len(hits) > 2 and hits[1].value == 0 and hits[2].first == hits[1].last + 1
        if minute == 0 and zero and hits[1].first == first.last + 1:
            minute = int(hits[2].value)  # "sekiz sıfır beş"
            if minute > 9:
                return NONE
        elif minute == 0 and len(hits) > 1 and hits[1].first == first.last + 1:
            nxt = hits[1].value
            if nxt == hour + 1 and any(t in ("gibi", "civarı", "civarında", "falan") for t in tokens):
                return NONE  # "dokuz on gibi": nine or ten
            if nxt != int(nxt) or not 10 <= nxt <= 59:
                return NONE  # "yedi sekiz gibi": two hours, not 7:08
            minute = int(nxt)
    if hour < 12 and (later or (night and hour >= 6) or (noon and 1 <= hour <= 5)):
        hour += 12
    if night and hour == 12:
        hour = 0
    return Parsed("value", (hour % 24, minute))


def parse_yes_no(
    text: str, yes: frozenset[str] = frozenset(), no: frozenset[str] = frozenset(), question: str = ""
) -> Parsed:
    """True/False. A negation wins: 'doğru değil' is no; 'neden olmasın' is yes.

    yes / no: more words for the question asked ("başlayalım" after "shall we start?").
    question: the bot's question as it was asked. Turkish answers with its verb: "Kargonuz
    ulaştı mı?" "Ulaştı." With it that is a yes, and "ulaşmadı" a no.
    """
    low = tr_lower(text)
    if question:
        plain = parse_yes_no(text, yes, no)
        outright = {"evet", "hayır", "yok", "yo", "tamam", "aynen", *yes, *no} & set(tokenize(low))
        if plain.ok and outright:
            return plain
        echo = echoed_answer(tokenize(tr_lower(question)), tokenize(low))
        if echo is None:
            return plain
        if echo == UNDECIDED or any(t.startswith(DONT_KNOW) for t in tokenize(low)) or UNDECIDED_RE.search(low):
            return NONE
        return Parsed("value", echo)
    if any(p in low for p in YES_PHRASES):
        return Parsed("value", True)
    unsure = UNDECIDED_RE.search(low) is not None
    low = NO_OBJECTION_RE.sub("tamam", UNDECIDED_RE.sub(" ", low))
    tokens = tokenize(low)
    if tokens and set(tokens) in ({"var"}, {"lütfen"}):
        return Parsed("value", True)
    last = None
    plain = False  # an outright yes or no, not only "olur" or a verb
    prev = ""
    for t, following in zip(tokens, [*tokens[1:], ""]):
        asked = following in ("mı", "mi", "mu", "mü", "mıyım", "miyim", "musunuz", "misiniz")
        if asked and t not in yes and t not in no:
            pass  # "doğru mu anladım", "öyle değil mi": a question
        elif t.startswith("değil"):
            if last is True or prev in ("müsait", "uygun", "hazır", "şimdi"):
                last = False
        elif t in NO_WORDS or t in no:
            last, plain = False, plain or t in ("hayır", "yok", "yo")
        elif t in YES_WORDS or t in yes:
            last, plain = True, plain or t in ("evet", "tamam", "aynen")
        elif t.startswith(DONT_KNOW):
            unsure = True
        elif NEGATED_VERB_RE.search(t) and not t.startswith(NOT_A_NO):
            last = False
        elif (t in WEAK_YES or PERMISSION_RE.search(t)) and last is None and "sonra" not in tokens:
            last = True
        elif t in WANT and last is None and len(tokens) <= 3:
            last = True
        prev = t
    if last is None or (unsure and not plain):
        return NONE
    return Parsed("value", last)


def _squeeze(tok: str) -> str:
    """'çaay' -> 'çay', 'kahvee' -> 'kahve': a recognizer stretches a held vowel."""
    return re.sub(r"([aeıioöuü])\1+", r"\1", tok)
