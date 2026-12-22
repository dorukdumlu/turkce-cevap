"""turkce_cevap used on its own, with other questions than the survey's."""

from turkce_cevap import NONE, Parsed, parse_choice, parse_number, parse_score, parse_time, parse_yes_no


def test_number_without_a_question_specific_word_list():
    assert parse_number("on beş") == Parsed("value", 15)
    assert parse_number("iki üç tane") == Parsed("range", 2, 3)
    assert parse_number("dört yok yok beş") == Parsed("value", 5)
    assert parse_number("bir buçuk") == Parsed("value", 1.5)
    assert parse_number("onu alırım").kind == "ambiguous"
    assert parse_number("içmem") == NONE  # only the survey knows this is zero cups
    assert parse_number("haftada üç") == Parsed("value", 3)  # and that a week is the wrong unit


def test_number_with_the_words_of_another_question():
    kids = dict(zero_stems=("yok", "çocuğum yok"), reject_stems=("torun",))
    assert parse_number("yok", **kids) == Parsed("value", 0)
    assert parse_number("iki torunum var", **kids) == NONE
    assert parse_number("üç çocuğum var", **kids) == Parsed("value", 3)


def test_score_on_another_scale():
    assert parse_score("beş", 1, 5) == Parsed("value", 5)
    assert parse_score("tam puan", 1, 5) == Parsed("value", 5)
    assert parse_score("altı", 1, 5) == NONE
    assert parse_score("sıfır", 1, 5) == NONE
    assert parse_score("onu veririm", 1, 5) == NONE  # ten is not on the scale: nothing to ask about
    assert parse_score("onu veririm").kind == "ambiguous"


def test_choice_among_other_options():
    banks = {"vadesiz": 1, "vadeli": 2, "kredi": 3, "kart": 3}
    assert parse_choice("vadeli hesap", banks, 3) == Parsed("value", 2)
    assert parse_choice("sonuncusu", banks, 3) == Parsed("value", 3)
    assert parse_choice("ikincisi", banks, 3) == Parsed("value", 2)
    assert parse_choice("dördüncü", banks, 3) == NONE
    assert parse_choice("üç", banks, 3) == Parsed("value", 3)
    assert parse_choice("vadeli değil kredi kartı", banks, 3) == Parsed("value", 3)
    assert parse_choice("altıncısı", {}, 7) == Parsed("value", 6)


def test_yes_no_plain_and_with_the_question_s_own_words():
    assert parse_yes_no("evet") == Parsed("value", True)
    assert parse_yes_no("doğru değil") == Parsed("value", False)
    assert parse_yes_no("başlayalım") == NONE
    assert parse_yes_no("başlayalım", yes=frozenset({"başlayalım"})) == Parsed("value", True)
    assert parse_yes_no("sonra", no=frozenset({"sonra"})) == Parsed("value", False)


def test_time():
    assert parse_time("akşam sekiz buçuk") == Parsed("value", (20, 30))
    assert parse_time("dörde çeyrek var") == Parsed("value", (3, 45))
    assert parse_time("Akşam 11.10 var.") == Parsed("value", (22, 50))
