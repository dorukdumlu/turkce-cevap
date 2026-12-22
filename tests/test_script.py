"""Every sentence the agent can say must reach the TTS with nothing left to read as a symbol.

turkce-normalize is the safety net in the pipeline; these tests check the agent never needs it:
the normalizer must leave each line unchanged.
"""

import re

import pytest
from turkce_normalize import normalize

from survey import script
from survey.numbers import amount_words, clock_words, locative, ordinal, to_words

LEFTOVER = re.compile(r"[0-9/%]|\w[.,]\w")


def every_sentence() -> list[str]:
    out = script.every_sentence()
    halves = [x / 2 for x in range(0, 41)]
    out += [script.count_ack(v)[0] for v in halves]
    out += [script.day_parts_ack(list(c))[0] for c in (("sabah",), ("öğle",), ("sabah", "akşam"),
                                                       ("sabah", "öğle", "gece"))]
    out += [script.score_ack(s)[0] for s in range(11)]
    out += [script.time_confirm(h, m)[0] for h in range(24) for m in range(60)]
    return out


SENTENCES = every_sentence()


def test_sentence_count():
    assert len(SENTENCES) > 1500


@pytest.mark.parametrize("text", SENTENCES)
def test_nothing_left_to_normalize(text):
    assert not LEFTOVER.search(text), text
    # The normalizer drops suffix apostrophes ("Doruk'un" -> "Dorukun"); that does not change the reading.
    assert normalize(text) == text.replace("'", "")


@pytest.mark.parametrize(
    "n,words",
    [(0, "sıfır"), (10, "on"), (14, "on dört"), (45, "kırk beş"), (100, "yüz"), (1000, "bin"),
     (2450, "iki bin dört yüz elli")],
)
def test_to_words(n, words):
    assert to_words(n) == words


@pytest.mark.parametrize(
    "n,words", [(1, "birinci"), (2, "ikinci"), (3, "üçüncü"), (4, "dördüncü"), (6, "altıncı"),
                (9, "dokuzuncu"), (10, "onuncu"), (20, "yirminci"), (40, "kırkıncı")],
)
def test_ordinal(n, words):
    assert ordinal(n) == words


@pytest.mark.parametrize(
    "h,m,said",
    [(14, 45, "on dört kırk beşte"), (8, 30, "sekiz otuzda"), (9, 0, "dokuzda"), (12, 0, "on ikide"),
     (15, 0, "on beşte"), (7, 0, "yedide"), (0, 0, "sıfırda"), (6, 0, "altıda"), (8, 5, "sekiz sıfır beşte"),
     (4, 0, "dörtte"), (10, 0, "onda"), (20, 40, "yirmi kırkta"), (3, 0, "üçte")],
)
def test_clock_locative(h, m, said):
    assert locative(clock_words(h, m)) == said


@pytest.mark.parametrize("x,said", [(1.5, "bir buçuk"), (0.5, "yarım"), (2, "iki"), (10.5, "on buçuk")])
def test_amount(x, said):
    assert amount_words(x) == said


def test_trap_lines_as_the_page_shows_them():
    assert script.score_question(3)[0] == "Bitki çayına sıfırdan ona kaç puan verirsiniz?"
    assert script.time_confirm(14, 45)[0] == "Genelde öğleden sonra iki kırk beşte, doğru mu?"
    assert script.count_ack(1.5)[0] == "Günde bir buçuk bardak."
