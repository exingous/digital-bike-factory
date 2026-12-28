"""Machines for several steps, several bikes or several people (D-063), worked out by hand. The
random days of test_simulated_day.py, test_money.py and test_stock.py meet all the rest."""

import json
import random
from pathlib import Path
from typing import Any

import pytest
from test_rules import network

from bikefactory.factory import Factory, FactoryError, load_factory
from bikefactory.orders import Day, bikes_in_a_row
from bikefactory.rules import (
    Network,
    Rule,
    RuleName,
    Weights,
    facts_in,
    method_called,
    new_network,
)
from bikefactory.simulator import BlockedEvent, Breakdown, JobEvent, RideEvent, Simulation

ROOT = Path(__file__).parents[1]
FILE = ROOT / "data/tiny-large-machines.json"
BEN_AND_CHLOE = {
    "Ben": {"shift": "Day", "speed": {"Paint": 1.0}},
    "Chloé": {"shift": "Day", "speed": {"Paint": 0.8, "Assemble": 1.0}},
}


def changed(**changes: Any) -> Factory:
    return Factory.model_validate(json.loads(load_factory(FILE).model_dump_json()) | changes)


def a_day(factory: Factory, *lines: str) -> Day:
    """An order for each line, like "City red 16:00": the time is the deadline. A second time says
    when it comes, else that is 08:00."""
    orders = []
    for number, line in enumerate(lines, start=1):
        model, colour, deadline, *comes = line.split()
        order = {"id": f"O{number}", "model": model, "colour": colour, "deadline": deadline}
        orders.append(order | {"quantity": 1, "release": (comes or ["08:00"])[0]})
    day = {"id": "day", "source": "test", "orders": orders}
    return Day.model_validate(day, context={"factory": factory})


def started(
    factory: Factory, *lines: str, breakdowns: tuple[Breakdown, ...] = (), luck: int = 100
) -> Simulation:
    """`a_day` with these lines. Every job takes `luck` percent of the planned time."""
    planned = a_day(factory, *lines)
    exactly = {bike.id: dict.fromkeys(factory.steps, luck) for bike in bikes_in_a_row(planned)}
    return Simulation(factory, planned, exactly, breakdowns)


def jobs(played: Simulation) -> list[tuple[int, int, str, str]]:
    """Start, end, machine, and who and what was there, like "Ben, Chloé: O3, O4"."""
    done = []
    people: dict[str, list[str]] = {}
    at_work: dict[str, tuple[int, list[str]]] = {}
    for event in played.log():
        if not isinstance(event, JobEvent):
            continue
        machine = event.trio.machine
        if event.what == "choice":
            people[machine] = [event.trio.worker]
        elif event.what == "helps":
            people[machine].append(event.trio.worker)
        elif event.what == "start":
            at_work.setdefault(machine, (event.minute, []))[1].append(event.trio.order)
        elif event.what in ("end", "pause") and machine in at_work:
            start, bikes = at_work.pop(machine)
            there = f"{', '.join(people[machine])}: {', '.join(bikes)}"
            done.append((start, event.minute, machine, there))
    return sorted(done)


def test_a_day_with_two_steps_in_one_go_and_several_bikes_agrees_with_the_one_worked_by_hand() -> (
    None
):
    day = started(
        load_factory(FILE), "City red 16:00", "Kids blue 16:00", "City red 16:00", "Kids red 16:00"
    )
    day.play("oldest-first")
    assert jobs(day) == [
        # The bike that came first goes first, to whoever is the quickest with it.
        (0, 20, "saw", "Ana: O1"),
        # Cut and welded in one go: 24 minutes. Ben cuts at 0.8 and welds at 1.2. The slowest
        # counts: 24 / 0.8.
        (0, 30, "tube machine", "Ben: O2"),
        (20, 40, "saw", "Ana: O3"),
        # O1 is cut already. The machine takes its 24 minutes all the same, at 1.2.
        (30, 50, "tube machine", "Ben: O1"),
        (40, 50, "saw", "Ana: O4"),
        # The tunnel needs both of them, and Chloé paints at 0.8: 32 / 0.8. O2 waits here too, but
        # it is blue.
        (50, 90, "paint tunnel", "Ben, Chloé: O1"),
        (90, 110, "tube machine", "Ben: O3"),
        (90, 120, "assemble", "Chloé: O1"),
        (110, 130, "tube machine", "Ben: O4"),
        # O3 and O4 are here now, but O2 came before them. From red to blue takes 15 minutes more.
        (130, 185, "paint tunnel", "Ben, Chloé: O2"),
        (185, 202, "assemble", "Chloé: O2"),
        (202, 257, "paint tunnel", "Ben, Chloé: O3, O4"),  # both red: in and out together
        (257, 287, "assemble", "Chloé: O3"),
        (287, 304, "assemble", "Chloé: O4"),
    ]
    assert day.finished() == {"O1": 120, "O2": 202, "O3": 287, "O4": 304}
    # An hour of a machine costs $3, also with 2 bikes in it: 55 minutes are $2.75 for both.
    energy = {entry.order: entry.cents for entry in day.entries() or () if entry.minute == 257}
    assert energy == {"O3": -138, "O4": -137}


def breaking(
    breakdowns: tuple[Breakdown, ...], *lines: str, luck: int = 100, **changes: Any
) -> Simulation:
    money = json.loads(load_factory(FILE).model_dump_json())["money"]
    minutes = {"shortest": 1, "longest": 60}
    factory = changed(
        models={"City": {"minutes": {"Paint": 25}}, "Kids": {"minutes": {"Assemble": 20}}},
        workers=BEN_AND_CHLOE,
        mechanics={"Max": {"shift": "Day"}},
        breakdowns={"small": {"average_per_day": 0, "hands_on_minutes": minutes}},
        money=money | {"repair_parts": {"small": 0}},
        **changes,
    )
    return started(factory, *lines, breakdowns=breakdowns, luck=luck)


def test_after_a_breakdown_each_bike_goes_on_with_its_share_of_the_job() -> None:
    tunnel = {"id": "tunnel", "step": "Paint", "bikes": 3, "people": 2, "minutes": 400}
    assemble = {"id": "assemble", "step": "Assemble"}
    broken = Breakdown(60, "tunnel", "small", 30)
    until_it_breaks = [
        (0, 60, "tunnel", "Ben, Chloé: O1, O2"),  # it would take 400 / 0.8 = 500 minutes
        (60, 80, "assemble", "Chloé: O3"),  # she is free as soon as the tunnel breaks
    ]

    # Both go on when it is repaired, with the 440 minutes that are left, until 16:50.
    bikes = "City red 16:00", "City red 16:00", "Kids red 16:00"
    day = breaking((broken,), *bikes, machines=[tunnel, assemble])
    day.play("oldest-first")
    assert jobs(day) == [*until_it_breaks, (90, 530, "tunnel", "Ben, Chloé: O1, O2")]
    # Their shift ends at 16:00, after 480 minutes. 50 more for both, at $15 an hour: $25.
    extra = [e.cents for e in day.entries() or () if e.reason == "work after the shift"]
    assert extra == [-1_250, -1_250]

    # A new bike goes in with them, and needs all of the 500 minutes.
    day = breaking((broken,), *bikes, "City red 16:00 09:10", machines=[tunnel, assemble])
    day.play("oldest-first")
    assert jobs(day) == [*until_it_breaks, (90, 590, "tunnel", "Ben, Chloé: O1, O2, O4")]

    # With a booth beside it nobody has to wait for the repair. 440 of 500 minutes are 88%, and 88%
    # of the 25 minutes there are 22.
    booth = {"id": "booth", "step": "Paint"}
    both = Breakdown(0, "booth", "small", 30), broken  # else they would begin there
    day = breaking(both, *bikes, machines=[tunnel, assemble, booth])
    day.play("oldest-first")
    alone = [(60, 82, "booth", "Ben: O1"), (82, 104, "booth", "Ben: O2")]
    assert jobs(day) == sorted([*until_it_breaks, *alone])


def test_a_machine_that_only_says_its_minutes_breaks_like_any_other() -> None:
    """25 minutes of work by plan. With bad luck it takes 33, and it breaks after 32 of them."""
    for minutes in {}, {"minutes": 25}:
        robot = {"id": "robot", "step": "Paint"} | minutes
        broken = Breakdown(32, "robot", "small", 10)
        machines = [robot, {"id": "assemble", "step": "Assemble"}]
        day = breaking((broken,), "City red 16:00", luck=130, machines=machines)
        day.play("oldest-first")
        assert jobs(day) == [(0, 32, "robot", "Ben: O1"), (42, 43, "robot", "Ben: O1")]


def test_bikes_leave_a_large_machine_as_there_is_room_and_share_a_cart() -> None:
    tiny = load_factory(ROOT / "data/tiny-factory.json")
    machines = [{"id": machine.id, "step": machine.step} for machine in tiny.machines]
    factory = Factory.model_validate(
        json.loads(tiny.model_dump_json())
        | {
            "machines": [
                one | ({"bikes": 3, "minutes": 30} if one["step"] == "Paint" else {})
                for one in machines
            ],
            "models": {"City": {"minutes": {"Paint": 25, "Assemble": 60}}},
            "workers": BEN_AND_CHLOE,
            "waiting_places_per_machine": {"Assemble": 2},
            "carts": {"number": 1},
            "money": None,
        }
    )
    day = started(factory, *["City red 16:00"] * 4)
    # Ben paints. So that Chloé does not, whoever assembles is asked for first.
    while options := day.trios():
        first = [n for n, trio in enumerate(options) if trio.step == "Assemble"]
        first += [n for n, trio in enumerate(options) if trio.worker == "Ben"]
        if not first:
            break
        day.choose(first[0])
    log = day.log()
    # At 30 there are 2 places for the 3 painted bikes. The cart takes both. It drives 48 m from the
    # door and 30 m with them, at 60 m a minute. At 32 Chloé takes one of them, and O3 gets
    # the place. Only then can the next job start in the tunnel, and the next cart needs a minute.
    assert [(e.minute, e.what, e.order) for e in log if isinstance(e, BlockedEvent)] == [
        (30, "blocked", "O3"),
        (32, "moved on", "O3"),
        (62, "blocked", "O4"),
        (92, "moved on", "O4"),
    ]
    rides = [event.ride for event in log if isinstance(event, RideEvent)]
    assert [(ride.order, ride.fetches, ride.arrives) for ride in rides] == [
        ("O1", 31, 32),
        ("O2", 31, 32),
        ("O3", 33, 33),
        ("O4", 93, 93),
    ]
    painted = [job for job in jobs(day) if job[2] == "paint"]
    assert painted == [(0, 30, "paint", "Ben: O1, O2, O3"), (32, 62, "paint", "Ben: O4")]
    assert day.finished() == {"O1": 92, "O2": 152, "O3": 212, "O4": 272}


def test_whoever_chooses_says_which_bikes_go_in_and_when_it_is_enough() -> None:
    tunnel = {"id": "tunnel", "step": "Paint", "bikes": 4, "minutes": 25}
    model = {"minutes": {"Paint": 25}}
    ben = {"Ben": BEN_AND_CHLOE["Ben"]}
    alone = changed(machines=[tunnel], models={"City": model}, workers=ben, money=None)
    booth = {"id": "booth", "step": "Paint"}
    with_booth = changed(machines=[booth, tunnel], models={"City": model}, workers=ben, money=None)

    def first_job(factory: Factory, rule: Rule, *lines: str) -> str:
        day = started(factory, *(lines or ["City red 16:00"] * 5))
        day.play(rule)
        return next(f"{machine}, {there}" for start, _, machine, there in jobs(day) if start == 0)

    def weights(**counts: float) -> Weights:
        named = {
            "together": "bikes that can be on the machine together",
            "full": "goes in too: share of the machine that is full",
            "always": "goes in too: always 1",
        }
        nothing = dict.fromkeys(facts_in(with_booth), 0.0)
        return Weights(nothing | {named[name]: weight for name, weight in counts.items()})

    # One more goes in as long as the sum is not below 0: 0.5 - 0.25, then 0.5 - 0.5.
    half_full = weights(together=1, full=-1, always=0.5)
    assert first_job(with_booth, half_full) == "tunnel, Ben: O1, O2, O3"
    assert first_job(with_booth, weights(together=1)) == "tunnel, Ben: O1, O2, O3, O4"
    assert first_job(with_booth, weights(together=-1)) == "booth, Ben: O1"
    # A network can say it too. Here only how many bikes go in counts for the first of them.
    for counts, machine in (1, "tunnel"), (-1, "booth"):
        together = ("bikes that can be on the machine together", 0)
        reads_it = network({together: 1, ("own 0", 0): 1, ("last", 0): counts}, large=True)
        assert first_job(with_booth, reads_it).startswith(machine)
    # These have numbers by chance.
    sizes = set()
    for seed in range(20):
        luck = random.Random(seed)
        numbers = [n or luck.gauss(0, 1) for n in new_network(seed, with_large=True).numbers]
        sizes.add(first_job(alone, Network(numbers)).count("O"))
    assert {1, 4} <= sizes

    # All the others fill it up, with the bikes that they would start first.
    names: list[RuleName] = ["quickest-first", "expert", "genetic", "network"]
    for rule in [*(method_called(name).rule for name in names), new_network(1, with_large=True)]:
        assert first_job(alone, rule).count("O") == 4
    # The expert rule sees what a large machine is good for: 4 bikes in the time of one.
    expert = method_called("expert").rule
    assert first_job(with_booth, expert).startswith("tunnel, Ben: O1, O2, O3, O4")
    assert first_job(with_booth, expert, "City red 16:00") == "booth, Ben: O1"
    lines = [f"City red {hour}:00" for hour in (16, 15, 14, 13, 12, 11)]
    assert first_job(alone, "oldest-first", *lines) == "tunnel, Ben: O1, O2, O3, O4"
    assert first_job(alone, "closest-deadline", *lines) == "tunnel, Ben: O6, O5, O4, O3"


def test_a_large_machine_that_makes_no_sense_is_refused_with_the_reason(tmp_path: Path) -> None:
    def refused(machine: str, **changes: Any) -> str:
        data = json.loads(FILE.read_text("utf-8"))
        data["same_as"] = str(ROOT / "data/tiny-factory.json")
        data["machines"] = [
            one | (changes if one["id"] == machine else {}) for one in data["machines"]
        ]
        file = tmp_path / "factory.json"
        file.write_text(json.dumps(data), "utf-8")
        with pytest.raises(FactoryError) as error:
            load_factory(file)
        return str(error.value)

    for message, reason in {
        refused("tube machine", also=["Wash"]): "unknown step 'Wash'",
        refused("tube machine", also=["Weld", "Cut"]): "it does 'Cut' already",
        refused("tube machine", also=["Weld", "Assemble"]): "'Paint' comes between them",
        refused("tube machine", step="Weld", also=["Cut"]): "must be 'Cut', the first one",
        refused("paint tunnel", in_one_go=True): "needs `also`",
        refused("tube machine", colour_change_minutes=3): "it doesn't do 'Paint'",
        refused("paint tunnel", people=3): "needs 3 who know 'Paint', and never more than 2",
        refused("paint tunnel", bikes=0): "greater than 0",
    }.items():
        assert reason in message
