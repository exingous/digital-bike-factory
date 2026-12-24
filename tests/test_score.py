"""The score of a run (D-027), against runs worked out by hand."""

import json
from pathlib import Path
from typing import Any

import pytest

from bikefactory.cli import main
from bikefactory.factory import Factory
from bikefactory.orders import Day
from bikefactory.simulator import Simulation

ROOT = Path(__file__).parents[1]


def one_worker(minutes: int, closes: str = "16:00") -> dict[str, Any]:
    """The tiny factory, open from 08:00 to midnight, with only Ana, from 08:00 to `closes`.
    A bike is one job of `minutes` minutes."""
    tiny: dict[str, Any] = json.loads((ROOT / "data/tiny-factory.json").read_text(encoding="utf-8"))
    return tiny | {
        "shifts": {"Day": {"start": "08:00", "end": closes}},
        "steps": ["Cut"],
        "machines": [{"id": "cut-1", "step": "Cut"}, {"id": "cut-2", "step": "Cut"}],
        "map": None,  # it shows the machines of the tiny factory
        "money": None,  # it has a price for each of its models
        "models": {"City": {"minutes": {"Cut": minutes}}},
        "workers": {"Ana": {"shift": "Day", "speed": {"Cut": 1.0}}},
        "paint_change": {"step": "Cut", "minutes": 0},
    }


def a_day(*orders: dict[str, object]) -> dict[str, Any]:
    return {
        "id": "d",
        "source": "test",
        "orders": [{"model": "City", "quantity": 1} | order for order in orders],
    }


def report(folder: Path, capsys: pytest.CaptureFixture[str], *days: dict[str, Any]) -> list[str]:
    """What `bikefactory run` prints for these days, when a bike takes two hours."""
    factory = folder / "factory.json"
    factory.write_text(json.dumps(one_worker(120)), encoding="utf-8")
    files = [folder / f"day-{number}.json" for number in range(len(days))]
    for file, day in zip(files, days, strict=True):
        file.write_text(json.dumps(day), encoding="utf-8")
    assert main(["run", *map(str, files), "--factory", str(factory)]) == 0
    return [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]


# Ana takes the closest deadline first, two hours each, and goes home at 16:00.
SMALL_DAY: list[dict[str, object]] = [
    {"id": "O1", "deadline": "10:00"},  # 08:00 to 10:00, exactly on time: 1 point
    {"id": "O2", "deadline": "11:00", "release": "08:30", "rush": True},
    # ... 10:00 to 12:00, 1 h late: 3 x 0.5 x 7/8 = 1.3125
    {"id": "O3", "deadline": "12:00"},  # 12:00 to 14:00, 2 h late: 0.5 x 6/8 = 0.375
    {"id": "O4", "deadline": "20:00"},  # 14:00 to 16:00, on time: 1
    {"id": "O5", "deadline": "23:00"},  # never finished: 0, and 1 h late at midnight
    {"id": "O6", "deadline": 1440},  # never finished, due the next day: still 0
]


def test_a_small_day_with_a_rush_order_gets_the_score_worked_out_by_hand(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Won 1 + 1.3125 + 0.375 + 1 = 3.6875 of 3 + 5 = 8 points: 46.09.
    # Lateness (60 + 120 + 60) / 6 orders = 40 minutes.
    # In the factory: O1 120 minutes, O2 210, O3 360, O4 480, and O5 and O6 until midnight, when the
    # run ends: 960 each. Together 3090 / 6 orders = 515 minutes = 8h35.
    # The order of the file changes nothing.
    for orders in (SMALL_DAY, SMALL_DAY[::-1]):
        shown = report(tmp_path, capsys, a_day(*orders))
        assert "Score: 46.1 of 100" in shown
        assert "On time: 2 of 6 orders, 33.3%" in shown
        assert any(line.startswith("Average lateness: 40 min") for line in shown)
        assert any(line.startswith("Time in the factory: 8h35 per order") for line in shown)
        assert "Not finished: 2, 1 of them past their deadline" in shown


def test_the_other_goals_count_hours_in_the_factory_and_changes_of_colour() -> None:
    colour_change = {"paint_change": {"step": "Cut", "minutes": 8}}
    factory = Factory.model_validate(one_worker(10) | colour_change)
    colours = ["red", "blue", "green", "green", "red"]
    orders: list[dict[str, object]] = [
        {"id": colour + str(place), "deadline": f"{10 + place}:00", "colour": colour}
        for place, colour in enumerate(colours)
    ]
    day = Day.model_validate(a_day(*orders), context={"factory": factory})
    played = Simulation(factory, day, {order.id: {"Cut": 100} for order in day.orders})
    played.play()

    # Ana has two machines, and their first colours cost nothing: red at 08:10, blue at 08:20. Then
    # one is changed to green, 08:38 and 08:48, and one to red, 09:06. All were there at 08:00.
    summary = played.summary()
    assert summary is not None
    assert summary.hours_in_factory == pytest.approx((10 + 20 + 38 + 48 + 66) / 60 / 5)
    assert summary.colour_changes == 2


def test_the_days_that_only_finish_what_is_left_do_not_make_everybody_look_idle(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Ana works all 8 hours of the first day, on one of two machines, and 4 hours of the second.
    shown = report(tmp_path, capsys, a_day(*SMALL_DAY), a_day())

    assert "Busy: machines 50%, workers 100% of their shift hours" in shown


def test_lateness_counts_only_the_minutes_the_factory_is_open() -> None:
    def alone(deadline: str, closes: str = "16:00") -> tuple[int, float]:
        """An order that arrives when it is due and takes 10 minutes, in a run of two days."""
        factory = Factory.model_validate(one_worker(10, closes))
        order: dict[str, object] = {"id": "O1", "release": deadline, "deadline": deadline}
        days = [
            Day.model_validate(day, context={"factory": factory}) for day in (a_day(order), a_day())
        ]
        played = Simulation(factory, days, {"day 1 O1": {"Cut": 100}})
        played.play()
        score = played.score()
        assert score is not None
        return played.minutes_late()["day 1 O1"], round(score, 4)

    # Ana is home at 16:00, so she does these from 08:00 to 08:10 the next day.
    assert alone("23:50") == (20, round(50 * 460 / 480, 4))
    assert alone("16:11") == (479, round(50 * 1 / 480, 4))
    assert alone("16:10") == (480, 0)  # exactly 8 hours: nothing left to win
    # Started at 23:55 and finished at 00:05: only the minutes before midnight count.
    assert alone("23:55", closes="24:00") == (5, round(50 * 475 / 480, 4))


def test_a_run_without_orders_has_no_score(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "No score: this run has no orders." in report(tmp_path, capsys, a_day())
