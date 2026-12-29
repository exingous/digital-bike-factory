"""The boss buys, moves and sells machines while the factory works (D-058, D-059)."""

import json
import re
from pathlib import Path

import pytest

from bikefactory.cli import main
from bikefactory.factory import DataError, Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY, Day, bikes_in_a_row
from bikefactory.report import journey
from bikefactory.runs import Runs
from bikefactory.simulator import JobEvent, MachineEvent, RideEvent, Simulation

DATA = Path(__file__).parents[1] / "data"
FILE = DATA / "factory-with-machines-to-buy.json"

HALL = [
    "#   #   #   #   #   #   #   #",
    "IN  .   .   .   .   .   .   #",
    "#   c   C1  w   W1  .   .   #",
    "#   a   A1  p   P1  .   .   #",
    "OUT .   .   .   .   .   .   #",
    "#   #   #   #   #   #   #   #",
]
OFFERS = [
    {"id": "Saw", "step": "Cut", "price": 400, "sold_for": 100},
    {"id": "Torch", "step": "Weld", "price": 200, "sold_for": 50},
    {"id": "Laser", "step": "Cut", "price": 1500, "sold_for": 0},
]
BUY = "day 1: buy Saw for row 3, column 7"


@pytest.fixture
def hall(factory: Factory) -> Factory:
    """The tiny factory with more room, and two people who know how to cut."""
    data = json.loads(factory.model_dump_json())
    data["map"]["squares"] = HALL
    data["carts"] = {"number": 1}
    data["workers"] = {
        "Ana": {"shift": "Day", "speed": {"Cut": 1, "Assemble": 1}},
        "Ben": {"shift": "Day", "speed": {"Cut": 1, "Weld": 1, "Paint": 1}},
    }
    more = {"there_after_working_days": 1, "moving_takes_hours": 2, "where_from": "invented"}
    data["machines_to_buy"] = [offer | more for offer in OFFERS]
    return Factory.model_validate(data | {"money_to_invest": 700})


def two_bikes_each_morning(factory: Factory, days: int) -> list[Day]:
    order = {"model": "City", "quantity": 1, "deadline": "16:00"}
    orders = [order | {"id": "O1"}, order | {"id": "O2"}]
    return [
        Day.model_validate(
            {"id": f"day {number}", "source": "test", "orders": orders},
            context={"factory": factory},
        )
        for number in range(1, days + 1)
    ]


def start(factory: Factory, *changes: str, days: int = 2) -> Simulation:
    all_days = two_bikes_each_morning(factory, days)
    bikes = [bike.id for bike in bikes_in_a_row(all_days)]
    as_planned = {bike: dict.fromkeys(factory.steps, 100) for bike in bikes}
    return Simulation(factory, all_days, as_planned, changes=changes)


def play(factory: Factory, *changes: str, days: int = 2) -> Simulation:
    played = start(factory, *changes, days=days)
    played.play()
    return played


def news(played: Simulation) -> list[tuple[int, str, str]]:
    return [
        (event.minute, event.machine, event.what.removeprefix("machine "))
        for event in played.log()
        if isinstance(event, MachineEvent)
    ]


def cuts(played: Simulation) -> list[tuple[int, str]]:
    log = [event for event in played.log() if isinstance(event, JobEvent)]
    begun = [e for e in log if (e.what, e.trio.step) == ("start", "Cut")]
    return sorted((event.minute, event.trio.machine) for event in begun)


def metres_to_welding(played: Simulation, machine: str) -> set[int]:
    rides = [event.ride for event in played.log() if isinstance(event, RideEvent)]
    from_it = [ride for ride in rides if ride.machine == machine]
    return {ride.loaded_metres for ride in from_it if ride.next_step == "Weld"}


def machine_money(played: Simulation) -> list[tuple[int, str, int]]:
    about_machines = ("machine bought", "worth of a bought machine") + (
        "machine sold",
        "worth of a sold machine",
    )
    entries = [entry for entry in played.entries() or () if entry.reason in about_machines]
    return [(entry.minute, entry.reason, entry.cents) for entry in entries]


DAY_2, DAY_3 = MINUTES_PER_DAY, 2 * MINUTES_PER_DAY
MIDNIGHT = 16 * 60  # the factory opens at 08:00


def test_a_bought_machine_is_delivered_and_used_and_the_run_pays_what_it_wears_off(
    hall: Factory,
) -> None:
    played = play(hall, BUY)
    assert news(played) == [(0, "Saw", "ordered"), (DAY_2, "Saw", "delivered")]
    # Day 1: one after the other. Day 2: both at once.
    assert cuts(played) == [(0, "cut"), (20, "cut"), (DAY_2, "Saw"), (DAY_2, "cut")]
    # Along the aisles, squares of 6 m: 3 from C1 to the area w, 5 from the new place.
    assert metres_to_welding(played, "cut") == {18}
    assert metres_to_welding(played, "Saw") == {30}
    # The 4 machines wear off $30 a day. New, those for Cut and Weld cost 400 and 200. Nobody
    # offers the other two: each counts as the average offer, 700. So the saw loses
    # 30 x 400 / 2000 = $6 a day.
    assert machine_money(played) == [
        (0, "machine bought", -400_00),
        (DAY_2 + MIDNIGHT, "worth of a bought machine", 394_00),
    ]


def test_one_can_follow_a_bike_that_was_on_a_bought_machine(hall: Factory) -> None:
    played = play(hall, BUY)
    log = played.log()
    on_the_saw = [e.trio.order for e in log if isinstance(e, JobEvent) and e.trio.machine == "Saw"]
    shown = journey(hall, two_bikes_each_morning(hall, 2), played, on_the_saw[0])
    assert re.search(r"^Cut +Saw +", shown, re.MULTILINE)


def test_a_moved_machine_stands_still_first_and_then_works_at_its_new_place(hall: Factory) -> None:
    played = play(hall, "day 2: move C1 to row 3, column 7")
    assert news(played) == [(DAY_2, "cut", "taken down"), (DAY_2 + 120, "cut", "moved")]
    assert cuts(played) == [(0, "cut"), (20, "cut"), (DAY_2 + 120, "cut"), (DAY_2 + 140, "cut")]
    assert metres_to_welding(played, "cut") == {18, 30}
    assert machine_money(played) == []


def test_a_sold_machine_leaves_its_square_for_another_one_and_a_sale_costs_more_than_it_brings(
    hall: Factory,
) -> None:
    changes = [BUY, "day 3: sell cut", "day 3: move Saw to row 3, column 3"]
    played = play(hall, *changes, days=3)
    assert news(played)[2:] == [
        (DAY_3, "cut", "on sale"),
        (DAY_3, "cut", "sold"),
        (DAY_3, "Saw", "taken down"),
        (DAY_3 + 120, "Saw", "moved"),
    ]
    assert cuts(played)[4:] == [(DAY_3 + 120, "Saw"), (DAY_3 + 140, "Saw")]
    # A new one costs $400, and it lost 3 x $6 since the first day.
    assert machine_money(played)[1:] == [
        (DAY_3, "machine sold", 100_00),
        (DAY_3 + MIDNIGHT, "worth of a bought machine", 388_00),
        (DAY_3 + MIDNIGHT, "worth of a sold machine", -382_00),
    ]


def test_a_sold_machine_stays_until_another_one_works_at_its_step(hall: Factory) -> None:
    played = play(hall, BUY, "day 3: move Saw to row 4, column 7", "day 3: sell cut", days=3)
    assert news(played)[-2:] == [(DAY_3 + 120, "Saw", "moved"), (DAY_3 + 120, "cut", "sold")]
    assert cuts(played)[4:] == [(DAY_3, "cut"), (DAY_3 + 20, "cut")]


def test_nobody_converts_the_last_machine_of_a_step_after_a_sale(hall: Factory) -> None:
    # Else nobody could cut any more, and no bike of day 3 would ever be finished. The genetic
    # algorithm did that with the last test bench, and every place filled up with bikes.
    data = json.loads(hall.model_dump_json()) | {"mechanics": {"Max": {"shift": "Day"}}}
    data["conversions"] = {"allowed": True, "families": [["Cut", "Weld"]], "minutes": 60}
    data["conversions"]["missed_after_hours"] = 12
    played = start(Factory.model_validate(data), BUY, "day 3: sell cut", days=3)
    while played.conversions() or played.trios():
        cutters = [n for n, it in enumerate(played.conversions()) if it.old_step == "Cut"]
        if played.now >= DAY_3 and cutters:
            played.convert(cutters[0])
        elif played.conversions():
            played.convert(None)
        else:
            played.choose(0)
    assert None not in played.finished().values()


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        (["day 1: buy Saw for row 3, column 5"], "machine weld (W1) stands at row 3, column 5"),
        (["day 1: buy Saw for row 1, column 2"], "there is a wall at row 1, column 2"),
        (["day 1: buy Saw for row 2, column 2"], "then nobody can come in"),
        ([BUY, "day 2: buy Saw for row 4, column 7"], "it costs $400, and $300 is left"),
        (["day 1: buy Laser for row 3, column 7"], "it costs $1,500, and $700 is left"),
        (["day 1: buy Crane for row 3, column 7"], "nobody offers that. On offer: Saw, Torch, L"),
        (["day 3: buy Saw for row 3, column 7"], "the run ends on day 2"),
        (["buy a saw"], 'write it like "day 6: buy Paint booth for row 4, column 8"'),
        (["day 1: buy Saw"], "say where"),
        ([BUY, "day 1: move Saw to row 4, column 7"], "it is only delivered on day 2"),
        ([BUY, "day 1: sell cut"], "then no machine could do 'Cut'"),
        ([BUY, "day 2: sell cut", "day 2: sell cut"], "it is sold already"),
        (["day 1: sell cut-7"], "no machine is called 'cut-7'"),
        (["day 1: sell paint"], "nobody knows what one gets for it"),
        (["day 1: move paint to row 3, column 7"], "nobody knows how long that takes"),
        ([BUY, "day 2: buy Torch for row 3, column 7"], "machine Saw (C2) stands at row 3, colu"),
    ],
)
def test_what_cannot_be_done_is_refused_with_the_reason(
    hall: Factory, changes: list[str], reason: str
) -> None:
    with pytest.raises(DataError) as refused:
        play(hall, *changes)
    assert f'"{changes[-1]}": ' in str(refused.value) and reason in str(refused.value)


def test_until_the_delivery_a_run_is_the_same_as_without_the_machine() -> None:
    run = Runs(load_factory(FILE), "tuning").run(5000, "normal", 10)
    bench = "day 1: buy Gear bench for row 4, column 8"
    with_it = Simulation(
        run.factory, run.days, run.variation, run.breakdowns, changes=[bench], whose_luck="somebody"
    )
    without = Simulation(run.factory, run.days, run.variation, run.breakdowns)
    for played in (with_it, without):
        played.play()
    delivered = 10 * MINUTES_PER_DAY
    ordered, *others = [event for event in with_it.log() if event.minute < delivered]
    assert isinstance(ordered, MachineEvent)
    assert others == [event for event in without.log() if event.minute < delivered]


def test_a_boss_plays_a_month_and_buys_a_machine_in_week_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    month = ["run", "--pool", "tuning", "--week", "1", "--days", "20", "--factory", str(FILE)]
    assert main([*month, "--change", "day 6: buy Gear bench for row 4, column 8"]) == 0
    shown = capsys.readouterr().out
    assert "day 6 08:00  Gear bench is bought for $5,000. It is delivered on day 16 08:00." in shown
    assert "day 16 08:00  Gear bench is delivered. It stands at row 4, column 8. From" in shown
    assert "Left to invest: $45,000" in shown

    assert main([*month, "--change", "day 6: buy Paint booth for row 4, column 9"]) == 2
    assert "machine weld-5 (W5) stands at row 4, column 9" in capsys.readouterr().err
