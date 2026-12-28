"""Play one or several days. The simulator is in Rust and only knows numbers
(rust/src/simulator.rs); this module gives it the factory, the orders and the luck, and puts
the names back on what it answers.
"""

import copy
import os
import statistics
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import Literal

import bikefactory_core

from bikefactory.factory import Factory, map_for_rust
from bikefactory.money import Entry, cents, money_for_rust
from bikefactory.orders import (
    Day,
    Order,
    open_minutes,
    orders_in_a_row,
    parse_time,
    weeks_of_orders,
)
from bikefactory.rules import Network, Rule, Weights
from bikefactory.stock import kinds, stock_for_rust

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
    spot, where no cart has fetched it yet (D-035). Moved on: it leaves the machine."""

    minute: int
    what: Literal["blocked", "spot taken", "moved on"]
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
    normal price, in cents: see stock.py."""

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
    drawn = bikefactory_core.breakdowns(
        breakdown_sizes_for_rust(factory),
        len(factory.machines),
        open_minutes(factory),
        days,
        str(seed),
    )
    return tuple(named_breakdown(factory, numbers) for numbers in drawn)


def named_breakdown(factory: Factory, numbers: tuple[int, int, int, int, int]) -> Breakdown:
    minute, machine, size, hands_on_minutes, wait_for_part_minutes = numbers
    return Breakdown(
        minute,
        factory.machines[machine].id,
        list(factory.breakdowns)[size],
        hands_on_minutes,
        wait_for_part_minutes,
    )


def breakdown_sizes_for_rust(factory: Factory) -> "list[bikefactory_core._BreakdownSize]":
    sizes: list[bikefactory_core._BreakdownSize] = []
    for size in factory.breakdowns.values():
        work, wait = size.hands_on_minutes, size.wait_for_part_hours
        sizes.append(
            {
                "average_per_day": size.average_per_day,
                "hands_on_minutes": (work.shortest, work.longest),
                "wait_for_part_minutes": (wait.shortest * 60, wait.longest * 60)
                if wait
                else (0, 0),
            }
        )
    return sizes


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


def play_games(
    games: Sequence[tuple["Simulation", Rule]], cores: int = HALF_OF_THE_CORES
) -> list[Summary]:
    """How each game went: a run, and who plays it. The runs stay as they are.

    One call plays them all in Rust, on several cores at once, so everything that needs many weeks
    uses this. The answer doesn't depend on the number of cores.
    """
    played = bikefactory_core.play_games(
        [run._core for run, _ in games], [rule_for_rust(rule) for _, rule in games], cores
    )
    weeks = [run._weeks for run, _ in games]
    return [Summary.of_a_run(numbers, w) for numbers, w in zip(played, weeks, strict=True)]


def play_many(
    runs: Sequence["Simulation"], rules: Sequence[Rule], cores: int = HALF_OF_THE_CORES
) -> list[list[Summary]]:
    """Every rule plays every run: `played[rule][run]`."""
    played = iter(play_games([(run, rule) for rule in rules for run in runs], cores))
    return [[next(played) for _ in runs] for _ in rules]


def rule_for_rust(rule: Rule) -> "bikefactory_core._Rule":
    match rule:
        case str():
            return rule
        case Weights():
            return rule.in_order()
        case Network():
            return {"numbers": rule.numbers}
        case _:
            return rule.model_dump()


def _carts_for_rust(factory: Factory) -> "bikefactory_core._Carts | None":
    if factory.carts is None or factory.map is None:
        return None
    return {
        "number": factory.carts.number,
        "metres_per_minute": factory.map.metres_per_minute,
        "map": map_for_rust(factory, factory.map),
    }


def _conversions_for_rust(factory: Factory) -> "bikefactory_core._Conversions | None":
    rules = factory.conversions
    if rules is None or not rules.allowed:
        return None
    return {
        "families": [[factory.steps.index(step) for step in family] for family in rules.families],
        "minutes": rules.minutes,
        "missed_after_minutes": rules.missed_after_hours * 60,
    }


def _express_parts_for_rust(factory: Factory) -> "bikefactory_core._ExpressParts | None":
    rules = factory.express_parts
    if rules is None or not rules.allowed:
        return None
    return {
        "minutes": rules.there_after_hours * 60,
        "price": cents(factory.money.express_part) if factory.money else 0,
    }


def _usual_work(factory: Factory) -> list[float]:
    """What an average day brings to each step, in base minutes. Every model is ordered as often as
    the others: see runs.py."""
    models = factory.models.values()
    return [
        statistics.fmean(model.minutes.get(step, 0) for model in models) * factory.bikes_per_day
        for step in factory.steps
    ]


def _mechanic_stays_for_rust(factory: Factory) -> "bikefactory_core._MechanicStays | None":
    rules = factory.mechanic_stays
    if rules is None or not rules.allowed:
        return None
    an_hour = factory.money.hour_of_a_mechanic_who_stays if factory.money else 0
    return {"at_most_minutes": rules.at_most_hours * 60, "price_of_an_hour": cents(an_hour)}


def _mechanic_called_in_for_rust(
    factory: Factory,
) -> "bikefactory_core._MechanicCalledIn | None":
    rules = factory.mechanic_called_in
    if rules is None or not rules.allowed:
        return None
    an_hour = factory.money.hour_of_a_mechanic_called_in if factory.money else 0
    return {
        "minutes": rules.there_after_minutes,
        "paid_at_least_minutes": rules.paid_at_least_hours * 60,
        "price_of_an_hour": cents(an_hour),
        "rest_minutes": rules.hours_of_rest * 60,
    }


def factory_for_rust(factory: Factory) -> "bikefactory_core._Factory":
    """The factory as Rust wants it: every name is a place in a list ("Ana" is worker 0). Only here,
    for Python and for the website (website_files.py)."""
    opens = factory.opens
    shifts: dict[str, bikefactory_core._Shift] = {
        name: {"start": parse_time(shift.start, opens), "end": parse_time(shift.end, opens)}
        for name, shift in factory.shifts.items()
    }
    numbers: bikefactory_core._Factory = {
        "machine_steps": [factory.steps.index(m.step) for m in factory.machines],
        "base_minutes": [
            [model.minutes.get(step) for step in factory.steps] for model in factory.models.values()
        ],
        "workers": [
            {
                "shift": shifts[worker.shift],
                "speeds": [worker.speed.get(step) for step in factory.steps],
            }
            for worker in factory.workers.values()
        ],
        "places": [factory.waiting_places(step) for step in factory.steps],
        "carts": _carts_for_rust(factory),
        "mechanics": [shifts[mechanic.shift] for mechanic in factory.mechanics.values()],
        "open_minutes": open_minutes(factory),
        "paint_step": factory.steps.index(factory.paint_change.step),
        "paint_change_minutes": factory.paint_change.minutes,
        "score": {
            "rush_order_counts": factory.score.rush_order_counts,
            "late_order_wins": factory.score.late_order_wins,
            "hours_late_to_win_nothing": factory.score.hours_late_to_win_nothing,
        },
        "usual_work": _usual_work(factory),
        "conversions": _conversions_for_rust(factory),
        "money": money_for_rust(factory),
    }
    if express_parts := _express_parts_for_rust(factory):
        numbers["express_parts"] = express_parts  # not even named where there are none
    if mechanic_stays := _mechanic_stays_for_rust(factory):
        numbers["mechanic_stays"] = mechanic_stays  # the same
    if mechanic_called_in := _mechanic_called_in_for_rust(factory):
        numbers["mechanic_called_in"] = mechanic_called_in
    if factory.has_large_machines:
        numbers["large_machines"] = [
            {
                "machine": place,
                "also": [factory.steps.index(step) for step in machine.also],
                "in_one_go": machine.in_one_go,
                "bikes": machine.bikes,
                "people": machine.people,
                "minutes": machine.minutes,
                "paint_change_minutes": machine.colour_change_minutes,
            }
            for place, machine in enumerate(factory.machines)
            if machine.is_large
        ]
    if factory.people_may_wait:
        numbers["people_may_wait"] = True
    if stock := stock_for_rust(factory):
        numbers["stock"] = stock
    if rules := factory.reputation:
        numbers["reputation"] = {
            "starts_at": rules.starts_at,
            "falls_if_all_are_late": rules.falls_if_all_are_late,
            "rises_if_none_is_late": rules.rises_if_none_is_late,
            "bikes_per_day": factory.bikes_per_day,
        }
    return numbers


def run_for_rust(
    factory: Factory,
    days: Day | Sequence[Day],
    variation: Variation,
    breakdowns: Sequence[Breakdown],
    season: int = USUAL_SEASON,
    days_with_orders: int | None = None,
) -> "bikefactory_core._Run":
    """A run as Rust wants it, with a line for each bike."""
    how_many = 1 if isinstance(days, Day) else len(days)
    orders = orders_in_a_row(days)
    machines = [machine.id for machine in factory.machines]
    models, sizes = list(factory.models), list(factory.breakdowns)
    colours = colours_of(factory, orders)
    return {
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
        },
    }


def colours_of(factory: Factory, orders: Sequence[Order]) -> list[str | None]:
    """A colour is its place in this list for Rust. Those of the factory file come first: the paint
    in the warehouse has the same numbers."""
    of_the_factory = factory.new_orders.colours if factory.new_orders else ()
    return list(dict.fromkeys([*of_the_factory, *(order.colour for order in orders)]))


class Simulation:
    """One day, or several in a row, that stops at every choice.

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
    ) -> None:
        """Whoever chooses knows that only the first `days_with_orders` days can bring orders.
        `None`: all of them can, also those that turn out to bring none."""
        numbers = run_for_rust(factory, days, variation, breakdowns, season, days_with_orders)
        core = bikefactory_core.Simulation(**numbers)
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

    @cached_property
    def _orders(self) -> list[str]:
        """The ids of the bikes. What follows calls each of them an order, as Rust does: D-061."""
        return [bike for order in orders_in_a_row(self._days()) for bike in order.bikes]

    @property
    def now(self) -> int:
        """Minutes since the first morning."""
        return self._core.now()

    @property
    def season(self) -> int:
        """What it brings, in percent of what is usual (D-072). Everybody who runs the factory knows
        it, and nothing else about the orders to come. 100 where they don't go up and down."""
        return self._core.season()

    def to_buy(self) -> str | None:
        """The material that can be bought now (D-065). Asked before everything else: each morning,
        when the deliveries are in, every material once. None in a factory without stock."""
        material = self._core.to_buy()
        return None if material is None else self._materials[material]

    def buy(self, by_express: int = 0, normally: int = 0) -> None:
        """Buy these amounts of the material that `to_buy()` names, in cents at the normal price:
        see stock.py. Of what doesn't fit in the warehouse any more, nothing comes."""
        self._core.buy(by_express, normally)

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

    def log(self) -> list[Event]:
        """Everything that happened so far, in order."""
        events: list[Event] = []
        for event in self._core.log():
            if event[1] == "breakdown":
                minute, what, breakdown, _ = event
                events.append(
                    BreakdownEvent(minute, what, named_breakdown(self._factory, breakdown))
                )
            elif event[1] == "cart sent":
                events.append(RideEvent(event[0], event[1], self._named_ride(event[2])))
            elif event[1] in ("blocked", "spot taken", "moved on"):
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
            elif event[1] in ("converting", "converted", "not converted"):
                conversion = self._named_conversion(event[2])
                events.append(ConversionEvent(event[0], event[1], conversion, event[3]))
            else:
                events.append(JobEvent(event[0], event[1], self._named_trio(event[2]), event[3]))
        return events

    def stock(self) -> dict[str, InStock]:
        """Each material, now. Empty in a factory without stock."""
        return {
            name: InStock(there, tuple(self._named_delivery(one) for one in on_the_way))
            for name, (there, on_the_way) in zip(self._materials, self._core.stock(), strict=True)
        }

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
