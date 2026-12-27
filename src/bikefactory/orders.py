"""Load a day of orders (data/days/*.json) against a loaded factory.

An order is some bikes of one model and one colour (D-061). Each bike goes through the factory by
itself, so everything after this file is about bikes: `bikes_in_a_row`.

Every time is stored as whole minutes from the day start. A file may also write it as
"HH:MM", and model names are checked, so validating needs the factory: pass it as
``context={"factory": factory}``, or use load_day.
"""

import json
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any

import bikefactory_core
from pydantic import AfterValidator, BeforeValidator, Field, ValidationInfo, model_validator

from bikefactory.factory import (
    MOST_BIKES_IN_AN_ORDER,
    ClockTime,
    DataError,
    Factory,
    Name,
    _duplicates,
    _load,
    _Record,
    minute_of_day,
)

MINUTES_PER_DAY = 24 * 60
WORKING_DAYS = bikefactory_core.WORKING_DAYS  # in a week


def open_minutes(factory: Factory) -> int:
    """How long the factory is open each day: from the first shift to midnight."""
    return MINUTES_PER_DAY - minute_of_day(factory.opens)


class DayError(DataError):
    """The day file is invalid."""


def parse_time(clock: str, day_start: str) -> int:
    """Turn "HH:MM" into minutes from the day start (when the factory opens)."""
    minutes = minute_of_day(clock) - minute_of_day(day_start)
    if minutes < 0:
        raise ValueError(f"'{clock}' is before the day starts at {day_start}")
    return minutes


def format_time(minutes: int, day_start: str) -> str:
    """Turn minutes from the day start back into "HH:MM", up to midnight (24:00)."""
    total = minute_of_day(day_start) + minutes
    if minutes < 0 or total > MINUTES_PER_DAY:
        raise ValueError(f"minute {minutes} is not between {day_start} and midnight")
    return f"{total // 60:02d}:{total % 60:02d}"


def _factory(info: ValidationInfo) -> Factory:
    factory = (info.context or {}).get("factory")
    if not isinstance(factory, Factory):
        raise ValueError('orders are validated with context={"factory": factory}')
    return factory


def _to_minutes(value: Any, info: ValidationInfo) -> Any:
    # Anything but a string goes on to the strict int check, which rejects bools and floats.
    if isinstance(value, str):
        return parse_time(value, _factory(info).opens)
    return value


def _known_model(model: str, info: ValidationInfo) -> str:
    models = _factory(info).models
    if model not in models:
        raise ValueError(f"unknown model '{model}' (known: {', '.join(models)})")
    return model


_FromStart = Annotated[int, Field(strict=True, ge=0)]
Time = Annotated[
    _FromStart,
    BeforeValidator(_to_minutes, json_schema_input_type=_FromStart | ClockTime),
]


def _known_paint(colour: str | None, info: ValidationInfo) -> str | None:
    factory = _factory(info)
    if factory.stock is None or factory.new_orders is None:
        return colour
    of_each_colour = any(m.one_for_each_colour for m in factory.stock.materials.values())
    if of_each_colour and colour not in factory.new_orders.colours:
        known = ", ".join(factory.new_orders.colours)
        which = "an order without a colour" if colour is None else f"the colour '{colour}'"
        raise ValueError(f"no paint is bought for {which} (known: {known})")
    return colour


class Order(_Record):
    """Some bikes of one model and one colour, all due at the same time."""

    id: Name
    model: Annotated[Name, AfterValidator(_known_model)]
    quantity: Annotated[int, Field(strict=True, ge=1, le=MOST_BIKES_IN_AN_ORDER)]
    deadline: Time  # may be after the end of the day: the order can simply be late
    release: Time = 0  # when it arrives: nobody can start it before
    colour: Annotated[Name | None, AfterValidator(_known_paint)] = Field(
        default=None, validate_default=True
    )  # without one, painting it never costs a colour change (D-025)
    rush: bool = Field(default=False, strict=True)  # counts 3 times in the score (D-027)
    # The order only comes if the reputation of the factory is at least this high (D-066). 0: it
    # comes anyway. Only looked at in a factory with `reputation`.
    needs_reputation: Annotated[float, Field(strict=True, ge=0, le=100)] = 0

    @property
    def bikes(self) -> list[str]:
        """Their names: "O3-1", "O3-2" and so on, or that of the order if it is only one."""
        if self.quantity == 1:
            return [self.id]
        return [f"{self.id}-{number}" for number in range(1, self.quantity + 1)]

    @model_validator(mode="after")
    def _check_deadline(self) -> "Order":
        if self.deadline < self.release:
            raise ValueError(
                f"order '{self.id}': deadline (minute {self.deadline}) "
                f"is before release (minute {self.release})"
            )
        return self


class Day(_Record):
    """A named set of orders, kept in file order."""

    id: Name
    seed: Annotated[int, Field(strict=True)] | None = None  # for generated days
    source: Name | None = None  # for days from elsewhere, e.g. written by hand
    orders: tuple[Order, ...]  # may be empty: a run ends with such a day (D-028)

    @model_validator(mode="after")
    def _check_day(self) -> "Day":
        errors = _duplicates("orders", [bike for order in self.orders for bike in order.bikes])
        if self.seed is None and self.source is None:
            errors.append("day: needs a seed or a source")
        if errors:
            raise ValueError("\n".join(errors))
        return self


def load_day(path: str | Path, factory: Factory) -> Day:
    """Read and validate a day file, raising DayError if it is invalid."""
    return _load(path, Day, DayError, context={"factory": factory})


def day_text(day: Day) -> str:
    """The day as the content of a day file, one order per line. load_day gives it back."""
    content = day.model_dump(exclude_defaults=True)
    orders = [json.dumps(order, ensure_ascii=False) for order in content.pop("orders")]
    head = json.dumps(content, ensure_ascii=False, indent=2).removesuffix("\n}")
    listed = "[\n    " + ",\n    ".join(orders) + "\n  ]" if orders else "[]"
    return f'{head},\n  "orders": {listed}\n}}\n'


def orders_in_a_row(days: Day | Sequence[Day]) -> list[Order]:
    """The orders of one or several days in a row, with times counted from the first morning.

    Two days may both have an "O1", so with several days the ids become "day 1 O1", "day 2 O1".
    """
    days = [days] if isinstance(days, Day) else days
    if len(days) == 1:
        return list(days[0].orders)
    return [
        order.model_copy(
            update={
                "id": f"day {number} {order.id}",
                "release": order.release + (number - 1) * MINUTES_PER_DAY,
                "deadline": order.deadline + (number - 1) * MINUTES_PER_DAY,
            }
        )
        for number, day in enumerate(days, start=1)
        for order in day.orders
    ]


def bikes_of(order: Order) -> list[Order]:
    """Each bike as an order of its own."""
    if order.quantity == 1:
        return [order]
    return [order.model_copy(update={"id": bike, "quantity": 1}) for bike in order.bikes]


def bikes_in_a_row(days: Day | Sequence[Day]) -> list[Order]:
    """All the bikes of these days, those of one order one after the other."""
    return [bike for order in orders_in_a_row(days) for bike in bikes_of(order)]


def called(name: str, days: Sequence[Day]) -> Order:
    """The order with this name in a run of these days, or one of the bikes of an order."""
    orders = orders_in_a_row(days)
    for order in orders:
        if name == order.id:
            return order
        if name in order.bikes:
            return bikes_of(order)[order.bikes.index(name)]
    example = f'; with several days, write it like "{orders[0].id}"' if len(days) > 1 else ""
    raise DataError(f"no order '{name}' in this run{example}")


def weeks_of_orders(days: Day | Sequence[Day]) -> int:
    """How many working weeks bring new orders, at least 1. A run goes on after them until its
    orders are finished, so what it earns is shown for each of these weeks."""
    days = [days] if isinstance(days, Day) else days
    last = max((number for number, day in enumerate(days, start=1) if day.orders), default=1)
    return math.ceil(last / WORKING_DAYS)
