"""Says what it means when one person is ill, or gone for good (D-064). Everything is played and
worked out in rust/src/absence.rs, which also says what is left out on purpose. Here is what a
terminal adds: the cores, how far it is, and the words. They are about steps that few people know,
never about how good somebody is."""

import textwrap
from collections.abc import Callable, Sequence

import bikefactory_core

from bikefactory.factory import DataError, Factory, load_factory
from bikefactory.money import cents, money_of
from bikefactory.rules import Rule
from bikefactory.runs import WEEKS
from bikefactory.simulator import rule_for_rust
from bikefactory.text import amount, count, table

GAMES_AT_ONCE = 20  # for each core. After them Ctrl+C can stop it

# How long it takes to learn a step, for a factory file that says nothing about it.
WITH_LESSONS = "data/factory-with-lessons.json"


def without(
    factory: Factory,
    rule: Rule,
    name: str,
    days: int | None,
    runs: int,
    cores: int,
    say: Callable[[str], None] = print,
) -> "bikefactory_core._Absence":
    """`days`: ill for so many working days. None: gone for good."""
    money_of(factory)  # better before playing than after
    file = factory.model_dump(mode="json")
    lessons = (factory if factory.lessons else load_factory(WITH_LESSONS)).model_dump(mode="json")
    try:
        absence = bikefactory_core.Absence(
            file, rule_for_rust(rule), lessons["lessons"], name, days, runs
        )
    except ValueError as problem:
        raise DataError(str(problem)) from problem
    while True:
        games, played = absence.games(), list[Sequence[float]]()
        while len(played) < games:
            now = min(GAMES_AT_ONCE * cores, games - len(played))
            played += absence.play(len(played), now, cores)
            say(f"{len(played):,} of {games:,} runs played")
        answer = absence.go_on(played)
        if absence.games() == 0:
            return answer


def absence_text(factory: Factory, name: str, answer: "bikefactory_core._Absence") -> str:
    skills = bikefactory_core.skills(factory.model_dump(mode="json"), name)
    assert skills is not None  # `without` has found this person
    parts = [
        textwrap.fill(_costs(factory, name, answer), 80),
        _who_can_take_over(skills),
        textwrap.fill(_few_know(skills), 80),
        textwrap.fill(_lesson(factory, skills, answer), 80),
        *(textwrap.fill(note, 80) for note in _notes(name, answer)),
    ]
    return "\n\n".join(parts)


def _money(factory: Factory, dollars: float) -> str:
    return amount(cents(dollars), money_of(factory).currency)


def _costs(factory: Factory, name: str, answer: "bikefactory_core._Absence") -> str:
    days, costs = answer["days"], answer["costs"]
    money, late, longer = costs["money"], costs["late_orders"], costs["work_days"]
    if money["average"] is None:
        what = f"nothing that one can measure: {_money(factory, money['at_most'])} at most"
    else:
        what = f"{_money(factory, money['average'])} ± {money['margin']:,.0f}"
    if days:
        first = f"If {name} is ill for {count(days, 'day')}, that costs {what}."
    else:
        first = f"Each week without {name} costs {what}."
    if late["average"] is not None:
        too_late = f"{late['average']:.1f} ± {late['margin']:.1f} more orders are late"
    elif late["at_most"] > 0:
        too_late = f"at most {late['at_most']:.1f} more orders are late"
    else:
        too_late = "no more orders are late"
    if longer["average"] is None:
        return f"{first} {too_late[0].upper()}{too_late[1:]}."
    orders = "The same orders" if days else "The orders of a week"
    much = f"{longer['average']:.1f} ± {longer['margin']:.1f}"
    return f"{first} {orders} take {much} working days longer, and {too_late}."


def _who_can_take_over(skills: "bikefactory_core._Skills") -> str:
    shift = f"the {skills['shift'].lower()} shift"
    if skills["is_mechanic"]:
        others = ", ".join(skills["other_mechanics"]) or "nobody"
        return f"Who can do the repairs then, in {shift}: {others}."
    rows = [[one["step"], ", ".join(one["can_take_over"]) or "nobody"] for one in skills["steps"]]
    return f"Who can take over, in {shift}:\n" + table(["Step", "Who"], rows)


def _few_know(skills: "bikefactory_core._Skills") -> str:
    shift = f"the {skills['shift'].lower()} shift"
    few = [f"{one['step']} ({', '.join(one['people']) or 'nobody'})" for one in skills["few_know"]]
    if not few:
        return f"At least three people of {shift} know each step."
    return f"Steps that only one or two people of {shift} know: {', '.join(few)}."


def _lesson(
    factory: Factory, skills: "bikefactory_core._Skills", answer: "bikefactory_core._Absence"
) -> str:
    name, tried = skills["name"], answer["lessons_tried"]
    if skills["is_mechanic"]:
        return "No lesson helps: nobody learns to repair machines here."
    if tried == 0:
        return (
            f"No lesson is needed for this: others know what {name} does, or nobody could learn it."
        )
    lesson = answer.get("best_lesson")
    if lesson is None:
        return f"None of the {count(tried, 'lesson')} that were tried would help."
    saves = lesson["saves"]["money"]
    who = f"somebody shows {lesson['learner']} the step {lesson['step']} before that"
    first = f"It takes about {answer['lessons_needed']} jobs together first."
    best = f"The best of {count(tried, 'lesson')} that were tried" if tried > 1 else "The only one"
    if saves["average"] is None:
        most = _money(factory, saves["at_most"])
        return f"{best}: {who}. But what it saves isn't clear, {most} at most. {first}"
    a_week = "" if answer["days"] else " each week"
    much = f"{_money(factory, saves['average'])} ± {saves['margin']:,.0f}"
    return f"{best}: {who}. That saves {much} of it{a_week}. {first}"


def _notes(name: str, answer: "bikefactory_core._Absence") -> list[str]:
    when = "is missing in the second week" if answer["days"] else "never comes"
    notes = [
        f"The same {answer['runs']} runs of {WEEKS} weeks of orders were played with and without "
        f"{name}, who {when}. The wage counts as paid in both. ±: over endless runs it would be "
        "within that margin, 95 times out of 100.",
    ]
    if answer["lessons_tried"] > 0:
        notes.append(
            "Whoever has just learned a step does it slowly: that is how it was played, in all "
            "weeks. Somebody else of the shift could learn it nearly as well."
        )
    return notes
