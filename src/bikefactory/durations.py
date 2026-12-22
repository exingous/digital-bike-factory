"""Who can do what and how long it takes (D-009, D-010). The only place speed is applied."""

import math
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from typing import Protocol

from bikefactory.factory import Factory


class Line(Protocol):
    """What raw_load needs from an order; frozen models fit."""

    @property
    def model(self) -> str: ...

    @property
    def quantity(self) -> int: ...


@dataclass(frozen=True)
class RawLoad:
    """Worker-minutes a day's orders need, against what the workers have."""

    by_step: tuple[tuple[str, int], ...]  # (step, needed), in production order
    workers: int
    day_length: int

    @property
    def needed(self) -> int:
        return sum(minutes for _, minutes in self.by_step)

    @property
    def available(self) -> int:
        return self.workers * self.day_length

    def __str__(self) -> str:
        steps = ", ".join(f"{step} {minutes}" for step, minutes in self.by_step)
        return (
            f"needed {self.needed} worker-minutes ({steps}) vs "
            f"{self.workers} x {self.day_length} = {self.available} available"
        )


class DurationError(ValueError):
    """An unknown model, step or worker, or a worker without the skill for a step."""


def _check_known(kind: str, name: str, known: Iterable[str]) -> None:
    if name not in known:
        raise DurationError(f"unknown {kind} '{name}'")


def effective_duration(
    factory: Factory, model: str, step: str, worker: str, quantity: int = 1
) -> int:
    """Whole minutes for `worker` to do `step` on `quantity` bikes of `model`.

    The time for one bike is ceil(base / speed) (D-009), then multiplied by the
    quantity (D-010): round first, then multiply.
    """
    _check_known("model", model, factory.models)
    _check_known("step", step, factory.steps)
    _check_known("worker", worker, factory.workers)
    if step not in factory.workers[worker]:
        raise DurationError(f"worker '{worker}' cannot do step '{step}'")
    # The speed's decimal text, not its binary float: 21 / 0.7 must be 30, not 30.000...04.
    speed = Fraction(str(factory.workers[worker][step]))
    return quantity * math.ceil(factory.models[model][step] / speed)


def eligible_workers(factory: Factory, step: str) -> tuple[str, ...]:
    """The workers who can do `step`, in file order."""
    _check_known("step", step, factory.steps)
    return tuple(name for name, skills in factory.workers.items() if step in skills)


def raw_load(factory: Factory, orders: Iterable[Line]) -> RawLoad:
    """A day's load before any scheduling.

    needed = sum of quantity x BASE minutes over all steps: no speeds, because no worker
    is assigned yet (and Q2 is open). available = number of workers x day length.
    """
    needed = dict.fromkeys(factory.steps, 0)
    for order in orders:
        _check_known("model", order.model, factory.models)
        for step in factory.steps:
            needed[step] += order.quantity * factory.models[order.model][step]
    return RawLoad(tuple(needed.items()), len(factory.workers), factory.day.length_minutes)
