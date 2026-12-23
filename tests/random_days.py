"""Made-up factories and days for the tests and `make bench`. Not the real day generator:
that is E03-S03."""

import random

from bikefactory.factory import Factory
from bikefactory.orders import Day

COLOURS = ["red", "blue", "green", "black", "white"]


def small_factory(luck: random.Random) -> Factory:
    """4 steps, up to 8 machines, 2 to 8 workers. The two shifts may leave a gap or overlap."""
    steps = ["Cut", "Weld", "Paint", "Test"]
    shifts = {
        "Early": {"start": "08:00", "end": luck.choice(["11:00", "12:00", "13:00"])},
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
                        step: luck.randint(1, 40) for step in luck.sample(steps, luck.randint(1, 4))
                    }
                }
                for name in ["City", "Kids", "Cargo"]
            },
            "workers": workers,
            "mechanics": {},
            "breakdowns": {},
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
