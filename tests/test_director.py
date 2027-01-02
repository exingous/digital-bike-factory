"""The director buys machines and hires people every Monday (D-078)."""

import dataclasses
from functools import cache
from pathlib import Path
from typing import Any

import bikefactory_core
import pytest

from bikefactory.cli import main
from bikefactory.director_report import week_by_week
from bikefactory.factory import Factory, read_factory_file
from bikefactory.orders import MINUTES_PER_DAY, WORKING_DAYS, parse_time
from bikefactory.rules import method_called
from bikefactory.runs import Run, training
from bikefactory.simulator import (
    Decision,
    DirectorEvent,
    JobEvent,
    MachineEvent,
    Simulation,
    Years,
)

DATA = Path("data/factory-with-director.json")
WEEKS = 14
MINUTES_PER_WEEK = WORKING_DAYS * MINUTES_PER_DAY
# The first machines are ordered and the first people hired in the first weeks.
RULE = ("rule", None)


@cache
def short_of_paint_and_welders() -> Factory:
    """What `reckon` says for 100 bikes a day, but short of paint booths and welders, with money."""
    data = read_factory_file(DATA)
    machines, people = bikefactory_core.reckon_factory(data, 100)
    step_of = {offer["id"]: offer["step"] for offer in data["machines_to_buy"]}
    machines = [(name, 1 if step_of[name] == "Paint" else n) for name, n in machines]
    people = [(shift, step, 1 if step == "Weld" else n) for shift, step, n in people]
    file = bikefactory_core.open_factory(data, (150, 72), 3e6, 100, machines, people)[0]
    return Factory.model_validate(file)


def long_run(number: int) -> Run:
    with training(short_of_paint_and_welders()) as runs:
        return runs.long_run(number, WEEKS)


@cache
def with_the_rule() -> Simulation:
    return played(dataclasses.replace(long_run(1), director=RULE))


def played(run: Run) -> Simulation:
    simulation = run.start()
    simulation.play(method_called("expert", run.factory).rule)
    return simulation


def by_weeks(run: Run) -> Years:
    """Played so that any week can be opened again."""
    return Years(run.start(), method_called("expert", run.factory).rule)


@cache
def with_trying() -> Years:
    return by_weeks(dataclasses.replace(long_run(1), director=("try", None)))


def decisions_before(run: Simulation | Years, week: int) -> list[Decision]:
    morning = (week - 1) * MINUTES_PER_WEEK
    return [one for one in run.decisions() if one.minute < morning]


def test_the_log_says_each_decision_what_it_saw_and_what_it_cost() -> None:
    run = with_the_rule()
    said = [event.decision for event in run.log() if isinstance(event, DirectorEvent)]
    assert said == run.decisions()
    assert {one.asked for one in said} >= {"more machines", "more people"}
    assert all(one.minute % MINUTES_PER_WEEK == 0 and len(one.facts) == 21 for one in said)

    # A machine that the director buys costs what it costs a boss, and a hire too.
    # The first offer of a step is its ordinary machine.
    prices = {it.machine.step: it.price for it in reversed(run.factory.machines_to_buy)}
    bought = [one for one in said if one.asked == "more machines"]
    assert all(one.cost == one.how_many * prices[str(one.step)] * 100 for one in bought)
    paid = [entry.cents for entry in run.entries() or [] if entry.reason == "machine bought"]
    assert -sum(paid) == sum(one.cost for one in bought)
    hired = sum(one.how_many for one in said if one.asked == "more people")
    hiring = [entry.cents for entry in run.entries() or [] if entry.reason == "hiring"]
    assert run.factory.hiring is not None
    assert -sum(hiring) == hired * run.factory.hiring.cost_to_hire * 100


def test_a_director_that_nobody_taught_changes_nothing() -> None:
    run = long_run(1)
    untrained = played(dataclasses.replace(run, director=("untrained", None)))
    assert untrained.decisions() == []
    assert untrained.log() == played(run).log()


def test_a_week_opened_again_is_the_same_with_a_director() -> None:
    run = dataclasses.replace(long_run(1), director=RULE)
    years = Years(run.start(), method_called("expert", run.factory).rule)
    assert years.decisions() == with_the_rule().decisions()
    # The last week, after all that was bought and hired: with the new machines and people.
    monday = (WEEKS - 1) * MINUTES_PER_WEEK
    again = years.week(WEEKS).log()
    first = [event for event in with_the_rule().log() if event.minute >= monday]
    assert [(e.minute, e.what) for e in again] == [(e.minute, e.what) for e in first]


def changed_later() -> Run:
    """The run of week 1, with other orders, step times and breakdowns from week 11 on."""
    one, other = long_run(1), long_run(2)
    days = 10 * WORKING_DAYS
    later = days // WORKING_DAYS * MINUTES_PER_WEEK
    return dataclasses.replace(
        one,
        days=one.days[:days] + other.days[days:],
        variation={**other.variation, **one.variation},
        breakdowns=tuple(b for b in one.breakdowns if b.minute < later)
        + tuple(b for b in other.breakdowns if b.minute >= later),
    )


def test_what_comes_later_changes_no_decision_before_it() -> None:
    mixed = played(dataclasses.replace(changed_later(), director=RULE))
    assert decisions_before(mixed, 11) == decisions_before(with_the_rule(), 11)
    assert mixed.log() != with_the_rule().log()


def test_a_director_that_tries_ideas_does_not_see_what_comes_either() -> None:
    """It makes up its own futures: not even what it expects of an idea changes."""
    mixed = by_weeks(dataclasses.replace(changed_later(), director=("try", None)))
    assert decisions_before(mixed, 11) == decisions_before(with_trying(), 11) != []
    assert mixed.week(10).ideas(10) == with_trying().week(10).ideas(10) != []


def test_a_factory_twice_as_large_gives_the_same_facts() -> None:
    """Twice the machines, people, orders, money and hall."""
    data = read_factory_file(DATA)

    def opened(times: int) -> dict[str, Any]:
        offers = bikefactory_core.reckon_factory(data, 100)[0]
        machines = [(name, 3 * times) for name, _ in offers]
        steps = data["steps"]
        people = [(shift, step, 1) for shift in data["shifts"] for step in steps]
        size, money, orders = (144 * times, 36), 2e6 * times, 100 * times
        return bikefactory_core.open_factory(data, size, money, orders, machines, people)[0]

    small, large = opened(1), opened(2)
    # The same people twice: whom `open` would give the other steps may differ.
    large["workers"] = {
        f"{name} {twin}": one for name, one in small["workers"].items() for twin in (1, 2)
    }
    for twice, one in zip(
        bikefactory_core.director_facts(large, 2e6),
        bikefactory_core.director_facts(small, 1e6),
        strict=True,
    ):
        assert twice[0] == one[0]
        assert all(abs(a - b) < 1e-9 for a, b in zip(twice[1], one[1], strict=True)), one[0]


def test_a_machine_that_the_director_moves_stands_still_and_the_log_says_where_and_why() -> None:
    """The rule by hand never moves (moving earned nothing): trying each idea does."""
    run = played(dataclasses.replace(long_run(1), director=("try", None)))
    factory = run.factory
    step_of = {machine.id: machine.step for machine in factory.machines}
    # The ordinary machine of a step is its first offer.
    hours = {o.machine.step: o.moving_takes_hours for o in reversed(factory.machines_to_buy)}
    open_minutes = max(parse_time(shift.end, factory.opens) for shift in factory.shifts.values())

    def open_clock(minute: int) -> int:
        day, of_the_day = divmod(minute, MINUTES_PER_DAY)
        return day * open_minutes + min(of_the_day, open_minutes)

    moves = [one for one in run.decisions() if one.moved and one.moved.name in step_of]
    assert moves
    log = run.log()
    for one in moves:
        moved = one.moved
        assert moved is not None and moved.metres[1] < moved.metres[0] and one.cost == 0
        assert moved.minutes == hours[step_of[moved.name]] * 60
        of_it = [
            event
            for event in log
            if isinstance(event, MachineEvent)
            and event.machine == moved.name
            and event.minute >= one.minute
        ]
        taken, there = of_it[0], of_it[1]
        assert (taken.what, there.what) == ("machine taken down", "machine moved")
        assert taken.square == moved.to_square
        # Open minutes: the night does not count.
        assert open_clock(there.minute) - open_clock(taken.minute) == moved.minutes
        assert not any(
            isinstance(event, JobEvent)
            and event.what == "start"
            and event.trio.machine == moved.name
            and taken.minute <= event.minute < there.minute
            for event in log
        )
        # While it is on its way, no other machine of its step is moved.
        others = [o for o in moves if o is not one and o.step == one.step]
        others = [o for o in others if o.minute >= one.minute]
        assert all(o.minute >= there.minute for o in others)

    said = week_by_week(factory, run.decisions(), "try")
    name, (row, column), (to_row, to_column) = (
        moves[0].moved.name,
        moves[0].moved.from_square,
        moves[0].moved.to_square,
    )
    assert (
        f"Move {name} from row {row + 1}, column {column + 1} to row {to_row + 1}, column "
        f"{to_column + 1}: the carts drive" in said
    )
    assert f"stands still for {moves[0].moved.minutes // 60} opening hours" in said


def test_the_ideas_of_a_monday_say_what_each_would_earn() -> None:
    """The factory is short of paint booths: trying finds that, and what it has ordered counts."""
    ideas = with_trying().week(1).ideas(1)
    assert [one.more for one in ideas] == sorted((one.more for one in ideas), reverse=True)
    best = ideas[0]
    assert (best.asked, best.step, best.clear) == ("more machines", "Paint", True)
    first = with_trying().decisions()[0]
    assert (first.minute, first.asked, first.step) == (0, best.asked, best.step)
    # A week later the booth is on its way, and one more is worth far less than that one was.
    again = [one for one in with_trying().week(2).ideas(2) if one.asked == "more machines"]
    assert all(one.more < best.more / 5 for one in again if one.step == "Paint")


def test_a_director_can_try_the_best_few_ideas_of_another_one() -> None:
    tried = by_weeks(dataclasses.replace(long_run(1), director=("rule+try", None)))
    ideas = tried.week(1).ideas(1)
    assert len(ideas) == 5
    # Alone, the rule buys many more machines that morning, each of the five ideas among them.
    alone = [(one.asked, one.step) for one in with_the_rule().decisions() if one.minute == 0]
    assert {(one.asked, one.step) for one in ideas} <= set(alone)
    taken = [(one.asked, one.step) for one in tried.decisions() if one.minute == 0]
    assert taken[0] == (ideas[0].asked, ideas[0].step) and ideas[0].clear
    assert len(taken) < len(alone)


def test_it_fills_an_empty_hall_and_says_what_it_did(capsys: pytest.CaptureFixture[str]) -> None:
    hall = ["--size", "96x54", "--money", "1500000", "--orders", "day 1: 100, day 60: 160"]
    assert main(["run", "--weeks", "12", "--director", "rule", *hall]) == 0
    said = capsys.readouterr().out
    assert "Before the opening, in a hall of 96 x 54 m with $1,500,000" in said
    assert "Week " in said and "costs $" in said
    assert "with the rule by hand" in said and "without a director" in said
