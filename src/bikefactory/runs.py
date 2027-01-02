"""Made-up runs: three weeks of orders (D-061), how long each step really takes, and what breaks.

A run comes from one of four pools: "training", "tuning" to compare settings, "test" for the
results, and "website" for the weeks that visitors watch. Number 3 of a pool is always the same run,
here and in the browser: rust/src/made_up.rs draws them all. This file gives them their names.
"""

import os
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Literal, get_args

import bikefactory_core

from bikefactory.factory import DataError, Factory
from bikefactory.orders import WORKING_DAYS, Day, orders_in_a_row
from bikefactory.rules import learned_in
from bikefactory.simulator import (
    USUAL_SEASON,
    Breakdown,
    Director,
    Ill,
    Simulation,
    Variation,
    factory_for_rust,
    named_breakdown,
    named_illnesses,
    named_variation,
)

Pool = Literal["training", "tuning", "test", "website"]
Kind = Literal["calm", "normal", "hard"]
WEEKS = bikefactory_core.WEEKS  # with new orders, one after the other, in each run
DAYS_TO_FINISH = bikefactory_core.DAYS_TO_FINISH  # after them, without new orders
MOST_WEEKS = bikefactory_core.MOST_WEEKS  # of a long run

PoolError = bikefactory_core.PoolError  # a test run asked for in training, or the other way around
# How many `training` blocks are open. An environment variable, because the processes started inside
# a block get a copy of it: their test runs are closed too. Rust reads it.
_OPEN_TRAININGS = bikefactory_core.OPEN_TRAININGS


def _open_trainings() -> int:
    return int(os.environ.get(_OPEN_TRAININGS, "0"))


@dataclass(frozen=True)
class Run:
    """Everything that is decided before anybody chooses, so every method meets the same."""

    factory: Factory
    days: tuple[Day, ...]
    variation: Variation
    breakdowns: tuple[Breakdown, ...]
    season: int = USUAL_SEASON  # what it brings, in percent of what is usual (D-072)
    days_with_orders: int | None = None  # the days after them never bring any: see `Simulation`
    whose_luck: str = ""  # that a machine breaks down by which is bought during the run
    changes: tuple[str, ...] = ()  # that the boss decided before it, see `Simulation`
    past_jobs: bikefactory_core.PastJobs | None = None  # from which speeds are known at the start
    illnesses: tuple[Ill, ...] = ()
    seasons_of_weeks: tuple[int, ...] | None = None  # only a long run: rust/src/long_run.rs
    world: "bikefactory_core._World | None" = None  # what will happen in it: rust/src/world.rs
    director: Director | None = None  # who buys and hires every Monday: rust/src/director.rs

    def start(self) -> Simulation:
        """The run at its first choice. Each call begins again from the first morning."""
        what_comes = self.days, self.variation, self.breakdowns, self.season, self.days_with_orders
        from_the_boss = self.changes, self.whose_luck, self.past_jobs
        return Simulation(
            self.factory,
            *what_comes,
            *from_the_boss,
            self.illnesses,
            self.seasons_of_weeks,
            self.world,
            self.director,
        )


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
        orders = self._days(made, number, kind, days)
        return _named(self.factory, made, orders, days, f"{self.pool} {number}")

    def long_run(
        self, number: int, weeks: int, orders: str | None = None, kind: Kind = "normal"
    ) -> Run:
        """`weeks` weeks of orders, and then it is over, whatever is left (rust/src/long_run.rs).

        `orders`: how many bikes a usual day brings, like "day 1: 100, day 260: 150". None: as
        many as the factory file says, all the time. A shorter run begins like the longer one.
        """
        made = self._made_up_long(number, weeks, orders, kind)
        days = self._days(made, number, kind, weeks * WORKING_DAYS, finishing=0)
        return _named(self.factory, made, days, weeks * WORKING_DAYS, f"{self.pool} {number}")

    def long_start(
        self,
        number: int,
        weeks: int,
        orders: str | None = None,
        kind: Kind = "normal",
        changes: Sequence[str] = (),
        past_jobs: bikefactory_core.PastJobs | None = None,
        director: Director | None = None,
    ) -> tuple[Simulation, list[tuple[int, bool]]]:
        """`long_run(...).start()` without a name for anything, which three years have too many
        of. And of each of its orders: how many bikes, and whether it is a rush order."""
        made = self._made_up_long(number, weeks, orders, kind)
        ordered = [(order[0], order[5]) for order in made.orders()]

        def days() -> tuple[Day, ...]:
            return self._days(made, number, kind, weeks * WORKING_DAYS, finishing=0)

        whose = f"{self.pool} {number}"
        run = Simulation.of_a_long_run(
            self.factory, made, weeks, days, changes, whose, past_jobs, director
        )
        return run, ordered

    def _made_up_long(
        self, number: int, weeks: int, orders: str | None, kind: Kind
    ) -> bikefactory_core.MadeUpRun:
        if not 1 <= weeks <= MOST_WEEKS:
            raise DataError(f"a run has from 1 to {MOST_WEEKS} weeks, not {weeks}")
        self._check(number)
        try:
            return bikefactory_core.MadeUpRun.long(
                self._luck, self.pool, number, kind, weeks, orders
            )
        except ValueError as error:
            raise DataError(str(error)) from None

    def started(self, numbers: Iterable[int], kind: Kind = "normal") -> list[Simulation]:
        """The runs with these numbers, each at its first choice: `run(number, kind).start()`, but
        without giving everything a name first. That takes much longer than making the run."""
        if self.factory.planned_changes:  # their machines need names too
            return [self.run(number, kind).start() for number in numbers]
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

    @cached_property
    def _luck(self) -> "bikefactory_core._Luck":
        return luck_for_rust(self.factory)

    def _check(self, number: int) -> None:
        if not 0 <= number < 2**53:  # JavaScript can't tell larger ones apart
            raise DataError(f"there is no run {number}")

    def _made_up(self, number: int, kind: Kind, days: int) -> bikefactory_core.MadeUpRun:
        self._check(number)
        return bikefactory_core.MadeUpRun(self._luck, self.pool, number, kind, days)

    def _days(
        self,
        made: bikefactory_core.MadeUpRun,
        number: int,
        kind: Kind,
        with_orders: int,
        finishing: int = DAYS_TO_FINISH,
    ) -> tuple[Day, ...]:
        name = f"{self.pool}-{number}-{kind}"
        return _days(self.factory, made, with_orders, {"seed": number}, name, finishing)


def past_orders(factory: Factory, file: Path, seed: int) -> tuple[Run, bikefactory_core.PastOrders]:
    """The weeks of this table with orders that a company really had. How long the jobs take and
    what breaks is luck, as in the made-up weeks. The website plays them in the same way."""
    luck, text = luck_for_rust(factory), file.read_text("utf-8", errors="replace")
    try:
        past = bikefactory_core.PastOrders(text, factory.model_dump(mode="json"))
    except ValueError as error:
        raise DataError(f"{file}: these orders can't be played.\n{error}") from None
    factory = factory.model_copy(update={"bikes_per_day": past.bikes_per_day()})
    made, with_orders = past.run(luck, str(seed)), past.weeks() * WORKING_DAYS
    days = _days(factory, made, with_orders, {"source": file.name}, "my-orders")
    return _named(factory, made, days, with_orders, f"own orders {seed}"), past


def past_jobs(factory: Factory, file: Path) -> bikefactory_core.PastJobs:
    """The jobs of this table, that people really finished. A run that gets them starts with the
    speeds that they show, and not with everybody as average."""
    text = file.read_text("utf-8", errors="replace")
    try:
        return bikefactory_core.PastJobs(text, factory.model_dump(mode="json"))
    except ValueError as error:
        raise DataError(f"{file}: these jobs can't be used.\n{error}") from None


def _named(
    factory: Factory,
    made: bikefactory_core.MadeUpRun,
    days: tuple[Day, ...],
    with_orders: int,
    whose_luck: str,
) -> Run:
    bikes = [bike for order in orders_in_a_row(days) for bike in order.bikes]
    return Run(
        factory,
        days,
        named_variation(factory, bikes, made.percents()),
        tuple(named_breakdown(factory, numbers) for numbers in made.breakdowns()),
        made.season(),
        with_orders,
        whose_luck,
        illnesses=named_illnesses(factory, made.illnesses()),
        seasons_of_weeks=_tuple_or_none(made.seasons_of_weeks()),
        world=made.world(),
    )


def _tuple_or_none(values: list[int] | None) -> tuple[int, ...] | None:
    return None if values is None else tuple(values)


def _days(
    factory: Factory,
    made: bikefactory_core.MadeUpRun,
    with_orders: int,
    where_from: Mapping[str, object],
    name: str,
    finishing: int = DAYS_TO_FINISH,
) -> tuple[Day, ...]:
    """The orders with their names, day by day, and the days to finish them."""
    assert factory.new_orders is not None
    models, colours = list(factory.models), factory.new_orders.colours
    days: list[list[dict[str, object]]] = [[] for _ in range(with_orders + finishing)]
    orders = zip(made.orders(), made.in_their_days(), made.needs_reputation(), strict=True)
    for (quantity, model, _, _, colour, rush), of_its_day, needs_reputation in orders:
        day, order_id, release, deadline = of_its_day
        days[day].append(
            {
                "id": order_id,
                "model": models[model],
                "quantity": quantity,
                "release": release,
                "deadline": deadline,
                "colour": None if colour is None else colours[colour],
                "rush": rush,
                # Else it would only puzzle whoever reads the days.
                "needs_reputation": needs_reputation if factory.reputation else 0,
            }
        )
    return tuple(
        Day.model_validate(
            {
                "id": f"{name}-day-{day}",
                **where_from,
                "orders": that_day,
            },
            context={"factory": factory},
        )
        for day, that_day in enumerate(days, start=1)
    )


def runs_fingerprint(factory: Factory) -> str:
    """Of what is drawn for one run. So it changes by itself when a number of a pool becomes another
    run, and a training remembers it: it can't go on with other runs than it began with."""
    return bikefactory_core.runs_fingerprint(luck_for_rust(factory), factory.reputation is not None)


def played_todays_runs(factory: Factory, about: Mapping[str, str | int | float]) -> bool:
    """Whether this training was judged on the runs that everybody plays now. What it learned stays
    good when it was not (`learned_in`), but its profits can't be compared with new ones."""
    then = about.get("runs_fingerprint")
    return learned_in(factory, about) and then == runs_fingerprint(factory)


def luck_for_rust(factory: Factory) -> "bikefactory_core._Luck":
    """What rust/src/made_up.rs needs to know of a factory, also in the browser."""
    if factory.new_orders is None:
        raise DataError("this factory file has no `new_orders`, so no days can be made up for it")
    return bikefactory_core.luck_numbers(factory.model_dump(mode="json"))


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
