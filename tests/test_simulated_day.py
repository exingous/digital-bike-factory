"""Days played by the simulator (D-020 to D-023, D-025)."""

import json
import random
import statistics
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest
from random_days import (
    cramped,
    in_batches,
    small_breakdowns,
    small_day,
    small_factory,
    with_carts,
    with_conversions,
    with_express_parts,
    with_large_machines,
    with_mechanics_called_in,
    with_mechanics_who_stay,
)
from rule_check import Help, Offer, check_run, enough_rest, follow_the_mechanics

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import Day, bikes_in_a_row
from bikefactory.rules import ExpertSettings, Rule, load_expert, load_genetic, load_network
from bikefactory.runs import Runs
from bikefactory.simulator import (
    AskedForEvent,
    BlockedEvent,
    Breakdown,
    BreakdownEvent,
    Call,
    CallEvent,
    CartRuleEvent,
    ConversionEvent,
    DeliveryEvent,
    DirectorEvent,
    Event,
    ExpressEvent,
    ExpressPart,
    FewerLeftEvent,
    HiredEvent,
    IllEvent,
    JobEvent,
    JoinsEvent,
    LeavesEvent,
    LessonEvent,
    MachineEvent,
    MissingEvent,
    Repair,
    RepairEvent,
    RideEvent,
    Simulation,
    UsedEvent,
    Variation,
    WaitEvent,
    draw_breakdowns,
    draw_variation,
)

ROOT = Path(__file__).parents[1]


def orders(factory: Factory, *lines: dict[str, object]) -> Day:
    data = {
        "id": "d",
        "source": "test",
        "orders": [
            {"id": f"O{number}", "model": "City", "quantity": 1, "deadline": 500} | line
            for number, line in enumerate(lines, start=1)
        ],
    }
    return Day.model_validate(data, context={"factory": factory})


def as_planned(factory: Factory, day: Day) -> Variation:
    return {bike.id: dict.fromkeys(factory.steps, 100) for bike in bikes_in_a_row(day)}


def edited(factory: Factory, **changes: object) -> Factory:
    # Without the map and the money: some of these factories have other machines and models.
    data = json.loads(factory.model_dump_json()) | {"map": None, "money": None}
    return Factory.model_validate(data | changes)


def with_a_mechanic(factory: Factory, **changes: object) -> Factory:
    """Max works from 08:00 to 16:00."""
    sizes = {
        size: {"average_per_day": 1, "hands_on_minutes": {"shortest": 30, "longest": 60}}
        for size in ("small", "large")
    }
    return edited(factory, mechanics={"Max": {"shift": "Day"}}, breakdowns=sizes, **changes)


def play(
    factory: Factory,
    day: Day,
    variation: Variation | None = None,
    breakdowns: tuple[Breakdown, ...] = (),
) -> Simulation:
    played = Simulation(factory, day, variation or as_planned(factory, day), breakdowns)
    played.play()
    return played


def jobs(played: Simulation) -> list[tuple[str, str, str, int, int]]:
    """Order, step, worker, start and end of every job, by start. For days without breakdowns."""
    log = [event for event in played.log() if isinstance(event, JobEvent)]
    ends = {(e.trio.order, e.trio.step): e.minute for e in log if e.what == "end"}
    return [
        (e.trio.order, e.trio.step, e.trio.worker, e.minute, ends[e.trio.order, e.trio.step])
        for e in log
        if e.what == "start"
    ]


def story_of(machine: str, played: Simulation) -> list[tuple[int, str]]:
    """What happened to one machine: the minute and the event."""
    story: list[tuple[int, str]] = []
    for event in played.log():
        if isinstance(event, JobEvent):
            where = event.trio.machine
        elif isinstance(event, BlockedEvent):
            where = event.machine
        elif isinstance(event, RideEvent):
            continue
        elif isinstance(event, ConversionEvent):
            where = event.conversion.machine
        elif isinstance(event, ExpressEvent):
            where = event.part.machine
        elif isinstance(event, CallEvent):
            where = event.call.machine
        elif isinstance(event, MachineEvent):
            where = event.machine
        elif isinstance(
            event,
            DeliveryEvent
            | UsedEvent
            | MissingEvent
            | WaitEvent
            | AskedForEvent
            | IllEvent
            | HiredEvent
            | JoinsEvent
            | LeavesEvent
            | FewerLeftEvent
            | LessonEvent
            | CartRuleEvent
            | DirectorEvent,
        ):
            continue
        else:
            where = (event.breakdown if event.what == "breakdown" else event.repair).machine
        if where == machine and event.what != "choice":
            story.append((event.minute, event.what))
    return story


def test_an_order_alone_finishes_at_the_minute_worked_out_by_hand(factory: Factory) -> None:
    # D-009: Ana cuts, Ben welds and paints, Chloé assembles.
    city = play(factory, orders(factory, {"model": "City"}))
    assert [end for *_, end in jobs(city)] == [17, 42, 67, 97]  # 17 + 25 + 25 + 30: 09:37
    kids = play(factory, orders(factory, {"model": "Kids"}))
    assert kids.finished() == {"O1": 59}  # 9 + 13 + 20 + 17
    # D-061: two bikes of one order go their own way. The second one is cut until 34. Ben has time
    # for it when he has painted the first one, at 67: 67 + 25 + 25 + 30.
    two = play(factory, orders(factory, {"quantity": 2}))
    assert two.finished() == {"O1-1": 97, "O1-2": 147}
    # D-025: 17 planned, +10% is 18.7, so 19.
    slow_cut = {"O1": {"Cut": 110, "Weld": 100, "Paint": 100, "Assemble": 100}}
    assert play(factory, orders(factory, {}), slow_cut).finished() == {"O1": 99}


def test_only_changing_from_one_colour_to_another_costs_time(factory: Factory) -> None:
    painting = edited(
        factory,
        models={"City": {"minutes": {"Paint": 25}}},
        paint_change={"step": "Paint", "minutes": 8},
    )
    colours: list[dict[str, object]] = [
        {"colour": "red"},  # 25: the first colour is free
        {"colour": "red"},  # 50
        {"colour": "blue"},  # 83 = 50 + 8 + 25
        {},  # 108: any colour will do, and the machine stays blue
        {"colour": "blue"},  # 133
    ]
    day = orders(painting, *({"deadline": n} | line for n, line in enumerate(colours)))

    assert list(play(painting, day).finished().values()) == [25, 50, 83, 108, 133]


def test_at_the_shift_change_started_jobs_are_finished_and_only_the_next_shift_starts_new_ones(
    factory: Factory,
) -> None:
    two_shifts = edited(
        factory,
        shifts={
            "Day": {"start": "08:00", "end": "16:00"},
            "Evening": {"start": "16:00", "end": "17:00"},
        },
        models={"City": {"minutes": {"Cut": 20}}, "Kids": {"minutes": {"Weld": 15}}},
        workers={
            name: {"shift": shift, "speed": {"Cut": 1.0, "Weld": 1.0}}
            for name, shift in {"Ana": "Day", "Bea": "Day", "Dan": "Evening"}.items()
        },
    )
    day = orders(
        two_shifts,
        {"release": 460},  # Ana, done at 16:00 exactly
        {"release": 470},  # the cut machine is free at 16:00: Ana and Bea have just left
        {"release": 479, "model": "Kids"},  # Bea starts at 15:59 and stays until it is done
        {"release": 480, "model": "Kids"},  # her machine is busy until 16:14, Dan until 16:20
        {"release": 540, "deadline": 540},  # 17:00: too late for everybody
    )
    played = play(two_shifts, day)

    assert jobs(played) == [
        ("O1", "Cut", "Ana", 460, 480),
        ("O3", "Weld", "Bea", 479, 494),
        ("O2", "Cut", "Dan", 480, 500),
        ("O4", "Weld", "Dan", 500, 515),
    ]
    assert played.finished()["O5"] is None


def test_the_built_in_rule_takes_the_closest_deadline_then_the_fastest_worker(
    factory: Factory,
) -> None:
    welders = edited(
        factory,
        models={"City": {"minutes": {"Weld": 30}}},
        workers={
            name: {"shift": "Day", "speed": {"Weld": speed}}
            for name, speed in {"Slow": 0.8, "Fast": 1.2, "Fast too": 1.2}.items()
        },
    )
    day = orders(welders, {"deadline": 300}, {"deadline": 200}, {"deadline": 200})

    # One machine. O2 and O3 are equal, so the first in the file; so are the two fast workers.
    assert [job[:3] for job in jobs(play(welders, day))] == [
        ("O2", "Weld", "Fast"),
        ("O3", "Weld", "Fast"),
        ("O1", "Weld", "Fast"),
    ]

    alone = edited(
        factory,
        paint_change={"step": "Paint", "minutes": 8},
        machines=[
            {"id": id, "step": step}
            for id, step in {"cut": "Cut", "weld": "Weld", "paint": "Paint", "new": "Paint"}.items()
        ],
        models={
            "Cargo": {"minutes": {"Paint": 25}},
            "City": {"minutes": {"Weld": 30}},
            "Kids": {"minutes": {"Cut": 10}},
        },
        workers={"Ana": {"shift": "Day", "speed": {"Cut": 1.0, "Weld": 1.0, "Paint": 1.0}}},
    )
    day = orders(
        alone,
        {"model": "Cargo", "colour": "red", "deadline": 100},
        {"model": "Kids", "release": 20},
        {"model": "City", "release": 10},
        {"model": "Cargo", "colour": "blue", "deadline": 200},
    )

    # Ana does everything. Blue goes to the new machine, because "paint" is red. O2 and O3 are
    # equal and O3 arrived first.
    starts = [event.trio for event in play(alone, day).log() if event.what == "start"]
    assert [(trio.order, trio.machine) for trio in starts] == [
        ("O1", "paint"),
        ("O4", "new"),
        ("O3", "weld"),
        ("O2", "cut"),
    ]


def test_a_job_whose_machine_breaks_goes_on_after_the_repair_with_the_minutes_it_had_left(
    factory: Factory,
) -> None:
    # The example of D-022: a 20-minute weld starts at 09:50 and the machine breaks at 10:00.
    # The repair ends at 11:00, so the last 10 minutes end at 11:10 = minute 190.
    welding = with_a_mechanic(
        factory,
        models={"City": {"minutes": {"Weld": 20}}},
        workers={"Ben": {"shift": "Day", "speed": {"Weld": 1.0}}},
    )
    day = orders(welding, {"release": 110})
    played = play(welding, day, breakdowns=(Breakdown(120, "weld", "small", 60),))

    assert story_of("weld", played) == [
        (110, "start"),
        (120, "breakdown"),
        (120, "pause"),
        (120, "sent"),
        (180, "repaired"),
        (180, "start"),
        (190, "end"),
    ]
    assert played.finished() == {"O1": 190}


def test_two_stopped_jobs_are_one_option_only_if_as_much_is_left_of_the_same_workers_job(
    factory: Factory,
) -> None:
    def offered(speeds: dict[str, float], second_breaks_at: int) -> list[tuple[str, str, int]]:
        """Two equal bikes with a weld of 20 minutes, both stopped, when a machine works again."""
        welding = with_a_mechanic(
            factory,
            models={"City": {"minutes": {"Weld": 20}}},
            workers={n: {"shift": "Day", "speed": {"Weld": speed}} for n, speed in speeds.items()},
            machines=[{"id": id, "step": "Weld"} for id in ("left", "right")]
            + [{"id": step, "step": step} for step in ("Cut", "Paint", "Assemble")],
        )
        day = orders(welding, {}, {})
        breakdowns = [
            Breakdown(5, "left", "small", 60),  # repaired at 65
            Breakdown(second_breaks_at, "right", "small", 60),  # after that
        ]
        run = Simulation(welding, day, as_planned(welding, day), breakdowns)
        for order in ("O1", "O2"):
            while run.repairs():
                run.send_mechanic(0)
            run.choose([trio.order for trio in run.trios()].index(order))
        while run.repairs():
            run.send_mechanic(0)
        assert run.now == 65
        return [(trio.order, trio.worker, trio.planned_minutes) for trio in run.trios()]

    # Ana welds O1 from 0 to 5, so 15 minutes are left. Then she starts O2 on the right machine.
    alone = {"Ana": 1.0}
    assert offered(alone, second_breaks_at=10) == [("O1", "Ana", 15)]  # 15 left of both
    assert offered(alone, second_breaks_at=12) == [("O1", "Ana", 15), ("O2", "Ana", 13)]
    # Ben starts O2 at 0 and needs 40 minutes, so 15 are left at 25. They are 7.5 for Ana.
    assert offered({"Ana": 1.0, "Ben": 0.5}, second_breaks_at=25) == [
        ("O1", "Ana", 15),
        ("O1", "Ben", 30),
        ("O2", "Ana", 8),
        ("O2", "Ben", 15),
    ]


def test_a_change_of_colour_that_a_breakdown_interrupts_has_to_be_done_again(
    factory: Factory,
) -> None:
    painting = with_a_mechanic(
        factory,
        models={"City": {"minutes": {"Paint": 25}}},
        paint_change={"step": "Paint", "minutes": 8},
        machines=[{"id": id, "step": "Paint"} for id in ("left", "right")]
        + [{"id": step, "step": step} for step in ("Cut", "Weld", "Assemble")],
    )
    day = orders(
        painting,
        {"colour": "red"},  # left, 0 to 25
        {"colour": "blue"},  # right, from 0; it breaks at 10, so 15 minutes are left
        {"colour": "red", "release": 60},
    )
    breakdowns = (
        Breakdown(10, "right", "small", 20),  # repaired at 30
        Breakdown(30, "left", "small", 20),  # changing to blue since 25; repaired at 50
    )

    # O2 goes back to the right machine, still blue: the 15 minutes from 30 to 45. The left one
    # never became blue, so O3 needs no change there: 60 to 85.
    finished = play(painting, day, breakdowns=breakdowns).finished()
    assert finished == {"O1": 25, "O2": 45, "O3": 85}


def test_a_shift_around_the_clock_goes_on_at_midnight(factory: Factory) -> None:
    always_open = with_a_mechanic(
        factory,
        shifts={"Day": {"start": "00:00", "end": "24:00"}},
        models={"City": {"minutes": {"Weld": 30}}},
        workers={"Ben": {"shift": "Day", "speed": {"Weld": 1.0}}},
    )
    days = [
        orders(always_open, {"release": 1425, "deadline": 1500}),
        orders(always_open, {"release": 30}),
    ]
    variation = {f"day {n} O1": dict.fromkeys(always_open.steps, 100) for n in (1, 2)}
    run = Simulation(always_open, days, variation, [Breakdown(1430, "weld", "small", 30)])
    run.play()

    # The mechanic starts at 23:50. At midnight one shift ends and the next begins at once, so
    # the repair still ends at 00:20 and the last 25 minutes of the weld at 00:45.
    assert run.finished() == {"day 1 O1": 1440 + 45, "day 2 O1": 1440 + 75}


def test_whoever_chooses_decides_which_broken_machine_is_repaired_first(factory: Factory) -> None:
    three_broken = with_a_mechanic(factory)
    day = orders(three_broken, {"release": 400})
    breakdowns = (
        Breakdown(10, "weld", "small", 60),  # until 70: then cut and paint are both waiting
        Breakdown(20, "paint", "small", 30),
        Breakdown(30, "cut", "small", 30),
    )
    run = Simulation(three_broken, day, as_planned(three_broken, day), breakdowns)
    run.send_mechanic(0)
    assert (run.now, [repair.machine for repair in run.repairs()]) == (70, ["cut", "paint"])
    other = run.copy()

    run.send_mechanic(0)
    assert (run.now, [repair.machine for repair in run.repairs()]) == (100, ["paint"])
    other.play()  # the built-in rule: no work waits for either, so the one that broke first
    assert story_of("paint", other)[1:3] == [(70, "sent"), (100, "repaired")]
    assert story_of("cut", other)[1:3] == [(100, "sent"), (130, "repaired")]


def test_a_large_breakdown_waits_for_its_part_then_for_the_mechanic_over_three_days(
    factory: Factory,
) -> None:
    broken = with_a_mechanic(
        factory,
        models={
            "City": {"minutes": {"Cut": 20, "Weld": 30, "Paint": 25, "Assemble": 35}},
            "Kids": {"minutes": {"Paint": 20}},
        },
    )
    monday = orders(broken, {"release": 100}, {"release": 480, "model": "Kids"})
    tuesday = wednesday = orders(broken, {"release": 480, "model": "Kids"})
    days = [monday, tuesday, wednesday]
    variation = {
        f"day {n} {order.id}": dict.fromkeys(broken.steps, 100)
        for n, day in enumerate(days, start=1)
        for order in day.orders
    }
    # 30 hours from Monday 09:00 is Tuesday 15:00.
    breakdowns = [Breakdown(60, "weld", "large", 120, 30 * 60), Breakdown(90, "cut", "small", 30)]
    run = Simulation(broken, days, variation, breakdowns)
    run.play()

    tuesday_8, wednesday_8 = 1440, 2880
    assert story_of("cut", run)[:3] == [(90, "breakdown"), (90, "sent"), (120, "repaired")]
    assert story_of("weld", run) == [
        (60, "breakdown"),
        (tuesday_8 + 420, "sent"),  # 15:00, the part is there
        (tuesday_8 + 480, "stopped"),  # 16:00, one hour done and one to go
        (wednesday_8, "sent"),
        (wednesday_8 + 60, "repaired"),
        (wednesday_8 + 60, "start"),  # the bike of Monday
        (wednesday_8 + 85, "end"),
    ]
    assert run.finished() == {
        "day 1 O1": wednesday_8 + 85 + 25 + 30,  # welded, then painted and assembled
        "day 1 O2": tuesday_8 + 20,  # it came at 16:00: nobody works before 08:00
        "day 2 O1": wednesday_8 + 20,
        "day 3 O1": None,  # the run is over
    }


def test_a_bike_without_a_place_blocks_its_machine_and_the_longest_blocked_gets_the_next_one(
    factory: Factory,
) -> None:
    # Two machines to cut, one to weld, and one place before it.
    cramped = edited(
        factory,
        machines=[
            {"id": id, "step": step}
            for id, step in {
                "left": "Cut",
                "right": "Cut",
                "weld": "Weld",
                "paint": "Paint",
            }.items()
        ],
        waiting_places_per_machine={"Weld": 1},
        models={
            "City": {"minutes": {"Cut": 10, "Weld": 40}},
            "Slow": {"minutes": {"Cut": 35, "Weld": 40}},
            "Kids": {"minutes": {"Paint": 15}},
            "Part": {"minutes": {"Cut": 10}},
        },
        workers={
            "Ana": {"shift": "Day", "speed": {"Cut": 1.0, "Paint": 1.0}},
            "Bea": {"shift": "Day", "speed": {"Cut": 1.0}},
            "Ben": {"shift": "Day", "speed": {"Weld": 1.0}},
        },
    )
    day = orders(
        cramped,
        {"model": "City", "deadline": 100},
        {"model": "Slow", "deadline": 400},
        {"model": "City", "release": 5, "deadline": 200},
        {"model": "City", "release": 5, "deadline": 300},
        {"model": "Kids", "release": 30},
        {"model": "Part", "release": 30},
    )
    played = play(cramped, day)

    # O1 is welded from 10 to 50. O3 is cut by 20 and takes the only place. O4 is cut by 30 and
    # blocks the left machine, O2 is cut by 35 and blocks the right one. Ana is free, so she
    # paints O5 meanwhile, but O6 finds no machine to be cut on.
    # At 50 Ben starts O3. O4 has been blocked longer than O2, which arrived before it, so O4 gets
    # the place, and in the same minute O6 gets the machine. At 90 he starts O4, and O2 moves on.
    blocked = [
        (event.minute, event.what, event.order, event.machine)
        for event in played.log()
        if isinstance(event, BlockedEvent)
    ]
    assert blocked == [
        (30, "blocked", "O4", "left"),
        (35, "blocked", "O2", "right"),
        (50, "moved on", "O4", "left"),
        (90, "moved on", "O2", "right"),
    ]
    assert ("O5", "Paint", "Ana", 30, 45) in jobs(played)
    assert ("O6", "Cut", "Ana", 50, 60) in jobs(played)
    assert played.finished() == {"O1": 50, "O2": 170, "O3": 90, "O4": 130, "O5": 45, "O6": 60}


def with_one_cart(factory: Factory, **changes: object) -> Factory:
    """The tiny factory with its map, where a cart now drives a square in half a minute.

    IN  .   .   .   .   .   #      In squares, along the aisles:
    #   c   C1  w   W1  .   #      IN to C1 3, C1 to w 3, w to C1 3
    #   a   A1  p   P1  .   #      IN to W1 5, W1 to p 6, p to P1 3, P1 to a 5
    OUT .   .   .   .   .   #      a to C1 12, C1 to p 10: c and a stand in the short way
    """
    drawn = json.loads((ROOT / "data/tiny-factory.json").read_text("utf-8"))["map"]
    return edited(
        factory,
        map=drawn | {"metres_per_square": 30, "metres_per_minute": 60},
        carts={"number": 1},
        **changes,
    )


def rides(played: Simulation) -> list[tuple[int, str, int, int, int, int]]:
    """Sent at, order, metres empty and with the bike, when it fetches the bike and arrives."""
    sent = [(e.minute, e.ride) for e in played.log() if isinstance(e, RideEvent)]
    return [
        (minute, r.order, r.empty_metres, r.loaded_metres, r.fetches, r.arrives)
        for minute, r in sent
    ]


def test_a_bike_waits_beside_its_machine_for_a_cart_and_the_next_one_on_the_machine(
    factory: Factory,
) -> None:
    # A minute to cut, 40 to weld, and two places before the weld.
    quick_cut = with_one_cart(
        factory,
        waiting_places_per_machine={"Weld": 2},
        models={"City": {"minutes": {"Cut": 1, "Weld": 40}}},
        workers={
            "Ana": {"shift": "Day", "speed": {"Cut": 1.0}},
            "Ben": {"shift": "Day", "speed": {"Weld": 1.0}},
        },
    )
    played = play(quick_cut, orders(quick_cut, {}, {}, {}, {}))

    # O1 is cut at 1. The cart needs 1.5 minutes to it and 1.5 to w: it is there at 1 + 3 = 4.
    # O2 is cut at 2 and gets the second place, but O1 stands beside the machine until 3 (2.5,
    # rounded up). Then O2 stands there, and the machine cuts O3 until 4. The cart is back at 4 + 3.
    # At 4 O1 is there. Ben starts it, which leaves a place for O3, but O2 stands there until 6.
    # O4 is cut from 6 to 7. O2 and O3 have the two places, so it stays until Ben starts O2 at 44.
    assert rides(played) == [
        (1, "O1", 90, 90, 3, 4),
        (4, "O2", 90, 90, 6, 7),
        (7, "O3", 90, 90, 9, 10),
        (44, "O4", 90, 90, 46, 47),
    ]
    assert story_of("cut", played) == [
        *[(0, "start"), (1, "end")],
        *[(1, "start"), (2, "end"), (2, "spot taken"), (3, "moved on")],
        *[(3, "start"), (4, "end"), (4, "blocked"), (4, "spot taken"), (6, "moved on")],
        *[(6, "start"), (7, "end"), (7, "blocked"), (44, "moved on")],
    ]
    assert played.finished() == {"O1": 44, "O2": 84, "O3": 124, "O4": 164}


def test_a_free_cart_takes_the_nearest_bike_even_after_closing_or_from_a_broken_machine(
    factory: Factory,
) -> None:
    # Open for the 15 minutes before midnight, when a day ends for the simulator too: minute 15 is
    # the last closing if nothing follows. O1 is welded, O2 cut and O3 painted from minute 0.
    short_day = with_one_cart(
        with_a_mechanic(factory),
        shifts={"Day": {"start": "23:45", "end": "24:00"}},
        models={
            "City": {"minutes": {"Weld": 10, "Paint": 5}},
            "Kids": {"minutes": {"Cut": 12, "Paint": 5}},
            "Cargo": {"minutes": {"Paint": 13, "Assemble": 5}},
        },
        workers={
            name: {
                "shift": "Day",
                "speed": {"Cut": 1.0, "Weld": 1.0, "Paint": 1.0, "Assemble": 1.0},
            }
            for name in ("Ana", "Ben", "Cleo")
        },
    )
    day = orders(short_day, {"model": "City"}, {"model": "Kids"}, {"model": "Cargo"})
    percents = as_planned(short_day, day)
    breakdown = [Breakdown(14, "cut", "small", 60)]
    only_today = Simulation(short_day, day, percents, breakdown)
    percents = {f"day 1 {order}": steps for order, steps in percents.items()}
    with_tomorrow = Simulation(short_day, [day, orders(short_day)], percents, breakdown)

    # At 16 the cart brings O1 to p: 2.5 minutes to W1 and 3 with the bike. O2 has waited at C1
    # since 12, and O3 at P1 since 13, but P1 is only 3 squares away and C1 is 10.
    # From a it is 6 minutes to C1, which is broken, and 5 more to p.
    # No job runs any more and everybody has left at 15, but every bike with a place gets there.
    for run, name in ((only_today, ""), (with_tomorrow, "day 1 ")):
        run.play()
        assert rides(run) == [
            (10, f"{name}O1", 150, 180, 13, 16),
            (16, f"{name}O3", 90, 150, 18, 20),
            (20, f"{name}O2", 360, 300, 26, 31),
        ]
    # The next jobs start when somebody is there again, a day later. One machine paints.
    starts = [e.minute for e in with_tomorrow.log() if e.what == "start"]
    assert starts == [0, 0, 0, 1440, 1440, 1445]


def test_the_factory_never_locks_up_for_ever() -> None:
    """With one place per machine, hardly any workers and many breakdowns, every bike is finished
    in the end, whoever chooses. In two of three factories carts bring the bikes, often only one.
    The last 100 have large machines (D-063)."""
    rest = [Day(id="rest", seed=0, orders=())] * 90
    blocked = waited_for_a_cart = 0
    for seed in range(400):
        luck = random.Random(f"cramped {seed}")
        factory = cramped(luck, small_factory(luck))
        if seed >= 300:
            factory = with_large_machines(luck, factory)
        if seed % 3:
            factory = with_carts(luck, factory)
        days = [small_day(luck, factory) for _ in range(3)]
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        played = Simulation(factory, [*days, *rest], variation, breakdowns)
        while options := played.repairs() or played.trios():
            (played.send_mechanic if played.repairs() else played.choose)(
                luck.randrange(len(options))
            )
        blocked += any(event.what == "blocked" for event in played.log())
        waited_for_a_cart += any(event.what == "spot taken" for event in played.log())
        assert None not in played.finished().values(), seed
    assert blocked > 250
    assert waited_for_a_cart > 30  # of 200 with carts: it takes a slow cart and a quick job


# Four days of the large factory take longer than all the small ones together.
@pytest.mark.parametrize(
    "seeds",
    [
        pytest.param(range(4, 700), id="small factories"),
        pytest.param(range(4), id="the large factory", marks=pytest.mark.long),
    ],
)
def test_the_rules_of_the_floor_hold_on_many_random_days(seeds: range) -> None:
    met: Counter[str] = Counter()
    large = load_factory(ROOT / "data/factory.json")
    rules: list[Rule] = ["oldest-first", "closest-deadline", "quickest-first"]
    expert = load_expert(ROOT / "data/expert-rule.json").rule
    assert isinstance(expert, ExpertSettings)
    rules.append(expert.model_copy(update={"conversion_must_ease": 0}))  # it converts more often
    for seed in seeds:
        luck = random.Random(seed)
        factory = large if seed < 4 else small_factory(luck)
        if seed >= 400:  # large machines (D-063)
            factory = with_large_machines(random.Random(f"large {seed}"), factory)
        days = [small_day(luck, factory) for _ in range(luck.randint(1, 3))]
        if seed < 4:  # then a day without new orders
            days = list(Runs(large, "tuning").run(seed, days=luck.randint(1, 2)).days)
        elif seed % 4 >= 2:
            factory = with_carts(random.Random(f"carts {seed}"), factory)
        if seed >= 4 and seed % 9 < 4:  # equal bikes, which are offered once
            days = [in_batches(random.Random(f"batches {seed}"), factory, day) for day in days]
        if seed % 7 == 1:  # no orders come on the last day, as on Saturday
            days.append(Day(id="rest", seed=0, orders=()))
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        if can_convert := seed % 5 < 4:
            factory = with_conversions(random.Random(f"conversions {seed}"), factory)
            can_convert = factory.machines_can_be_converted
        if can_hurry := seed % 7 < 5:
            factory = with_express_parts(random.Random(f"express {seed}"), factory)
        # The second one: so that a next shift begins at once.
        if can_stay := seed % 11 < 7 or factory.opens == "00:00":
            factory = with_mechanics_who_stay(random.Random(f"stays {seed}"), factory)
        if can_call := seed % 13 < 9:
            factory = with_mechanics_called_in(random.Random(f"called in {seed}"), factory)
        if can_wait := seed % 3 > 0:
            factory = factory.model_copy(update={"people_may_wait": True})
        if seed % 7 < 2:  # one machine is out for long, and when another has replaced it, all are
            first, *_ = machines = luck.sample(factory.machines, len(factory.machines))
            breakdowns.append(Breakdown(10, first.id, "small", 30, 900))
            breakdowns += [Breakdown(300, it.id, "small", 30, 900) for it in machines]
        if seed % 13 < 3:  # early in the morning, when whoever left late needs more rest
            many = luck.sample(factory.machines, min(4, len(factory.machines)))
            breakdowns += [Breakdown(5, machine.id, "small", 90) for machine in many]
        played = Simulation(factory, days, variation, breakdowns)
        offers: list[Offer] = []
        help_offered: list[Help] = []
        picks = []
        noes = Counter[str]()  # "nothing more now", to these questions
        log: list[Event] = []  # read bit by bit: the whole one at each choice would take minutes
        while (help := played.help()) or played.repairs() or played.conversions() or played.trios():
            options = played.repairs() or played.conversions() or played.trios()
            made = len(offers) + len(help_offered)
            log += played.log(since=len(log))
            if help:
                assert not options
                assert {ExpressPart: can_hurry, Call: can_call, Repair: can_stay}[type(help)]
                now = played.now
                if seed % 2:
                    played.pay_for_help(luck.random() < 0.5)
                else:
                    played.play(rules[seed // 2 % 4], stop_at=made + 1)
                paid = any(
                    event.what in ("express part", "called in", "stays")
                    for event in played.log(since=len(log))[:1]
                )
                help_offered.append((now, help, paid))
                continue
            offers.append((played.now, options))
            # One question at a time: the jobs come last.
            asked = [bool(played.repairs()), bool(played.conversions()), bool(played.trios())]
            assert sum(asked) == 1 and (can_convert or not played.conversions())
            if seed % 2 == 0:
                may_wait = played.may_wait() and asked[2]
                played.play(rules[seed // 2 % 4], stop_at=made + 1)
                new = played.log(since=len(log))
                starts = any(event.what == "choice" for event in new)
                noes["jobs"] += may_wait and not starts
            elif played.conversions() and luck.random() < 0.6:
                played.convert(None)
            elif played.may_start() and luck.random() < 0.2:
                played.choose(None)
            elif played.may_wait() and luck.random() < 0.3:
                assert can_wait
                noes["repairs" if played.repairs() else "jobs"] += 1
                (played.send_mechanic if played.repairs() else played.choose)(None)
            else:  # any choice at all must respect the rules
                place = luck.randrange(len(options))
                picks.append(options[place])
                choose = played.send_mechanic if played.repairs() else played.choose
                (played.convert if played.conversions() else choose)(place)
        log += played.log(since=len(log))
        assert log == played.log()
        chose = Counter(type(options[0]).__name__ for _, options in offers)
        paid_for = Counter(type(help).__name__ for _, help, _ in help_offered)
        happened = Counter(event.what for event in log)
        assert happened["sent"] == chose["Repair"] - noes["repairs"]
        assert played.choices_made() == [
            happened["choice"] + noes["jobs"],
            chose["Repair"],
            chose["Conversion"],
            paid_for["ExpressPart"],
            paid_for["Call"],
            paid_for["Repair"],  # done by a mechanic who may stay
            0,  # nobody has to buy material here
            happened["helps"],
            # No more bikes: not in the log.
            chose["Trio"] - happened["choice"] - noes["jobs"] - happened["helps"],
            0,  # nobody is seasonal here
            0,  # nobody can teach anybody here
            0,  # no bikes may wait beside their machine here
        ]

        finished = played.finished()
        asked_about = offers, help_offered
        replay = check_run(factory, days, variation, breakdowns, *asked_about, log, finished)
        for mechanic, work in follow_the_mechanics(factory, log).items():
            if can_call:  # else nothing says how much rest he needs
                assert factory.mechanic_called_in
                hours = replay.hours(factory.mechanics[mechanic].shift)
                assert enough_rest(work, hours, 60 * factory.mechanic_called_in.hours_of_rest)
                met["worked outside the shift more than once"] += len(work) > 1
        if seed % 2:
            chosen = [
                event.repair
                if event.what == "sent"
                else event.conversion
                if event.what == "converting"
                else event.trio
                for event in log
                if event.what in ("choice", "helps", "goes in too")
                or event.what == "sent"
                or event.what == "converting"
            ]
            assert chosen == picks

        met += replay.seen
        met["bike unfinished"] += None in finished.values()
        met["machine converted by the expert rule"] += (
            seed % 8 == 6 and replay.seen["machine converted"] > 0
        )
        met["machine broken at the end"] += bool(replay.broken)
        met["bike blocked at the end"] += bool(replay.blocked)
    if len(seeds) > 4:  # all 71 rare situations were met, or the days are too easy to prove much
        assert len(met) == 71 and min(met.values()) > 0, met.most_common()


def test_every_method_plays_as_if_each_of_several_equal_bikes_were_offered() -> None:
    """4 bikes in a row are equal here. In the second run they are of 4 models with the same
    numbers: that helps nobody to choose, but now each of them is offered. How long their jobs
    really take differs, and nobody is told."""
    data = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    names = {model: [f"{model} {n}" for n in range(4)] for model in data["models"]}
    for by_model in data["models"], data["money"]["bikes"]:
        for model in list(by_model):
            by_model |= dict.fromkeys(names[model], by_model[model])
            del by_model[model]
    factory = Factory.model_validate(data)
    days = Runs(load_factory(ROOT / "data/factory.json"), "tuning").run(1, days=2).days

    def play(rule: Rule, how_many_models: int) -> tuple[list[Event], int]:
        batches = []
        for day in days:
            orders = []
            for place, order in enumerate(day.orders):
                first, number = day.orders[place - place % 4], place % 4 % how_many_models
                changes = {"id": order.id, "model": names[first.model][number]}
                orders.append(first.model_copy(update=changes))
            batches.append(day.model_copy(update={"orders": tuple(orders)}))
        variation = draw_variation(factory, batches, "batches")
        breakdowns = draw_breakdowns(factory, "batches", days=2)
        run = Simulation(factory, batches, variation, breakdowns)
        run.play(rule)
        jobs = [event for event in run.log() if isinstance(event, JobEvent)]
        log = [replace(e, options=None) if isinstance(e, JobEvent) else e for e in run.log()]
        return log, sum(event.options or 0 for event in jobs)

    for rule in (
        "oldest-first",
        "closest-deadline",
        "quickest-first",
        load_expert(ROOT / "data/expert-rule.json").rule,
        load_genetic(ROOT / "data/genetic-algorithm.json").rule,
        load_network(ROOT / "data/network.json").rule,
    ):
        offered_once, once = play(rule, how_many_models=1)
        all_offered, all_of_them = play(rule, how_many_models=4)
        assert offered_once == all_offered
        assert once < all_of_them


def test_no_mechanic_of_the_large_factory_is_in_two_places_or_without_11_hours_of_rest() -> None:
    """Over 102 weeks with vans, mechanics who stay or are called in, and converted machines, all
    together. Each mechanic is followed by the log alone."""
    factory = load_factory(ROOT / "data/factory.json")
    factory = with_allowed(factory, True, "express_parts", "mechanic_stays", "mechanic_called_in")
    expert = load_expert(ROOT / "data/expert-rule.json").rule
    assert isinstance(expert, ExpertSettings)
    converts = expert.model_copy(update={"conversion_must_ease": 1.0})
    met: Counter[str] = Counter()
    for run in Runs(factory, "tuning").started(range(1, 35)):
        run.play(converts)
        log = run.log()
        met.update(event.what for event in log)
        for mechanic, work in follow_the_mechanics(factory, log).items():
            shift = range(0, 480) if mechanic == "Victor" else range(480, 960)
            assert enough_rest(work, shift, 11 * 60)
    assert min(met[what] for what in ("stays", "converting", "called in", "express part")) >= 5


def test_our_own_mechanic_comes_when_it_was_said_unless_something_else_breaks_first() -> None:
    """Over 5 weeks, by the log alone. This rule takes the shortest repair, and nobody comes from
    home or stays."""
    factory = load_factory(ROOT / "data/factory.json")
    factory = with_allowed(factory, True, "express_parts", "mechanic_stays", "mechanic_called_in")
    could_be_foreseen = 0
    for week in Runs(factory, "tuning").started(range(1, 6)):
        said: list[tuple[int, Call]] = []
        made = 0
        while (help := week.help()) or week.conversions() or week.repairs() or week.trios():
            if isinstance(help, Call):
                said.append((week.now, help))
            made += 1
            week.play("closest-deadline", stop_at=made)
        breaks = [event.minute for event in week.log() if isinstance(event, BreakdownEvent)]
        sent = [e for e in week.log() if isinstance(e, RepairEvent) and e.what == "sent"]
        for now, call in said:
            [came, *_] = (
                event.minute
                for event in sent
                if event.repair.machine == call.machine and event.minute >= now
            )
            if not any(now < minute <= min(came, call.instead_of) for minute in breaks):
                assert came == call.instead_of, call
                could_be_foreseen += 1
    assert could_be_foreseen > 40


def test_the_same_seeds_give_the_same_log_and_another_seed_changes_times_or_breakdowns() -> None:
    first, again, other_times, other_breakdowns = (
        two_large_days(times_seed, breakdowns_seed)
        for times_seed, breakdowns_seed in ((7, 7), (7, 7), (8, 7), (7, 8))
    )
    for run in (first, again, other_times, other_breakdowns):
        run.play()

    assert first.log() == again.log()
    assert first.log() != other_times.log()
    assert first.log() != other_breakdowns.log()


def with_allowed(factory: Factory, allowed: bool, *names: str) -> Factory:
    changes = {
        name: getattr(factory, name).model_copy(update={"allowed": allowed}) for name in names
    }
    return factory.model_copy(update=changes)


def two_large_days(
    times_seed: int = 7, breakdowns_seed: int = 7, more_choices: bool = False
) -> Simulation:
    """Always the same orders; the seeds draw the step times and the breakdowns. `more_choices`:
    machines can be converted, and money can help a broken one."""
    factory = load_factory(ROOT / "data/factory.json")
    factory = with_allowed(
        factory,
        more_choices,
        "conversions",
        "express_parts",
        "mechanic_stays",
        "mechanic_called_in",
    )
    days = Runs(factory, "tuning").run(1, days=2).days[:2]
    return Simulation(
        factory,
        days,
        draw_variation(factory, days, times_seed),
        draw_breakdowns(factory, breakdowns_seed, days=2),
    )


def test_a_run_stopped_at_a_choice_and_copied_can_go_on_differently() -> None:
    whole_run = two_large_days()
    whole_run.play()
    log = whole_run.log()
    # Stop at 16:00: a whole shift is free, so there is a lot to choose from.
    choices = [event for event in log if event.what == "choice" or event.what == "sent"]
    next_choice = next(n for n, event in enumerate(choices) if event.minute >= 480)
    while choices[next_choice].what == "sent":
        next_choice += 1
    original = two_large_days()
    original.play(stop_at=next_choice)
    before = original.log()

    same, different = original.copy(), original.copy()
    pick_of_the_rule = choices[next_choice]
    assert isinstance(pick_of_the_rule, JobEvent)
    different.choose(
        next(n for n, trio in enumerate(different.trios()) if trio != pick_of_the_rule.trio)
    )
    different.play()
    same.play()
    assert original.log() == before  # untouched by its copies

    original.play()
    assert original.log() == same.log() == log
    assert different.log() != log
    assert original.log()[: len(before)] == different.log()[: len(before)] == before


def test_who_never_converts_or_pays_plays_as_where_that_is_impossible() -> None:
    # With these breakdowns a machine waits long for its part, so there is something to convert.
    usual = two_large_days(breakdowns_seed=2)
    usual.play()

    asked = two_large_days(breakdowns_seed=2, more_choices=True)
    made = machines = help = 0
    while asked.help() or asked.repairs() or asked.conversions() or asked.trios():
        made += 1
        if asked.help():
            help += 1
            asked.pay_for_help(False)
        elif asked.conversions():
            machines += 1
            asked.convert(None)
        else:  # one choice of the same rule
            asked.play(stop_at=made)

    assert asked.log() == usual.log()
    assert asked.summary() == usual.summary()
    assert machines > 0
    assert help > 0
    with pytest.raises(ValueError, match="money can't help"):
        asked.pay_for_help(True)
    with pytest.raises(ValueError, match="there is nothing to convert"):
        asked.convert(None)


def test_real_times_are_right_on_average_and_vary_as_the_factory_file_says() -> None:
    factory = load_factory(ROOT / "data/factory.json")  # 20%
    day = Runs(factory, "tuning").run(1).days[0]
    by_order = [
        list(steps.values())
        for seed in range(10)
        for steps in draw_variation(factory, day, seed).values()
    ]
    percents = [percent for steps in by_order for percent in steps]

    # 20,000 draws: chance moves the average by about 0.14 and the gap by about 0.1.
    assert statistics.mean(percents) == pytest.approx(100, abs=0.6)
    assert statistics.stdev(percents) == pytest.approx(20, abs=0.6)
    # Each step has its own luck, so over the 10 steps of an order it partly cancels out:
    # 20 / square root of 10 is 6.3.
    order_averages = [statistics.mean(steps) for steps in by_order]
    assert statistics.stdev(order_averages) == pytest.approx(6.3, abs=0.6)


def test_machines_break_as_often_and_for_as_long_as_the_factory_file_says() -> None:
    factory = load_factory(ROOT / "data/factory.json")
    days = 5000
    drawn = draw_breakdowns(factory, seed=1, days=days)

    # On average 5 small and 1 medium a day, and 1 large every 5 days. Of the 1000 large ones
    # expected, chance moves the count by about 32.
    count = Counter(breakdown.size for breakdown in drawn)
    assert count["small"] / days == pytest.approx(5, abs=0.1)
    assert count["medium"] / days == pytest.approx(1, abs=0.05)
    assert count["large"] / days == pytest.approx(0.2, abs=0.02)

    work_and_wait = {
        size: (
            {b.hands_on_minutes for b in drawn if b.size == size},
            {b.wait_for_part_minutes for b in drawn if b.size == size},
        )
        for size in count
    }
    assert work_and_wait["small"] == (set(range(30, 61)), {0})
    assert work_and_wait["medium"] == (set(range(120, 361)), {0})
    hands_on, waits = work_and_wait["large"]
    assert hands_on == {120}
    assert 22 * 60 <= min(waits) < 23 * 60 and 69 * 60 < max(waits) <= 70 * 60

    # From 08:00 to midnight, all day long, and each of the 30 machines as often as another: about
    # 1,030 times, and chance moves that by about 32.
    assert {b.minute % 1440 // 60 for b in drawn} == set(range(16))
    on_each = Counter(b.machine for b in drawn)
    for machine in factory.machines:
        assert on_each[machine.id] == pytest.approx(len(drawn) / 30, abs=130), machine.id
