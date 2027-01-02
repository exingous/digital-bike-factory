"""Play one or several days. The simulator is in Rust and only knows numbers
(rust/src/simulator.rs); this module gives it the factory, the orders and the luck, and puts
the names back on what it answers.
"""

import copy
import os
import statistics
import threading
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future
from dataclasses import dataclass
from functools import cached_property
from itertools import chain, repeat
from typing import Any, Literal

import bikefactory_core

from bikefactory.factory import DataError, Factory, Worker, minute_of_day
from bikefactory.money import Entry
from bikefactory.orders import (
    MINUTES_PER_DAY,
    WORKING_DAYS,
    Day,
    Order,
    open_minutes,
    orders_in_a_row,
    weeks_of_orders,
)
from bikefactory.rules import Rule, rule_for_rust
from bikefactory.stock import kinds

USUAL_SEASON = bikefactory_core.USUAL_SEASON  # 100 percent of what is usual (D-072)

# Real time in percent of the planned time: bike -> step -> percent.
Variation = Mapping[str, Mapping[str, int]]


@dataclass(frozen=True)
class Trio:
    """A job that can start: this worker, on this order, at this machine (D-021)."""

    order: str
    step: str
    worker: str
    machine: str
    planned_minutes: int
    paint_change_minutes: int  # comes on top of the planned minutes


@dataclass(frozen=True)
class Breakdown:
    """A machine that breaks, and what everybody then knows about it (D-023)."""

    minute: int  # since the first morning
    machine: str
    size: str  # a size of the factory file, like "small"
    hands_on_minutes: int
    wait_for_part_minutes: int = 0


@dataclass(frozen=True)
class Repair:
    """A broken machine that this mechanic can go to."""

    machine: str
    mechanic: str
    size: str
    broken_since: int
    minutes_left: int  # hands-on work


@dataclass(frozen=True)
class Conversion:
    """This mechanic can turn this machine into one for another step (D-048)."""

    machine: str
    mechanic: str
    old_step: str
    new_step: str


@dataclass(frozen=True)
class ExpressPart:
    """The part that this broken machine waits for could come by van (D-051)."""

    machine: str
    arrives: int  # the van
    instead_of: int  # when the usual part is there


@dataclass(frozen=True)
class Call:
    """This mechanic is at home and could be called in for this broken machine (D-051)."""

    machine: str
    mechanic: str
    arrives: int
    instead_of: int  # when our own mechanic would come, as far as anybody knows
    repair_minutes: int


@dataclass(frozen=True)
class Ride:
    """A cart fetches a bike at a machine and brings it to the area before its next step (D-035)."""

    order: str
    cart: int  # from 1
    machine: str
    next_step: str
    empty_metres: int  # from where the cart stood to the machine
    loaded_metres: int  # from there to the area, with the bike
    fetches: int  # the minute it takes the bike
    arrives: int  # the minute the bike can be started and the cart is free again


@dataclass(frozen=True)
class JobEvent:
    minute: int  # since the first morning
    # Pause: the machine broke. At a large machine (D-063) "helps" is one more worker, with the
    # first bike of the job, and "goes in too" one more bike, with the first worker. Then each bike
    # has its own start and its own end.
    what: Literal["choice", "helps", "goes in too", "start", "pause", "end"]
    trio: Trio
    # For what was picked: among this many. A job can always start without one more bike.
    options: int | None


@dataclass(frozen=True)
class BlockedEvent:
    """A bike that is done at a machine, but can't leave it. Blocked: no place is free before its
    next step (D-030). Spot taken: it has a place, but the bike before it still stands on the exit
    spot, where no cart has fetched it yet (D-035). Put beside: it has no place yet, and waits
    beside the machine, which is free of it (D-075). Moved on: it leaves the machine, or, of one
    beside it, it has its place now."""

    minute: int
    what: Literal["blocked", "spot taken", "put beside", "moved on"]
    order: str
    machine: str  # the one it is on
    next_step: str


@dataclass(frozen=True)
class RideEvent:
    minute: int
    what: Literal["cart sent"]
    ride: Ride


@dataclass(frozen=True)
class RepairEvent:
    minute: int
    # The mechanic's shift ended: stopped, or he stays for the minutes that are left (D-051). Came
    # in: he was called at home, and starts.
    what: Literal["sent", "stopped", "stays", "came in", "repaired"]
    repair: Repair
    options: int | None  # for "sent": the repair was picked among this many


@dataclass(frozen=True)
class BreakdownEvent:
    minute: int
    what: Literal["breakdown"]
    breakdown: Breakdown


@dataclass(frozen=True)
class ConversionEvent:
    """Converting: it has begun. Not converted: the machine broke first, so it stays one for its old
    step. Leaving all machines as they are is not in the log."""

    minute: int
    what: Literal["converting", "converted", "not converted"]
    conversion: Conversion
    options: int | None  # for "converting": it was picked among this many


@dataclass(frozen=True)
class ExpressEvent:
    """A van was ordered. One that nobody wanted is not in the log."""

    minute: int
    what: Literal["express part"]
    part: ExpressPart


@dataclass(frozen=True)
class CallEvent:
    """A mechanic who is at home was called in. Who could have been is not in the log."""

    minute: int
    what: Literal["called in"]
    call: Call


@dataclass(frozen=True)
class Delivery:
    """What was bought of one material on one morning (D-065). An amount is what it costs at the
    normal price of the factory file, in cents: see stock.py."""

    material: str
    amount: int
    paid: int  # more than the amount if it comes by express
    express: bool
    arrives: int  # the minute of the morning when it is there


@dataclass(frozen=True)
class DeliveryEvent:
    minute: int
    what: Literal["bought", "delivered"]
    delivery: Delivery


@dataclass(frozen=True)
class UsedEvent:
    """A job that has just started took this out of the warehouse. The rest of a job that a
    breakdown had stopped takes nothing more."""

    minute: int
    what: Literal["used"]
    order: str
    material: str
    amount: int


@dataclass(frozen=True)
class MissingEvent:
    """Missing: too little of the material is there to start the next step of this bike, which waits
    for it. There again: no bike waits for the material any more."""

    minute: int
    what: Literal["missing", "there again"]
    material: str
    order: str | None  # None for "there again"


@dataclass(frozen=True)
class WaitEvent:
    """This person could have started a job or a repair, and waits on purpose from now on, or no
    more (rust/src/waiting.rs)."""

    minute: int
    what: Literal["waits", "waits no more"]
    person: str
    is_worker: bool  # if not, it is a mechanic


@dataclass(frozen=True)
class AskedForEvent:
    """So many seasonal people come to this shift in this week (D-073)."""

    minute: int
    what: Literal["asked for"]
    week: int  # from 1
    shift: str
    people: int


@dataclass(frozen=True)
class HiredEvent:
    """So many were hired (D-078), for this step and shift. They start in the minute `starts`."""

    minute: int
    what: Literal["hired"]
    people: int
    step: str
    shift: str
    starts: int


@dataclass(frozen=True)
class JoinsEvent:
    """The first morning of somebody who was hired."""

    minute: int
    what: Literal["joins"]
    worker: str


@dataclass(frozen=True)
class LeavesEvent:
    """The first morning without somebody who was let go (D-078)."""

    minute: int
    what: Literal["leaves"]
    worker: str


@dataclass(frozen=True)
class FewerLeftEvent:
    """So many fewer were asked for in this shift than could leave."""

    minute: int
    what: Literal["fewer left"]
    asked: int
    left: int
    shift: str


Asked = Literal["more machines", "fewer machines", "more people", "fewer people", "move a machine"]


@dataclass(frozen=True)
class Moved:
    """The machine that the director moves: squares are (row, column) from 0, `metres` what a cart
    drives to it and on for one bike, before and after, and `minutes` of opening time how long it
    stands still."""

    name: str
    from_square: tuple[int, int]
    to_square: tuple[int, int]
    metres: tuple[float, float]
    minutes: int


@dataclass(frozen=True)
class Decision:
    """What the director decided one Monday (D-078, rust/src/director.rs): one more or one fewer
    machine of a step, person of a step and shift, or person of a shift, or a machine moved.
    `facts`: the shares that it saw, in the order of `facts()` there."""

    minute: int
    asked: Asked
    step: str | None
    shift: str | None
    how_many: int
    cost: int  # in cents; below 0: it brings money
    facts: tuple[float, ...]
    moved: Moved | None = None

    @classmethod
    def of(cls, factory: Factory, numbers: tuple[Any, ...]) -> "Decision":
        minute, asked, step, shift, how_many, cost, facts, moved = numbers
        shifts = sorted(factory.shifts, key=lambda name: factory.shifts[name].start)
        return cls(
            minute,
            asked,
            None if step is None else factory.steps[step],
            None if shift is None else shifts[shift],
            how_many,
            cost,
            tuple(facts),
            None if moved is None else Moved(*moved),
        )


@dataclass(frozen=True)
class Idea:
    """What a director tried before it acted: what it would earn more in a week than doing nothing,
    on average over made-up years, and how far those disagree (the standard error)."""

    asked: Asked
    step: str | None
    shift: str | None
    how_many: int
    more: float  # in cents
    error: float  # in cents
    clear: bool  # clearly more than nothing


@dataclass(frozen=True)
class DirectorEvent:
    """The director decided something."""

    minute: int
    what: Literal["decided"]
    decision: Decision


@dataclass(frozen=True)
class CartRuleEvent:
    """The rule for the carts from this morning on (D-075): may a finished bike wait beside its
    machine when the area before its next step is full?"""

    minute: int
    what: Literal["may wait beside", "may not wait beside"]


@dataclass(frozen=True)
class IllEvent:
    """This worker would be here today, and is ill (D-070). Once for each day, when it opens."""

    minute: int
    what: Literal["ill"]
    worker: str


@dataclass(frozen=True)
class LessonEvent:
    """Somebody learns along with the worker of this job (D-069). Lesson: chosen, just before the
    job starts. Lesson over: the job has ended, so it counts. If the machine breaks before that, it
    doesn't."""

    minute: int
    what: Literal["lesson", "lesson over"]
    trio: Trio  # the worker is the teacher
    learner: str
    lesson: int  # its number, for this learner and this step
    options: int | None  # for "lesson": this one was picked among so many who could learn


@dataclass(frozen=True)
class Taught:
    learner: str
    step: str
    teacher: str
    lessons: int


@dataclass(frozen=True)
class MachineEvent:
    """The boss buys, moves or sells a machine (rust/src/changes.rs)."""

    minute: int
    what: Literal[
        "machine ordered",
        "machine delivered",
        "machine taken down",
        "machine moved",
        "machine on sale",
        "machine sold",
    ]
    machine: str
    square: tuple[int, int] | None  # row and column from 0, where it stands or will stand
    price: int | None  # in cents, for "ordered" and "sold"
    ready: int | None  # the minute when it can be used, for "ordered" and "taken down"


@dataclass(frozen=True)
class InStock:
    """One material at one moment."""

    there: int
    on_the_way: tuple[Delivery, ...]  # its place in the warehouse is kept free


@dataclass(frozen=True)
class Week:
    """What one week did to the reputation, and what the reputation did to it (D-066).
    rust/src/reputation.rs works it out."""

    reputation: float  # on Monday morning, in points
    due: int  # bikes, and
    late: int  # so many of them were not out by then
    ordered: int | None  # bikes. None: after the last week that brings orders
    # The bikes of the customers who went somewhere else. Without new orders: so many as would be
    # missing in a usual week.
    stayed_away: float
    lost: int  # what those would have left, in cents


Event = (
    JobEvent
    | BlockedEvent
    | RideEvent
    | RepairEvent
    | BreakdownEvent
    | ConversionEvent
    | ExpressEvent
    | CallEvent
    | DeliveryEvent
    | UsedEvent
    | MissingEvent
    | WaitEvent
    | AskedForEvent
    | CartRuleEvent
    | DirectorEvent
    | IllEvent
    | HiredEvent
    | JoinsEvent
    | LeavesEvent
    | FewerLeftEvent
    | LessonEvent
    | MachineEvent
)


def draw_variation(factory: Factory, days: Day | Sequence[Day], seed: int | str) -> Variation:
    """How much longer or shorter than planned each step of each bike really takes (D-025), for days
    that were not made up. rust/src/made_up.rs draws it, as for the made-up runs."""
    bikes = [bike for order in orders_in_a_row(days) for bike in order.bikes]
    percents = bikefactory_core.step_times(
        len(bikes), len(factory.steps), factory.step_time_variation_percent, str(seed)
    )
    return named_variation(factory, bikes, percents)


def named_variation(
    factory: Factory, bikes: Sequence[str], percents: Sequence[Sequence[int]]
) -> Variation:
    return {
        bike: dict(zip(factory.steps, steps, strict=True))
        for bike, steps in zip(bikes, percents, strict=True)
    }


def draw_breakdowns(factory: Factory, seed: int | str, days: int = 1) -> tuple[Breakdown, ...]:
    """What breaks during `days` days in a row, by time (D-023), when they were not made up."""
    luck = bikefactory_core.luck_numbers(factory.model_dump(mode="json"))
    drawn = bikefactory_core.breakdowns(
        luck["breakdowns"],
        len(factory.machines),
        open_minutes(factory),
        days,
        str(seed),
    )
    return tuple(named_breakdown(factory, numbers) for numbers in drawn)


@dataclass(frozen=True)
class Ill:
    """This worker is ill on so many days in a row (rust/src/illness.rs)."""

    worker: str
    first_day: int  # of the run, from 1
    days: int


def draw_illnesses(factory: Factory, seed: int | str, days: int = 1) -> tuple[Ill, ...]:
    """Who is ill during `days` days in a row (D-070), when they were not made up."""
    luck = bikefactory_core.luck_numbers(factory.model_dump(mode="json"))
    return named_illnesses(factory, bikefactory_core.illnesses(luck, days, str(seed)))


def named_illnesses(factory: Factory, illnesses: Sequence[tuple[int, int, int]]) -> tuple[Ill, ...]:
    names = list(factory.workers)
    return tuple(Ill(names[worker], first + 1, days) for worker, first, days in illnesses)


def named_breakdown(factory: Factory, numbers: tuple[int, int, int, int, int]) -> Breakdown:
    minute, machine, size, hands_on_minutes, wait_for_part_minutes = numbers
    return Breakdown(
        minute,
        factory.machines[machine].id,
        list(factory.breakdowns)[size],
        hands_on_minutes,
        wait_for_part_minutes,
    )


@dataclass(frozen=True)
class Summary:
    """A run in a few numbers, or the average of several."""

    score: float
    on_time: float  # share of the bikes
    # How long a bike was there, on average, counting opening hours only. An unfinished one is there
    # until the last closing time of the run, which is longer than finishing it.
    hours_in_factory: float
    colour_changes: float  # in a week: all of them, divided by the weeks that brought new orders
    # In a week too: what came in less what went out, in the currency of the factory file. None if
    # it has no money. Only of a run that is over: before that it already holds the rent of all
    # days, and the highest penalty of each bike that is not finished, even if it is still to come.
    profit: float | None = None

    @classmethod
    def of_a_run(cls, numbers: "bikefactory_core._Summary", weeks: int) -> "Summary":
        """`numbers` are those of the whole run, with so many weeks of new orders."""
        score, on_time, hours, changes, profit = numbers
        a_week = None if profit is None else profit / weeks
        return cls(score, on_time, hours, changes / weeks, a_week)


def average(played: Sequence[Summary]) -> Summary:
    profits = [run.profit for run in played if run.profit is not None]
    return Summary(
        statistics.fmean(run.score for run in played),
        statistics.fmean(run.on_time for run in played),
        statistics.fmean(run.hours_in_factory for run in played),
        statistics.fmean(run.colour_changes for run in played),
        statistics.fmean(profits) if profits else None,
    )


# How many to use for long work, so that the computer can still be used for something else.
HALF_OF_THE_CORES = max((os.cpu_count() or 1) // 2, 1)


def still_listening[T](work: Callable[[], T]) -> T:
    """`work()`, on a thread of its own. Python hears Ctrl+C only between two of its own steps, and
    playing is one step in Rust that can last minutes. This one waits, and can be stopped."""
    done: Future[T] = Future()

    def run() -> None:
        try:
            done.set_result(work())
        except BaseException as problem:  # also a panic of Rust: it belongs to whoever waits
            done.set_exception(problem)

    threading.Thread(target=run, daemon=True).start()  # daemon: it ends with the program
    return done.result()


def play_games(
    games: Sequence[tuple["Simulation", Rule]], cores: int = HALF_OF_THE_CORES
) -> list[Summary]:
    """How each game went: a run, and who plays it. The runs stay as they are.

    One call plays them all in Rust, on several cores at once, so everything that needs many weeks
    uses this. The answer doesn't depend on the number of cores.
    """
    starts = [run._core for run, _ in games]
    rules = [rule_for_rust(rule) for _, rule in games]
    played = still_listening(lambda: bikefactory_core.play_games(starts, rules, cores))
    weeks = [run._weeks for run, _ in games]
    return [Summary.of_a_run(numbers, w) for numbers, w in zip(played, weeks, strict=True)]


def play_many(
    runs: Sequence["Simulation"], rules: Sequence[Rule], cores: int = HALF_OF_THE_CORES
) -> list[list[Summary]]:
    """Every rule plays every run: `played[rule][run]`."""
    played = iter(play_games([(run, rule) for rule in rules for run in runs], cores))
    return [[next(played) for _ in runs] for _ in rules]


# Who decides about machines and people, and the curve of the bikes a usual day that the boss typed.
Director = tuple[str, str | None]


def _of_the_boss(
    factory: Factory,
    changes: Sequence[str],
    of_plan: tuple[int, int],
    whose_luck: str,
    director: Director | None = None,
) -> bikefactory_core.Changes | None:
    """What the factory file plans and these sentences say, read by rust/src/changes.rs, and who
    the director is."""
    changes = (*factory.planned_changes, *changes)
    if not changes and director is None:
        return None
    file = factory.model_dump(mode="json")
    try:
        return bikefactory_core.Changes(file, changes, of_plan, whose_luck, director)
    except ValueError as error:
        raise DataError(f"nothing was played, because of this:\n{error}") from None


def _with_what_is_new(factory: Factory, of_the_boss: bikefactory_core.Changes | None) -> Factory:
    """With the machines that are bought and the people who are hired: events name them."""
    if of_the_boss is None:
        return factory
    new = {
        # What a new person can do, the simulator says: `speeds()`.
        name: Worker(shift=shift, speed={})
        for name, shift in of_the_boss.newcomers(factory.model_dump(mode="json"))
    }
    factory = factory.model_copy(update={"workers": {**factory.workers, **new}})
    offers = {offer.id: offer.machine for offer in factory.machines_to_buy}
    bought = (offers[offer].model_copy(update={"id": name}) for name, offer in of_the_boss.bought())
    return factory.model_copy(update={"machines": (*factory.machines, *bought)})


def factory_for_rust(factory: Factory) -> "bikefactory_core._Factory":
    """The factory as the simulator wants it: every name is a place in a list ("Ana" is worker 0).
    rust/src/numbers.rs works it out, for Python and for the website."""
    return bikefactory_core.factory_numbers(factory.model_dump(mode="json"))


def run_for_rust(
    factory: Factory,
    days: Day | Sequence[Day],
    variation: Variation,
    breakdowns: Sequence[Breakdown],
    season: int = USUAL_SEASON,
    days_with_orders: int | None = None,
    illnesses: Sequence[Ill] = (),
    seasons_of_weeks: Sequence[int] | None = None,
) -> "bikefactory_core._Run":
    """A run as Rust wants it, with a line for each bike."""
    how_many = 1 if isinstance(days, Day) else len(days)
    orders = orders_in_a_row(days)
    machines = [machine.id for machine in factory.machines]
    models, sizes = list(factory.models), list(factory.breakdowns)
    workers = list(factory.workers)
    colours = colours_of(factory, orders)
    run: bikefactory_core._Run = {
        "factory": factory_for_rust(factory),
        "orders": [
            {
                "model": models.index(order.model),
                "release": order.release,
                "deadline": order.deadline,
                "colour": None if order.colour is None else colours.index(order.colour),
                "rush": order.rush,
            }
            for order in orders
            for _ in order.bikes
        ],
        "percents": [
            [variation[bike][step] for step in factory.steps]
            for order in orders
            for bike in order.bikes
        ],
        "breakdowns": [
            {
                "minute": breakdown.minute,
                "machine": machines.index(breakdown.machine),
                "size": sizes.index(breakdown.size),
                "hands_on_minutes": breakdown.hands_on_minutes,
                "wait_for_part_minutes": breakdown.wait_for_part_minutes,
            }
            for breakdown in breakdowns
        ],
        "needs_reputation": [order.needs_reputation for order in orders for _ in order.bikes],
        "plan": {
            "days": how_many,
            "days_with_orders": how_many if days_with_orders is None else days_with_orders,
            "season": season,
            "illnesses": [
                {
                    "worker": workers.index(ill.worker),
                    "first_day": ill.first_day - 1,
                    "days": ill.days,
                }
                for ill in illnesses
            ],
        },
    }
    if seasons_of_weeks is not None:
        run["plan"]["seasons_of_weeks"] = list(seasons_of_weeks)
    return run


def colours_of(factory: Factory, orders: Sequence[Order]) -> list[str | None]:
    """A colour is its place in this list for Rust. Those of the factory file come first: the paint
    in the warehouse has the same numbers."""
    of_the_factory = factory.new_orders.colours if factory.new_orders else ()
    return list(dict.fromkeys([*of_the_factory, *(order.colour for order in orders)]))


class Simulation:
    """One day, or several in a row, that stops at every choice.

    `to_plan()` is a week and a shift for which seasonal people can be asked now, and `ask_for(...)`
    says how many come. When there is none,
    `to_buy()` is the material that can be bought now, each morning one after the other, and
    `buy(...)` says how much of it. When there is none, `help()` is what money can do now for a
    broken machine: a part that a van could bring, a mechanic who could be called in, or one who
    could stay after his shift. `pay_for_help(yes)` does it or not. When there is none,
    `conversions()` lists what machines can become, if this factory may convert some, and
    `convert(place)` picks one or none. When there are none, `repairs()` lists the broken machines a
    mechanic can go to now and `send_mechanic(place)` picks one. When there are none, `trios()`
    lists the jobs that can start and `choose(place)` picks one. All run on to the next choice; when
    there is none of them, the run is over. `play()` lets the built-in rules do it.

    A job at a large machine (D-063) is put together first: `trios()` then lists who else can come,
    until there are enough people, and then which bike can go in too. As soon as `may_start()`,
    `choose(None)` starts it with the bikes that are in.

    Where people teach each other (D-069), a job that was chosen doesn't start at once if somebody
    could learn along: `could_learn()` says who, and `teach(place)` picks one, or nobody. That comes
    before everything else.

    If `may_wait()`, both `send_mechanic(None)` and `choose(None)` start nothing more now: whoever
    is free waits on purpose. The same question comes again as soon as something changes.
    """

    def __init__(
        self,
        factory: Factory,
        days: Day | Sequence[Day],
        variation: Variation,
        breakdowns: Sequence[Breakdown] = (),
        season: int = USUAL_SEASON,
        days_with_orders: int | None = None,
        changes: Sequence[str] = (),
        whose_luck: str = "",
        past_jobs: bikefactory_core.PastJobs | None = None,
        illnesses: Sequence[Ill] = (),
        seasons_of_weeks: Sequence[int] | None = None,
        world: "bikefactory_core._World | None" = None,
        director: Director | None = None,
    ) -> None:
        """Whoever chooses knows that only the first `days_with_orders` days can bring orders.
        `None`: all of them can, also those that turn out to bring none.

        `changes`: what the boss buys, moves and sells, like "day 6: sell weld-2", on top of what
        the factory file plans. A DataError if one can't be done. A bought machine breaks down by
        the luck of that name.

        `past_jobs`: they show how fast people are, where nobody was told (`runs.past_jobs`).

        `seasons_of_weeks`: only for a long run (rust/src/long_run.rs), which is over on its last
        day whatever is left. Then nobody who chooses knows when that is.

        `world`: what happens in the world of a long run, of which nobody is told.

        `director`: who buys machines and hires people, asked every Monday (D-078)."""
        what_comes = days, variation, breakdowns, season, days_with_orders, illnesses
        numbers = run_for_rust(factory, *what_comes, seasons_of_weeks)
        of_plan = numbers["plan"]["days"], numbers["plan"]["days_with_orders"]
        of_the_boss = _of_the_boss(factory, changes, of_plan, whose_luck, director)
        core = bikefactory_core.Simulation(
            **numbers, changes=of_the_boss, past_jobs=past_jobs, world=world
        )
        factory = _with_what_is_new(factory, of_the_boss)
        self._begin(factory, core, weeks_of_orders(days), lambda: days)

    @classmethod
    def of_a_made_up_run(
        cls,
        factory: Factory,
        core: bikefactory_core.Simulation,
        weeks: int,
        days: Callable[[], Sequence[Day]],
    ) -> "Simulation":
        """One that Rust has made up by itself (runs.py). `days` are only asked for when somebody
        wants to know the name of an order."""
        run = cls.__new__(cls)
        run._begin(factory, core, weeks, days)
        return run

    @classmethod
    def of_a_long_run(
        cls,
        factory: Factory,
        made: "bikefactory_core.MadeUpRun",
        weeks: int,
        days: Callable[[], Sequence[Day]],
        changes: Sequence[str],
        whose_luck: str,
        past_jobs: bikefactory_core.PastJobs | None,
        director: Director | None = None,
    ) -> "Simulation":
        """A long run that is started in Rust, without a name for anything: the names of three years
        of orders alone take 200 MB."""
        of_plan = weeks * WORKING_DAYS, weeks * WORKING_DAYS
        of_the_boss = _of_the_boss(factory, changes, of_plan, whose_luck, director)
        core = made.start(factory_for_rust(factory), of_the_boss, past_jobs)
        factory = _with_what_is_new(factory, of_the_boss)
        return cls.of_a_made_up_run(factory, core, weeks, days)

    def _begin(
        self,
        factory: Factory,
        core: bikefactory_core.Simulation,
        weeks: int,
        days: Callable[[], Day | Sequence[Day]],
    ) -> None:
        self._factory = factory
        self._core = core
        self._weeks = weeks
        self._days = days
        self._workers = list(factory.workers)
        self._mechanics = list(factory.mechanics)
        self._sizes = list(factory.breakdowns)
        self._materials = [kind.name for kind in kinds(factory)]
        self._seasonal = [shift for shift in factory.shifts if factory.seasonal_in(shift)]

    @cached_property
    def _orders(self) -> list[str]:
        """The ids of the bikes. What follows calls each of them an order, as Rust does: D-061."""
        return [bike for order in orders_in_a_row(self._days()) for bike in order.bikes]

    @property
    def factory(self) -> Factory:
        """With the machines that are bought during the run, whether they are there yet or not."""
        return self._factory

    @property
    def now(self) -> int:
        """Minutes since the first morning."""
        return self._core.now()

    @property
    def ends_by_the_clock(self) -> bool:
        """A long run: over on its last day, whatever is left (D-077)."""
        return self._core.ends_by_the_clock()

    @property
    def season(self) -> int:
        """What it brings, in percent of what is usual (D-072). Everybody who runs the factory knows
        it, and nothing else about the orders to come. 100 where they don't go up and down."""
        return self._core.season()

    def what_happened(self) -> list[tuple[int, str]]:
        """What has happened in the world by now: the week, from 1, and what (rust/src/world.rs)."""
        return self._core.what_happened()

    def all_that_is_known(self) -> str:
        """To compare two runs: everything that whoever chooses can know now."""
        return self._core.all_that_is_known()

    def how_near(self) -> tuple[float, float] | None:
        """How far the learned speeds are from the true ones, in percent: the middle one, and what 9
        of 10 stay below. None: everybody knows them. Only to check the learning (D-064)."""
        near = self._core.how_near()
        return None if near is None else (near[0], near[1])

    def to_plan(self) -> tuple[int, str] | None:
        """The week, from 1, and the shift for which seasonal people can be asked now (D-073). Asked
        before everything else: each Monday morning for the week after, and on the first one of the
        run for that week too. None in a factory without them."""
        asked = self._core.to_plan()
        return None if asked is None else (asked[0] + 1, self._seasonal[asked[1]])

    def ask_for(self, people: int) -> None:
        """So many seasonal people come then: the first ones of the factory file."""
        self._core.ask_for(people)

    def to_buy(self) -> str | None:
        """The material that can be bought now (D-065). Asked before all that follows: each morning,
        when the deliveries are in, every material once. None in a factory without stock."""
        material = self._core.to_buy()
        return None if material is None else self._materials[material]

    def buy(self, by_express: int = 0, normally: int = 0) -> None:
        """Buy these amounts of the material that `to_buy()` names, in cents at the normal price:
        see stock.py. Of what doesn't fit in the warehouse any more, nothing comes."""
        self._core.buy(by_express, normally)

    def asks_about_carts(self) -> bool:
        """Is the rule for the carts to be said now (D-075)? Asked each morning after what is to
        buy, before the first job. Never in a factory without that rule."""
        return self._core.asks_about_carts()

    def say_for_carts(self, may_wait_beside: bool) -> None:
        """From now until the next morning a finished bike may wait beside its machine when the
        area before its next step is full, or not. Those that wait there already stay."""
        self._core.say_for_carts(may_wait_beside)

    def help(self) -> ExpressPart | Call | Repair | None:
        """What money can do now for a broken machine (rust/src/sooner.rs): a van brings its part,
        a mechanic comes from home, or the one who repairs it stays after his shift, which ends
        now. Asked before all but the buying, each time that something changes for the mechanics or
        that a machine breaks, and again as soon as a mechanic is sent somewhere or help is paid
        for. Always None in a factory without all that."""
        help = self._core.help()
        if help is None:
            return None
        if help[0] == "express part":
            return self._named_express_part(*help[1])
        if help[0] == "called in":
            return self._named_call(*help[1])
        return self._named_repair(help[1])

    def pay_for_help(self, yes: bool) -> None:
        """Pay for what `help()` offers, or not. Then the van, the mechanic or the rest of the
        repair comes when it would have."""
        self._core.pay_for_help(yes)

    def repairs(self) -> list[Repair]:
        """Where a mechanic can go now. These choices come before the jobs of the same minute."""
        return [self._named_repair(repair) for repair in self._core.repairs()]

    def may_wait(self) -> bool:
        """Whether "nothing more now" is an answer to `repairs()` and to `trios()`, see
        rust/src/waiting.rs. Only where the factory file says that people may wait."""
        return self._core.may_wait()

    def send_mechanic(self, place: int | None) -> None:
        """Start the repair at this place in `repairs()`. None, if `may_wait()`: the mechanics
        wait."""
        self._core.send_mechanic(place)

    def conversions(self) -> list[Conversion]:
        """Every conversion that can start now: each free machine of a family to each other step of
        it. Asked before the repairs and the jobs of the same minute. After a no, only again if
        something changes for the mechanics, a machine breaks, or another kind is possible."""
        return [self._named_conversion(numbers) for numbers in self._core.conversions()]

    def convert(self, place: int | None) -> None:
        """Start the conversion at this place in `conversions()`. None: change nothing."""
        self._core.convert(place)

    def could_learn(self) -> tuple[Trio, list[str]] | None:
        """The job that was just chosen, and who could learn along: free, of the same shift, and not
        able to do it alone. None if nobody could, and always in a factory without lessons."""
        asked = self._core.could_learn()
        if asked is None:
            return None
        return self._named_trio(asked[0]), [self._workers[worker] for worker in asked[1]]

    def teach(self, place: int | None) -> None:
        """The one at this place in `could_learn()` learns along, or nobody. Then the job starts."""
        self._core.teach(place)

    def who_taught_whom(self) -> list[Taught]:
        """So far, in the order of the factory file: by learner, step and teacher."""
        steps, names = self._factory.steps, self._workers
        return [
            Taught(names[learner], steps[step], names[teacher], lessons)
            for learner, step, teacher, lessons in self._core.who_taught_whom()
        ]

    def speeds(self) -> dict[str, dict[str, float]]:
        """What each worker can do now, and how fast, as far as anybody knows."""
        # Of those who are hired and not there yet: nothing.
        nothing: list[float | None] = [None] * len(self._factory.steps)
        return {
            name: {
                step: speed
                for step, speed in zip(self._factory.steps, speeds, strict=True)
                if speed is not None
            }
            for name, speeds in zip(
                self._workers, chain(self._core.speeds(), repeat(nothing)), strict=False
            )
        }

    def trios(self) -> list[Trio]:
        """The jobs that can start now; empty while there is something else to choose. Of several
        bikes that look the same (same order, same step), only the first is in here. While a job at
        a large machine is put together: who else can come, or which bike can go in too."""
        return [self._named_trio(trio) for trio in self._core.trios()]

    def may_start(self) -> bool:
        """Whether the job that is put together now could also start without one more bike."""
        return self._core.may_start()

    def choose(self, place: int | None) -> None:
        """Start the trio at this place in `trios()`, or add it to the job that is put together.
        None: start that job as it is, or nothing more now if `may_wait()`."""
        self._core.choose(place)

    def play(self, rule: Rule = "closest-deadline", stop_at: int | None = None) -> None:
        """Let a rule make all the choices (rust/src/rules.rs). Goes on to the end of the run, or
        until `stop_at` choices of all kinds have been made since the start."""
        self._core.play(rule_for_rust(rule), stop_at)

    def copy(self) -> "Simulation":
        """The same run at the same moment; what happens to one doesn't change the other.

        The copy has the same luck: playing it on shows how long the jobs really take and what
        breaks later. That is for practice; a method that is judged must choose without looking
        ahead like this.
        """
        twin = copy.copy(self)
        twin._core = self._core.copy()
        return twin

    def log(self, since: int = 0) -> list[Event]:
        """Everything that happened so far, in order. Without the first `since` events, for whoever
        has read them already: a log gets long, and each call copies it."""
        self._name_those_of_the_director()
        events: list[Event] = []
        for event in self._core.log(since):
            if event[1] == "breakdown":
                minute, what, breakdown, _ = event
                events.append(
                    BreakdownEvent(minute, what, named_breakdown(self._factory, breakdown))
                )
            elif event[1] == "cart sent":
                events.append(RideEvent(event[0], event[1], self._named_ride(event[2])))
            elif event[1] in ("blocked", "spot taken", "put beside", "moved on"):
                order, machine, next_step = event[2]
                events.append(
                    BlockedEvent(
                        event[0],
                        event[1],
                        self._orders[order],
                        self._factory.machines[machine].id,
                        self._factory.steps[next_step],
                    )
                )
            elif event[1] in ("sent", "stopped", "stays", "came in", "repaired"):
                events.append(
                    RepairEvent(event[0], event[1], self._named_repair(event[2]), event[3])
                )
            elif event[1] == "express part":
                part = self._named_express_part(*event[2])
                events.append(ExpressEvent(event[0], event[1], part))
            elif event[1] == "called in":
                events.append(CallEvent(event[0], event[1], self._named_call(*event[2])))
            elif event[1] in ("bought", "delivered"):
                delivery = self._named_delivery(event[2])
                events.append(DeliveryEvent(event[0], event[1], delivery))
            elif event[1] == "used":
                order, material, amount = event[2]
                names = self._orders[order], self._materials[material]
                events.append(UsedEvent(event[0], event[1], *names, amount))
            elif event[1] in ("missing", "there again"):
                waits, material = event[2]
                bike = None if waits is None else self._orders[waits]
                name = self._materials[material]
                events.append(MissingEvent(event[0], event[1], name, bike))
            elif event[1] in ("waits", "waits no more"):
                is_worker, place = event[2]
                person = (self._workers if is_worker else self._mechanics)[place]
                events.append(WaitEvent(event[0], event[1], person, is_worker))
            elif event[1] in ("may wait beside", "may not wait beside"):
                events.append(CartRuleEvent(event[0], event[1]))
            elif event[1] == "decided":
                decision = Decision.of(self._factory, event[2])
                events.append(DirectorEvent(event[0], event[1], decision))
            elif event[1] == "ill":
                events.append(IllEvent(event[0], event[1], self._workers[event[2]]))
            elif event[1] == "hired":
                people, step, start, starts = event[2]
                asked = self._factory.steps[step], _shift_at(self._factory, start)
                events.append(HiredEvent(event[0], event[1], people, *asked, starts))
            elif event[1] == "joins":
                events.append(JoinsEvent(event[0], event[1], self._workers[event[2]]))
            elif event[1] == "leaves":
                events.append(LeavesEvent(event[0], event[1], self._workers[event[2]]))
            elif event[1] == "fewer left":
                asked_for, gone, start = event[2]
                of_shift = _shift_at(self._factory, start)
                events.append(FewerLeftEvent(event[0], event[1], asked_for, gone, of_shift))
            elif event[1] in ("lesson", "lesson over"):
                trio, learner, number = event[2]
                about = self._named_trio(trio), self._workers[learner], number
                events.append(LessonEvent(event[0], event[1], *about, event[3]))
            elif event[1] == "asked for":
                week, shift, people = event[2]
                events.append(
                    AskedForEvent(event[0], event[1], week + 1, self._seasonal[shift], people)
                )
            elif event[1] in (
                "machine ordered",
                "machine delivered",
                "machine taken down",
                "machine moved",
                "machine on sale",
                "machine sold",
            ):
                machine, square, price, ready = event[2]
                name = self._factory.machines[machine].id
                events.append(MachineEvent(event[0], event[1], name, square, price, ready))
            elif event[1] in ("converting", "converted", "not converted"):
                conversion = self._named_conversion(event[2])
                events.append(ConversionEvent(event[0], event[1], conversion, event[3]))
            else:
                events.append(JobEvent(event[0], event[1], self._named_trio(event[2]), event[3]))
        return events

    def decisions(self) -> list[Decision]:
        """All that the director has decided until now."""
        return [Decision.of(self._factory, one) for one in self._core.decisions()]

    def ideas(self, week: int) -> list[Idea]:
        """What the director tried on the Monday of this week, from 1: the best idea first."""
        shifts = sorted(self._factory.shifts, key=lambda name: self._factory.shifts[name].start)
        return [
            Idea(
                asked,
                None if step is None else self._factory.steps[step],
                None if shift is None else shifts[shift],
                how_many,
                more,
                error,
                clear,
            )
            for asked, step, shift, how_many, more, error, clear in self._core.ideas(week - 1)
        ]

    def _name_those_of_the_director(self) -> None:
        """What it bought and whom it hired gets a name, so that events can name them."""
        machines, shifts = self._core.added()
        offers = {offer.id: offer.machine for offer in self._factory.machines_to_buy}
        there = {machine.id for machine in self._factory.machines}
        bought = [offers[offer].model_copy(update={"id": name}) for name, offer in machines]
        bought = [machine for machine in bought if machine.id not in there]
        opens = self._factory.shifts.items()
        workers = dict(self._factory.workers)
        number = 0
        for start in shifts[len(workers) :]:
            number += 1
            while f"Worker {number}" in workers or f"Worker {number}" in self._factory.mechanics:
                number += 1
            shift = _shift_at(self._factory, start) if opens else ""
            workers[f"Worker {number}"] = Worker(shift=shift, speed={})
        if bought or len(workers) > len(self._factory.workers):
            self._factory = self._factory.model_copy(
                update={"machines": (*self._factory.machines, *bought), "workers": workers}
            )
            self._workers = list(workers)

    def happened(self) -> list[tuple[int, str]]:
        """The minute and the kind of each event of `log`, without a name for anything."""
        return [(event[0], event[1]) for event in self._core.log()]

    def stock(self) -> dict[str, InStock]:
        """Each material, now. Empty in a factory without stock."""
        return {
            name: InStock(there, tuple(self._named_delivery(one) for one in on_the_way))
            for name, (there, on_the_way) in zip(self._materials, self._core.stock(), strict=True)
        }

    def stayed_away(self) -> int:
        """How many never ordered, because the reputation was too low (D-066)."""
        return self._core.came().count(False)

    def finished(self) -> dict[str, int | None]:
        """The minute each order was finished, or None for one that is not. Here, in `minutes_late`
        and in `on_time`, an order is left out if it never came because the reputation was too low
        (D-066)."""
        return self._of_those_that_came(self._core.finish_minutes())

    def _of_those_that_came[T](self, values: Sequence[T]) -> dict[str, T]:
        orders = zip(self._orders, values, self._core.came(), strict=True)
        return {order: value for order, value, came in orders if came}

    def reputation(self) -> list[Week] | None:
        """Every week of a run that is over, and then until the reputation is back at 100. None
        where late orders cost no reputation."""
        weeks = self._core.reputation()
        return None if weeks is None else [Week(*week) for week in weeks]

    def a_bike_leaves(self) -> float | None:
        """After its material, on average, in cents. None without money."""
        return self._core.a_bike_leaves()

    def choices_made(self) -> list[int]:
        """How many of each kind so far, a no included, in the order of `Choice` in
        rust/src/simulator.rs."""
        return self._core.choices_made()

    def conversions_unseen(self) -> int:
        """How many of the questions about conversions the rule that plays never got to see: see
        rust/src/published.rs."""
        return self._core.conversions_unseen()

    def minutes_late(self) -> dict[str, int]:
        """How late each order is, counting opening hours only (D-027); 0 if it is on
        time. An order that is not finished is late until the last closing time of the run."""
        return self._of_those_that_came(self._core.minutes_late())

    def on_time(self) -> dict[str, bool]:
        """Which orders were finished, and not late. rust/src/score.rs says it, for everybody."""
        return self._of_those_that_came(self._core.on_time())

    def score(self) -> float | None:
        """Points won out of 100 (D-027), or None for a run without orders. An order that is
        not finished wins nothing, so before the end this is the score if nobody worked on."""
        return self._core.score()

    def summary(self) -> Summary | None:
        """The run in a few numbers, or None for a run without orders."""
        numbers = self._core.summary()
        return None if numbers is None else Summary.of_a_run(numbers, self._weeks)

    def counted(self) -> dict[str, Any]:
        """All that rust/src/counted.rs counts of a run that is over, by places in the file."""
        return self._core.counted()

    def accounts(self) -> "bikefactory_core._Accounts | None":
        """The money of a run that is over, added up in rust/src/accounts.rs; None without money."""
        return self._core.accounts()

    def wages_go_on(self) -> tuple[int, int]:
        """Until which minute wages and rent are paid in a run that is over, and how many days have
        new orders (D-067)."""
        return self._core.wages_go_on()

    def entries(self) -> list[Entry] | None:
        """Every amount that came in or went out in a run that is over, by time; None if the
        factory file has no money. rust/src/money.rs works them out, for everybody."""
        entries = self._core.entries()
        if entries is None:
            return None
        machines = self._factory.machines
        named = (
            Entry(
                minute,
                reason,
                cents,
                None if order is None else self._orders[order],
                None if machine is None else machines[machine].id,
            )
            for minute, reason, cents, order, machine in entries
        )
        return sorted(named, key=lambda entry: entry.minute)

    def _named_trio(self, trio: tuple[int, int, int, int, int, int]) -> Trio:
        order, worker, machine, step, planned_minutes, paint_change_minutes = trio
        return Trio(
            self._orders[order],
            self._factory.steps[step],
            self._workers[worker],
            self._factory.machines[machine].id,
            planned_minutes,
            paint_change_minutes,
        )

    def _named_ride(self, ride: tuple[int, int, int, int, int, int, int, int]) -> Ride:
        order, cart, machine, next_step, *metres_and_minutes = ride
        return Ride(
            self._orders[order],
            cart + 1,
            self._factory.machines[machine].id,
            self._factory.steps[next_step],
            *metres_and_minutes,
        )

    def _named_express_part(self, machine: int, arrives: int, instead_of: int) -> ExpressPart:
        return ExpressPart(self._factory.machines[machine].id, arrives, instead_of)

    def _named_call(
        self, machine: int, mechanic: int, arrives: int, instead_of: int, repair_minutes: int
    ) -> Call:
        return Call(
            self._factory.machines[machine].id,
            self._mechanics[mechanic],
            arrives,
            instead_of,
            repair_minutes,
        )

    def _named_conversion(self, conversion: tuple[int, int, int, int]) -> Conversion:
        machine, mechanic, old_step, new_step = conversion
        return Conversion(
            self._factory.machines[machine].id,
            self._mechanics[mechanic],
            self._factory.steps[old_step],
            self._factory.steps[new_step],
        )

    def _named_delivery(self, delivery: tuple[int, int, int, bool, int]) -> Delivery:
        material, amount, paid, express, arrives = delivery
        return Delivery(self._materials[material], amount, paid, express, arrives)

    def _named_repair(self, repair: tuple[int, int, int, int, int]) -> Repair:
        machine, mechanic, size, broken_since, minutes_left = repair
        return Repair(
            self._factory.machines[machine].id,
            self._mechanics[mechanic],
            self._sizes[size],
            broken_since,
            minutes_left,
        )


class Years:
    """A long run that is over and has kept no events (rust/src/years.rs): the money, the bikes and,
    of each Monday, the factory, from which a week is played again. An order is known by its place
    in the day file, because a name for each takes too much memory."""

    ends_by_the_clock = True

    def __init__(self, run: Simulation, rule: Rule) -> None:
        """Plays `run`, a long run at its first choice, to its end. `run` stays as it is."""
        self._run = run
        self._core = bikefactory_core.Years(run._core, rule_for_rust(rule))

    @property
    def weeks(self) -> int:
        return self._core.weeks()

    def week(self, number: int) -> Simulation:
        """Week 1 to `weeks` played again. Its log holds only the events of that week."""
        if not 1 <= number <= self.weeks:
            raise DataError(f"the run has weeks 1 to {self.weeks}, not {number}")
        return self._run_of(self._core.week(number - 1))

    def decisions(self) -> list[Decision]:
        """What the director decided in all weeks (D-078)."""
        return [Decision.of(self._run.factory, one) for one in self._core.decisions()]

    def log_of_people(self) -> list[Event]:
        """Who was hired, came and left, in all weeks: these few events are kept."""
        return self._run_of(self._core.people()).log()

    def what_happened(self) -> list[tuple[int, str]]:
        """As `Simulation.what_happened`."""
        return self._core.people().what_happened()

    def _run_of(self, core: bikefactory_core.Simulation) -> Simulation:
        run = Simulation.__new__(Simulation)
        days = self._run._days  # its names are only worked out when somebody asks for them
        run._begin(self._run.factory, core, self.weeks, days)
        return run

    def weeks_of_bikes(self) -> list[tuple[int, int, int]]:
        """Of each week: the bikes ordered, those built, and those left at its end."""
        counted = [(week[0], week[1], week[2]) for week in self._core.weeks_of_bikes()]
        # The count stops where no order comes any more and none is left.
        counted += [(0, 0, 0)] * (self.weeks - len(counted))
        # Around the clock it takes the last midnight for a week of its own: that is the last one.
        ordered, built, left = zip(*counted[self.weeks - 1 :], strict=True)
        return [*counted[: self.weeks - 1], (sum(ordered), sum(built), left[-1])]

    def accounts(self) -> "bikefactory_core._Accounts | None":
        return self._core.accounts()

    def summary(self) -> Summary | None:
        numbers = self._core.summary()
        return None if numbers is None else Summary.of_a_run(numbers, self.weeks)

    def finished(self) -> dict[int, int | None]:
        """As `Simulation.finished`, by places."""
        return self._of_those_that_came(self._core.finish_minutes())

    def minutes_late(self) -> dict[int, int]:
        return self._of_those_that_came(self._core.minutes_late())

    def on_time(self) -> dict[int, bool]:
        return self._of_those_that_came(self._core.on_time())

    def stayed_away(self) -> int:
        """How many never ordered, because the reputation was too low (D-066)."""
        return self._core.came().count(False)

    def _of_those_that_came[T](self, values: Sequence[T]) -> dict[int, T]:
        orders = zip(values, self._core.came(), strict=True)
        return {order: value for order, (value, came) in enumerate(orders) if came}

    def reputation(self) -> list[Week] | None:
        weeks = self._core.reputation()
        return None if weeks is None else [Week(*week) for week in weeks]

    def wages_go_on(self) -> tuple[int, int]:
        """A long run pays wages and rent until its end."""
        days = self.weeks * WORKING_DAYS
        return (days - 1) * MINUTES_PER_DAY + open_minutes(self._run.factory), days


def _shift_at(factory: Factory, start: int) -> str:
    """The name of the shift that starts so many minutes after the factory opens."""
    opens = minute_of_day(factory.opens)
    shifts = factory.shifts.items()
    return next(name for name, shift in shifts if minute_of_day(shift.start) - opens == start)
