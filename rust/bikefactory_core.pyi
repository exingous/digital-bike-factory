"""What Python can call in the Rust code. Written by hand: keep it equal to src/python.rs.

The dicts are the structs of src/factory.rs, which explains each key.
"""

from collections.abc import Sequence
from typing import Literal, TypedDict

class _Worker(TypedDict):
    shift_start: int
    shift_end: int
    speeds: Sequence[float | None]

class _Factory(TypedDict):
    machine_steps: Sequence[int]
    base_minutes: Sequence[Sequence[int | None]]
    workers: Sequence[_Worker]
    paint_step: int
    paint_change_minutes: int

class _Order(TypedDict):
    model: int
    quantity: int
    release: int
    deadline: int
    colour: int | None

# Order, worker, machine, planned minutes, paint change minutes.
_Trio = tuple[int, int, int, int, int]

def minutes_for_job(base_minutes: float, speed: float) -> int:
    """Whole minutes for a job: base minutes / worker speed, rounded up (D-009).

    Raises ValueError if the minutes are not a whole number from 1 up, or if the speed is
    not above 0.
    """

class Simulation:
    """A day being played, in numbers. `bikefactory.simulator` is the same with names."""

    def __init__(
        self, factory: _Factory, orders: Sequence[_Order], percents: Sequence[Sequence[int]]
    ) -> None: ...
    def copy(self) -> Simulation: ...
    def now(self) -> int: ...
    def trios(self) -> list[_Trio]: ...
    def choose(self, place: int) -> None: ...
    def play(self, rule: str, stop_at: int | None) -> None: ...
    def finish_minutes(self) -> list[int | None]: ...
    def log(self) -> list[tuple[int, Literal["choice", "start", "end"], _Trio, int | None]]: ...
