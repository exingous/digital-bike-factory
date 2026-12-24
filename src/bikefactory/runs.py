"""Make up runs: a week of orders, how long each step really takes, and what breaks (D-028).

A run comes from one of four pools: "training", "tuning" to compare settings, "test" for the
results, and "website" for the weeks that visitors watch. Number 3 of a pool is always the same run.
The name of the pool is part of every seed, so no number of one pool can give a run of another.
"""

import os
import random
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Literal, get_args

from bikefactory.factory import DataError, Factory, TimesTheWork, minute_of_day
from bikefactory.orders import Day, after_open_minutes
from bikefactory.simulator import (
    Breakdown,
    Simulation,
    Variation,
    draw_breakdowns,
    draw_variation,
)

Pool = Literal["training", "tuning", "test", "website"]
Kind = Literal["calm", "normal", "hard"]
WEEK = 5  # days with new orders

# How many `training` blocks are open. An environment variable, because the processes started
# inside a block get a copy of it: their test runs are closed too.
_OPEN_TRAININGS = "BIKEFACTORY_OPEN_TRAININGS"


def _open_trainings() -> int:
    return int(os.environ.get(_OPEN_TRAININGS, "0"))


class PoolError(RuntimeError):
    """A test run asked for during training, or a training run outside of it."""


@dataclass(frozen=True)
class Run:
    """Everything that is decided before anybody chooses, so every method meets the same."""

    factory: Factory
    days: tuple[Day, ...]
    variation: Variation
    breakdowns: tuple[Breakdown, ...]

    def start(self) -> Simulation:
        """The run at its first choice. Each call begins again from the first morning."""
        return Simulation(self.factory, self.days, self.variation, self.breakdowns)


class Runs:
    """Makes the runs of one pool, and only those. For training, use `training`."""

    def __init__(self, factory: Factory, pool: Pool) -> None:
        if pool not in get_args(Pool):  # a typo must not open another pool
            raise ValueError(f"unknown pool '{pool}' (known: {', '.join(get_args(Pool))})")
        self.factory = factory
        self.pool = pool

    def run(self, number: int, kind: Kind = "normal", days: int = WEEK) -> Run:
        """`days` days of orders, then one without, to finish what is left.

        A shorter run is the beginning of the longer one. The same number is the same run on
        calm, normal and hard: only the deadlines move, and not those of the rush orders.
        """
        if days < 1:
            raise ValueError(f"a run needs at least 1 day of orders, not {days}")
        if self.pool == "test" and _open_trainings():
            raise PoolError(
                f"test run {number} was asked for during training. Test runs are only for the "
                'results: train on what `training` gives, compare settings on the "tuning" pool'
            )
        if self.pool == "training" and not _open_trainings():
            raise PoolError(
                "training runs are only made inside `with training(factory) as runs:`, "
                "which keeps the test runs closed meanwhile"
            )
        seed = f"{self.pool} {number}"
        name = f"{self.pool}-{number}-{kind}-day"
        # Each day of orders has a seed of its own. The step times have one for the whole run, and
        # so has each size of breakdown.
        with_orders = [
            _day(self.factory, f"{name}-{day}", number, kind, random.Random(f"orders {seed} {day}"))
            for day in range(1, days + 1)
        ]
        to_finish = Day(id=f"{name}-{days + 1}", seed=number, orders=())
        all_days = (*with_orders, to_finish)
        return Run(
            self.factory,
            all_days,
            draw_variation(self.factory, all_days, seed),
            draw_breakdowns(self.factory, seed, days),  # nothing new breaks on the last day
        )

    def started(self, numbers: Iterable[int], kind: Kind = "normal") -> list[Simulation]:
        """The weeks with these numbers, each at its first choice."""
        return [self.run(number, kind).start() for number in numbers]


def _day(factory: Factory, day_id: str, number: int, kind: Kind, luck: random.Random) -> Day:
    new = factory.new_orders
    if new is None:
        raise DataError("this factory file has no `new_orders`, so no days can be made up for it")
    ranges: dict[Kind, TimesTheWork] = {
        "calm": new.deadline_times_the_work.calm,
        "normal": new.deadline_times_the_work.normal,
        "hard": new.deadline_times_the_work.hard,
    }
    until = minute_of_day(new.last_arrival) - minute_of_day(factory.opens)
    waiting = new.waiting_at_opening
    later = [luck.randint(1, until) for _ in range(factory.orders_per_day - waiting)]
    models = list(factory.models)
    orders = []
    for place, release in enumerate([0] * waiting + sorted(later), start=1):
        model = luck.choice(models)
        rush = luck.random() * 100 < new.rush_percent
        times = new.deadline_times_the_work.rush if rush else ranges[kind]
        # The same luck on calm, normal and hard: the shortest wait of one is that of the others.
        times_the_work = times.shortest + luck.random() * (times.longest - times.shortest)
        wait = round(times_the_work * _promised_work(factory, model))
        orders.append(
            {
                "id": f"O{place}",
                "model": model,
                "quantity": 1,
                "release": release,
                "deadline": after_open_minutes(factory, release, max(wait, 1)),
                "colour": luck.choice(new.colours),
                "rush": rush,
            }
        )
    data = {"id": day_id, "seed": number, "orders": orders}
    return Day.model_validate(data, context={"factory": factory})


def _promised_work(factory: Factory, model: str) -> int:
    """The minutes that a deadline is a multiple of. With carts the way counts too (D-035): one ride
    to each step but the first."""
    minutes = factory.models[model].minutes
    a_ride = factory.carts.promised_minutes_per_ride if factory.carts else 0
    return sum(minutes.values()) + (len(minutes) - 1) * a_ride


@contextmanager
def training(factory: Factory) -> Iterator[Runs]:
    """Gives the training runs. Until the block ends, this program and the processes it
    starts meanwhile can make no test run:

    with training(factory) as runs:
        learn_from(runs.run(1))
    """
    os.environ[_OPEN_TRAININGS] = str(_open_trainings() + 1)
    try:
        yield Runs(factory, "training")
    finally:
        os.environ[_OPEN_TRAININGS] = str(_open_trainings() - 1)
