"""What Python can call in the Rust code. Written by hand: keep it equal to src/python.rs.

The dicts are the structs of src/factory.rs, src/call_in.rs, src/carts.rs, src/conversion.rs,
src/express.rs, src/map.rs, src/money.rs, src/score.rs and src/stays.rs, which explain each key.
"""

from collections.abc import Mapping, Sequence
from typing import Literal, NotRequired, TypedDict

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

class _Drawing(TypedDict):
    rows: Sequence[str]
    metres_per_square: int
    steps: Sequence[tuple[str, str]]
    machines: Sequence[tuple[str, int]]

class _Carts(TypedDict):
    number: int
    metres_per_minute: int
    map: _Drawing

class _LatePenalty(TypedDict):
    each_hour: int
    at_most: int

class _EachDay(TypedDict):
    wages: int
    rent: int
    wear_of_the_machines: int
    insurance_and_office: int

class _Money(TypedDict):
    """Amounts in cents."""

    prices: Sequence[int]
    materials: Sequence[int]
    rush_order_pays_percent_more: int
    late_order_costs_percent: _LatePenalty
    paint_for_a_colour_change: int
    energy_for_a_machine_hour: int
    repair_parts: Sequence[int]
    hour_of_work_after_the_shift: int
    conversion_of_a_machine: int
    each_day: _EachDay

class _Conversions(TypedDict):
    families: Sequence[Sequence[int]]
    minutes: int
    missed_after_minutes: int

class _ExpressParts(TypedDict):
    minutes: int
    least_minutes_won: int
    price: int
    usual_work: Sequence[float]

class _MechanicStays(TypedDict):
    at_most_minutes: int
    price_of_an_hour: int

class _MechanicCalledIn(TypedDict):
    minutes: int
    least_minutes_won: int
    paid_at_least_minutes: int
    price_of_an_hour: int
    rest_minutes: int
    usual_work: Sequence[float]

class _Factory(TypedDict):
    machine_steps: Sequence[int]
    base_minutes: Sequence[Sequence[int | None]]
    workers: Sequence[_Worker]
    places: Sequence[int | None]
    carts: _Carts | None
    mechanics: Sequence[_Shift]
    open_minutes: int
    paint_step: int
    paint_change_minutes: int
    score: _ScoreRules
    orders_can_be_refused: bool
    conversions: _Conversions | None
    express_parts: NotRequired[_ExpressParts]
    mechanic_stays: NotRequired[_MechanicStays]
    mechanic_called_in: NotRequired[_MechanicCalledIn]
    money: _Money | None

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

class _Run(TypedDict):
    factory: _Factory
    orders: Sequence[_Order]
    percents: Sequence[Sequence[int]]
    breakdowns: Sequence[_BreakdownToCome]
    days: int

# Order, worker, machine, step, planned minutes, paint change minutes.
_Trio = tuple[int, int, int, int, int, int]
# Machine, mechanic, size, broken since, minutes left.
_Repair = tuple[int, int, int, int, int]
# Machine, mechanic, old step, new step.
_Conversion = tuple[int, int, int, int]
# Machine, when the van is there, when the usual part is there.
_ExpressPart = tuple[int, int, int]
# Machine, mechanic, when he is there, when our own one would come, minutes of the repair.
_Call = tuple[int, int, int, int, int]
# Order, the machine it is on, the step it has to go to.
_Blocked = tuple[int, int, int]
# Order, cart, machine, next step, metres empty, metres loaded, fetches the bike, arrives.
_Ride = tuple[int, int, int, int, int, int, int, int]
# Minute, machine, size, hands-on minutes, wait for part minutes.
_Breakdown = tuple[int, int, int, int, int]

# Minute, what happened, to what, and for a choice the number of options.
_OrderEvent = tuple[int, Literal["refused"], int, None]
_JobEvent = tuple[int, Literal["choice", "start", "pause", "end"], _Trio, int | None]
_BlockedEvent = tuple[int, Literal["blocked", "spot taken", "moved on"], _Blocked, None]
_RideEvent = tuple[int, Literal["cart sent"], _Ride, None]
_RepairEvent = tuple[
    int, Literal["sent", "stopped", "stays", "came in", "repaired"], _Repair, int | None
]
_BreakdownEvent = tuple[int, Literal["breakdown"], _Breakdown, None]
_ConversionEvent = tuple[
    int, Literal["converting", "converted", "not converted"], _Conversion, int | None
]
_ExpressEvent = tuple[
    int, Literal["express part", "usual part"], tuple[int, int, int, bool], None
]  # the bool: the rule by hand answered
_CallEvent = tuple[
    int, Literal["called in", "not called in"], tuple[int, int, int, int, int, bool], None
]  # the same

# Score, share of the accepted orders on time, hours in the factory, colour changes, profit, refused
# orders.
_Summary = tuple[float, float, float, int, float | None, int]

_Reason = Literal[
    "sale",
    "materials",
    "late",
    "paint",
    "energy",
    "repair parts",
    "express part",
    "work after the shift",
    "mechanic who stays",
    "mechanic called in",
    "conversion",
    "wages",
    "rent",
    "wear of the machines",
    "insurance and office",
]
# Minute, reason, cents, order, machine.
_Entry = tuple[int, _Reason, int, int | None, int | None]

class _Network(TypedDict):
    numbers: Sequence[float]  # in the order of src/network.rs

# A name, the settings of the expert rule (src/expert.rs), one weight for each of `facts()`,
# maybe of `more_facts()` and then maybe of `sooner_facts()`, or a network.
_Rule = str | Mapping[str, float] | Sequence[float] | _Network

def facts() -> list[tuple[str, str, float, float, float]]:
    """What the AI sees of a job, then of a repair (src/facts.rs): name, group, what the number is
    divided by, lowest and highest value."""

def more_facts() -> list[tuple[str, str, float, float, float]]:
    """The same for an order that has just arrived, then for a conversion. They only count where
    orders can be refused or machines converted."""

def sooner_facts() -> list[tuple[str, str, float, float, float]]:
    """The same for a machine that could work again sooner for money. They only count where there
    are express parts or where a mechanic can be called in."""

def play_games(runs: Sequence[Simulation], rules: Sequence[_Rule], cores: int) -> list[_Summary]:
    """The first run played with the first rule, the second with the second, and so on. Plays copies
    of the runs, on several cores at once."""

def network_first_sizes(with_more: bool, with_sooner: bool) -> list[float]:
    """How large each number of a new network should typically be (src/network.rs). `with_more`:
    for a factory where orders can be refused or machines converted. `with_sooner`: also for one
    with express parts or with mechanics who are called in."""

def network_scores(
    numbers: Sequence[float],
    are_repairs: bool,
    facts: Sequence[float],
) -> list[float]:
    """The score the network gives each option of one choice. `facts`: all those of the first
    option, then of the second, and so on, already divided and limited."""

def minutes_for_job(base_minutes: float, speed: float) -> int:
    """Whole minutes for a job: base minutes / worker speed, rounded up (D-009).

    Raises ValueError if the minutes are not a whole number from 1 up, or if the speed is
    not above 0.
    """

class FloorMap:
    """The map of the factory (src/map.rs). Raises ValueError with one line per mistake."""

    def __init__(self, drawing: _Drawing) -> None: ...
    def signs(self) -> list[str]:
        """Of the machines as in the factory file, then of the area of each step, then IN and OUT.
        Only Rust works them out."""
    def metres(self, from_: str, to: str, /) -> int:
        """Along the aisles, between two signs of the map, like "C1" and "w"."""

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
    def express_part(self) -> _ExpressPart | None: ...
    def order_express(self, yes: bool) -> None: ...
    def call(self) -> _Call | None: ...
    def call_in(self, yes: bool) -> None: ...
    def offer(self) -> int | None: ...
    def answer(self, accept: bool) -> None: ...
    def conversions(self) -> list[_Conversion]: ...
    def convert(self, place: int | None) -> None: ...
    def trios(self) -> list[_Trio]: ...
    def choose(self, place: int) -> None: ...
    def send_mechanic(self, place: int) -> None: ...
    def play(self, rule: _Rule, stop_at: int | None) -> None: ...
    def finish_minutes(self) -> list[int | None]: ...
    def refused(self) -> list[bool]: ...
    def minutes_late(self) -> list[int]: ...
    def on_time(self) -> list[bool]: ...
    def score(self) -> float | None: ...
    def summary(self) -> _Summary | None: ...
    def entries(self) -> list[_Entry] | None: ...
    def log(
        self,
    ) -> list[
        _OrderEvent
        | _JobEvent
        | _BlockedEvent
        | _RideEvent
        | _RepairEvent
        | _BreakdownEvent
        | _ConversionEvent
        | _ExpressEvent
        | _CallEvent
    ]: ...
