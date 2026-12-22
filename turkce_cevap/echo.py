"""Yes and no said with the question's own verb.

"Kargonuz ulaştı mı?" is answered "ulaştı" or "ulaşmadı" more readily than with "evet" or "hayır".
The verb is taken from the question (the word before "mı"), its suffixes are cut off, and the
answer is searched for a finite form of the same verb. The form says which it is: -ma/-me is a no.
Suffixes are matched whole, so "gelirsem" (if I come) and "gelmek" (to come) are neither.
"""

import re

from .numbers import TENS, UNITS

_PERSON = r"(?:y?[ıiuü]m|y?[ıiuü]z|k|n[ıiuü]z|s[ıiuü]n(?:[ıiuü]z)?|l[ae]r|m)?"
_COPULA = r"(?:y?[dt][ıiuü](?:m|k|n[ıiuü]z|l[ae]r)?|d[ıiuü]r)?"
_CAN = r"(?:y?[ae]bil)?"
_PAST = rf"(?:[dt][ıiuü]|m[ıiuü]ş){_PERSON}{_COPULA}"
_FUTURE = rf"y?[ae]c[ae][kğ]{_PERSON}{_COPULA}"
_NOW = rf"[ıiuü]?yor{_PERSON}{_COPULA}"
_WISH = r"(?:y?[ae]l[ıi]m|y?[ae]y[ıi]m|s[ıiuü]n(?:l[ae]r)?|y?[ıiuü]n(?:[ıiuü]z)?)"
_YES = re.compile(
    rf"{_CAN}(?:(?P<past>{_PAST})|(?P<now>{_NOW})|(?P<future>{_FUTURE}|[ıiuüae]?r{_PERSON}{_COPULA}|{_WISH}"
    rf"|m[ae]l[ıi]{_PERSON}))"
)
_NO = re.compile(
    rf"(?:y?[ae])?(?:(?P<past>m[ae]{_PAST})|(?P<now>m{_NOW})|(?P<future>m[ae](?:{_FUTURE}"
    rf"|z(?:s[ıi]n(?:[ıi]z)?|l[ae]r)?{_COPULA}|m|y[ıi]z|{_WISH})))"
)
_ASKING = re.compile(r"m[ıiuü](?:s[ıiuü]n(?:[ıiuü]z)?|y[ıiuü][mz]|yd[ıiuü]\w*)?")
_NOMINAL = r"(?:y?[ıiuü]m|y?[ıiuü]z|d[ıiuü]r|yd[ıiuü](?:m|k)?)?"
# "çalışıyordu", "alacaktım": it was so then, which says nothing about now
_WAS = re.compile(r"(?:yor|[ae]c[ae]k|[ae]?r|z)[dt][ıiuü](?:m|k|n[ıiuü]z|l[ae]r)?$")
_IMPERATIVE = re.compile(r"y?[ıiuü]n(?:[ıiuü]z)?")
_VOWELS = "aeıioöuü"
_SOFT = {"t": "[td]", "d": "[td]", "k": "[kğ]", "ğ": "[kğ]", "p": "[pb]", "b": "[pb]", "ç": "[çc]", "c": "[çc]"}
_NUMBERS = frozenset([*TENS, *UNITS])  # "altı" is also al-tı
_QUESTION_WORDS = ("nereye", "nerede", "nereden", "nasıl", "hangi", "niye", "neden", "kime", "kaça")
_NOT_ECHOES = ("sorum", "sorunum")


def _pattern(stem: str) -> str:
    """The stem with its last consonant softened or not ("git": "gidiyorum"), without its last vowel."""
    if stem[-1] in _VOWELS:
        stem = stem[:-1]
    return re.escape(stem[:-1]) + _SOFT.get(stem[-1], re.escape(stem[-1]))


def _verb(word: str) -> tuple[str, str] | None:
    """(stem, tense) of a finite verb: 'ulaştı' -> ('ulaş', 'past'). The shortest stem that fits."""
    for cut in range(2, len(word)):
        if not any(v in word[:cut] for v in _VOWELS):
            continue
        for form in (_NO, _YES):
            m = form.fullmatch(word, cut)
            # "emin misiniz" is not a verb, and "girdiniz" is gir-, not gi-r-diniz
            if m and not _IMPERATIVE.fullmatch(word, cut) and not (m.lastgroup == "future" and _WAS.search(word)):
                return word[:cut], m.lastgroup or ""
    return None


def _question_verbs(question: list[str]) -> tuple[list[tuple[str, str]], str, str]:
    """The verbs an answer may repeat, the word before "mı" when that is not a verb, and the word
    before the verb."""
    at = next((k for k in range(len(question) - 1, 0, -1) if _ASKING.fullmatch(question[k])), None)
    if at is None:
        return [], "", ""
    word = question[at - 1]
    verbs = []
    predicate = ""
    if word in ("var", "yok", "değil"):
        predicate = word
    else:
        verb = _verb(word)
        if verb:
            verbs.append(verb)
        else:
            predicate = word
            if at + 1 < len(question):  # "siz mi yaptınız"
                after = _verb(question[at + 1])
                if after:
                    verbs.append(after)
    if at >= 2 and question[at - 2].endswith(("mak", "mek")):  # "yenilemek ister misiniz"
        verbs.append((question[at - 2][:-3], "future"))
    elif at >= 2:  # "silmemi onaylıyor musunuz", "aramamızı ister misiniz"
        noun = re.fullmatch(r"(.{2,})m[ae](?:m[ıi]|m[ıi]z[ıi])", question[at - 2])
        if noun:
            verbs.append((noun[1], "future"))
    for stem, tense in list(verbs):  # "ödendi mi": "ödedim", "yapıldı mı": "yaptım"
        active = re.sub(r"(?:[ıiuü]?[ln])$", "", stem)
        if active != stem and len(active) > 2:
            verbs.append((active, tense))
    return verbs, predicate, question[at - 2] if at >= 2 else ""


def _is_place(word: str) -> bool:
    return len(word) > 4 and re.search(r"[dt][ea]$", word) is not None


UNDECIDED = "undecided"


def echoed_answer(question: list[str], answer: list[str]) -> bool | str | None:
    """True or False when the answer repeats the question's verb or predicate, None when it does not,
    UNDECIDED when it repeats it about something else ("bahçede olsun mu?" "içeride olsun")."""
    verbs, predicate, before = _question_verbs(question)
    if any(t.startswith(_QUESTION_WORDS) for t in answer):
        return UNDECIDED  # "nereye göndereceğim": a question back
    said: bool | str | None = None
    for k, tok in enumerate(answer):
        following = answer[k + 1] if k + 1 < len(answer) else ""
        previous = answer[k - 1] if k else ""
        if _ASKING.fullmatch(following) or following in ("musunuz", "misiniz"):
            continue  # a question back
        if tok in _NUMBERS:
            continue
        if predicate == "var":
            if tok == "var" and previous not in _NOT_ECHOES:
                said = True
            continue
        if predicate and predicate not in ("yok", "değil"):
            # "yanınızda mı": "yanımda"
            mine = re.sub(r"(?<=.)[ıiuü]n[ıiuü]z", "[ıiuü](?:m|n[ıiuü]z)", predicate[:-1]) + _SOFT.get(predicate[-1], predicate[-1])
            if re.fullmatch(mine + _NOMINAL, tok):
                said = not following.startswith("değil")
        if tok.startswith("değilim") and predicate and k == 0:
            said = False  # "velisi siz misiniz?" "değilim, teyzesiyim"
        for stem, tense in verbs:
            found = _form(stem, tok)
            if found is None:
                continue
            value, answered = found
            if (tense == "past") != (answered == "past") and "now" not in (tense, answered):
                continue  # "geldiniz mi?" "ilk defa geleceğim": another tense is another matter
            if tense == "now" and re.search(r"[ae]c[ae][kğ]", tok):
                continue  # "gidiyor mu?" "seneye gidecek"
            if tense != "past" and _WAS.search(tok):
                continue
            if value and _is_place(before) and _is_place(previous) and previous[:3] != before[:3]:
                said = UNDECIDED
            elif predicate == "siz" and not re.search(r"[mk]$", tok):
                said = UNDECIDED  # "siz mi yaptınız?" "eşim yaptı"
            elif value and predicate not in ("", "siz") and not any(t.startswith(predicate) for t in answer):
                said = UNDECIDED  # "nakit mi ödeyeceksiniz?" "kartla ödeyeceğim"
            else:
                said = value
            break
    return said


def _form(stem: str, tok: str) -> tuple[bool, str] | None:
    """(yes or no, tense) when the token is a finite form of the verb."""
    head = re.match(_pattern(stem), tok)
    if head is None:
        return None
    starts = [head.end()]
    if tok[head.end() : head.end() + 1] in tuple("aeıiuü"):  # "bekler" gives "bekl": "bekle-yemem"
        starts.append(head.end() + 1)
    for form, value in ((_NO, False), (_YES, True)):
        for start in starts:
            m = form.fullmatch(tok, start)
            if m:
                return value, m.lastgroup or ""
    return None
