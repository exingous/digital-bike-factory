"""What `bikefactory run` says about a day, checked against days worked out by hand."""

import json
from pathlib import Path
from typing import Any

import pytest

from bikefactory.cli import main
from bikefactory.factory import Factory
from bikefactory.orders import Day
from bikefactory.report import journey, summary
from bikefactory.simulator import Breakdown, Simulation

ROOT = Path(__file__).parents[1]
TINY = ROOT / "data/tiny-factory.json"
Output = pytest.CaptureFixture[str]


def words(text: str) -> list[str]:
    """The lines with the column padding removed."""
    return [" ".join(line.split()) for line in text.splitlines()]


def write(path: Path, data: object) -> str:
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def a_day(*lines: dict[str, object]) -> dict[str, object]:
    orders = [
        {"id": f"O{number}", "model": "City", "quantity": 1} | line
        for number, line in enumerate(lines, start=1)
    ]
    return {"id": "d", "source": "test", "orders": orders}


def factory_with(**changes: object) -> dict[str, Any]:
    tiny: dict[str, Any] = json.loads(TINY.read_text(encoding="utf-8"))
    return tiny | changes


def with_a_mechanic(**changes: object) -> Factory:
    """The tiny factory, where machines can break. Max works from 08:00 to 16:00."""
    sizes = {
        size: {"average_per_day": 1, "hands_on_minutes": {"shortest": 30, "longest": 60}}
        for size in ("small", "large")
    }
    return Factory.model_validate(
        factory_with(mechanics={"Max": {"shift": "Day"}}, breakdowns=sizes, **changes)
    )


def run(factory: Factory, days: list[Day], breakdowns: list[Breakdown]) -> Simulation:
    ids = [f"day {n} {o.id}" for n, day in enumerate(days, start=1) for o in day.orders]
    if len(days) == 1:
        ids = [order.id for order in days[0].orders]
    as_planned = {order: dict.fromkeys(factory.steps, 100) for order in ids}
    played = Simulation(factory, days, as_planned, breakdowns)
    played.play()
    return played


def day_of(factory: Factory, *lines: dict[str, object]) -> Day:
    return Day.model_validate(a_day(*lines), context={"factory": factory})


def test_it_says_who_was_on_time_how_late_the_others_were_and_which_steps_were_busy(
    tmp_path: Path, capsys: Output
) -> None:
    # The tiny factory, times of D-009. O1 alone: 17 + 25 + 25 + 30 minutes, done 09:37, so
    # 37 late. O2, a Kids bike from 12:00: 9 + 13 + 20 + 17, done 12:59. O3 from 15:00 is
    # painted at 16:07, when the only assembler left has gone home.
    day = write(
        tmp_path / "day.json",
        a_day(
            {"deadline": "09:00", "rush": True},
            {"model": "Kids", "release": "12:00", "deadline": "14:00"},
            {"release": "15:00", "deadline": "15:30"},
        ),
    )

    assert main(["run", day, "--factory", str(TINY)]) == 0
    shown = words(capsys.readouterr().out)

    assert "On time: 1 of 3 orders, 33.3%" in shown
    assert "Finished late: 1" in shown
    assert "O1 09:00 09:37 37 min" in shown
    assert "Not finished: 1, 1 of them past their deadline" in shown
    assert "O3 15:30 waiting for Assemble" in shown
    # Of the 480 minutes of the shift: weld 25 + 13 + 25 = 63. Paint 25 + 20 + the 18 before
    # 16:00 = 63. Assemble 30 + 17 = 47. Cut 17 + 9 + 17 = 43.
    # In all 216 minutes, of 4 x 480 for the machines and 3 x 480 for the workers.
    assert "Busy: machines 11%, workers 15% of their shift hours" in shown
    for row in ["Weld 1 13%", "Paint 1 13%", "Assemble 1 10%", "Cut 1 9%"]:
        assert row in shown


def test_the_three_parts_of_a_breakdown_add_up_to_the_time_the_machine_was_out() -> None:
    factory = with_a_mechanic()
    days = [day_of(factory, {"release": 480, "deadline": 500})] * 3
    day_3 = 2 * 1440
    breakdowns = [
        # 09:00 on day 1, the part takes 30 hours. Max starts at 15:00 on day 2, goes home at
        # 16:00 and ends the second hour on day 3 at 09:00.
        Breakdown(60, "weld", "large", 120, 30 * 60),
        Breakdown(90, "cut", "small", 30),  # Max comes at once: done 10:00
        Breakdown(100, "assemble", "small", 30),  # so this one waits 20 minutes for him
        Breakdown(day_3 + 450, "paint", "small", 60),  # 15:30: half done when the run ends
    ]

    shown = words(summary(factory, days, run(factory, days, breakdowns)))

    # In all: the part 30h; the mechanic 16h + 20 min + 8h; the work 2h + 3 x 30 min.
    assert "Breakdowns: 4. Machines were broken 57h50 in all, nights included:" in shown
    assert "30h00 waiting for a part, 24h20 waiting for a mechanic, 3h30 of hands-on work." in shown
    # Came after, waiting for the part, waiting for a mechanic, hands-on work.
    assert (
        "weld large day 1 09:00 30h00 30h00 16h00 2h00 in 2 visits day 3 09:00" in shown
    )  # 16:00 on day 2 to 08:00 on day 3 is 16 hours without Max
    assert "assemble small day 1 09:40 20 min 0 min 20 min 30 min day 1 10:30" in shown
    assert "paint small day 3 15:30 0 min 0 min 8h00 30 min of 1h00 not yet" in shown


def test_the_journey_of_a_paused_job_shows_the_pause_the_wait_and_the_rest() -> None:
    # The example of D-022: a 20-minute weld starts at 09:50 and the machine breaks at 10:00.
    # The repair ends at 11:00, and the last 10 minutes at 11:10.
    welding = with_a_mechanic(
        models={"City": {"minutes": {"Weld": 20}}},
        workers={"Ben": {"shift": "Day", "speed": {"Weld": 1.0}}},
    )
    days = [day_of(welding, {"release": 110, "deadline": 180})]
    played = run(welding, days, [Breakdown(120, "weld", "small", 60)])

    shown = words(journey(welding, days, played, "O1"))

    assert "Weld weld Ben 0 min 09:50 10:00 10 min machine broke" in shown
    assert "Weld weld Ben 1h00 11:00 11:10 10 min the rest" in shown
    assert "Finished 11:10: 10 min late, counting opening hours only." in shown
    assert "Jobs stopped by a breakdown: O1 (weld)" in words(summary(welding, days, played))


def test_several_days_say_the_day_also_for_a_bike_finished_after_midnight(
    tmp_path: Path, capsys: Output
) -> None:
    factory = factory_with(
        shifts={"Day": {"start": "08:00", "end": "24:00"}},
        models={"City": {"minutes": {"Cut": 20}}},  # Ana takes 17
    )
    path = write(tmp_path / "factory.json", factory)
    day = write(tmp_path / "day.json", a_day({"release": "23:50", "deadline": "23:55"}))
    two_days = ["run", day, day, "--factory", path]

    assert main(two_days) == 0
    shown = words(capsys.readouterr().out)
    assert "day 1 O1 day 1 23:55 day 2 00:07 5 min" in shown  # late until midnight only
    assert "Cut 1 1%" in shown  # only the 10 minutes before midnight, of 960 a day

    assert main([*two_days, "--order", "day 2 O1"]) == 0
    assert "Cut cut Ana 0 min day 2 23:50 day 3 00:07 17 min" in words(capsys.readouterr().out)

    assert main([*two_days, "--order", "O1"]) == 2
    assert "day 1 O1" in capsys.readouterr().err  # says how to write it
