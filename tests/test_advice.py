"""Which machine to buy or to sell first (D-059), in factories where a boss sees it at once."""

import json
import statistics
from pathlib import Path
from typing import Any

import bikefactory_core
import pytest

from bikefactory.aim import aim
from bikefactory.cli import main
from bikefactory.factory import Factory, load_factory
from bikefactory.rules import load_expert
from bikefactory.runs import Runs, luck_for_rust
from bikefactory.simulator import factory_for_rust, play_many

JUDGING = range(30_001, 30_021)  # the first 20 tuning runs that judge


def offer(name: str, step: str) -> dict[str, Any]:
    prices = {"price": 1000, "sold_for": 400}
    times = {"there_after_working_days": 10, "moving_takes_hours": 1}
    return {"id": name, "step": step, **prices, **times, "where_from": "invented"}


@pytest.fixture
def slow_welding(factory: Factory) -> dict[str, Any]:
    """Each Monday 60 bikes are ordered, and none is ever late. A frame is welded in an hour, on
    one machine, and everything else takes 10 minutes. Two people can weld. Open 8 hours a day.

    A day costs $420: 4 people $80 each, rent $50, office $20, and $30 that 4 machines wear off.
    """
    file: dict[str, Any] = json.loads(factory.model_dump_json())
    del file["map"]
    file["shifts"] = {"Day": {"start": "16:00", "end": "24:00"}}
    minutes = {"Cut": 10, "Weld": 60, "Paint": 10, "Assemble": 10}
    file["models"] = {"City": {"minutes": minutes}}
    file["money"]["bikes"] = {"City": {"price": 200, "materials": 140}}
    file["money"]["hour_of_work_after_the_shift"] = 0
    can = {"Ana": ["Cut"], "Ben": ["Weld"], "Cleo": ["Weld"], "Dan": ["Paint", "Assemble"]}
    file["workers"] = {
        name: {"shift": "Day", "speed": dict.fromkeys(steps, 1)} for name, steps in can.items()
    }
    due = dict.fromkeys(["calm", "normal", "hard", "rush"], {"shortest": 26, "longest": 26})
    file["new_orders"] = {
        "orders_by_size": {"1": 1},
        "percent_on_monday_morning": 100,
        "last_arrival": "23:00",
        "colours": ["red"],
        "rush_percent": 0,
        "due_after_working_days": due,
    }
    offers = [offer("Saw", "Cut"), offer("Torch", "Weld"), offer("Spray gun", "Paint")]
    return file | {"bikes_per_day": 12, "machines_to_buy": offers, "money_to_invest": 1500}


def advice(
    file: dict[str, Any], folder: Path, capsys: pytest.CaptureFixture[str]
) -> tuple[str, dict[str, str]]:
    """The answer, and what the table says of each machine."""
    path = folder / "mine.json"
    path.write_text(json.dumps(file), "utf-8")
    assert main(["advice", "--runs", "20", "--factory", str(path)]) == 0
    said = capsys.readouterr().out
    answer, after = said.split("What was tried", 1)
    rows = [" ".join(line.split()) for line in after.split("\n\n")[0].splitlines()[2:]]
    of_each = [row.partition(" $") for row in rows]
    return " ".join(answer.split()), {name: dollar[1:] + rest for name, dollar, rest in of_each}


def test_the_machine_that_a_factory_lacks_is_bought_first_and_pays_what_one_can_work_out(
    slow_welding: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answer, tried = advice(slow_welding, tmp_path, capsys)
    # One machine welds 8 frames a day, so all 180 are welded on day 23, after 4 hours. The last
    # one is painted and assembled 20 minutes later: 22 days and 260 minutes.
    # Two weld 16 a day, so the 60 frames of the last Monday, day 11, are welded on day 14, after 6
    # hours. Two are ready then, and Dan paints and assembles both: 13 days and 400 minutes.
    # That is 9 days less 140 minutes of 480, or 8.7083 days of $420 in three weeks: $1,219.17 a
    # week. The new machine wears off a fourth of $30 a day, $37.50 a week. Left: $1,181.67.
    # $1,000 / $1,219.17 a week = 0.8 weeks, and 2 weeks until it is delivered.
    first = "Buy a Torch for $1,000: it brings $1,182 ± 0 more profit a week and is paid back in 3"
    assert first in answer
    # Two people can weld, so a third machine would only wear off. And the others wait for frames.
    assert "Then:" not in answer and "$500" in answer
    assert tried == {
        "Buy Torch": "$1,000 +1,182 ± 0 3 weeks",
        "Buy Saw": "$1,000 -38 ± 0 never",
        "Buy Spray gun": "$1,000 -38 ± 0 never",
    }


def test_the_next_machine_is_looked_for_with_the_first_one_there_until_the_money_is_spent(
    slow_welding: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Painting takes 40 minutes now, so one spray gun does 12 bikes a day. Two people can paint. A
    # day costs $510, and each of the 4 machines wears off $50 a week.
    slow_welding["models"]["City"]["minutes"]["Paint"] = 40
    slow_welding["workers"]["Eve"] = slow_welding["workers"]["Dan"]
    slow_welding["money"]["each_day"]["wear_of_the_machines"] = 40
    answer, tried = advice(slow_welding | {"money_to_invest": 2500}, tmp_path, capsys)
    # Alone a second spray gun would wait for frames.
    assert tried["Buy Spray gun"] == "$1,000 -50 ± 0 never"
    # The last of 180 frames is welded after 22 days and 240 minutes, and done 50 minutes later.
    # With two for welding they wait for paint. That is 11 bikes on a Monday, when the first frame
    # comes after 70 minutes, and 12 on the other days: 59 a week. The last one is done on day 16,
    # after 50 minutes. 7.5 days less: $1,275 a week, less $50.
    assert "Buy a Torch for $1,000: it brings $1,225 ± 0 more profit a week" in answer
    # With two of both nothing waits. The last two frames are welded after 13 days and 360 minutes,
    # painted 40 minutes later, and assembled one after the other: 13 days and 420 minutes. A day
    # and 110 minutes less: $208.96 a week, less $50. $1,000 / $208.96 = 4.8 weeks, and 2 to
    # deliver it.
    assert "Then: buy a Spray gun for $1,000: it brings $159 ± 0 more profit a week" in answer
    assert "paid back in 7 weeks" in answer and answer.count("uy a") == 2

    answer, tried = advice(slow_welding | {"money_to_invest": 999}, tmp_path, capsys)
    assert "Buy nothing" in answer
    assert "It would pay to buy a Torch, but that costs $1,000" in answer
    assert tried["Buy Torch"].endswith("not enough money")


def test_where_a_person_is_missing_and_not_a_machine_the_advice_is_to_buy_nothing(
    slow_welding: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    del slow_welding["workers"]["Cleo"]
    answer, tried = advice(slow_welding, tmp_path, capsys)
    assert "Buy nothing" in answer and "people are missing" in answer
    assert tried["Buy Torch"] == "$1,000 -38 ± 0 never"


def test_a_machine_is_sold_only_if_its_money_is_worth_more_than_its_work_for_as_long_as_it_lasts(
    slow_welding: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    slow_welding["machines"] += [{"id": "cut-2", "step": "Cut"}, {"id": "weld-2", "step": "Weld"}]
    answer, tried = advice(slow_welding, tmp_path, capsys)
    # Each of 6 machines wears off $5 a day, so one of $1,000 lasts 200 days or 40 weeks. Nobody
    # needs the second saw: $400 for it is $10 a week for that long. It costs $600 less than a new
    # one, and wears off no $25 a week any more: 24 weeks.
    assert "Sell cut-2 for $400: that is $10 ± 0 more profit a week, and after 24 weeks" in answer
    # The second one for welding would bring $400 at once too, but it earns $1,219.17 a week.
    assert tried["Sell weld-2"] == "$400 -1,209 ± 0 never"
    # The last machine for a step is never sold.
    assert "Sell paint" not in tried


def test_the_gain_that_is_shown_is_that_of_weeks_that_did_not_choose_the_machine(
    slow_welding: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    slow_welding["step_time_variation_percent"] = 40  # so that no week is like another
    _, tried = advice(slow_welding, tmp_path, capsys)

    # The other way to know it: play the weeks that judge in a factory that has the machine already.
    def earned(factory: Factory) -> list[float]:
        runs = Runs(factory, "tuning").started(JUDGING)
        return [aim(week) for week in play_many(runs, [load_expert().rule])[0]]

    without = load_factory(tmp_path / "mine.json")
    slow_welding["machines"].append({"id": "weld-2", "step": "Weld"})
    with_it = Factory.model_validate(slow_welding)
    gaps = [one - other for one, other in zip(earned(with_it), earned(without), strict=True)]
    gain = statistics.fmean(gaps) - 37.5  # what it wears off
    margin = 2.093 * statistics.stdev(gaps) / 20**0.5  # Student's t for 20 runs
    shown, shown_margin = tried["Buy Torch"].removeprefix("$1,000 ").split()[:3:2]
    assert float(shown.replace(",", "")) == pytest.approx(gain, abs=0.51)
    assert margin > 1
    assert float(shown_margin.replace(",", "")) == pytest.approx(margin, abs=1.01)


def test_a_machine_that_only_looked_good_by_luck_is_not_bought(
    slow_welding: dict[str, Any],
) -> None:
    factory = Factory.model_validate(slow_welding)
    file, numbers = factory.model_dump(mode="json"), factory_for_rust(factory)
    search = bikefactory_core.Advice(file, numbers, luck_for_rust(factory), "oldest-first", 20)
    # The runs are not played here: this is what they earned. First the factory of today, then with
    # the Saw, the Torch and the Spray gun. On the 10 runs that choose, the Torch brings $500.
    assert search.go_on([0] * 20 + [500] * 10 + [0] * 10) is None
    # On the 20 that judge, it brings $401 in one and costs $300 in the next one: $50.50 on average,
    # less $37.50 that it wears off.
    advice = search.go_on([0] * 40 + [401, -300] * 10 + [0] * 20)
    assert advice is not None and not advice["found"] and advice["money_left"] == 1500
    lucky = advice["only_looked_good"]
    assert lucky is not None and (lucky["name"], lucky["extra"]) == ("Torch", 13)
    assert lucky["margin"] > 100 and lucky["weeks_until_paid_back"] is None
