"""The quick factory that thinks in weeks, for a director to practise in (D-078, rust/src/weeks.rs).
How well it agrees with the real one is measured by research_notes/weeks/weeks.py."""

import time
from pathlib import Path
from typing import Any

import bikefactory_core
import pytest

from bikefactory.factory import Factory, read_factory_file
from bikefactory.runs import luck_for_rust

DATA = Path(__file__).parents[1] / "data"
EVERYTHING = read_factory_file(DATA / "factory-with-everything.json")
HIRING = read_factory_file(DATA / "factory-with-hiring.json")["hiring"]


def opened(bikes: int, one_only: str | None = None) -> dict[str, Any]:
    """The factory that `reckon` says for so many bikes a day. `one_only`: one machine there."""
    data = {**EVERYTHING, "hiring": HIRING}
    machines, people = bikefactory_core.reckon_factory(data, bikes)
    offers = {offer["id"]: offer["step"] for offer in data["machines_to_buy"]}
    machines = [(name, 1 if offers[name] == one_only else number) for name, number in machines]
    return bikefactory_core.open_factory(data, (150, 72), 2_000_000.0, bikes, machines, people)[0]


def in_weeks(file: dict[str, Any], weeks: int) -> bikefactory_core.InWeeks:
    factory = Factory.model_validate(file)
    luck = luck_for_rust(factory)
    run = bikefactory_core.MadeUpRun.long(luck, "tuning", 1, "normal", weeks, None)
    return bikefactory_core.InWeeks(factory.model_dump(mode="json"), run)


def profit(factory: bikefactory_core.InWeeks, *plan: str) -> float:
    return factory.play(list(plan))[0]


def test_three_years_take_a_few_milliseconds_at_most_and_give_the_same_each_time() -> None:
    factory = in_weeks(opened(250), 156)
    plan = ["day 40: hire 4 for Weld in the Morning", "day 300: 2 fewer in the Evening"]
    results, times = set(), []
    for _ in range(20):
        start = time.perf_counter()
        results.add(factory.play(plan))
        times.append(time.perf_counter() - start)
    assert len(results) == 1
    # About 1.1 ms on Leo's Mac (research_notes/weeks/README.md). Slower computers pass too.
    assert min(times) < 0.005


def test_a_move_costs_the_time_standing_still_and_a_shorter_way_brings_bikes_sooner() -> None:
    # The only paint booth stands still for 40 hours of the one week that is played.
    one_booth = in_weeks(opened(250, "Paint"), 1)
    assert profit(one_booth, "day 1: move paint-1 to row 9, column 5") < profit(one_booth)
    # The same bench, the same 2 hours: next to the others it earns more than at the far end.
    factory = in_weeks(opened(250), 1)
    near = profit(factory, "day 1: move assemble-1 to row 9, column 5")
    far = profit(factory, "day 1: move assemble-1 to row 12, column 26")
    assert near > profit(factory) > far


def test_hiring_and_letting_go_cost_what_they_cost_in_the_factory() -> None:
    factory = in_weeks(opened(100), 1)
    # A hire is $4,700 (factory-with-hiring.json). Who is asked for in week 1 starts in week 7, so
    # the one week of this run costs that and nothing else.
    hired = profit(factory, "day 1: hire 3 for Weld in the Morning")
    assert hired - profit(factory) == pytest.approx(-3 * 4700)
    with pytest.raises(ValueError, match="there is no step 'Polish'"):
        profit(factory, "day 1: hire 3 for Polish in the Morning")


def test_it_says_that_a_missing_machine_pays_and_people_without_work_do_not() -> None:
    # One paint booth for 150 bikes a day, which need two: half the bikes would never leave.
    short = in_weeks(opened(150, one_only="Paint"), 26)
    booth = next(
        f"day 1: buy Paint booth for row {row}, column {column}"
        for row, signs in enumerate(opened(150, one_only="Paint")["map"]["squares"], 1)
        for column, sign in enumerate(signs.split(), 1)
        if sign == "."
    )
    assert profit(short, booth) > profit(short) + 1000
    enough = in_weeks(opened(150), 26)
    idle = [f"day 1: hire 10 for Test in the {shift}" for shift in ("Morning", "Evening")]
    assert profit(enough, *idle) < profit(enough) - 1000
