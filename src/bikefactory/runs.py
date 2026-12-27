"""Make up runs: three weeks of orders (D-061), how long each step really takes, and what breaks.

A run comes from one of four pools: "training", "tuning" to compare settings, "test" for the
results, and "website" for the weeks that visitors watch. Number 3 of a pool is always the same run.
The name of the pool is part of every seed, so no number of one pool can give a run of another.
"""

import math
import os
import random
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Literal, get_args

from bikefactory.factory import DataError, Factory, WorkingDays, minute_of_day
from bikefactory.orders import WORKING_DAYS, Day, after_open_minutes, open_minutes
from bikefactory.simulator import (
    Breakdown,
    Simulation,
    Variation,
    draw_breakdowns,
    draw_variation,
)

Pool = Literal["training", "tuning", "test", "website"]
Kind = Literal["calm", "normal", "hard"]
WEEKS = 3  # with new orders, one after the other, in each run
DAYS_TO_FINISH = 11  # after them, without new orders. Then nearly every bike is done

# How many `training` blocks are open. An environment variable, because the processes started
# inside a block get a copy of it: their test runs are closed too.
_OPEN_TRAININGS = "BIKEFACTORY_OPEN_TRAININGS"


def _open_trainings() -> int:
    return int(os.environ.get(_OPEN_TRAININGS, "0"))


def runs_for(weeks: int) -> int:
    """How many runs bring so many weeks of new orders, or a few more."""
    return math.ceil(weeks / WEEKS)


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

    def run(self, number: int, kind: Kind = "normal", days: int = WEEKS * WORKING_DAYS) -> Run:
        """`days` days of orders, then some without, to finish what is left.

        A shorter run begins like the longer one. The same number is the same run on calm, normal
        and hard: only the deadlines move, and not those of the rush orders.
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
        # Each week of orders has a seed of its own. The step times have one for the whole run, and
        # so has each size of breakdown.
        with_orders = [
            day
            for week, first_day in enumerate(range(1, days + 1, WORKING_DAYS), start=1)
            for day in _week_of_orders(
                self.factory, name, first_day, number, kind, random.Random(f"orders {seed} {week}")
            )
        ][:days]
        to_finish = [
            Day(id=f"{name}-{day}", seed=number, orders=())
            for day in range(days + 1, days + 1 + DAYS_TO_FINISH)
        ]
        all_days = (*with_orders, *to_finish)
        return Run(
            self.factory,
            all_days,
            draw_variation(self.factory, all_days, seed),
            draw_breakdowns(self.factory, seed, days),  # nothing new breaks after them
        )

    def started(self, numbers: Iterable[int], kind: Kind = "normal") -> list[Simulation]:
        """The runs with these numbers, each at its first choice."""
        return [self.run(number, kind).start() for number in numbers]


def _week_of_orders(
    factory: Factory, name: str, first_day: int, number: int, kind: Kind, luck: random.Random
) -> Iterator[Day]:
    """Five days. Most orders are there on Monday morning, the others come at any moment."""
    new = factory.new_orders
    if new is None:
        raise DataError("this factory file has no `new_orders`, so no days can be made up for it")
    due: dict[Kind, WorkingDays] = {
        "calm": new.due_after_working_days.calm,
        "normal": new.due_after_working_days.normal,
        "hard": new.due_after_working_days.hard,
    }
    until = minute_of_day(new.last_arrival) - minute_of_day(factory.opens)
    a_day = open_minutes(factory)
    models = list(factory.models)
    sizes, how_often = zip(*new.orders_by_size.items(), strict=True)
    days: list[list[tuple[int, dict[str, object]]]] = [[] for _ in range(WORKING_DAYS)]
    bikes_to_come = WORKING_DAYS * factory.bikes_per_day
    while bikes_to_come > 0:
        [size] = luck.choices(sizes, how_often)
        size = min(size, bikes_to_come)
        bikes_to_come -= size
        is_there_on_monday = luck.random() * 100 < new.percent_on_monday_morning
        day, release = luck.randrange(WORKING_DAYS), luck.randint(1, until)
        if is_there_on_monday:
            day = release = 0
        rush = luck.random() * 100 < new.rush_percent
        after = new.due_after_working_days.rush if rush else due[kind]
        # The same luck on calm, normal and hard: the shortest wait of one is that of the others.
        wait = after.shortest + luck.random() * (after.longest - after.shortest)
        order = {
            "model": luck.choice(models),
            "quantity": size,
            "release": release,
            "deadline": after_open_minutes(factory, release, round(wait * a_day)),
            "colour": luck.choice(new.colours),
            "rush": rush,
        }
        days[day].append((release, order))
    for place, orders in enumerate(days):
        orders.sort(key=lambda one: one[0])  # those of Monday morning stay as they were drawn
        named = [{"id": f"O{place}", **order} for place, (_, order) in enumerate(orders, start=1)]
        data = {"id": f"{name}-{first_day + place}", "seed": number, "orders": named}
        yield Day.model_validate(data, context={"factory": factory})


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
