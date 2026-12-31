"""Answers from bookings, banks, clinics and orders: what the readers must do outside the survey."""

import pytest

from turkce_cevap import (
    NONE, Parsed, parse_choice, parse_day_parts, parse_number, parse_score, parse_time, parse_yes_no,
)

PAYMENT = {"nakit": 1, "kart": 2, "havale": 3}

NUMBERS = [
    # from the third answer set
    ("dört yüz beş yüz bin arası", Parsed("range", 400000, 500000)),
    ("yüz bini geçti", NONE),
    ("bin iki yüz seksen lira geldi bu ay çok fazla", Parsed("value", 1280)),
    ("yani on üzerinden yedi diyelim", Parsed("value", 7)),
    ("yedi yüz elli lira", Parsed("value", 750)),
    ("2 milyon 500 bin", Parsed("value", 2500000)),
    ("iki yüz elli bin lira civarı", Parsed("value", 250000)),
    ("on iki bin beş yüz", Parsed("value", 12500)),
    ("üç bin beş yüz elli lira", Parsed("value", 3550)),
    ("149,90", Parsed("value", 149.9)),
    ("2.450,75 TL", Parsed("value", 2450.75)),
    ("1.5 milyon", Parsed("value", 1500000)),
    ("yirmi otuz bin", Parsed("range", 20000, 30000)),
    ("beş altı yüz bin", Parsed("range", 500000, 600000)),
    ("bin iki bin", Parsed("range", 1000, 2000)),
    ("yüz elli iki yüz", Parsed("range", 150, 200)),
    ("üç ile beş arası", Parsed("range", 3, 5)),
    ("iki oda beş kişi", NONE),
    ("bir yetişkin iki çocuk", NONE),
    ("dört kişi yok beş kişi", Parsed("value", 5)),
    ("dört kişiyiz yok bebek gelmiyor", Parsed("value", 4)),
    ("o yüzden üç", Parsed("value", 3)),
    ("yüzde on beş", Parsed("value", 15)),
    ("%20", Parsed("value", 20)),
    ("bir bakayım", NONE),
    ("beşe kadar", NONE),
    ("hiç bilmiyorum", NONE),
    ("bin", Parsed("value", 1000)),
    ("yüz", Parsed("value", 100)),
    ("bin yüz", Parsed("value", 1100)),
    ("yüz bin", Parsed("value", 100000)),
    ("bir milyon iki yüz bin", Parsed("value", 1200000)),
    ("05321234567", NONE),
    ("ikimiz geleceğiz", Parsed("value", 2)),
    ("150 bin", Parsed("value", 150000)),
    ("beş yüzlük", Parsed("value", 500)),
    ("yirmi beş bin yedi yüz", Parsed("value", 25700)),
    ("üç buçuk milyon", Parsed("value", 3500000)),
    ("yarım milyon", Parsed("value", 500000)),
    ("iki buçuk bin", Parsed("value", 2500)),
    ("dört yüz elli beş", Parsed("value", 455)),
    ("on beş yirmi", Parsed("range", 15, 20)),
    ("on beş yirmi bin", Parsed("range", 15000, 20000)),
    ("üç dört yüz", Parsed("range", 300, 400)),
    ("bir iki bin", Parsed("range", 1000, 2000)),
    ("doksan dokuz", Parsed("value", 99)),
    ("dört kişiyiz", Parsed("value", 4)),
    ("iki yetişkin bir çocuk", NONE),
    ("yüz elli bin lira", Parsed("value", 150000)),
    ("1.500 lira", Parsed("value", 1500)),
    ("1500", Parsed("value", 1500)),
    ("iki bin beş yüz", Parsed("value", 2500)),
    ("bir milyon", Parsed("value", 1000000)),
    ("yirmi beş yaşındayım", Parsed("value", 25)),
    ("yaşım otuz iki", Parsed("value", 32)),
    ("bin dokuz yüz doksan iki", Parsed("value", 1992)),
    ("iki tane yeter", Parsed("value", 2)),
    ("bir düzine", Parsed("value", 12)),
    ("yarım kilo", Parsed("value", 0.5)),
    ("iki buçuk milyon", Parsed("value", 2500000)),
    ("3,5", Parsed("value", 3.5)),
    ("kırk elli", Parsed("range", 40, 50)),
    ("beş altı kişi olabiliriz", Parsed("range", 5, 6)),
    ("on kişi", Parsed("value", 10)),
    ("yirmi kadar", Parsed("value", 20)),
    ("sanırım üç", Parsed("value", 3)),
    ("bilmiyorum ki", NONE),
    ("tek", Parsed("value", 1)),
    ("bir tane", Parsed("value", 1)),
    ("üçümüz geliyoruz", Parsed("value", 3)),
    ("ikimiz", Parsed("value", 2)),
    ("altı yedi yüz lira", Parsed("range", 600, 700)),
    ("en az beş", NONE),
    ("dört değil beş", Parsed("value", 5)),
    ("eksi iki", Parsed("value", -2)),
    ("yüzde yirmi", Parsed("value", 20)),
    ("bir şey diyeceğim", NONE),
    ("bir dakika", NONE),
    ("bir saniye bakıyorum", NONE),
    ("bir daha söyler misiniz", NONE),
    ("sıfır beş yüz otuz iki", NONE),
]

TIMES = [
    # from the fourth answer set
    ("gece on ikideki", Parsed("value", (0, 0))),
    ("dün akşam dokuzda yedi", Parsed("value", (21, 0))),
    # from the third answer set
    ("sanırım akşam dokuza yirmi vardı", Parsed("value", (20, 40))),
    ("üç saattir elektrik yok", NONE),
    ("aç geleceğim o yüzden erken olsun sabah 8", Parsed("value", (8, 0))),
    ("üç gün sonra saat beşte", Parsed("value", (5, 0))),
    ("yarın iki kişi saat sekizde", Parsed("value", (8, 0))),
    ("on beş mart saat üçte", Parsed("value", (3, 0))),
    ("beşe on kala", Parsed("value", (4, 50))),
    ("on on iki arası", NONE),
    ("altıdan sonra", NONE),
    ("öğleden sonra ikide", Parsed("value", (14, 0))),
    ("1430", Parsed("value", (14, 30))),
    ("sekiz sıfır beş", Parsed("value", (8, 5))),
    ("dokuz on gibi", NONE),
    ("dokuz on beş", Parsed("value", (9, 15))),
    ("yirmi dakika sonra", NONE),
    ("beşi on dakika geçe", Parsed("value", (5, 10))),
    ("akşam sekiz", Parsed("value", (20, 0))),
    ("on dört saat", NONE),
    ("saat 5 gibi", Parsed("value", (5, 0))),
    ("ayın yirmisinde", NONE),
    ("on bir buçuk", Parsed("value", (11, 30))),
    ("akşam yemekten sonra yedi gibi", Parsed("value", (19, 0))),
    ("5'ten sonra", NONE),
    ("gecenin üçü", Parsed("value", (3, 0))),
    ("on dört sıfır sıfır", Parsed("value", (14, 0))),
    ("yirmi otuz", Parsed("value", (20, 30))),
    ("yarın saat üçte", Parsed("value", (3, 0))),
    ("öğleden sonra dört buçuk", Parsed("value", (16, 30))),
    ("sabah dokuz gibi", Parsed("value", (9, 0))),
    ("on dört otuz", Parsed("value", (14, 30))),
    ("14:30", Parsed("value", (14, 30))),
    ("14.30'da", Parsed("value", (14, 30))),
    ("öğlen on iki", Parsed("value", (12, 0))),
    ("gece on iki", Parsed("value", (0, 0))),
    ("beşi yirmi geçe", Parsed("value", (5, 20))),
    ("sekize on var", Parsed("value", (7, 50))),
    ("salı günü", NONE),
    ("üç gün sonra", NONE),
    ("iki saat sonra", NONE),
    ("akşam altı yedi arası", NONE),
    ("saat on", Parsed("value", (10, 0))),
    ("fark etmez", NONE),
    ("yarım saat sürer", NONE),
    ("sabahın yedisinde", Parsed("value", (7, 0))),
    ("on yedi elli", Parsed("value", (17, 50))),
    ("sıfır sekiz otuz", Parsed("value", (8, 30))),
]

YES_NO = [
    # from the third answer set
    ("tabii sorun değil", Parsed("value", True)),
    ("yok içeride olsun hava soğuk", Parsed("value", False)),
    ("önce bir operatörle görüşmek istiyorum", NONE),
    ("sorun yok", Parsed("value", True)),
    ("gerek yok teşekkürler", Parsed("value", False)),
    ("bence sakıncası yok", Parsed("value", True)),
    ("istemiyoruz", Parsed("value", False)),
    ("almayayım", Parsed("value", False)),
    ("arayabilirsiniz", Parsed("value", True)),
    ("fikrim yok", NONE),
    ("anlamadım", NONE),
    ("hatırlamıyorum", NONE),
    ("doğru mu", NONE),
    ("evet doğru", Parsed("value", True)),
    ("evet bilmiyorum ama olsun", Parsed("value", True)),
    ("öyle değil mi", NONE),
    ("beni aramayın", Parsed("value", False)),
    ("düşünmem lazım", NONE),
    ("bir sorum var", NONE),
    ("göndermeyin", Parsed("value", False)),
    ("yapmıyorum", Parsed("value", False)),
    ("evet lütfen", Parsed("value", True)),
    ("yok teşekkürler", Parsed("value", False)),
    ("tabii ki", Parsed("value", True)),
    ("aynen öyle", Parsed("value", True)),
    ("yani olabilir", Parsed("value", True)),
    ("hiç sanmıyorum", Parsed("value", False)),
    ("şu an müsait değilim", Parsed("value", False)),
    ("neden", NONE),
    ("evet ama önce bir şey soracağım", Parsed("value", True)),
    ("hayır doğru", Parsed("value", True)),
    ("emin değilim", NONE),
    ("bilmiyorum", NONE),
    ("olmaz mı", Parsed("value", True)),
    ("istiyorum", Parsed("value", True)),
    ("kabul ediyorum", Parsed("value", True)),
    ("iptal edin", NONE),
    ("gerek yok", Parsed("value", False)),
    ("sıkıntı yok", Parsed("value", True)),
    ("yok yok doğru", Parsed("value", True)),
    ("evet değil", Parsed("value", False)),
    ("he he", Parsed("value", True)),
    ("cık", Parsed("value", False)),
    ("yanlış değil", Parsed("value", True)),
    ("hı hı", Parsed("value", True)),
    ("tamamdır", Parsed("value", True)),
]

SCORES = [
    ("sekiz buçuk", NONE),
    ("on üzerinden yedi", Parsed("value", 7)),
    ("yedi sekiz", NONE),
    ("tam puan", Parsed("value", 10)),
    ("on bir", NONE),
    ("onu geçmez", Parsed("ambiguous", 10)),
    ("dokuz nokta beş", NONE),
    ("sıfır", Parsed("value", 0)),
    ("10/10", Parsed("value", 10)),
    ("beş yıldız", Parsed("value", 5)),
]

CHOICES = [
]


# "bir de" is "also", and what a recognizer writes for "birde" (at one): chirp_3 wrote "Öğlen bir de,"
ALSO = [
    ("bir de sekizde", (8, 0)),
    ("bir de akşam sekizde", (20, 0)),
    ("Bir de 14:45", (14, 45)),
    ("birde sekizde içerim", (8, 0)),
    ("akşam sekizde bir de", (20, 0)),
    ("sekiz bir de", (8, 0)),
    ("bir de şey", None),
    ("Bir de şunu soracaktım.", None),
    ("bir de kahve", None),
    ("sekizde bir de onda", None),  # two times
    ("sabah sekizde bir de akşam", None),
    ("öğlen bir de akşam sekizde", None),
    # still one o'clock
    ("bir de", (1, 0)),
    ("birde", (1, 0)),
    ("saat bir de", (1, 0)),
    ("Öğlen bir de,", (13, 0)),
    ("öğlen bir de içerim", (13, 0)),
    ("öğleden sonra bir de", (13, 0)),
    ("öğle tatilinde bir de", (13, 0)),
    ("öğlen on ikide bir de", (12, 0)),
    ("Gece yarısından sonra bir de...", (1, 0)),
    ("akşam yemeğinden önce, öğlen birde", (13, 0)),
    ("genelde bir de içerim", (1, 0)),
    ("bir de içiyorum", (1, 0)),
    ("birde iki kişi", (1, 0)),
    ("yarın birde arayın", (1, 0)),
    ("on bir de", (11, 0)),
    ("gece on bir de içerim", (23, 0)),
]
ALSO_PARTS = [
    ("sabah bir de akşam", ["sabah", "akşam"]),
    ("bir de akşam", ["akşam"]),
    ("Sabah içerim, bir de öğlen.", ["sabah", "öğle"]),
    ("akşam bir de", ["akşam"]),
    ("öğlen bir de", None),  # a clock time
    ("gece birde", None),
]


@pytest.mark.parametrize("said,expected", NUMBERS)
def test_numbers(said, expected):
    assert parse_number(said) == expected


@pytest.mark.parametrize("said,expected", TIMES)
def test_times(said, expected):
    assert parse_time(said) == expected


@pytest.mark.parametrize("said,expected", ALSO)
def test_also_is_not_one_oclock(said, expected):
    assert parse_time(said) == (Parsed("value", expected) if expected else NONE)


@pytest.mark.parametrize("said,expected", ALSO_PARTS)
def test_also_between_parts_of_the_day(said, expected):
    assert parse_day_parts(said) == (Parsed("value", expected) if expected else NONE)


@pytest.mark.parametrize("said,expected", YES_NO)
def test_yes_no(said, expected):
    assert parse_yes_no(said) == expected


@pytest.mark.parametrize("said,expected", SCORES)
def test_scores(said, expected):
    assert parse_score(said) == expected


@pytest.mark.parametrize("said,expected", CHOICES)
def test_choices(said, expected):
    assert parse_choice(said, PAYMENT, 3) == expected
