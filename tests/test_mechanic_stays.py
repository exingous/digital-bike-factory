"""Mechanics who stay after the shift to end a repair (D-051), worked out by hand. The random days
of test_simulated_day.py check the same rules in odder factories."""

import json

from test_conversions import workshop
from test_rules import EXPERT

from bikefactory.factory import Factory, MechanicStays
from bikefactory.money_report import earned
from bikefactory.orders import Day
from bikefactory.report import summary
from bikefactory.simulator import Breakdown, RepairEvent, Simulation

MIDNIGHT, NEXT_MORNING = 960, 1440


def two_shifts(tiny: Factory, **changes: object) -> Factory:
    """Two saws and one table to assemble. Max repairs until 16:00 and Mia until midnight. Whoever
    stays gets $18 an hour, and stays for 4 hours at most."""
    shifts = {"Day": {"start": "08:00", "end": "16:00"}, "Late": {"start": "16:00", "end": "24:00"}}
    speed = dict.fromkeys(tiny.steps, 1.0)
    both = {
        "shifts": shifts,
        "workers": {
            "Ana": {"shift": "Day", "speed": speed},
            "Eve": {"shift": "Late", "speed": speed},
        },
        "mechanics": {"Max": {"shift": "Day"}, "Mia": {"shift": "Late"}},
        "conversions": None,
        "mechanic_stays": {"allowed": True, "at_most_hours": 4},
    }
    return workshop(tiny, **both | changes)


def played(factory: Factory, *breakdowns: Breakdown) -> tuple[Simulation, str]:
    """Two days. On the second one a Kids bike is ordered at 08:00: an hour at the table."""
    kids = {"id": "O1", "model": "Kids", "quantity": 1, "deadline": 900}
    days = [
        Day.model_validate(
            {"id": "d", "source": "test", "orders": orders}, context={"factory": factory}
        )
        for orders in ([], [kids])
    ]
    run = Simulation(factory, days, {"day 2 O1": dict.fromkeys(factory.steps, 100)}, breakdowns)
    run.play(EXPERT)
    text = summary(factory, days, run) + "\n" + earned(factory, days, run)
    return run, "\n".join(" ".join(line.split()) for line in text.splitlines())


def repairs(run: Simulation) -> list[tuple[int, str, str, str]]:
    return [
        (event.minute, event.repair.mechanic, event.what, event.repair.machine)
        for event in run.log()
        if isinstance(event, RepairEvent)
    ]


def test_a_repair_that_ends_in_the_night_costs_no_time_in_the_morning_and_the_report_says_it(
    factory: Factory,
) -> None:
    # At 23:30 the table breaks for 40 minutes, and a saw for an hour.
    breakdowns = Breakdown(930, "assemble", "small", 40), Breakdown(930, "cut-1", "small", 60)
    run, shown = played(two_shifts(factory), *breakdowns)

    assert repairs(run) == [
        (930, "Mia", "sent", "assemble"),
        (MIDNIGHT, "Mia", "stays", "assemble"),
        (MIDNIGHT + 10, "Mia", "repaired", "assemble"),  # and then she goes home
        (NEXT_MORNING, "Max", "sent", "cut-1"),  # he is free for it
        (NEXT_MORNING + 60, "Max", "repaired", "cut-1"),
    ]
    assert run.finished() == {"day 2 O1": NEXT_MORNING + 60}  # begun at 08:00
    # 10 minutes at $18 an hour. No worker stayed, and nobody counts Mia as one.
    assert "\nMechanics who stayed after the shift to end a repair: 1, 10 min for $3\n" in shown
    assert "\nMia assemble day 1 24:00 10 min day 2 00:10 $3\n" in shown
    assert "\nMechanics who stay -$3.00 -$1.50 -$3.00 1 repair\n" in shown
    assert "\nWork after the shift $0.00 $0.00 $0.00 0 jobs\n" in shown

    # Where nobody stays, Max begins the day at the table: the bike is 10 minutes later.
    slow, shown = played(two_shifts(factory, mechanic_stays=None), *breakdowns)
    assert repairs(slow)[1:3] == [
        (MIDNIGHT, "Mia", "stopped", "assemble"),
        (NEXT_MORNING, "Max", "sent", "assemble"),
    ]
    assert slow.finished() == {"day 2 O1": NEXT_MORNING + 70}
    assert "who stay" not in shown


def test_in_the_afternoon_he_only_stays_if_the_next_mechanic_has_another_repair_to_do(
    factory: Factory,
) -> None:
    table = Breakdown(450, "assemble", "small", 60)  # Max is at it from 15:30, and it needs 30 more
    here = two_shifts(factory)

    def from_four_on(*others: Breakdown) -> list[tuple[int, str, str, str]]:
        return [event for event in repairs(played(here, table, *others)[0]) if event[0] >= 480]

    # Mia goes on with it at 16:00, at the usual wage.
    goes_on = [
        (480, "Max", "stopped", "assemble"),
        (480, "Mia", "sent", "assemble"),
        (510, "Mia", "repaired", "assemble"),
    ]
    assert from_four_on() == goes_on
    # Two saws are broken too. She begins with one of them. At 16:30 he is done and goes home: he
    # doesn't begin with the other one.
    saws = Breakdown(460, "cut-1", "small", 120), Breakdown(470, "cut-2", "small", 120)
    assert from_four_on(*saws) == [
        (480, "Max", "stays", "assemble"),
        (480, "Mia", "sent", "cut-1"),
        (510, "Max", "repaired", "assemble"),
        (600, "Mia", "repaired", "cut-1"),
        (600, "Mia", "sent", "cut-2"),
        (720, "Mia", "repaired", "cut-2"),
    ]
    # With a second mechanic in the evening, only one saw is left for the two of them: he goes home.
    mechanics = {"Max": {"shift": "Day"}, "Mia": {"shift": "Late"}, "Moe": {"shift": "Late"}}
    run, _ = played(two_shifts(factory, mechanics=mechanics), table, saws[0])
    assert [event for event in repairs(run) if event[0] == 480] == [
        (480, "Max", "stopped", "assemble"),
        (480, "Mia", "sent", "assemble"),
        (480, "Moe", "sent", "cut-1"),
    ]
    # A saw that nobody can repair yet, because its part comes at 16:01, is no reason to stay.
    assert from_four_on(Breakdown(460, "cut-1", "large", 10, 21))[:3] == [
        *goes_on[:2],
        (510, "Mia", "repaired", "assemble"),
    ]


def test_he_stays_for_4_hours_at_most_and_not_when_the_run_is_over(factory: Factory) -> None:
    def at_midnight(minute: int, minutes: int) -> str:
        run, _ = played(two_shifts(factory), Breakdown(minute, "assemble", "small", minutes))
        return repairs(run)[1][2]

    assert at_midnight(950, 10 + 240) == "stays"
    assert at_midnight(950, 10 + 241) == "stopped"
    # After the last closing nobody uses the machine any more.
    assert at_midnight(NEXT_MORNING + 950, 10 + 1) == "stopped"


def test_where_it_is_switched_off_the_factory_is_the_one_without_it(factory: Factory) -> None:
    without = two_shifts(factory, mechanic_stays=None)
    off = MechanicStays(allowed=False, at_most_hours=4)
    switched_off = without.model_copy(update={"mechanic_stays": off})
    broken = Breakdown(930, "assemble", "small", 40)
    assert played(switched_off, broken)[1] == played(without, broken)[1]
    assert json.loads(switched_off.model_dump_json()) == json.loads(without.model_dump_json())
