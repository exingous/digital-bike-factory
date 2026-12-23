"""A day played by the simulator (D-020 to D-022, D-025)."""

import json
import random
import statistics
from pathlib import Path

import pytest
from random_days import large_day, small_day, small_factory
from rule_check import check_day

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import Day
from bikefactory.simulator import Simulation, Variation, draw_variation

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
    return {order.id: dict.fromkeys(factory.steps, 100) for order in day.orders}


def edited(factory: Factory, **changes: object) -> Factory:
    return Factory.model_validate(json.loads(factory.model_dump_json()) | changes)


def play(factory: Factory, day: Day, variation: Variation | None = None) -> Simulation:
    played = Simulation(factory, day, variation or as_planned(factory, day))
    played.play()
    return played


def jobs(played: Simulation) -> list[tuple[str, str, str, int, int]]:
    """Order, step, worker, start and end of every job, by start."""
    log = played.log()
    ends = {(e.trio.order, e.trio.step): e.minute for e in log if e.what == "end"}
    return [
        (e.trio.order, e.trio.step, e.trio.worker, e.minute, ends[e.trio.order, e.trio.step])
        for e in log
        if e.what == "start"
    ]


def test_an_order_alone_finishes_at_the_minute_worked_out_by_hand(factory: Factory) -> None:
    # D-009: Ana cuts, Ben welds and paints, Chloé assembles.
    city = play(factory, orders(factory, {"model": "City"}))
    assert [end for *_, end in jobs(city)] == [17, 42, 67, 97]  # 17 + 25 + 25 + 30: 09:37
    kids = play(factory, orders(factory, {"model": "Kids"}))
    assert kids.finished() == {"O1": 59}  # 9 + 13 + 20 + 17
    # D-010: two bikes are one batch.
    assert play(factory, orders(factory, {"quantity": 2})).finished() == {"O1": 194}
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


def test_the_rules_of_the_floor_hold_on_many_random_days() -> None:
    unfinished = across_shifts = 0
    large = load_factory(ROOT / "data/factory.json")
    for seed in range(400):
        luck = random.Random(seed)
        factory = large if seed < 4 else small_factory(luck)
        day = large_day(luck, factory) if seed < 4 else small_day(luck, factory)
        variation = draw_variation(factory, day, seed)
        played = Simulation(factory, day, variation)
        offers, picks = [], []
        while trios := played.trios():
            offers.append((played.now, trios))
            if seed % 2:  # any choice at all must respect the rules
                picks.append(luck.choice(trios))
                played.choose(trios.index(picks[-1]))
            else:
                played.play(stop_at=len(offers))
        log = played.log()

        check_day(factory, day, variation, offers, log, played.finished())
        if seed % 2:
            assert [event.trio for event in log if event.what == "choice"] == picks

        unfinished += None in played.finished().values()
        late = min(m for m in (240, 480) if factory is not large or m == 480)
        across_shifts += any(start < late < end for *_, start, end in jobs(played))
    assert unfinished > 50 and across_shifts > 50  # or the days are too easy to prove much


def test_the_same_day_and_seed_give_the_same_log_and_another_seed_does_not() -> None:
    factory = load_factory(ROOT / "data/factory.json")
    day = large_day(random.Random(1), factory)

    first, again, other = (
        play(factory, day, draw_variation(factory, day, seed)).log() for seed in (7, 7, 8)
    )

    assert first == again
    assert first != other


def test_a_day_stopped_at_a_choice_and_copied_can_go_on_differently() -> None:
    factory = load_factory(ROOT / "data/factory.json")
    day = large_day(random.Random(1), factory)
    variation = draw_variation(factory, day, 7)
    whole_day = play(factory, day, variation).log()
    # Stop at 16:00: a whole shift is free, so there is a lot to choose from.
    choices = sum(event.what == "choice" and event.minute < 480 for event in whole_day)
    original = Simulation(factory, day, variation)
    original.play(stop_at=choices)
    before = original.log()

    same, different = original.copy(), original.copy()
    pick_of_the_rule = whole_day[len(before)].trio
    different.choose(next(n for n, t in enumerate(different.trios()) if t != pick_of_the_rule))
    different.play()
    same.play()
    assert original.log() == before  # untouched by its copies

    original.play()
    assert original.log() == same.log() == whole_day
    assert different.log() != whole_day
    assert original.log()[: len(before)] == different.log()[: len(before)] == before


def test_real_times_are_right_on_average_and_vary_as_the_factory_file_says() -> None:
    factory = load_factory(ROOT / "data/factory.json")  # 20%
    day = large_day(random.Random(1), factory)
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
