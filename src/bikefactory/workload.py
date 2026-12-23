"""Who can do which step, and how much work a day brings. How long a job takes for one worker is
worked out in rust/src/durations.rs, and only there."""

from collections.abc import Iterable
from dataclasses import dataclass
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
    by_shift: tuple[tuple[str, int, int], ...]  # (shift, workers, minutes each)

    @property
    def needed(self) -> int:
        return sum(minutes for _, minutes in self.by_step)

    @property
    def available(self) -> int:
        return sum(workers * minutes for _, workers, minutes in self.by_shift)

    def __str__(self) -> str:
        steps = ", ".join(f"{step} {minutes}" for step, minutes in self.by_step)
        shifts = ", ".join(f"{name} {n} x {minutes}" for name, n, minutes in self.by_shift)
        return (
            f"needed {self.needed} worker-minutes ({steps}) vs "
            f"{self.available} available ({shifts})"
        )


def eligible_workers(factory: Factory, step: str) -> tuple[str, ...]:
    """The workers who can do `step`, in file order."""
    return tuple(name for name, worker in factory.workers.items() if step in worker.speed)


def raw_load(factory: Factory, orders: Iterable[Line]) -> RawLoad:
    """A day's load before any scheduling.

    needed = sum of quantity x BASE minutes over the steps of each bike: no speeds, because
    no worker is assigned yet. available = each worker for the length of their own shift.
    """
    needed = dict.fromkeys(factory.steps, 0)
    for order in orders:
        for step, minutes in factory.models[order.model].minutes.items():
            needed[step] += order.quantity * minutes
    present = [worker.shift for worker in factory.workers.values()]
    by_shift = [(name, present.count(name), s.minutes) for name, s in factory.shifts.items()]
    return RawLoad(tuple(needed.items()), tuple(by_shift))
