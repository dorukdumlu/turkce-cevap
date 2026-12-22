import pytest

from survey.parse import (
    parse_day_parts,
    Parsed, parse_count, parse_drink, parse_item, parse_score, parse_time, parse_yes_no, tr_lower,
)


def test_turkish_lowercase():
    assert tr_lower("IŞIK") == "ışık"
    assert tr_lower("İKİ") == "iki"


@pytest.mark.parametrize(
    "said,expected",
    [
        ("on", Parsed("value", 10)),
        ("on beş", Parsed("value", 15)),
        ("Günde on beş bardak", Parsed("value", 15)),
        ("yirmi üç", Parsed("value", 23)),
        ("bir bardak", Parsed("value", 1)),
        ("bir buçuk", Parsed("value", 1.5)),
        ("yarım bardak", Parsed("value", 0.5)),
        ("iki üç bardak", Parsed("range", 2, 3)),
        ("2-3", Parsed("range", 2, 3)),
        ("4", Parsed("value", 4)),
        ("hiç", Parsed("value", 0)),
        ("hiç içmiyorum", Parsed("value", 0)),
        ("hiç, yok yok dört", Parsed("value", 4)),
        ("bazen hiç bazen bir", Parsed("range", 0, 1)),
        ("onu bilmiyorum", Parsed("none")),
        ("ona bakarız", Parsed("ambiguous", 10)),
        ("bilmiyorum", Parsed("none")),
        ("onaylıyorum", Parsed("none")),
        ("biraz", Parsed("none")),
    ],
)
def test_count(said, expected):
    assert parse_count(said) == expected


@pytest.mark.parametrize(
    "said,expected",
    [
        ("dokuz", Parsed("value", 9)),
        ("on", Parsed("value", 10)),
        ("ON", Parsed("value", 10)),
        ("tam puan", Parsed("value", 10)),
        ("sıfır", Parsed("value", 0)),
        ("yedi puan veririm", Parsed("value", 7)),
        ("onu veririm", Parsed("ambiguous", 10)),
        ("Onu veririm.", Parsed("ambiguous", 10)),
        ("on bir", Parsed("none")),
        ("yedi sekiz", Parsed("none")),
        ("bilmem", Parsed("none")),
    ],
)
def test_score(said, expected):
    assert parse_score(said) == expected


@pytest.mark.parametrize(
    "said,item",
    [
        ("üçüncüsü", 3), ("üçüncü", 3), ("sonuncusu", 4), ("sonuncu", 4), ("son", 4),
        ("ilki", 1), ("birincisi", 1), ("dördüncüyü", 4), ("bitki çayı", 3), ("kahve", 4),
        ("yeşil çay", 2), ("siyah", 1), ("üç", 3), ("iki", 2),
    ],
)
def test_item(said, item):
    assert parse_item(said) == Parsed("value", item)


@pytest.mark.parametrize("said", ["bilmiyorum", "sonra söylerim", "siyah ya da yeşil", "beş"])
def test_item_none(said):
    assert parse_item(said) == Parsed("none")


@pytest.mark.parametrize(
    "said,hm",
    [
        ("öğleden sonra üçte", (15, 0)),
        ("on dört kırk beşte", (14, 45)),
        ("saat on dört kırk beş", (14, 45)),
        ("sabah dokuz buçukta", (9, 30)),
        ("sabah dokuzda", (9, 0)),
        ("akşam yedide", (19, 0)),
        ("akşamları sekiz gibi", (20, 0)),
        ("gece on birde", (23, 0)),
        ("saat onda", (10, 0)),
        ("14:45", (14, 45)),
        ("14.45'te", (14, 45)),
        ("öğlen", (12, 0)),
        ("iki buçukta", (2, 30)),
    ],
)
def test_time(said, hm):
    assert parse_time(said) == Parsed("value", hm)


@pytest.mark.parametrize("said", ["bilmiyorum", "kahvaltıda", "sabah"])
def test_time_none(said):
    assert parse_time(said) == Parsed("none")


@pytest.mark.parametrize(
    "said,yes",
    [
        ("evet", True), ("Evet, başlayalım", True), ("hı hı", True), ("tamam", True), ("olur", True),
        ("hayır", False), ("doğru değil", False), ("yok", False), ("istemiyorum", False),
    ],
)
def test_yes_no(said, yes):
    assert parse_yes_no(said) == Parsed("value", yes)


def test_yes_no_none():
    assert parse_yes_no("bilmiyorum") == Parsed("none")


@pytest.mark.parametrize(
    "said,drink",
    [("çay", "çay"), ("Kahve", "kahve"), ("kahveyi", "kahve"), ("ikisi de", "ikisi"),
     ("hiçbiri", "hiçbiri")],
)
def test_drink(said, drink):
    assert parse_drink(said) == Parsed("value", drink)


def test_drink_none():
    assert parse_drink("kahve değil çay") == Parsed("value", "çay")


@pytest.mark.parametrize(
    "said,reader,expected",
    [
        ("ona dokuz veririm", parse_score, Parsed("value", 9)),
        ("ona yakın bir şey", parse_score, Parsed("ambiguous", 10)),
        ("onun gibi bir şey", parse_count, Parsed("ambiguous", 10)),
        ("on üzerinden dokuz", parse_score, Parsed("value", 9)),
        ("dört yok yok beş", parse_count, Parsed("value", 5)),
        ("bir iki bardak, yok aslında üç", parse_count, Parsed("value", 3)),
        ("bir bardak bile içmem", parse_count, Parsed("value", 0)),
        ("ikiden fazla", parse_count, Parsed("none")),
        ("ne kadar uzun bir soru", parse_item, Parsed("none")),
        ("ıhlamur", parse_item, Parsed("value", 3)),
        ("sabah yedi sekiz gibi", parse_time, Parsed("none")),
        ("öğlen birde", parse_time, Parsed("value", (13, 0))),
        ("üçü çeyrek geçe", parse_time, Parsed("value", (3, 15))),
        ("ikisini de içmem", parse_drink, Parsed("value", "hiçbiri")),
        ("hem çay hem kahve", parse_drink, Parsed("value", "ikisi")),
    ],
)
def test_found_by_the_dev_set(said, reader, expected):
    assert reader(said) == expected


@pytest.mark.parametrize(
    "said,reader,expected",
    [
        # from the first microphone test, 2026-12-17 (local Whisper transcripts)
        ("İkisini de geçmem.", parse_drink, Parsed("value", "hiçbiri")),
        ("bu akşam sekize çeyrek orken falan", parse_time, Parsed("none")),
        ("akşam sekize çeyrek var", parse_time, Parsed("value", (19, 45))),
        ("ikisini de severim", parse_drink, Parsed("value", "ikisi")),
    ],
)
def test_found_by_the_microphone_test(said, reader, expected):
    assert reader(said) == expected


@pytest.mark.parametrize(
    "said,expected",
    [
        # from the second microphone test, 2026-12-17
        ("Sabah, öğlen.", Parsed("value", ["sabah", "öğle"])),
        ("Ya saat olarak bilmiyorum ama sabah uyanınca içerim.", Parsed("value", ["sabah"])),
        ("akşam yemekten sonra", Parsed("value", ["akşam"])),
        ("öğleden sonra genelde", Parsed("value", ["öğleden sonra"])),
        ("gece yatmadan önce", Parsed("value", ["gece"])),
        ("akşam sekizde", Parsed("none")),
        ("bilmiyorum", Parsed("none")),
    ],
)
def test_day_parts(said, expected):
    assert parse_day_parts(said) == expected


def test_sometimes_none_is_not_zero():
    assert parse_count("Bazen hiç içmiyorum.") == Parsed("none")
    assert parse_count("hiç içmiyorum") == Parsed("value", 0)


@pytest.mark.parametrize(
    "said,reader,expected",
    [
        # what Whisper writes for spoken answers (bench/, synthetic voices): digits, not words
        ("Akşam 6.30", parse_time, Parsed("value", (18, 30))),
        ("Valla sabah kalkar kalkmaz 7 buçuk gibi.", parse_time, Parsed("value", (7, 30))),
        ("Hava 9.30 ya da 10.00", parse_time, Parsed("none")),
        ("Haftada 2-3", parse_count, Parsed("none")),
        ("2-3 belki 4.", parse_count, Parsed("range", 2, 4)),
        ("2-3 bardak", parse_count, Parsed("range", 2, 3)),
    ],
)
def test_digits_from_stt(said, reader, expected):
    assert reader(said) == expected


def test_stt_writes_a_clock_for_the_words():
    assert parse_time("Akşam 11.10 var.") == Parsed("value", (22, 50))
    assert parse_time("Sabah 7:10 var.") == Parsed("value", (6, 50))
    assert parse_time("Akşam 6.30") == Parsed("value", (18, 30))
    assert parse_time("Sabah 6:50 var.") == Parsed("value", (6, 50))
