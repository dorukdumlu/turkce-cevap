"""The survey as a state machine, with no audio, network or model in it.

A voice pipeline turns each finished user turn into an Answer and speaks what the
returned Turn says. Everything the page shows (slots, events) comes from the Turn too.
"""

import re
from dataclasses import dataclass, field

from . import parse, script

TAG_RE = re.compile(r"[\(\[][^\)\]]*[\)\]]")
MIN_YES_LOGPROB = 0.7  # tr-tts-norm-bench: ElevenLabs logprob >= 0.7 kept 19/19 real yeses


@dataclass
class Answer:
    """One finished user turn.

    event_tagged: the STT tagged a non-speech sound in it ("(öksürük)"), batch Scribe only.
    min_logprob: the lowest word logprob, as a probability, when the STT gives one (realtime).
    """

    text: str
    event_tagged: bool = False
    min_logprob: float | None = None


@dataclass
class Turn:
    say: list[str] = field(default_factory=list)
    gloss: list[str] = field(default_factory=list)
    slots: dict = field(default_factory=dict)
    events: list[str] = field(default_factory=list)
    done: bool = False

    def add(self, pair: tuple[str, str]) -> None:
        self.say.append(pair[0])
        self.gloss.append(pair[1])

    def add_line(self, key: str) -> None:
        self.add(script.LINES[key])


class Survey:
    def __init__(self) -> None:
        self.state = "consent"
        self.slots: dict = {}
        self.misses = 0
        self.pending: tuple | None = None  # (slot, value, ack pair, next state, state to re-ask)

    def start(self) -> Turn:
        turn = Turn()
        turn.add_line("open")
        return turn

    def time_up(self) -> Turn:
        self.state = "done"
        turn = Turn(done=True, events=["time cap reached"])
        turn.add_line("time_up")
        return turn

    def on_answer(self, answer: Answer) -> Turn:
        if self.state == "done":
            return Turn(done=True)
        words = TAG_RE.sub(" ", answer.text).strip()
        if not words:
            return Turn(events=["non-speech ignored" if answer.event_tagged else "empty turn ignored"])
        handler = getattr(self, f"_on_{self.state}")
        return handler(answer, words)

    # helpers

    def _ask(self, turn: Turn, state: str) -> Turn:
        self.state = state
        self.misses = 0
        if state == "score":
            turn.add(script.score_question(self.slots["preferred"]))
        else:
            turn.add_line(state)
        return turn

    def _finish(self, turn: Turn) -> Turn:
        self.state = "done"
        turn.done = True
        turn.add_line("close")
        return turn

    def _next(self, turn: Turn, state: str) -> Turn:
        return self._finish(turn) if state == "end" else self._ask(turn, state)

    def _miss(self, heard: str) -> Turn:
        self.misses += 1
        turn = Turn(events=[f"not understood: {heard!r}"])
        if self.misses >= 3:
            self.state = "done"
            turn.done = True
            turn.add_line("give_up")
            return turn
        if self.misses == 2:
            turn.add_line("offtopic")
        turn.add_line(f"{self.state}_retry")
        return turn

    def _set(self, turn: Turn, slot: str, value) -> None:
        self.slots[slot] = value
        turn.slots[slot] = value

    def _confirm(self, key: str, slot: str, value, ack, next_state: str, heard: str) -> Turn:
        self.pending = (slot, value, ack, next_state, self.state)
        self.state = "confirm"
        turn = Turn(events=[f'heard "{heard}": ambiguous, asking to confirm'])
        turn.add_line(key)
        return turn

    # states

    def _on_consent(self, answer: Answer, words: str) -> Turn:
        yes = parse.parse_yes_no(words)
        if not yes.ok:
            return self._miss(words)
        if yes.value is False:
            self.state = "done"
            turn = Turn(done=True, slots={"consent": False})
            turn.add_line("declined")
            return turn
        if answer.event_tagged or (
            answer.min_logprob is not None and answer.min_logprob < MIN_YES_LOGPROB
        ):
            turn = Turn(events=["short yes not trusted (sound tag or low confidence), asking again"])
            turn.add_line("consent_retry")
            return turn
        turn = Turn()
        self._set(turn, "consent", True)
        return self._ask(turn, "count")

    def _on_count(self, answer: Answer, words: str) -> Turn:
        p = parse.parse_count(words)
        if p.kind == "ambiguous":
            return self._confirm("count_confirm_ten", "cups_per_day", 10, script.count_ack(10),
                                 "item", words)
        if not p.ok:
            return self._miss(words)
        turn = Turn()
        if p.kind == "range":
            self._set(turn, "cups_per_day", [p.value, p.high])
            turn.add(script.count_ack(p.value, p.high))
        else:
            self._set(turn, "cups_per_day", p.value)
            turn.add(script.count_ack(p.value))
        return self._ask(turn, "item")

    def _on_item(self, answer: Answer, words: str) -> Turn:
        p = parse.parse_item(words)
        if not p.ok:
            return self._miss(words)
        turn = Turn()
        self._set(turn, "preferred", p.value)
        return self._ask(turn, "score")  # the question names the choice

    def _on_score(self, answer: Answer, words: str) -> Turn:
        p = parse.parse_score(words)
        if p.kind == "ambiguous":
            return self._confirm("score_confirm_ten", "score", 10, script.score_ack(10), "time", words)
        if not p.ok:
            return self._miss(words)
        turn = Turn()
        self._set(turn, "score", p.value)
        turn.add(script.score_ack(p.value))
        return self._ask(turn, "time")

    def _on_time(self, answer: Answer, words: str) -> Turn:
        parts = parse.parse_day_parts(words)
        if parts.ok:  # "sabah, öğlen": plain words, nothing to confirm
            turn = Turn()
            self._set(turn, "usual_time", parts.value)
            turn.add(script.day_parts_ack(parts.value))
            return self._finish(turn)
        p = parse.parse_time(words)
        if not p.ok:
            return self._miss(words)
        hour, minute = p.value
        self.pending = ("usual_time", f"{hour:02d}:{minute:02d}", None, "end", "time")
        self.state = "confirm"
        turn = Turn()
        turn.add(script.time_confirm(hour, minute))
        return turn

    def _on_confirm(self, answer: Answer, words: str) -> Turn:
        slot, value, ack, next_state, reask = self.pending
        p = parse.parse_yes_no(words)
        if not p.ok:
            self.state = reask
            self.pending = None
            return self.on_answer(answer)  # treat it as a fresh answer to the question
        self.pending = None
        turn = Turn()
        if p.value:
            self._set(turn, slot, value)
            if ack:
                turn.add(ack)
            return self._next(turn, next_state)
        turn.events.append(f"{slot}: not confirmed, asking again")
        return self._ask(turn, reask)


# What the voice is given: one string per turn, so a confirmation and the next question are read
# as one utterance and not as two sentences that each start and end flat.

def turn_text(turn: Turn) -> str:
    return " ".join(turn.say)


def fixed_turns() -> list[str]:
    """Turns that do not depend on an answer."""
    L = lambda k: script.line(k)  # noqa: E731
    out = [L(k) for k in ("open", "declined", "resting", "count", "count_confirm_ten",
                          "score_confirm_ten", "time", "close", "give_up", "time_up", "idle",
                          "consent_retry")]
    for state in ("consent", "count", "item", "score", "time"):
        out += [L(f"{state}_retry"), f"{L('offtopic')} {L(f'{state}_retry')}"]
    out += [script.score_question(n)[0] for n in script.ITEM_NAMES]
    return list(dict.fromkeys(out))


def every_turn(minute_step: int = 1) -> list[str]:
    """Every turn the survey can say, each once: the set rendered ahead of time, so the hosted
    agent never synthesizes speech live. tests/test_flow.py checks the survey never says a turn
    missing from every_turn(). minute_step > 1 leaves out clock times off that grid."""
    from itertools import combinations

    item_q, time_q, close = script.line("item"), script.line("time"), script.line("close")
    out = fixed_turns()
    acks = [script.count_ack(x / 2)[0] for x in range(0, 43)]  # 21 says "more than twenty"
    acks += [script.count_ack(x / 2, 30)[0] for x in range(0, 41)]  # a range that ends above twenty
    acks += [script.count_ack(a, b)[0] for a in range(0, 20) for b in range(a + 1, 21)]
    out += [f"{a} {item_q}" for a in acks]
    out += [f"{script.score_ack(s)[0]} {time_q}" for s in range(11)]
    out += [f"{script.day_parts_ack(list(c))[0]} {close}"
            for n in range(1, 6) for c in combinations(script.DAY_PART_ORDER, n)]
    out += [script.time_confirm(h, m)[0] for h in range(24) for m in range(0, 60, minute_step)]
    return list(dict.fromkeys(out))
