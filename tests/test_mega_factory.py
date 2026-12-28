"""The second factory (D-062): 5 times the bikes of the small one, with large machines."""

import json
from pathlib import Path
from typing import get_args

import pytest

from bikefactory.cli import main
from bikefactory.factory import load_factory
from bikefactory.orders import MINUTES_PER_DAY, WORKING_DAYS
from bikefactory.rules import RuleName, method_called, new_network
from bikefactory.runs import WEEKS, Runs

ROOT = Path(__file__).parents[1]
FILE = ROOT / "data/mega-factory.json"


def test_it_has_about_as_many_machines_as_the_small_one_and_nobody_is_the_only_one_who_can() -> (
    None
):
    mega, small = load_factory(FILE), load_factory(ROOT / "data/factory.json")
    assert mega.bikes_per_day == 5 * small.bikes_per_day == 1250
    assert abs(len(mega.machines) - len(small.machines)) <= 3
    for machine in mega.machines:
        for shift in mega.shifts:
            know_it = [
                worker
                for worker in mega.workers.values()
                if worker.shift == shift and worker.speed.keys() >= set(machine.steps)
            ]
            assert len(know_it) > machine.people, f"{machine.id}: one is ill, and it stands still"


def test_it_keeps_up_with_1250_bikes_a_day_and_not_with_1500() -> None:
    def days_of_orders_left(bikes_a_day: int) -> float:
        """When the three weeks with orders are over."""
        factory = load_factory(FILE).model_copy(update={"bikes_per_day": bikes_a_day})
        [run] = Runs(factory, "tuning").started([1])
        run.play(method_called("expert").rule)
        over = WEEKS * WORKING_DAYS * MINUTES_PER_DAY
        done = [minute for minute in run.finished().values() if minute and minute <= over]
        return WEEKS * WORKING_DAYS - len(done) / bikes_a_day

    assert days_of_orders_left(1250) < 1  # some came on the last evening
    assert days_of_orders_left(1500) > 1.5


def test_every_method_can_run_it_but_a_good_one_earns_more() -> None:
    """With the orders of a Monday, about 4,800 bikes."""
    monday = Runs(load_factory(FILE), "tuning").run(1, days=1)
    rules = {name: method_called(name).rule for name in get_args(RuleName)}
    earned = {}
    for name, rule in (rules | {"never learned": new_network(1, *[True] * 5)}).items():
        run = monday.start()
        run.play(rule)
        assert None not in run.finished().values(), f"{name} didn't finish every bike"
        summary = run.summary()
        assert summary and summary.profit
        earned[name] = summary.profit
    # On one Monday, most networks that never learned earn something too, but not as much.
    good = min(earned["expert"], earned["genetic"], earned["network"])
    assert good > max(0, earned["quickest-first"], earned["never learned"])


def test_it_says_of_each_number_where_it_comes_from(capsys: pytest.CaptureFixture[str]) -> None:
    file = json.loads(FILE.read_text("utf-8"))
    entries = file.keys() - {"same_as", "where_from", "money"}  # `show money` says it of the prices
    entries |= {f"machines ({machine['id'].split('-')[0]})" for machine in file["machines"]}
    assert main(["show", "factory", "--factory", str(FILE)]) == 0
    said = capsys.readouterr().out.split("WHERE THE NUMBERS COME FROM")[1]
    assert [entry for entry in entries if f"\n- {entry}: " not in said] == []
