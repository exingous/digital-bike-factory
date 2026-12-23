"""Made-up factories and days for the tests and `make bench`. Not the real day generator:
that is E03-S03."""

import random

from bikefactory.factory import Factory
from bikefactory.orders import Day
from bikefactory.simulator import Breakdown, Event, JobEvent, Simulation, Variation, draw_breakdowns

COLOURS = ["red", "blue", "green", "black", "white"]


def small_factory(luck: random.Random) -> Factory:
    """4 steps, up to 8 machines, 2 to 8 workers, 2 or 3 mechanics. The two shifts may leave a
    gap or overlap. Some steps are so long that a job can go on until the next morning."""
    steps = ["Cut", "Weld", "Paint", "Test"]
    shifts = {
        "Early": {
            "start": luck.choice(["07:00", "08:00"]),
            "end": luck.choice(["11:00", "12:00", "13:00"]),
        },
        "Late": {"start": "12:00", "end": luck.choice(["15:00", "24:00"])},
    }
    workers = {}
    for shift in shifts:
        for number in range(luck.randint(1, 4)):
            skills = luck.sample(steps, luck.randint(1, 4))
            speed = {step: luck.choice([0.7, 0.8, 1.0, 1.2, 1.3]) for step in skills}
            workers[f"{shift} {number}"] = {"shift": shift, "speed": speed}
    workers["Early 0"]["speed"] = dict.fromkeys(steps, 1.0)  # so that every bike can be built
    return Factory.model_validate(
        {
            "shifts": shifts,
            "orders_per_day": 10,
            "step_time_variation_percent": luck.choice([0, 20, 60]),
            "paint_change": {"step": "Paint", "minutes": luck.choice([0, 8])},
            "steps": steps,
            "machines": [
                {"id": f"{step} {number}", "step": step}
                for step in steps
                for number in range(luck.randint(1, 2))
            ],
            "models": {
                name: {
                    "minutes": {
                        step: luck.choice([luck.randint(1, 40)] * 15 + [600])
                        for step in luck.sample(steps, luck.randint(1, 4))
                    }
                }
                for name in ["City", "Kids", "Cargo"]
            },
            "workers": workers,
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


def small_day(luck: random.Random, factory: Factory) -> Day:
    """Up to 12 orders. Many arrive in the same minute, some after everybody has left."""
    orders = []
    for number in range(luck.randint(1, 12)):
        release = luck.choice([0, 0, 0, 10, 20, 60, 240, luck.randint(0, 1100)])
        orders.append(
            {
                "id": f"O{number}",
                "model": luck.choice(list(factory.models)),
                "quantity": luck.randint(1, 2),
                "release": release,
                "deadline": release + luck.randint(0, 400),
                "colour": luck.choice([None, "red", "blue"]),
            }
        )
    return _day(orders, factory)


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
    """Ends of jobs, or changes of colour, or changes of colour for a bike paused before."""
    ends: list[tuple[int, str]] = []
    changes: list[tuple[int, str]] = []
    changes_after_a_pause: list[tuple[int, str]] = []
    paused = set()
    for event in log:
        if isinstance(event, JobEvent):
            machine, change = event.trio.machine, event.trio.paint_change_minutes
            if event.what == "pause":
                paused.add(event.trio.order)
            elif event.what == "end":
                ends.append((event.minute, machine))
            elif event.what == "start" and change:
                moment = (event.minute + luck.randint(1, change + 1), machine)
                (changes_after_a_pause if event.trio.order in paused else changes).append(moment)
    moments = changes_after_a_pause or luck.choice([ends, changes])
    # Only while the factory is open.
    return [(m, machine) for m, machine in moments if m % 1440 < 960 and m < days * 1440]


def large_day(luck: random.Random, factory: Factory) -> Day:
    """200 orders as in the prototype: 15 at opening, the others over 14 hours."""
    releases = [0] * 15 + [luck.randrange(14 * 60) for _ in range(factory.orders_per_day - 15)]
    orders = []
    for number, release in enumerate(sorted(releases)):
        model = luck.choice(list(factory.models))
        work = sum(factory.models[model].minutes.values())
        orders.append(
            {
                "id": f"O{number}",
                "model": model,
                "quantity": 1,
                "release": release,
                "deadline": release + round(work * luck.uniform(1.5, 4)),
                "colour": luck.choice(COLOURS),
            }
        )
    return _day(orders, factory)


def _day(orders: list[dict[str, object]], factory: Factory) -> Day:
    data = {"id": "random", "source": "test", "orders": orders}
    return Day.model_validate(data, context={"factory": factory})
