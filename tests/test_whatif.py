"""What a bad day costs (D-041), in a factory where a boss can work it out."""

import json
from pathlib import Path
from typing import Any

import pytest

from bikefactory.cli import main
from bikefactory.factory import Factory

ROOT = Path(__file__).parents[1]


@pytest.fixture
def file(factory: Factory, tmp_path: Path) -> Path:
    """Each Monday 60 bikes are ordered, and none is ever late. A frame is welded in an hour, on
    one machine, and everything else takes 10 minutes. Open from 16:00 to 24:00.

    So 8 frames are welded in a day, and the 180 of three weeks on day 23, after 4 hours. The last
    one is painted and assembled 20 minutes later: 22 days and 260 minutes, and nothing is paid
    after that. A day costs $420: 4 people $80 each, rent $50, office $20, and $30 that the
    machines wear off. That is $52.50 an hour.
    """
    data: dict[str, Any] = json.loads(factory.model_dump_json())
    del data["map"]
    data["shifts"] = {"Day": {"start": "16:00", "end": "24:00"}}
    minutes = {"Cut": 10, "Weld": 60, "Paint": 10, "Assemble": 10}
    data["models"] = {"City": {"minutes": minutes}}
    data["money"]["bikes"] = {"City": {"price": 200, "materials": 140}}
    data["money"]["hour_of_work_after_the_shift"] = 0
    can = {"Ana": ["Cut"], "Ben": ["Weld"], "Cleo": ["Weld"], "Dan": ["Paint", "Assemble"]}
    data["workers"] = {
        name: {"shift": "Day", "speed": dict.fromkeys(steps, 1)} for name, steps in can.items()
    }
    data["new_orders"] = {
        "orders_by_size": {"1": 1},
        "percent_on_monday_morning": 100,
        "last_arrival": "23:00",
        "colours": ["red"],
        "rush_percent": 0,
        "due_after_working_days": dict.fromkeys(
            ["calm", "normal", "hard", "rush"], {"shortest": 26, "longest": 26}
        ),
    }
    path = tmp_path / "mine.json"
    path.write_text(json.dumps(data | {"bikes_per_day": 12}), "utf-8")
    return path


def more_profit(file: Path, capsys: pytest.CaptureFixture[str], *changes: str) -> str:
    """With the expert rule, in a week: what the table says."""
    options = [word for change in changes for word in ("--change", change)]
    assert main(["whatif", "--runs", "20", "--factory", str(file), *options]) == 0
    rows = capsys.readouterr().out.splitlines()
    [row] = [row for row in rows if row.startswith("Profit a week")]
    return " ".join(row.split()[-3:])


DOWN = "day 8 at 18:30: 1 of 1 welding machines down for 4 hours"  # in the middle of a job


def test_a_machine_that_is_down_costs_what_one_can_work_out(
    file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # The frame keeps its half hour. All ends 4 hours later: $210, or $70 a week. The last frame is
    # welded at 24:00 then, and painted the next morning.
    assert more_profit(file, capsys, DOWN) == "-70 ± 0"
    # Two days more on top of that: $840.
    assert more_profit(file, capsys, DOWN, "day 10: weld down for 2 days") == "-350 ± 0"


def test_a_change_that_makes_no_sense_is_explained(
    file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for change, why in {
        "2 of 5 welding machines down for 4 hours": "this factory has 1 machine for Weld",
        "day 20: weld down for 1 day": "orders come on day 1 to 15",
        "day 8 at 09:00: weld down for 1 day": "the factory is closed at 09:00",
        "a storm": 'write it like "3 of 5 welding machines down for 4 hours"',
    }.items():
        assert main(["whatif", "--factory", str(file), "--change", change]) != 0
        assert why in capsys.readouterr().err
