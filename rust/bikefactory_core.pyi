"""What Python can call in the Rust code. Written by hand: keep it equal to src/python.rs.

The dicts are the structs of src/factory.rs and src/score.rs, which explain each key.
"""

from collections.abc import Mapping, Sequence
from typing import Literal, TypedDict

class _Shift(TypedDict):
    start: int
    end: int

class _Worker(TypedDict):
    shift: _Shift
    speeds: Sequence[float | None]

class _ScoreRules(TypedDict):
    rush_order_counts: int
    late_order_wins: float
    hours_late_to_win_nothing: int

class _Factory(TypedDict):
    machine_steps: Sequence[int]
    base_minutes: Sequence[Sequence[int | None]]
    workers: Sequence[_Worker]
    places: Sequence[int | None]
    mechanics: Sequence[_Shift]
    open_minutes: int
    paint_step: int
    paint_change_minutes: int
    score: _ScoreRules

class _Order(TypedDict):
    model: int
    quantity: int
    release: int
    deadline: int
    colour: int | None
    rush: bool

class _BreakdownToCome(TypedDict):
    minute: int
    machine: int
    size: int
    hands_on_minutes: int
    wait_for_part_minutes: int

# Order, worker, machine, planned minutes, paint change minutes.
_Trio = tuple[int, int, int, int, int]
# Machine, mechanic, size, broken since, minutes left.
_Repair = tuple[int, int, int, int, int]
# Order, the machine it is on, the step it has to go to.
_Blocked = tuple[int, int, int]
# Minute, machine, size, hands-on minutes, wait for part minutes.
_Breakdown = tuple[int, int, int, int, int]

# Minute, what happened, to what, and for a choice the number of options.
_JobEvent = tuple[int, Literal["choice", "start", "pause", "end"], _Trio, int | None]
_BlockedEvent = tuple[int, Literal["blocked", "moved on"], _Blocked, None]
_RepairEvent = tuple[int, Literal["sent", "stopped", "repaired"], _Repair, int | None]
_BreakdownEvent = tuple[int, Literal["breakdown"], _Breakdown, None]

# A name, the settings of the expert rule (src/expert.rs), or one weight for each of `facts()`.
_Rule = str | Mapping[str, float] | Sequence[float]

def facts() -> list[tuple[str, str, float, float, float]]:
    """What the AI sees of a job, then of a repair (src/facts.rs): name, group, what the number is
    divided by, lowest and highest value."""

def play_many(runs: Sequence[Simulation], rules: Sequence[_Rule]) -> list[list[float]]:
    """`scores[rule][run]`. Plays copies of the runs, on all cores at once."""

def minutes_for_job(base_minutes: float, speed: float) -> int:
    """Whole minutes for a job: base minutes / worker speed, rounded up (D-009).

    Raises ValueError if the minutes are not a whole number from 1 up, or if the speed is
    not above 0.
    """

class Simulation:
    """A run being played, in numbers. `bikefactory.simulator` is the same with names."""

    def __init__(
        self,
        factory: _Factory,
        orders: Sequence[_Order],
        percents: Sequence[Sequence[int]],
        breakdowns: Sequence[_BreakdownToCome],
        days: int,
    ) -> None: ...
    def copy(self) -> Simulation: ...
    def now(self) -> int: ...
    def repairs(self) -> list[_Repair]: ...
    def trios(self) -> list[_Trio]: ...
    def choose(self, place: int) -> None: ...
    def send_mechanic(self, place: int) -> None: ...
    def play(self, rule: _Rule, stop_at: int | None) -> None: ...
    def finish_minutes(self) -> list[int | None]: ...
    def minutes_late(self) -> list[int]: ...
    def on_time(self) -> list[bool]: ...
    def score(self) -> float | None: ...
    def log(self) -> list[_JobEvent | _BlockedEvent | _RepairEvent | _BreakdownEvent]: ...
