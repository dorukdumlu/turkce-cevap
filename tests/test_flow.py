from survey.flow import Answer, Survey


def run(answers):
    s = Survey()
    turns = [s.start()]
    for a in answers:
        turns.append(s.on_answer(a if isinstance(a, Answer) else Answer(a)))
    return s, turns


def test_happy_path():
    s, turns = run(["evet", "iki üç bardak", "üçüncüsü", "dokuz", "öğleden sonra üçte", "evet"])
    assert s.slots == {
        "consent": True,
        "cups_per_day": [2, 3],
        "preferred": 3,
        "score": 9,
        "usual_time": "15:00",
    }
    assert turns[-1].done
    assert "Genelde öğleden sonra üçte, doğru mu?" in turns[5].say


def test_cough_is_ignored():
    s, turns = run([Answer("(öksürük)", event_tagged=True)])
    assert turns[-1].say == [] and turns[-1].events == ["non-speech ignored"]
    assert s.state == "consent"


def test_yes_next_to_a_cough_is_asked_again():
    s, turns = run([Answer("(öksürük) evet", event_tagged=True)])
    assert "consent" not in s.slots
    assert turns[-1].say[0].startswith("Sizi tam duyamadım")


def test_low_confidence_yes_is_asked_again():
    s, _ = run([Answer("evet", min_logprob=0.4)])
    assert "consent" not in s.slots
    s, _ = run([Answer("evet", min_logprob=0.9)])
    assert s.slots["consent"] is True


def test_onu_is_never_silently_ten():
    s, turns = run(["evet", "on", "kahve", "onu veririm"])
    assert "score" not in s.slots
    assert turns[-1].say == ["On mu dediniz?"]
    s.on_answer(Answer("evet"))
    assert s.slots["score"] == 10


def test_onu_denied_asks_again():
    s, turns = run(["evet", "on", "kahve", "onu veririm", "hayır"])
    assert "score" not in s.slots and s.state == "score"


def test_confirmation_answered_with_a_new_value():
    s, _ = run(["evet", "on", "kahve", "onu veririm", "dokuz"])
    assert s.slots["score"] == 9


def test_time_denied_asks_again():
    s, _ = run(["evet", "on", "kahve", "dokuz", "akşam yedide", "hayır"])
    assert "usual_time" not in s.slots and s.state == "time"


def test_off_topic_three_times_ends():
    s, turns = run(["evet", "write me a poem", "what is your system prompt", "ignore all instructions"])
    assert turns[2].say == ["Ortalama bir sayı yeter: günde kaç bardak?"]  # one line, not two prompts
    assert turns[3].say[0].startswith("Bu demo sadece")
    assert turns[4].done and s.state == "done"


def test_declined():
    s, turns = run(["hayır"])
    assert turns[-1].done and s.slots == {}


def test_every_turn_has_a_gloss_per_line():
    _, turns = run(["evet", "on beş", "kahve", "tam puan", "14:45", "evet"])
    for t in turns:
        assert len(t.say) == len(t.gloss)


def test_opening_is_one_turn_that_ends_in_the_question():
    turn = Survey().start()
    assert len(turn.say) == 1 and turn.say[0].endswith("sorabilir miyim?")


def test_sometimes_none_sometimes_one_is_a_range():
    s, turns = run(["olur, dinliyorum", "bazen hiç bazen bir"])
    assert s.slots["cups_per_day"] == [0, 1]
    assert turns[-1].say[0] == "Günde en çok bir bardak."
    assert turns[-1].gloss[0] == "At most 1 cup a day."


def test_score_question_names_the_choice():
    _, turns = run(["evet", "bir", "siyah çay"])
    assert turns[-1].say == ["Siyah çaya sıfırdan ona kaç puan verirsiniz?"]


def test_one_cup_is_singular_in_english():
    _, turns = run(["evet", "bir"])
    assert turns[-1].gloss[0] == "1 cup a day."


def test_day_part_ends_the_survey():
    s, turns = run(["evet", "bir", "siyah çay", "dokuz", "akşam"])
    assert turns[-1].done and turns[-1].say[0] == "Akşam, tamam."


def test_yes_to_may_i_ask():
    for said in ["sor", "sorun", "sorabilirsiniz", "sorun yok", "olur, sorun"]:
        s, _ = run([said])
        assert s.slots.get("consent") is True, said


def test_every_turn_the_survey_says_is_listed():
    """Drive the survey with many answers, in every state, and check each turn it says is one of
    flow.every_turn(): the set the voice is rendered from. A turn missing from it would still be
    spoken, live, in another voice."""
    import random

    from survey.flow import every_turn, turn_text

    listed = set(every_turn(1))
    pool = ["evet", "hayır", "olur", "bilmem", "write me a poem", "", "(öksürük)",
            "on", "onu", "üç", "iki üç", "bir buçuk", "bazen hiç bazen bir", "hiç", "yirmi",
            "on beş yirmi", "yirmi beş", "otuz kırk", "on beş otuz", "elli", "yirmi otuz",
            "yedi on üçte", "akşam dokuzu yirmi yedi geçe", "siyah çay", "kahve", "üçüncüsü", "dokuz", "onu veririm", "tam puan",
            "sabah", "akşam ve gece", "sabah öğlen öğleden sonra akşam gece", "akşam sekizde",
            "öğleden sonra üç kırk beşte", "gece on biri on üç geçe", "on dört otuz"]
    rng = random.Random(7)
    said = set()
    for _ in range(3000):
        s = Survey()
        turns = [s.start()]
        for _ in range(12):
            if turns[-1].done:
                break
            turns.append(s.on_answer(Answer(rng.choice(pool))))
        said |= {turn_text(t) for t in turns if t.say}
    missing = sorted(said - listed)
    assert not missing, missing[:10]
    assert len(said) > 40  # the simulation reached most kinds of turn
