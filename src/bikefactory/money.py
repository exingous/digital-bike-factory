"""The money of a factory (D-045). Its file has dollars; we count in whole cents, which add up
exactly. rust/src/money.rs works out every amount of a run, for everybody; here they are only
added up."""

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal, get_args

import bikefactory_core

from bikefactory.factory import DataError, Factory, Money
from bikefactory.orders import MINUTES_PER_DAY, Order

Choice = Literal[
    "materials",
    "express material",
    "material left",
    "late",
    "lost customers",
    "paint",
    "energy",
    "repair parts",
    "express part",
    "work after the shift",
    "mechanic who stays",
    "mechanic called in",
    "conversion",
]
EveryDay = Literal["wages", "rent", "wear of the machines", "insurance and office"]
Reason = Literal["sale"] | Choice | EveryDay
BY_CHOICE: tuple[Reason, ...] = get_args(Choice)
EVERY_DAY: tuple[Reason, ...] = get_args(EveryDay)  # paid whatever is chosen
OF_A_JOB: tuple[Reason, ...] = "paint", "energy", "work after the shift"  # not of a bike


@dataclass(frozen=True)
class Entry:
    """One amount of a run, and what it is for."""

    minute: int  # since the first morning
    reason: Reason
    cents: int  # above 0 it comes in, below 0 it goes out
    order: str | None  # None: it belongs to no order
    machine: str | None


@dataclass(frozen=True)
class DayAccounts:
    bikes: int  # finished
    comes_in: int
    goes_out: int


@dataclass(frozen=True)
class ModelAccounts:
    bikes: int  # finished
    sales: int
    own_costs: int  # of its orders
    # Of what belongs to no order: repair parts, wages, rent and so on. Shared out by the base
    # minutes of the orders, so the profits of all models add up to that of the run.
    share: int

    @property
    def profit(self) -> int:
        return self.sales + self.own_costs + self.share


@dataclass(frozen=True)
class Accounts:
    """A run in cents. What goes out is below 0."""

    totals: Mapping[Reason, int]
    times: Mapping[Reason, int]  # how many entries, or jobs for what is paid `OF_A_JOB`
    days: tuple[DayAccounts, ...]
    # With wages and rent, until the last bike is finished (D-067). The last one is only a part.
    paid_days: Fraction
    lost: int  # what went into orders that were never finished, without their penalty
    models: Mapping[str, ModelAccounts]

    @property
    def bikes(self) -> int:
        return sum(day.bikes for day in self.days)

    @property
    def every_day(self) -> int:
        """What goes out whatever is chosen."""
        return sum(self.totals[reason] for reason in EVERY_DAY)

    @property
    def left(self) -> int:
        """To pay for that."""
        return self.profit - self.every_day

    @property
    def profit(self) -> int:
        return sum(self.totals.values())

    @property
    def lateness_cost(self) -> int:
        """The penalties, what went into orders that were never finished, and the customers who stay
        away afterwards."""
        return self.totals["late"] + self.lost + self.totals["lost customers"]

    @property
    def left_if_on_time(self) -> int:
        """What the finished bikes would have left, if every order had been on time."""
        return self.left - self.lateness_cost

    @property
    def bikes_needed(self) -> int | None:
        """A day, to stop losing money, if all are on time. None: they leave nothing even then.

        Not what a bike left on average: more bikes than the factory can do are only later, so
        that number runs away, and following it loses money."""
        if self.left_if_on_time <= 0:
            return None
        a_bike = Fraction(self.left_if_on_time, self.bikes)
        return math.ceil(-self.every_day / self.paid_days / a_bike)


def add_up(
    factory: Factory,
    orders: Sequence[Order],
    days: int,
    entries: Sequence[Entry],
    finished: Mapping[str, int | None],
    used: Sequence[tuple[str, int]] = (),
) -> Accounts:
    """`used`: in a factory with stock, what each job took out of the warehouse: the order, and the
    normal price. No entry says that, because it was paid when it was bought."""

    def day_of(minute: int) -> int:
        # The last job can end after the last closing, even the next morning. It still belongs to
        # the last day.
        return min(minute // MINUTES_PER_DAY, days - 1)

    lost = 0
    shared = set[tuple[int, Reason, str | None]]()
    totals, times = Counter[Reason](), Counter[Reason]()
    comes_in, goes_out, by_day = Counter[int](), Counter[int](), Counter[int]()
    sales, own_costs, by_model = Counter[str](), Counter[str](), Counter[str]()
    minutes = Counter[str]()
    by_id = {order.id: order for order in orders}
    for order in orders:
        minutes[order.model] += order.quantity * sum(factory.models[order.model].minutes.values())
        end = finished[order.id]
        if end is not None:
            by_model[order.model] += order.quantity
            by_day[day_of(end)] += order.quantity
    for entry in entries:
        totals[entry.reason] += entry.cents
        # Several bikes on one machine share what their job costs: that is one time.
        job = entry.minute, entry.reason, entry.machine
        times[entry.reason] += entry.reason not in OF_A_JOB or job not in shared
        shared.add(job)
        (comes_in if entry.cents > 0 else goes_out)[day_of(entry.minute)] += entry.cents
        if entry.order is not None:
            model = by_id[entry.order].model
            (sales if entry.cents > 0 else own_costs)[model] += entry.cents
            if finished[entry.order] is None and entry.reason != "late":
                lost += entry.cents
    for name, price in used:
        own_costs[by_id[name].model] -= price
        if finished[name] is None:
            lost -= price
    whole_days = Fraction(-sum(totals[reason] for reason in EVERY_DAY), paid_each_day(factory) or 1)
    of_no_order = totals.total() - sales.total() - own_costs.total()
    models, given, so_far = {}, 0, 0
    for model in (name for name in factory.models if minutes[name]):
        # Rounded so that the shares add up to exactly the whole.
        so_far += minutes[model]
        share = round(of_no_order * so_far / minutes.total()) - given
        given += share
        models[model] = ModelAccounts(by_model[model], sales[model], own_costs[model], share)
    return Accounts(
        totals,
        times,
        tuple(DayAccounts(by_day[day], comes_in[day], goes_out[day]) for day in range(days)),
        whole_days or Fraction(times["wages"]),  # nothing to pay: those that began
        lost,
        models,
    )


def money_of(factory: Factory) -> Money:
    if factory.money is None:
        raise DataError('this factory file has no "money", so nobody can say what it earns')
    return factory.money


def cents(amount: float) -> int:
    return round(amount * 100)  # the file has no smaller parts


def wages_a_day(factory: Factory) -> int:
    """In cents, for everybody's shift."""
    an_hour = money_of(factory).wages_an_hour
    people = [(worker.shift, an_hour.worker) for worker in factory.workers.values()]
    people += [(mechanic.shift, an_hour.mechanic) for mechanic in factory.mechanics.values()]
    return round(sum(factory.shifts[shift].minutes * cents(wage) for shift, wage in people) / 60)


def paid_each_day(factory: Factory) -> int:
    """In cents: wages, rent and all that is paid for a whole day, whatever is chosen."""
    others = money_of(factory).each_day
    return wages_a_day(factory) + sum(cents(cost) for _, cost in others)


def money_for_rust(factory: Factory) -> "bikefactory_core._Money | None":
    money = factory.money
    if money is None:
        return None
    return {
        "prices": [cents(money.bikes[model].price) for model in factory.models],
        "materials": [cents(money.bikes[model].materials) for model in factory.models],
        "rush_order_pays_percent_more": money.rush_order_pays_percent_more,
        "late_order_costs_percent": {
            "each_day": money.late_order_costs_percent.each_day,
            "at_most": money.late_order_costs_percent.at_most,
        },
        "paint_for_a_colour_change": cents(money.paint_for_a_colour_change),
        "energy_for_a_machine_hour": cents(money.energy_for_a_machine_hour),
        "repair_parts": [cents(money.repair_parts[size]) for size in factory.breakdowns],
        "hour_of_work_after_the_shift": cents(money.hour_of_work_after_the_shift),
        "conversion_of_a_machine": cents(money.conversion_of_a_machine),
        "each_day": {
            "wages": wages_a_day(factory),
            "rent": cents(money.each_day.rent),
            "wear_of_the_machines": cents(money.each_day.wear_of_the_machines),
            "insurance_and_office": cents(money.each_day.insurance_and_office),
        },
    }
