"""Small, awkward factories and days for the tests. The real days come from bikefactory.runs."""

import json
import math
import random
from fractions import Fraction

from pydantic import ValidationError

from bikefactory.factory import Factory, Money
from bikefactory.orders import MINUTES_PER_DAY, Day
from bikefactory.simulator import Breakdown, Event, JobEvent, Simulation, Variation, draw_breakdowns
from bikefactory.stock import kinds


def small_factory(luck: random.Random) -> Factory:
    """5 steps, up to 10 machines, 2 to 8 workers, 2 or 3 mechanics. The two shifts may leave a
    gap or overlap. Some steps are so long that a job can go on until the next morning."""
    steps = ["Cut", "Weld", "Sand", "Paint", "Test"]
    around_the_clock = {"start": "00:00", "end": "24:00"}
    shifts = {
        "Early": {
            "start": luck.choice(["07:00", "08:00"]),
            "end": luck.choice(["11:00", "12:00", "13:00"]),
        },
        "Late": {"start": "12:00", "end": luck.choice(["15:00", "24:00"])},
    }
    if luck.random() < 0.1:
        shifts["Early"] = around_the_clock
    workers = {}
    for shift in shifts:
        for number in range(luck.randint(1, 4)):
            skills = luck.sample(steps, luck.randint(1, 5))
            speed = {step: luck.choice([0.7, 0.8, 1.0, 1.2, 1.3]) for step in skills}
            workers[f"{shift} {number}"] = {"shift": shift, "speed": speed}
    workers["Early 0"]["speed"] = dict.fromkeys(steps, 1.0)  # so that every bike can be built
    little_room = luck.random() < 0.7  # the others have no limit at all
    factory = Factory.model_validate(
        {
            "shifts": shifts,
            "bikes_per_day": 10,
            "step_time_variation_percent": luck.choice([0, 20, 60]),
            "paint_change": {"step": "Paint", "minutes": luck.choice([0, 8])},
            "steps": steps,
            "machines": [
                {"id": f"{step} {number}", "step": step}
                for step in steps
                for number in range(luck.randint(1, 2))
            ],
            "waiting_places_per_machine": {
                step: luck.choice([1, 1, 2])
                for step in steps[1:]
                if little_room and luck.random() < 0.8
            },
            "models": {
                name: {
                    "minutes": {
                        step: luck.choice([luck.randint(1, 40)] * 15 + [600])
                        for step in luck.sample(steps, needed)
                    }
                }
                for name, needed in {
                    "City": 5,
                    "Kids": luck.randint(1, 5),
                    "Cargo": luck.randint(1, 5),
                }.items()
            },
            "workers": workers,
            "score": {
                "rush_order_counts": 3,
                "late_order_wins": 0.5,
                "hours_late_to_win_nothing": 8,
            },
            "mechanics": {
                "Max": {"shift": "Early"},
                "Mona": {"shift": "Late"},
                **({"Moe": {"shift": luck.choice(list(shifts))}} if luck.random() < 0.5 else {}),
            },
            "breakdowns": {
                "small": {
                    "average_per_day": luck.choice([0, 2, 6]),
                    "hands_on_minutes": {"shortest": 1, "longest": 60},
                },
                "large": {
                    "average_per_day": luck.choice([0, 0.5, 2]),
                    "hands_on_minutes": {"shortest": 60, "longest": 400},
                    "wait_for_part_hours": {"shortest": 1, "longest": 30},
                },
            },
        }
    )
    return factory.model_copy(update={"money": odd_prices(factory)})


def odd_prices(factory: Factory) -> Money:
    """So that nearly every amount has to be rounded."""
    prices = {
        "currency": "$",
        "bikes": {
            "City": {"price": 99.95, "materials": 74.33},
            "Kids": {"price": 49.99, "materials": 38.07},
            "Cargo": {"price": 201.49, "materials": 0},
        },
        "rush_order_pays_percent_more": 13,
        "late_order_costs_percent": {"each_day": 7, "at_most": 33},
        "paint_for_a_colour_change": 3.21 if factory.paint_change.minutes else 0,
        "energy_for_a_machine_hour": 4.87,
        "repair_parts": {"small": 10.01, "large": 99.99},
        "express_part": 55.55,
        "hour_of_work_after_the_shift": 31.13,
        "hour_of_a_mechanic_who_stays": 37.19,
        "hour_of_a_mechanic_called_in": 41.23,
        "conversion_of_a_machine": 17.03,
        "wages_an_hour": {"worker": 20.57, "mechanic": 23.99},
        "each_day": {"rent": 11.11, "wear_of_the_machines": 7.77, "insurance_and_office": 5.55},
    }
    where_from = dict.fromkeys(list(prices)[1:], "invented")
    return Money.model_validate(prices | {"where_from": where_from})


def cramped(luck: random.Random, factory: Factory) -> Factory:
    """The same factory with one place per machine and hardly any workers: one who can do
    everything, and one more."""
    data = json.loads(factory.model_dump_json())
    names = list(data["workers"])
    keep = {"Early 0", luck.choice(names)}
    data["workers"] = {name: data["workers"][name] for name in names if name in keep}
    data["waiting_places_per_machine"] = dict.fromkeys(data["steps"][1:], 1)
    return Factory.model_validate(data)


def with_carts(luck: random.Random, factory: Factory) -> Factory:
    """The same factory in a hall drawn at random, with walls in the way, and 1 to 4 carts. A ride
    takes from 1 minute to several hours."""
    data = json.loads(factory.model_dump_json())
    signs = {step[0]: step for step in factory.steps}
    number = dict.fromkeys(signs, 0)
    things = [letter.lower() for letter in signs]
    for machine in factory.machines:
        number[machine.step[0]] += 1
        things.append(f"{machine.step[0]}{number[machine.step[0]]}")
    data["carts"] = {
        "number": luck.choice([1, 1, 2, 4]),
    }
    while True:
        data["map"] = {
            "metres_per_square": luck.choice([1, 6, 6, 40, 200]),
            "metres_per_minute": luck.choice([20, 60, 61]),
            "signs": signs,
            "squares": _hall(luck, things),
        }
        try:
            return Factory.model_validate(data)
        except ValidationError:
            continue  # something can't be reached: draw another one


def with_conversions(luck: random.Random, factory: Factory) -> Factory:
    """The same factory, where a mechanic can turn a machine into one for another step (D-048). The
    steps are in one family, or in two."""
    data = json.loads(factory.model_dump_json())
    steps = [step for step in factory.steps if step != factory.paint_change.step]
    luck.shuffle(steps)
    end = luck.randint(2, len(steps))
    families = [steps[:end], steps[end:]] if end <= len(steps) - 2 else [steps[:end]]
    data["conversions"] = {
        "allowed": True,
        "families": families,
        "minutes": luck.choice([1, 30, 60, 200]),
        "missed_after_hours": luck.choice([1, 1, 3, 12]),
    }
    return Factory.model_validate(data)


def with_large_machines(luck: random.Random, factory: Factory) -> Factory:
    """The same factory with some large machines (D-063): for several steps, in one go or one at a
    time, for several bikes, with several people."""
    data = json.loads(factory.model_dump_json())
    steps = list(factory.steps)
    for place, machine in enumerate(factory.machines):
        later = steps[steps.index(machine.step) + 1 :]
        others = [step for step in steps if step != machine.step]
        while luck.random() < 0.7:
            in_one_go = bool(later) and luck.random() < 0.4
            also = later[: luck.randint(1, 2)] if in_one_go else []
            if not in_one_go and luck.random() < 0.4:
                also = luck.sample(others, luck.randint(1, 2))
            large = {
                "id": machine.id,
                "step": machine.step,
                "also": also,
                "in_one_go": in_one_go,
                "bikes": luck.choice([1, 2, 5]),
                "people": luck.choice([1, 2, 3]),
                "minutes": luck.choice([None, luck.randint(1, 60)]),
            }
            if "Paint" in (machine.step, *also):
                large["colour_change_minutes"] = luck.choice([None, 1, 30])
            machines = [*data["machines"]]
            machines[place] = large
            try:
                Factory.model_validate(data | {"machines": machines})
            except ValidationError:
                continue  # never enough people who know it
            data["machines"] = machines
            break
    return Factory.model_validate(data)


def with_express_parts(luck: random.Random, factory: Factory) -> Factory:
    """The same factory, where a van can bring the part of a broken machine (D-051)."""
    data = json.loads(factory.model_dump_json())
    data["express_parts"] = {
        "allowed": True,
        "there_after_hours": luck.choice([1, 1, 6, 14]),
    }
    return Factory.model_validate(data)


def with_mechanics_who_stay(luck: random.Random, factory: Factory) -> Factory:
    """The same factory, where a mechanic can stay after the shift to end a repair (D-051). Some
    repairs need more than that."""
    data = json.loads(factory.model_dump_json())
    data["mechanic_stays"] = {"allowed": True, "at_most_hours": luck.choice([1, 4, 20])}
    return Factory.model_validate(data)


def with_mechanics_called_in(luck: random.Random, factory: Factory) -> Factory:
    """The same factory, where a mechanic can be called in from home (D-051). With little rest or
    much: some shifts are too long, or too close to the next one, for a call."""
    data = json.loads(factory.model_dump_json())
    data["mechanic_called_in"] = {
        "allowed": True,
        "there_after_minutes": luck.choice([1, 30, 60, 200]),
        "paid_at_least_hours": luck.choice([1, 4]),
        "hours_of_rest": luck.choice([1, 4, 10, 10, 11]),
    }
    return Factory.model_validate(data)


def with_stock(luck: random.Random, factory: Factory) -> Factory:
    """The same factory, where material has to be bought (D-065). Each step uses one, and two
    materials are only for City bikes. The warehouse is just large enough, to the cm³, or has some
    room left."""
    data = json.loads(factory.model_dump_json())
    data["bikes_per_day"] = luck.choice([3, 10, 25])
    steps = [*factory.steps, luck.choice(factory.steps), "Test"]
    materials = {}
    for number, step in enumerate(steps):
        express_days = luck.randint(1, 3)
        materials[f"{number} for {step}"] = {
            "step": step,
            "normal_days": express_days + luck.randint(1, 3),
            "express_days": express_days,
            "m3_for_a_bike": luck.choice([0.001, 0.07, 1.3]),
            "share_of_the_price": luck.randint(1, 80),
            "buy_for_days": luck.randint(1, 4),
        }
        if number >= len(factory.steps):
            materials[f"{number} for {step}"]["only_for"] = ["City"]
    data["stock"] = {
        "warehouse_m3": 1_000_000,
        "express_costs_percent_more": luck.choice([0, 17, 30]),
        "materials": materials,
        "where_from": dict.fromkeys(
            ["warehouse_m3", "express_costs_percent_more", "materials"], "invented"
        ),
    }
    full = m3_when_full(Factory.model_validate(data))
    data["stock"]["warehouse_m3"] = round(full * luck.choice([1, 1.5]), 6)
    return Factory.model_validate(data)


def m3_when_full(factory: Factory) -> float:
    """The room for all that the simple rule buys. Each material is rounded up to whole cm³: with a
    little less, the last one could never be filled up."""
    cm3 = 0
    for kind in kinds(factory):
        its_cm3, amount = kind.place
        full = kind.used_on_a_usual_day * kind.about.buy_for_days
        cm3 += math.ceil(Fraction(full * its_cm3, amount))
    return cm3 / 1_000_000


def with_reputation(luck: random.Random, factory: Factory) -> Factory:
    """The same factory, where late orders cost reputation (D-066). It moves fast, so that a few
    weeks show everything. Some open long before the first worker is there."""
    data = json.loads(factory.model_dump_json())
    if luck.random() < 0.3:
        data["shifts"]["Nobody"] = {"start": "03:00", "end": "04:00"}
    data["reputation"] = {
        "starts_at": luck.choice([100, 100, 70]),
        "falls_if_all_are_late": luck.choice([25, 60, 100]),
        "rises_if_none_is_late": luck.choice([1, 7, 30]),
    }
    data["reputation"]["where_from"] = dict.fromkeys(data["reputation"], "invented")
    return Factory.model_validate(data)


def needing_reputation(luck: random.Random, days: list[Day]) -> list[Day]:
    """The same days with orders that need any reputation, and some of them later: due tomorrow, or
    in another week."""
    changed = []
    for day in days:
        orders = [
            order.model_copy(
                update={
                    "needs_reputation": luck.choice([0, 100, round(luck.uniform(0, 100), 2)]),
                    "deadline": order.deadline + luck.choice([0, 1, 5, 11]) * MINUTES_PER_DAY,
                }
            )
            for order in day.orders
        ]
        changed.append(day.model_copy(update={"orders": tuple(orders)}))
    return changed


def _hall(luck: random.Random, things: list[str]) -> list[str]:
    """One or two rows of things, an aisle, and so on. The aisle on the left leads to them all."""
    wide = luck.randint(2, 7)
    left = luck.sample(things, len(things))
    rows = [["."] * wide]
    while left:
        for _ in range(luck.randint(1, 2)):
            row = [left.pop() if left and luck.random() < 0.8 else "." for _ in range(wide)]
            rows.append(row)
        rows.append(["." if luck.random() < 0.9 else "#" for _ in range(wide)])
    doors = ["#"] * len(rows)
    entrance, way_out = luck.sample(range(len(rows)), 2)
    doors[entrance], doors[way_out] = "IN", "OUT"
    wall = " ".join(["#"] * (wide + 3))
    inside = [" ".join([door, ".", *row, "#"]) for door, row in zip(doors, rows, strict=True)]
    return [wall, *inside, wall]


def small_day(luck: random.Random, factory: Factory) -> Day:
    """Up to 12 orders. Many arrive in the same minute, some after everybody has left."""
    orders = []
    for number in range(luck.randint(1, 12)):
        release = luck.choice([0, 0, 0, 10, 20, 60, 240, luck.randint(0, 1100)])
        orders.append(
            {
                "id": f"O{number}",
                "model": luck.choice(list(factory.models)),
                "quantity": luck.choice([1, 1, 2, 3]),
                "release": release,
                "deadline": release + luck.randint(0, 400),
                "colour": luck.choice([None, "red", "blue"]),
            }
        )
    data = {"id": "random", "source": "test", "orders": orders}
    return Day.model_validate(data, context={"factory": factory})


def in_batches(luck: random.Random, factory: Factory, day: Day) -> Day:
    """The same day, with many orders placed several times. One of them may differ from the others
    in a single thing, and other orders may come between them."""
    orders = []
    for order in day.orders:
        for _ in range(luck.choice([1, 2, 5])):
            changes: list[dict[str, object]] = [
                {"model": luck.choice(list(factory.models))},
                {"quantity": luck.randint(1, 3)},
                {"deadline": order.deadline + 1},
                {"colour": luck.choice([None, "red", "blue"])},
                {"rush": True},
            ]
            change = luck.choice(changes) if luck.random() < 0.3 else {}
            orders.append(order.model_copy(update=change))
    if luck.random() < 0.5:
        luck.shuffle(orders)
    renamed = [order.model_copy(update={"id": f"O{n}"}) for n, order in enumerate(orders)]
    return day.model_copy(update={"orders": tuple(renamed)})


def small_breakdowns(
    luck: random.Random, factory: Factory, days: list[Day], variation: Variation
) -> list[Breakdown]:
    """Drawn ones, plus some at awkward moments: at opening, when a shift changes, just before
    midnight, two at once. Then, going by how the days are played with the breakdowns so far,
    more of them as a job ends, or during a change of colour and just after it."""
    breakdowns = list(draw_breakdowns(factory, luck.randrange(10**6), len(days)))
    machines = [machine.id for machine in factory.machines]

    def add(minute: int, machine: str) -> None:
        wait = luck.choice([0, 0, 60, 900])
        breakdowns.append(Breakdown(minute, machine, "small", luck.choice([1, 30, 60]), wait))

    for minute in luck.choice([[], [0, 0], [240, 300, 300, 959]]):
        add(minute, luck.choice(machines))
    for _ in range(luck.choice([0, 8])):
        played = Simulation(factory, days, variation, breakdowns)
        played.play()
        moments = _awkward_moments(luck, played.log(), len(days))
        if moments:
            add(*luck.choice(moments))
    luck.shuffle(breakdowns)
    return breakdowns


def _awkward_moments(luck: random.Random, log: list[Event], days: int) -> list[tuple[int, str]]:
    """Ends of jobs, or changes of colour."""
    ends: list[tuple[int, str]] = []
    changes: list[tuple[int, str]] = []
    for event in log:
        if isinstance(event, JobEvent):
            machine, change = event.trio.machine, event.trio.paint_change_minutes
            if event.what == "end":
                ends.append((event.minute, machine))
            elif event.what == "start" and change:
                changes.append((event.minute + luck.randint(1, change + 1), machine))
    # Only while the factory is open.
    return [
        (minute, machine)
        for minute, machine in luck.choice([ends, changes])
        if minute % 1440 < 960 and minute < days * 1440
    ]
