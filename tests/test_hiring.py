"""People are hired by number during a run (D-078, rust/src/hiring.rs)."""

import dataclasses
import json
import math
from pathlib import Path

import pytest
from test_planned_changes import play_on_page

from bikefactory.factory import DataError, Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY, bikes_in_a_row
from bikefactory.rules import RuleName, method_called
from bikefactory.runs import Runs
from bikefactory.simulator import JobEvent, Simulation
from bikefactory.whatif import try_out

DATA = Path(__file__).parents[1] / "data"
FACTORY = load_factory(DATA / "factory-with-hiring.json")


def played(factory: Factory, days: int, *changes: str, rule: RuleName = "expert") -> Simulation:
    run = Runs(factory, "tuning").run(1, days=days)
    simulation = dataclasses.replace(run, changes=changes).start()
    simulation.play(method_called(rule, factory).rule)
    return simulation


def soon(factory: Factory) -> Factory:
    """The same, but new people start after one week: a short run is enough."""
    assert factory.hiring
    hiring = factory.hiring.model_copy(update={"weeks_until_start": 1})
    return factory.model_copy(update={"hiring": hiring})


def test_a_hire_is_paid_when_asked_and_the_wages_begin_six_weeks_later() -> None:
    run = played(FACTORY, 40, "day 6: hire 2 for Weld in the morning")
    entries = run.entries()
    assert entries
    # $4,700 for each of the two, on the morning of day 6.
    hiring = [(one.minute, one.cents) for one in entries if one.reason == "hiring"]
    assert hiring == [(5 * MINUTES_PER_DAY, -2 * 470_000)]
    wages = {o.minute // MINUTES_PER_DAY + 1: -o.cents for o in entries if o.reason == "wages"}
    # Day 6 + 6 weeks of 5 days is day 36. From then on: 2 people x 8 hours x $30 more a day.
    assert {wages[day] for day in range(1, 36)} == {wages[1]}
    assert {wages[day] for day in range(36, 41)} == {wages[1] + 2 * 8 * 3000}
    # Nobody new does anything before that morning, and afterwards they do.
    jobs = [event for event in run.log() if isinstance(event, JobEvent)]
    new = [event.minute for event in jobs if event.trio.worker in ("Worker 1", "Worker 2")]
    assert new and min(new) >= 35 * MINUTES_PER_DAY


def test_somebody_new_knows_the_step_asked_for_is_slow_at_first_and_gets_faster() -> None:
    factory = soon(FACTORY)
    run = Runs(factory, "tuning").run(1, days=15)
    simulation = dataclasses.replace(
        run, changes=("day 1: hire 1 for Weld in the morning",)
    ).start()
    choices = 0
    while not simulation.speeds()["Worker 1"]:  # until the first morning of that person
        choices += 100
        simulation.play(method_called("expert", factory).rule, stop_at=choices)
    # Weld and 2 others (the file says 2), each at 0.7 of the usual speed, as after lessons.
    speeds = simulation.speeds()["Worker 1"]
    assert "Weld" in speeds and len(speeds) == 3
    assert all(0.7 <= speed < 0.75 for speed in speeds.values())
    simulation.play(method_called("expert", factory).rule)
    models = {bike.id: bike.model for bike in bikes_in_a_row(run.days)}
    jobs = [event.trio for event in simulation.log() if isinstance(event, JobEvent)]
    first = next(trio for trio in jobs if trio.worker == "Worker 1")
    usual = factory.models[models[first.order]].minutes[first.step]
    assert first.planned_minutes == math.ceil(usual * 10 / 7)
    assert max(simulation.speeds()["Worker 1"].values()) > 0.75  # 10 days of work later


def test_a_factory_that_may_hire_and_does_not_plays_as_before() -> None:
    without = load_factory(DATA / "factory-with-lessons.json")
    one, other = played(FACTORY, 8), played(without, 8)
    assert one.log() == other.log()
    assert one.entries() == other.entries()


@pytest.mark.parametrize("rule", ["network", "genetic"])
def test_those_who_learned_without_hiring_play_on_with_more_people(rule: RuleName) -> None:
    run = played(soon(FACTORY), 10, "day 1: hire 3 for Weld in the morning", rule=rule)
    jobs = [event.trio.worker for event in run.log() if isinstance(event, JobEvent)]
    assert any(worker.startswith("Worker ") for worker in jobs)


def test_a_what_if_counts_what_a_hire_costs() -> None:
    rule = method_called("expert", FACTORY).rule
    change = "day 1: hire 2 for Weld in the morning"
    answer = try_out(FACTORY, [rule], [change], runs=2, cores=2, say=lambda _: None)
    profit = answer["methods"][0]["profit"]
    # A run of the website has 26 days, so they never come: $9,400 less, over 3 weeks.
    assert profit["difference"] == pytest.approx(-2 * 4700 / 3)


def test_a_hire_that_cannot_be_done_says_why() -> None:
    with pytest.raises(DataError, match="there is no step 'Welding'"):
        played(FACTORY, 3, "day 1: hire 3 for Welding in the morning")
    without = load_factory(DATA / "factory.json")
    with pytest.raises(DataError, match="has no `hiring`"):
        played(without, 3, "day 1: hire 3 for Weld in the morning")


def test_the_page_plays_a_week_in_which_somebody_new_comes() -> None:
    file = soon(FACTORY).model_dump(mode="json")
    file["planned_changes"] = ["day 1: hire 2 for Weld in the morning"]
    # The page draws the hall each hour. It would stop at a person whom it doesn't expect.
    assert play_on_page(json.dumps(file))["money"]["hiring"] == -2 * 470_000
