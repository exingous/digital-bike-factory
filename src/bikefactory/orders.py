"""Load a day of orders (data/days/*.json) against a loaded factory.

Every time is stored as whole minutes from the day start. A file may also write it as
"HH:MM", and model names are checked, so validating needs the factory: pass it as
``context={"factory": factory}``, or use load_day.
"""

import re
from pathlib import Path
from typing import Annotated, Any

from pydantic import AfterValidator, BeforeValidator, Field, ValidationInfo, model_validator

from bikefactory.factory import (
    CLOCK_PATTERN,
    ClockTime,
    DataError,
    Factory,
    _duplicates,
    _load,
    _Record,
)


class DayError(DataError):
    """The day file is invalid."""


def _minute_of_day(clock: str) -> int:
    if not re.fullmatch(CLOCK_PATTERN, clock):
        raise ValueError(f"expected minutes or 'HH:MM', got '{clock}'")
    hours, minutes = clock.split(":")
    return int(hours) * 60 + int(minutes)


def parse_time(clock: str, day_start: str) -> int:
    """Turn "HH:MM" into minutes from the day start."""
    minutes = _minute_of_day(clock) - _minute_of_day(day_start)
    if minutes < 0:
        raise ValueError(f"'{clock}' is before the day starts at {day_start}")
    return minutes


def format_time(minutes: int, day_start: str) -> str:
    """Turn minutes from the day start back into "HH:MM" (same day only)."""
    total = _minute_of_day(day_start) + minutes
    if minutes < 0 or total >= 24 * 60:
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
        return parse_time(value, _factory(info).day.start)
    return value


def _known_model(model: str, info: ValidationInfo) -> str:
    models = _factory(info).models
    if model not in models:
        raise ValueError(f"unknown model '{model}' (known: {', '.join(models)})")
    return model


Id = Annotated[str, Field(min_length=1)]
_FromStart = Annotated[int, Field(strict=True, ge=0)]
Time = Annotated[
    _FromStart,
    BeforeValidator(_to_minutes, json_schema_input_type=_FromStart | ClockTime),
]


class Order(_Record):
    """One job: a quantity of 2 is one batch that moves through the steps together (D-010)."""

    id: Id
    model: Annotated[str, AfterValidator(_known_model)]
    quantity: Annotated[int, Field(strict=True, ge=1, le=2)]
    deadline: Time  # may be after the end of the day: the order can simply be late
    release: Time = 0  # earliest start; the day start until Q5 is decided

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

    id: Id
    seed: Annotated[int, Field(strict=True)] | None = None  # for generated days
    source: str | None = None  # for days from elsewhere, e.g. written by hand
    orders: Annotated[tuple[Order, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def _check_day(self) -> "Day":
        errors = _duplicates("orders", [order.id for order in self.orders])
        if self.seed is None and self.source is None:
            errors.append("day: needs a seed or a source")
        if errors:
            raise ValueError("\n".join(errors))
        return self


def load_day(path: str | Path, factory: Factory) -> Day:
    """Read and validate a day file, raising DayError if it is invalid."""
    return _load(path, Day, DayError, context={"factory": factory})
