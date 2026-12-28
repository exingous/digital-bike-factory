"""Made-up runs: three weeks of orders (D-061), how long each step really takes, and what breaks.

A run comes from one of four pools: "training", "tuning" to compare settings, "test" for the
results, and "website" for the weeks that visitors watch. Number 3 of a pool is always the same run,
here and in the browser: rust/src/made_up.rs draws them all. This file gives them their names.
"""

import json
import math
import os
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Literal, get_args

import bikefactory_core

from bikefactory.factory import DataError, Factory, WorkingDays, minute_of_day
from bikefactory.orders import MINUTES_PER_DAY, WORKING_DAYS, Day, open_minutes, orders_in_a_row
from bikefactory.rules import _fingerprint, learned_in
from bikefactory.simulator import (
    USUAL_SEASON,
    Breakdown,
    Simulation,
    Variation,
    breakdown_sizes_for_rust,
    factory_for_rust,
    named_breakdown,
    named_variation,
)

Pool = Literal["training", "tuning", "test", "website"]
Kind = Literal["calm", "normal", "hard"]
WEEKS = bikefactory_core.WEEKS  # with new orders, one after the other, in each run
DAYS_TO_FINISH = bikefactory_core.DAYS_TO_FINISH  # after them, without new orders

PoolError = bikefactory_core.PoolError  # a test run asked for in training, or the other way around
# How many `training` blocks are open. An environment variable, because the processes started inside
# a block get a copy of it: their test runs are closed too. Rust reads it.
_OPEN_TRAININGS = bikefactory_core.OPEN_TRAININGS


def _open_trainings() -> int:
    return int(os.environ.get(_OPEN_TRAININGS, "0"))


def runs_for(weeks: int) -> int:
    """How many runs bring so many weeks of new orders, or a few more."""
    return math.ceil(weeks / WEEKS)


@dataclass(frozen=True)
class Run:
    """Everything that is decided before anybody chooses, so every method meets the same."""

    factory: Factory
    days: tuple[Day, ...]
    variation: Variation
    breakdowns: tuple[Breakdown, ...]
    season: int = USUAL_SEASON  # what it brings, in percent of what is usual (D-072)
    days_with_orders: int | None = None  # the days after them never bring any: see `Simulation`

    def start(self) -> Simulation:
        """The run at its first choice. Each call begins again from the first morning."""
        what_comes = self.days, self.variation, self.breakdowns
        return Simulation(self.factory, *what_comes, self.season, self.days_with_orders)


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
        made = self._made_up(number, kind, days)
        all_days = self._days(made, number, kind, days)
        bikes = [bike for order in orders_in_a_row(all_days) for bike in order.bikes]
        return Run(
            self.factory,
            all_days,
            named_variation(self.factory, bikes, made.percents()),
            tuple(named_breakdown(self.factory, numbers) for numbers in made.breakdowns()),
            made.season(),
            days,
        )

    def started(self, numbers: Iterable[int], kind: Kind = "normal") -> list[Simulation]:
        """The runs with these numbers, each at its first choice: `run(number, kind).start()`, but
        without giving everything a name first. That takes much longer than making the run."""
        factory, days = factory_for_rust(self.factory), WEEKS * WORKING_DAYS

        def started(number: int) -> Simulation:
            made = self._made_up(number, kind, days)
            return Simulation.of_a_made_up_run(
                self.factory,
                made.start(factory),
                WEEKS,
                lambda: self._days(made, number, kind, days),
            )

        return [started(number) for number in numbers]

    def _made_up(self, number: int, kind: Kind, days: int) -> bikefactory_core.MadeUpRun:
        if not 0 <= number < 2**53:  # JavaScript can't tell larger ones apart
            raise DataError(f"there is no run {number}")
        numbers = luck_for_rust(self.factory)
        return bikefactory_core.MadeUpRun(numbers, self.pool, number, kind, days)

    def _days(
        self,
        made: bikefactory_core.MadeUpRun,
        number: int,
        kind: Kind,
        with_orders: int,
    ) -> tuple[Day, ...]:
        """The orders with their names, day by day, and the days to finish them."""
        assert self.factory.new_orders is not None
        models, colours = list(self.factory.models), self.factory.new_orders.colours
        days: list[list[dict[str, object]]] = [[] for _ in range(with_orders + DAYS_TO_FINISH)]
        orders = zip(made.orders(), made.needs_reputation(), strict=True)
        for (quantity, model, release, deadline, colour, rush), needs_reputation in orders:
            place, release_that_day = divmod(release, MINUTES_PER_DAY)
            days[place].append(
                {
                    "id": f"O{len(days[place]) + 1}",
                    "model": models[model],
                    "quantity": quantity,
                    "release": release_that_day,
                    "deadline": deadline - place * MINUTES_PER_DAY,
                    "colour": None if colour is None else colours[colour],
                    "rush": rush,
                    # Else it would only puzzle whoever reads the days.
                    "needs_reputation": needs_reputation if self.factory.reputation else 0,
                }
            )
        return tuple(
            Day.model_validate(
                {
                    "id": f"{self.pool}-{number}-{kind}-day-{day}",
                    "seed": number,
                    "orders": that_day,
                },
                context={"factory": self.factory},
            )
            for day, that_day in enumerate(days, start=1)
        )


def runs_fingerprint(factory: Factory) -> str:
    """Of what is drawn for one run. So it changes by itself when a number of a pool becomes another
    run, and a training remembers it: it can't go on with other runs than it began with."""
    made = Runs(factory, "tuning")._made_up(1, "normal", WEEKS * WORKING_DAYS)
    drawn = [made.orders(), made.percents(), made.breakdowns()]
    if factory.reputation:  # without it nobody looks at these
        drawn.append(made.needs_reputation())
    return _fingerprint(json.dumps(drawn))


def played_todays_runs(factory: Factory, about: Mapping[str, str | int | float]) -> bool:
    """Whether this training was judged on the runs that everybody plays now. What it learned stays
    good when it was not (`learned_in`), but its profits can't be compared with new ones."""
    then = about.get("runs_fingerprint")
    return learned_in(factory, about) and then == runs_fingerprint(factory)


def luck_for_rust(factory: Factory) -> "bikefactory_core._Luck":
    """What rust/src/made_up.rs needs to know of a factory, also in the browser."""
    new = factory.new_orders
    if new is None:
        raise DataError("this factory file has no `new_orders`, so no days can be made up for it")

    def wait(days: WorkingDays) -> tuple[float, float]:
        return days.shortest, days.longest

    due = new.due_after_working_days
    numbers: bikefactory_core._Luck = {
        "models": len(factory.models),
        "colours": len(new.colours),
        "steps": len(factory.steps),
        "machines": len(factory.machines),
        "open_minutes": open_minutes(factory),
        "bikes_per_day": factory.bikes_per_day,
        "orders_by_size": list(new.orders_by_size.items()),
        "percent_on_monday_morning": new.percent_on_monday_morning,
        "last_arrival": minute_of_day(new.last_arrival) - minute_of_day(factory.opens),
        "rush_percent": new.rush_percent,
        "due_after_working_days": {
            "calm": wait(due.calm),
            "normal": wait(due.normal),
            "hard": wait(due.hard),
            "rush": wait(due.rush),
        },
        "step_time_variation_percent": factory.step_time_variation_percent,
        "breakdowns": breakdown_sizes_for_rust(factory),
    }
    if vary := factory.orders_vary:
        numbers["orders_vary"] = {  # not even named where they don't
            "season_percent": vary.season_percent,
            "week_percent": vary.week_percent,
            "model_times": vary.model_times,
        }
    return numbers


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
