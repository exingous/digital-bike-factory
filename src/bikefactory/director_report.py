"""What `run --director` says: what was decided each week and why, what it cost, and what the same
run earns without a director. What is asked and done is decided in rust/src/director.rs; this only
opens the hall and lays out the text."""

from collections.abc import Sequence
from itertools import groupby
from pathlib import Path

import bikefactory_core

from bikefactory.factory import DataError, Factory, load_factory, read_factory_file
from bikefactory.money import cents, money_of
from bikefactory.orders import MINUTES_PER_DAY, WORKING_DAYS
from bikefactory.simulator import Decision, Idea, Years
from bikefactory.text import amount, count

# The places of these facts, see `facts()` in rust/src/director.rs: how much of what can be done is
# asked for now, on a usual day of the last year and at the most of it, and the weeks until what is
# bought or hired is there, divided by 13.
NOW, UNTIL_THERE, MEAN, MOST = 1, 11, 16, 17
# Of the ideas of one Monday, so many are shown.
SHOWN = 8

WHO = {
    "rule": "the rule by hand",
    "try": "trying each purchase",
    "untrained": "a director that nobody has taught anything",
}
# What `--try` makes of a director.
WHO |= {
    f"{name}+try": f"{WHO[name]}, which tries its ideas first" for name in ("rule", "untrained")
}


def open_with_director(
    who: str, data_file: Path, size: tuple[int, int], money: float, curve: str
) -> tuple[Factory, str]:
    """The factory that the director opens in an empty hall, and what to say about it."""
    load_factory(data_file)  # a wrong file is explained, with its name
    data = read_factory_file(data_file)
    try:
        file, cost, wages, left, decided = bikefactory_core.director_opens(
            who, data, size, money, curve
        )
    except ValueError as why:
        raise DataError(str(why)) from why
    factory = Factory.model_validate(file)
    currency = factory.money.currency if factory.money else ""
    steps = [machine.step for machine in factory.machines]
    machines = ", ".join(f"{step} {steps.count(step)}" for step in factory.steps)
    shifts = ", ".join(
        f"{sum(worker.shift == shift for worker in factory.workers.values())} in the {shift}"
        for shift in factory.shifts
    )
    added = sum(1 for one in decided if one[1] in ("more machines", "more people"))
    return factory, (
        f"Before the opening, in a hall of {size[0]} x {size[1]} m with "
        f"{amount(money * 100, currency, 0)}: asked {count(added, 'time')} for more than the "
        "smallest factory.\n"
        f"Machines of each step: {machines}.\n"
        f"People: {shifts}.\n"
        f"The machines cost {amount(cost, currency, 0)}. {amount(left, currency, 0)} is left, "
        f"of which the wages of the first 4 weeks are {amount(wages, currency, 0)}."
    )


def week_by_week(factory: Factory, decisions: Sequence[Decision], who: str) -> str:
    """What was decided in each week that has decisions, why, and what it cost."""
    if not decisions:
        return "The director decided nothing."
    currency = money_of(factory).currency
    text = []
    for week, of_the_week in groupby(decisions, key=_week):
        lines = []
        # The same question several times in one week is one line, with the facts of the first. A step
        # has at most one move a week.
        asked: dict[tuple[str, str | None, str | None], list[Decision]] = {}
        for one in of_the_week:
            asked.setdefault((one.asked, one.step, one.shift), []).append(one)
        for same in asked.values():
            number = sum(one.how_many for one in same)
            cost = sum(one.cost for one in same)
            if same[0].moved is not None:
                lines.append(f"- {_the_move(same[0])}.")
                continue
            said = f"{_what(same[0], number)}, {_money(cost, currency)}"
            tried = who.endswith("try")
            why = "tried in made-up years, and it earned more" if tried else _why(same[0])
            lines.append(f"- {said}: {why}.")
        text.append(f"Week {week}:\n" + "\n".join(lines))
    return "\n".join(text)


def the_ideas(factory: Factory, ideas: Sequence[Idea]) -> str:
    """The ideas of one Monday, and what each would earn."""
    if not ideas:
        return "It tried no idea on this Monday."
    currency = money_of(factory).currency
    lines = [
        "What it tried on this Monday, before it did anything: how much more a week than doing "
        'nothing each idea earned, over 8 made-up years. After "±" is how far those years '
        "leave that open; only a gain larger than that counts."
    ]
    for one in ideas[:SHOWN]:
        sign = "+" if one.more >= 0 else "-"
        gain = f"{sign}{amount(abs(cents(one.more / 100)), currency, 0)}"
        open_ = amount(cents(one.error / 100), currency, 0)
        verdict = "" if one.clear else ", not clearly more"
        lines.append(f"- {_what(one, one.how_many)}: {gain} ± {open_}{verdict}")
    if len(ideas) > SHOWN:
        lines.append(f"- and {len(ideas) - SHOWN} more ideas that earned less")
    return "\n".join(lines)


def _week(decision: Decision) -> int:
    return decision.minute // (MINUTES_PER_DAY * WORKING_DAYS) + 1


def _money(cost: int, currency: str) -> str:
    if cost < 0:
        return f"brings {amount(-cost, currency, 0)}"
    return f"costs {amount(cost, currency, 0)}"


def _what(one: Decision | Idea, number: int) -> str:
    machines = count(number, f"{one.step} machine")
    people = f"{number:,} {'person' if number == 1 else 'people'}"
    return {
        "more machines": f"Buy {machines}",
        "fewer machines": f"Sell {machines}",
        "more people": f"Hire {people} for {one.step} in the {one.shift}",
        "fewer people": f"Let {people} go in the {one.shift}",
        "move a machine": f"Move a {one.step} machine",
    }[one.asked]


def _the_move(one: Decision) -> str:
    """Which machine, from where to where, why, and how long it stands still. Rows and columns from
    1, as in the sentences of the boss."""
    assert one.moved is not None
    name, (row, column), (to_row, to_column) = (
        one.moved.name,
        one.moved.from_square,
        one.moved.to_square,
    )
    before, after = one.moved.metres
    hours = count(round(one.moved.minutes / 60), "opening hour")
    return (
        f"Move {name} from row {row + 1}, column {column + 1} to row {to_row + 1}, column "
        f"{to_column + 1}: the carts drive {1 - after / before:.0%} less for each of its bikes "
        f"({after:.0f} m instead of {before:.0f} m), and it stands still for {hours} once it has "
        "ended its job"
    )


def _why(one: Decision) -> str:
    """In plain words, from the facts that the director saw. Of trying each purchase, what was tried
    says why."""

    def share(place: int) -> str:
        value = one.facts[place]
        return "3 times or more" if value >= 3 else f"{value:.0%}"

    weeks = count(round(one.facts[UNTIL_THERE] * 13), "week")
    asked = (
        f"asked {share(NOW)} of what they can do now, {share(MEAN)} on the average of the last year"
    )
    match one.asked:
        case "more machines":
            there = "" if weeks == "0 weeks" else f"; a new one is there in {weeks}"
            return f"the {one.step} machines are {asked}{there}"
        case "fewer machines":
            return (
                f"the {one.step} machines were asked at most {share(MOST)} of what they can do in "
                "the last year"
            )
        case "more people":
            there = "" if weeks == "0 weeks" else f"; new ones start in {weeks}"
            return f"the people for {one.step} in the {one.shift} are {asked}{there}"
        case _:
            return (
                f"the {one.shift} was asked at most {share(MOST)} of what its people can do in the "
                "last year"
            )


def against_nobody(factory: Factory, with_one: Years, alone: Years, who: str) -> str:
    """The profit of a week, with and without the director."""
    currency = money_of(factory).currency
    mine, without = with_one.summary(), alone.summary()
    assert mine is not None and without is not None
    assert mine.profit is not None and without.profit is not None

    def earned(profit: float) -> str:
        return amount(cents(profit), currency, 0)

    decisions = with_one.decisions()
    spent = sum(one.cost for one in decisions)
    return (
        f"Profit a week: {earned(mine.profit)} with {WHO[who]}, {earned(without.profit)} without "
        "a director, in the same run and with the same factory on its first day.\n"
        f"Its {count(len(decisions), 'decision')} cost {amount(spent, currency, 0)}, what sales "
        "bring taken off."
    )
