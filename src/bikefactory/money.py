"""The money of a factory (D-045). Its file has dollars; we count in whole cents, which add up
exactly. rust/src/money.rs works out every amount of a run, for everybody, and
rust/src/accounts.rs adds them up."""

from dataclasses import dataclass
from typing import Literal, get_args

import bikefactory_core

from bikefactory.factory import DataError, Factory, Money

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
    "seasonal people",
    "mechanic who stays",
    "mechanic called in",
    "conversion",
    "machine bought",
    "machine sold",
    "worth of a bought machine",
    "worth of a sold machine",
    "unfinished bikes",
    "hiring",
    "leaving",
]
EveryDay = Literal["wages", "rent", "wear of the machines", "insurance and office"]
Reason = Literal["sale"] | Choice | EveryDay
BY_CHOICE: tuple[Reason, ...] = get_args(Choice)
EVERY_DAY: tuple[Reason, ...] = get_args(EveryDay)  # paid whatever is chosen


@dataclass(frozen=True)
class Entry:
    """One amount of a run, and what it is for."""

    minute: int  # since the first morning
    reason: Reason
    cents: int  # above 0 it comes in, below 0 it goes out
    order: str | None  # None: it belongs to no order
    machine: str | None


def money_of(factory: Factory) -> Money:
    if factory.money is None:
        raise DataError('this factory file has no "money", so nobody can say what it earns')
    return factory.money


def cents(amount: float) -> int:
    return round(amount * 100)  # the file has no smaller parts


def _each_day(factory: Factory) -> "bikefactory_core._EachDay":
    """What a whole day costs, in cents (rust/src/numbers.rs)."""
    money_of(factory)  # DataError without it
    money = bikefactory_core.factory_numbers(factory.model_dump(mode="json"))["money"]
    assert money is not None
    return money["each_day"]


def wages_a_day(factory: Factory) -> int:
    """In cents, for everybody's shift, without the seasonal people."""
    return _each_day(factory)["wages"]


def paid_each_day(factory: Factory) -> int:
    """In cents: wages, rent and all that is paid for a whole day, whatever is chosen."""
    each_day = _each_day(factory)
    return sum(
        [
            each_day["wages"],
            each_day["rent"],
            each_day["wear_of_the_machines"],
            each_day["insurance_and_office"],
        ]
    )
