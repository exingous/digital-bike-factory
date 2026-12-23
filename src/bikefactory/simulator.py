"""Play a day. The simulator is in Rust and only knows numbers (rust/src/simulator.rs); this
module gives it the factory and the orders, and puts the names back on what it answers.
"""

import copy
import random
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import bikefactory_core

from bikefactory.factory import Factory
from bikefactory.orders import Day, parse_time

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
class Event:
    minute: int  # since the factory opened
    what: Literal["choice", "start", "end"]
    trio: Trio
    options: int | None  # for a choice: the trio was picked among this many


def draw_variation(factory: Factory, day: Day, seed: int) -> Variation:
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
        for order in day.orders
    }


class Simulation:
    """A day that stops at every choice.

    `trios()` lists what can start now, `choose(place)` starts one of them and runs to the
    next choice, `play()` lets a built-in rule do it. No trio left means the day is over.
    """

    def __init__(self, factory: Factory, day: Day, variation: Variation) -> None:
        self._factory = factory
        self._orders = [order.id for order in day.orders]
        self._workers = list(factory.workers)
        opens = factory.opens
        starts = {name: parse_time(shift.start, opens) for name, shift in factory.shifts.items()}
        ends = {name: parse_time(shift.end, opens) for name, shift in factory.shifts.items()}
        models = list(factory.models)
        colours = list(dict.fromkeys(order.colour for order in day.orders))
        self._core = bikefactory_core.Simulation(
            {
                "machine_steps": [factory.steps.index(m.step) for m in factory.machines],
                "base_minutes": [
                    [model.minutes.get(step) for step in factory.steps]
                    for model in factory.models.values()
                ],
                "workers": [
                    {
                        "shift_start": starts[worker.shift],
                        "shift_end": ends[worker.shift],
                        "speeds": [worker.speed.get(step) for step in factory.steps],
                    }
                    for worker in factory.workers.values()
                ],
                "paint_step": factory.steps.index(factory.paint_change.step),
                "paint_change_minutes": factory.paint_change.minutes,
            },
            [
                {
                    "model": models.index(order.model),
                    "quantity": order.quantity,
                    "release": order.release,
                    "deadline": order.deadline,
                    "colour": None if order.colour is None else colours.index(order.colour),
                }
                for order in day.orders
            ],
            [[variation[order.id][step] for step in factory.steps] for order in day.orders],
        )

    @property
    def now(self) -> int:
        """Minutes since the factory opened."""
        return self._core.now()

    def trios(self) -> list[Trio]:
        """What can start now; empty when the day is over."""
        return [self._named(trio) for trio in self._core.trios()]

    def choose(self, place: int) -> None:
        """Start the trio at this place in `trios()`."""
        self._core.choose(place)

    def play(self, rule: str = "closest-deadline", stop_at: int | None = None) -> None:
        """Let a rule of rust/src/rules.rs choose, to the end of the day or until `stop_at`
        choices have been made since the morning."""
        self._core.play(rule, stop_at)

    def copy(self) -> "Simulation":
        """The same day at the same moment; what happens to one doesn't change the other.

        The copy has the same luck: playing it on shows how long the jobs really take. That is
        for practice; a method that is judged must choose without looking ahead like this.
        """
        twin = copy.copy(self)
        twin._core = self._core.copy()
        return twin

    def log(self) -> list[Event]:
        """Every choice, start and end so far, in the order they happened."""
        return [
            Event(minute, what, self._named(trio), options)
            for minute, what, trio, options in self._core.log()
        ]

    def finished(self) -> dict[str, int | None]:
        """The minute each order was finished, or None for one that is not."""
        return dict(zip(self._orders, self._core.finish_minutes(), strict=True))

    def _named(self, trio: tuple[int, int, int, int, int]) -> Trio:
        order, worker, place, planned_minutes, paint_change_minutes = trio
        machine = self._factory.machines[place]
        return Trio(
            self._orders[order],
            machine.step,
            self._workers[worker],
            machine.id,
            planned_minutes,
            paint_change_minutes,
        )
