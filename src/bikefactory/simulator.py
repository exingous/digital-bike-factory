"""Play one or several days. The simulator is in Rust and only knows numbers
(rust/src/simulator.rs); this module gives it the factory, the orders and the luck, and puts
the names back on what it answers.
"""

import copy
import os
import random
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

import bikefactory_core

from bikefactory.factory import Factory, map_for_rust
from bikefactory.money import Entry, cents, money_for_rust
from bikefactory.orders import (
    MINUTES_PER_DAY,
    Day,
    Order,
    open_minutes,
    orders_in_a_row,
    parse_time,
)
from bikefactory.rules import Network, Rule, Weights

# Real time in percent of the planned time: order id -> step -> percent.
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
class OrderEvent:
    """This order was refused when it arrived (D-048). One that is accepted is not in the log."""

    minute: int  # since the first morning
    what: Literal["refused"]
    order: str


@dataclass(frozen=True)
class JobEvent:
    minute: int  # since the first morning
    what: Literal["choice", "start", "pause", "end"]  # pause: the machine broke
    trio: Trio
    options: int | None  # for a choice: the trio was picked among this many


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
    """The answer to the offer of a van: express part (yes) or usual part (no)."""

    minute: int
    what: Literal["express part", "usual part"]
    part: ExpressPart
    by_hand: bool  # who chooses never learned to answer this, so the rule by hand did


@dataclass(frozen=True)
class CallEvent:
    """Whether a mechanic who is at home was called in for a machine that had just broken."""

    minute: int
    what: Literal["called in", "not called in"]
    call: Call
    by_hand: bool  # as for an express part


Event = (
    OrderEvent
    | JobEvent
    | BlockedEvent
    | RideEvent
    | RepairEvent
    | BreakdownEvent
    | ConversionEvent
    | ExpressEvent
    | CallEvent
)


def draw_variation(factory: Factory, days: Day | Sequence[Day], seed: int | str) -> Variation:
    """How much longer or shorter than planned each step of each order really takes (D-025).

    Drawn before the day starts, so the luck is the same whoever chooses. 100 on average; the
    factory file gives the typical gap. Never below 1 nor above 199: cutting both ends at the
    same distance keeps the average.
    """
    # A text seed, so that other draws from the same number don't repeat this one.
    luck = random.Random(f"step times {seed}")
    typical_gap = factory.step_time_variation_percent
    return {
        order.id: {
            step: min(max(round(luck.gauss(100, typical_gap)), 1), 199) for step in factory.steps
        }
        for order in orders_in_a_row(days)
    }


def draw_breakdowns(factory: Factory, seed: int | str, days: int = 1) -> tuple[Breakdown, ...]:
    """What breaks during `days` days in a row, by time (D-023). Drawn before the run starts.

    Each size comes as often as the factory file says on average, at any minute between the
    first shift and midnight, on any machine. A longer run begins with the same breakdowns.
    """
    open_each_day = open_minutes(factory)
    breakdowns = []
    for size, numbers in factory.breakdowns.items():
        luck = random.Random(f"{size} breakdowns {seed}")
        work, wait = numbers.hands_on_minutes, numbers.wait_for_part_hours
        # In opening days: 1.5 is the middle of the second day. The time from one breakdown to
        # the next is drawn so that any moment is as likely as any other.
        moment = 0.0
        while numbers.average_per_day > 0:
            moment += luck.expovariate(numbers.average_per_day)
            if moment >= days:
                break
            day = int(moment)
            breakdowns.append(
                Breakdown(
                    minute=day * MINUTES_PER_DAY + int((moment - day) * open_each_day),
                    machine=luck.choice(factory.machines).id,
                    size=size,
                    hands_on_minutes=luck.randint(work.shortest, work.longest),
                    wait_for_part_minutes=(
                        luck.randint(wait.shortest * 60, wait.longest * 60) if wait else 0
                    ),
                )
            )
    return tuple(sorted(breakdowns, key=lambda breakdown: breakdown.minute))


@dataclass(frozen=True)
class Summary:
    """A run in a few numbers, or the average of several."""

    score: float
    on_time: float  # share of the accepted orders: say it together with `refused`
    # How long an accepted order was there, on average, counting opening hours only. An unfinished
    # one is there until the last closing time of the run, which is longer than finishing it.
    hours_in_factory: float
    colour_changes: float
    # What came in less what went out, in the currency of the factory file; None if it has no money.
    # Only of a run that is over: before that it already holds the rent of all days, and the highest
    # penalty of each order that is not finished, even of those that have not arrived.
    profit: float | None = None
    refused: float = 0  # orders


def average(played: Sequence[Summary]) -> Summary:
    profits = [run.profit for run in played if run.profit is not None]
    return Summary(
        statistics.fmean(run.score for run in played),
        statistics.fmean(run.on_time for run in played),
        statistics.fmean(run.hours_in_factory for run in played),
        statistics.fmean(run.colour_changes for run in played),
        statistics.fmean(profits) if profits else None,
        statistics.fmean(run.refused for run in played),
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
    return [Summary(*numbers) for numbers in played]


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
        "least_minutes_won": rules.least_hours_won * 60,
        "price": cents(factory.money.express_part) if factory.money else 0,
        "usual_work": _usual_work(factory),
    }


def _usual_work(factory: Factory) -> list[float]:
    """What a day brings to each step, in base minutes. Every model is ordered as often as the
    others: see runs.py."""
    models = factory.models.values()
    return [
        statistics.fmean(model.minutes.get(step, 0) for model in models) * factory.orders_per_day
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
        "least_minutes_won": rules.least_hours_won * 60,
        "paid_at_least_minutes": rules.paid_at_least_hours * 60,
        "price_of_an_hour": cents(an_hour),
        "rest_minutes": rules.hours_of_rest * 60,
        "usual_work": _usual_work(factory),
    }


def run_for_rust(
    factory: Factory,
    days: Day | Sequence[Day],
    variation: Variation,
    breakdowns: Sequence[Breakdown],
) -> "bikefactory_core._Run":
    """A run as Rust wants it: every name is a place in a list ("Ana" is worker 0). Only here, for
    Python and for the website, whose files hold what this returns (website_files.py)."""
    orders = orders_in_a_row(days)
    machines = [machine.id for machine in factory.machines]
    models, colours, sizes = list(factory.models), colours_of(orders), list(factory.breakdowns)
    opens = factory.opens
    shifts: dict[str, bikefactory_core._Shift] = {
        name: {"start": parse_time(shift.start, opens), "end": parse_time(shift.end, opens)}
        for name, shift in factory.shifts.items()
    }
    run: bikefactory_core._Run = {
        "factory": {
            "machine_steps": [factory.steps.index(m.step) for m in factory.machines],
            "base_minutes": [
                [model.minutes.get(step) for step in factory.steps]
                for model in factory.models.values()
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
            "orders_can_be_refused": factory.orders_can_be_refused,
            "conversions": _conversions_for_rust(factory),
            "money": money_for_rust(factory),
        },
        "orders": [
            {
                "model": models.index(order.model),
                "quantity": order.quantity,
                "release": order.release,
                "deadline": order.deadline,
                "colour": None if order.colour is None else colours.index(order.colour),
                "rush": order.rush,
            }
            for order in orders
        ],
        "percents": [[variation[order.id][step] for step in factory.steps] for order in orders],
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
        "days": 1 if isinstance(days, Day) else len(days),
    }
    if express_parts := _express_parts_for_rust(factory):
        run["factory"]["express_parts"] = express_parts  # not even named where there are none
    if mechanic_stays := _mechanic_stays_for_rust(factory):
        run["factory"]["mechanic_stays"] = mechanic_stays  # the same
    if mechanic_called_in := _mechanic_called_in_for_rust(factory):
        run["factory"]["mechanic_called_in"] = mechanic_called_in
    return run


def colours_of(orders: Sequence[Order]) -> list[str | None]:
    """A colour is its place in this list for Rust."""
    return list(dict.fromkeys(order.colour for order in orders))


class Simulation:
    """One day, or several in a row, that stops at every choice.

    `express_part()` is a part that a van could bring for a machine that has just broken and
    `order_express(yes)` orders it or not, if this factory has express parts. `call()` is a mechanic
    who could be called in for it and `call_in(yes)` does it or not. When there is neither,
    `offer()` is an order that has just arrived and `answer(accept)` accepts or refuses it, if this
    factory may refuse orders. When there is none, `repairs()` lists the broken machines a
    mechanic can go to now and `send_mechanic(place)` picks one. When there are none,
    `conversions()` lists what machines can become, if this factory may convert some, and
    `convert(place)` picks one or none. When there are none, `trios()` lists the jobs that can start
    and `choose(place)` picks one. All run on to the next choice; when there is none of them, the
    run is over. `play()` lets the built-in rules do it.
    """

    def __init__(
        self,
        factory: Factory,
        days: Day | Sequence[Day],
        variation: Variation,
        breakdowns: Sequence[Breakdown] = (),
    ) -> None:
        orders = orders_in_a_row(days)
        self._factory = factory
        self._orders = [order.id for order in orders]
        self._workers = list(factory.workers)
        self._mechanics = list(factory.mechanics)
        self._sizes = list(factory.breakdowns)
        self._core = bikefactory_core.Simulation(
            **run_for_rust(factory, days, variation, breakdowns)
        )

    @property
    def now(self) -> int:
        """Minutes since the first morning."""
        return self._core.now()

    def express_part(self) -> ExpressPart | None:
        """The part that a van could bring for a machine that has just broken. Asked first of all,
        once for each breakdown, where the answer matters (rust/src/express.rs). Always None in a
        factory without express parts."""
        numbers = self._core.express_part()
        return None if numbers is None else self._named_express_part(*numbers)

    def order_express(self, yes: bool) -> None:
        """Order the part of `express_part()` by van, or wait for the usual one."""
        self._core.order_express(yes)

    def call(self) -> Call | None:
        """The mechanic who could be called in from home for a machine that has just broken. Asked
        like `express_part()`, for a machine that lacks no part (rust/src/call_in.rs). Always None
        in a factory that calls nobody in."""
        numbers = self._core.call()
        return None if numbers is None else self._named_call(*numbers)

    def call_in(self, yes: bool) -> None:
        """Call in the mechanic of `call()`, or wait for our own one."""
        self._core.call_in(yes)

    def offer(self) -> str | None:
        """The order that has just arrived and waits for an answer. These choices come next, one
        order at a time. Always None in a factory that has to accept them all."""
        order = self._core.offer()
        return None if order is None else self._orders[order]

    def answer(self, accept: bool) -> None:
        """Accept the order of `offer()`, or refuse it."""
        self._core.answer(accept)

    def repairs(self) -> list[Repair]:
        """Where a mechanic can go now. These choices come before the jobs of the same minute."""
        return [self._named_repair(repair) for repair in self._core.repairs()]

    def send_mechanic(self, place: int) -> None:
        """Start the repair at this place in `repairs()`."""
        self._core.send_mechanic(place)

    def conversions(self) -> list[Conversion]:
        """Which machine can be converted now, one at most for each step that misses a machine.
        Asked once each morning and after each breakdown, before the jobs of the same minute."""
        return [self._named_conversion(numbers) for numbers in self._core.conversions()]

    def convert(self, place: int | None) -> None:
        """Start the conversion at this place in `conversions()`. None: change nothing."""
        self._core.convert(place)

    def trios(self) -> list[Trio]:
        """The jobs that can start now; empty while there is something else to choose."""
        return [self._named_trio(trio) for trio in self._core.trios()]

    def choose(self, place: int) -> None:
        """Start the trio at this place in `trios()`."""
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
            if event[1] == "refused":
                events.append(OrderEvent(event[0], event[1], self._orders[event[2]]))
            elif event[1] == "breakdown":
                minute, what, breakdown, _ = event
                events.append(BreakdownEvent(minute, what, self._named_breakdown(breakdown)))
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
            elif event[1] in ("express part", "usual part"):
                *numbers, by_hand = event[2]
                part = self._named_express_part(*numbers)
                events.append(ExpressEvent(event[0], event[1], part, by_hand))
            elif event[1] in ("called in", "not called in"):
                *numbers, by_hand = event[2]
                events.append(CallEvent(event[0], event[1], self._named_call(*numbers), by_hand))
            elif event[1] in ("converting", "converted", "not converted"):
                conversion = self._named_conversion(event[2])
                events.append(ConversionEvent(event[0], event[1], conversion, event[3]))
            else:
                events.append(JobEvent(event[0], event[1], self._named_trio(event[2]), event[3]))
        return events

    def finished(self) -> dict[str, int | None]:
        """The minute each order was finished, or None for one that is not."""
        return dict(zip(self._orders, self._core.finish_minutes(), strict=True))

    def refused(self) -> dict[str, bool]:
        """Which orders were refused when they arrived."""
        return dict(zip(self._orders, self._core.refused(), strict=True))

    def minutes_late(self) -> dict[str, int]:
        """How late each order is, counting opening hours only (D-027); 0 if it is on time or
        refused. An order that is not finished is late until the last closing time of the run."""
        return dict(zip(self._orders, self._core.minutes_late(), strict=True))

    def on_time(self) -> dict[str, bool]:
        """Which orders were finished, and not late. rust/src/score.rs says it, for everybody."""
        return dict(zip(self._orders, self._core.on_time(), strict=True))

    def score(self) -> float | None:
        """Points won out of 100 (D-027), or None for a run without orders. An order that is refused
        or not finished wins nothing, so before the end this is the score if nobody worked on."""
        return self._core.score()

    def summary(self) -> Summary | None:
        """The run in a few numbers, or None for a run without orders."""
        numbers = self._core.summary()
        return None if numbers is None else Summary(*numbers)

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

    def _named_repair(self, repair: tuple[int, int, int, int, int]) -> Repair:
        machine, mechanic, size, broken_since, minutes_left = repair
        return Repair(
            self._factory.machines[machine].id,
            self._mechanics[mechanic],
            self._sizes[size],
            broken_since,
            minutes_left,
        )

    def _named_breakdown(self, breakdown: tuple[int, int, int, int, int]) -> Breakdown:
        minute, machine, size, hands_on_minutes, wait_for_part_minutes = breakdown
        return Breakdown(
            minute,
            self._factory.machines[machine].id,
            self._sizes[size],
            hands_on_minutes,
            wait_for_part_minutes,
        )
