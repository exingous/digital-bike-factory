"""Load a factory file (data/*.json) into validated, immutable objects (D-008)."""

import json
import re
import textwrap
import unicodedata
from collections import Counter
from collections.abc import Iterator, Mapping
from functools import cache
from pathlib import Path
from typing import Annotated, Any, Self, TypeVar

import bikefactory_core
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    ValidationError,
    WrapSerializer,
    model_validator,
)

V = TypeVar("V")


class FrozenMap(Mapping[str, V]):
    """A read-only dict that can still be copied and pickled."""

    def __init__(self, data: Mapping[str, V]) -> None:
        self._data = dict(data)

    def __getitem__(self, key: str) -> V:
        return self._data[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __repr__(self) -> str:
        return repr(self._data)


def _thaw(value: Mapping[str, Any], handler: SerializerFunctionWrapHandler) -> Any:
    # The handler goes on into the values, so nested FrozenMaps are turned into dicts too.
    return handler(dict(value))


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _check_name(name: str) -> str:
    if not name.strip():
        raise ValueError("name is blank")
    return _nfc(name)


# Every name that is a key or a reference. NFC, so that two spellings of "é" are one name;
# min_length also makes pydantic reject lone surrogates.
Name = Annotated[str, Field(min_length=1), AfterValidator(_check_name)]


def _reject_merged_names(value: Any) -> Any:
    # Keys that differ only in their Unicode form would silently merge into one.
    if isinstance(value, Mapping):
        errors = _duplicates("names", [_nfc(key) for key in value if isinstance(key, str)])
        if errors:
            raise ValueError("\n".join(errors))
    return value


# A mapping in the file, a FrozenMap once loaded.
_AS_FROZEN_MAP = (
    BeforeValidator(_reject_merged_names),
    AfterValidator(FrozenMap),
    WrapSerializer(_thaw),
)
FrozenOrEmpty = Annotated[Mapping[Name, V], *_AS_FROZEN_MAP]
Frozen = Annotated[Mapping[Name, V], Field(min_length=1), *_AS_FROZEN_MAP]
Count = Annotated[int, Field(strict=True, gt=0)]
Minutes = Annotated[int, Field(strict=True, gt=0)]
Factor = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]
CLOCK_PATTERN = r"^(([01][0-9]|2[0-3]):[0-5][0-9]|24:00)$"
ClockTime = Annotated[str, Field(pattern=CLOCK_PATTERN)]  # "HH:MM"; midnight at closing is 24:00


@cache  # asked for each order of each week, always with the same few times
def minute_of_day(clock: str) -> int:
    if not re.fullmatch(CLOCK_PATTERN, clock):
        raise ValueError(f"expected minutes or 'HH:MM', got '{clock}'")
    hours, minutes = clock.split(":")
    return int(hours) * 60 + int(minutes)


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Shift(_Record):
    start: ClockTime
    end: ClockTime

    @property
    def minutes(self) -> int:
        return minute_of_day(self.end) - minute_of_day(self.start)

    @model_validator(mode="after")
    def _check_order(self) -> "Shift":
        if self.minutes <= 0:
            raise ValueError(
                f"ends at {self.end}, not after its start at {self.start} "
                "(a shift cannot go past midnight, written 24:00)"
            )
        return self


MOST_AT_ONE_MACHINE = 1000
AtOnce = Annotated[int, Field(strict=True, gt=0, le=MOST_AT_ONE_MACHINE)]


class Machine(_Record):
    """One that only says its step does it for 1 bike, with 1 person, in the minutes of the bike.

    What it says besides makes it a large machine (D-063): rust/src/large.rs has the rules. None of
    that is written out if it isn't there, for the reason that `waiting_places_per_machine` gives.
    """

    id: Name
    step: Name
    also: tuple[Name, ...] = Field(default=(), exclude_if=lambda also: not also)  # other steps
    # All of these steps for the same bike in one job, `step` first. If not, a job is one of them.
    in_one_go: Annotated[bool, Field(strict=True)] = Field(
        default=False, exclude_if=lambda in_one_go: not in_one_go
    )
    # They go in together and come out together. Those that are painted all get one colour.
    bikes: AtOnce = Field(default=1, exclude_if=lambda bikes: bikes == 1)
    # All of them stay until the job ends, and the slowest sets the speed.
    people: AtOnce = Field(default=1, exclude_if=lambda people: people == 1)
    # Of a job at speed 1.0, however many bikes are in. None: those of the model, as on any machine.
    minutes: Minutes | None = Field(default=None, exclude_if=lambda minutes: minutes is None)
    # None: that of `paint_change`.
    colour_change_minutes: Minutes | None = Field(
        default=None, exclude_if=lambda minutes: minutes is None
    )

    @property
    def steps(self) -> tuple[str, ...]:
        """All that it does. In the order of the file, not always that of the production."""
        return self.step, *self.also

    @property
    def is_large(self) -> bool:
        return self != Machine(id=self.id, step=self.step)


class Model(_Record):
    minutes: Frozen[Minutes]  # step -> base minutes for one bike; a step left out is skipped


class Worker(_Record):
    shift: Name
    speed: Frozen[Factor]  # step -> speed factor; a step left out is one they cannot do


class Mechanic(_Record):
    shift: Name


class PaintChange(_Record):
    """Time a machine of this step loses when the next bike has another colour."""

    step: Name
    minutes: Annotated[int, Field(strict=True, ge=0)]


class _FromShortestToLongest(_Record):
    shortest: float
    longest: float

    @model_validator(mode="after")
    def _check_order(self) -> Self:
        if self.longest < self.shortest:
            raise ValueError(f"longest ({self.longest}) is below shortest ({self.shortest})")
        return self


Percent = Annotated[int, Field(strict=True, ge=0, le=100)]
MOST_BIKES_IN_AN_ORDER = 100
# In the file it is a name, as everything before a colon: "12".
OrderSize = Annotated[int, Field(ge=1, le=MOST_BIKES_IN_AN_ORDER)]


class Range(_FromShortestToLongest):
    shortest: Count
    longest: Count


class WorkingDays(_FromShortestToLongest):
    """How long a customer waits, in days on which the factory is open: 10 means two weeks."""

    shortest: Factor
    longest: Factor


class Breakdown(_Record):
    """One size of breakdown (D-023). The mechanic is free during the wait for a part."""

    average_per_day: Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
    hands_on_minutes: Range
    # On top of the hands-on time. Clock hours: the wait goes on while the factory is closed.
    wait_for_part_hours: Range | None = None


class DueAfter(_Record):
    """When orders are due, in a calm, normal or hard run. Rush orders are the same in all."""

    calm: WorkingDays
    normal: WorkingDays
    hard: WorkingDays
    rush: WorkingDays


class NewOrders(_Record):
    """What the orders of a made-up week look like (D-061). An order is some bikes of one model and
    one colour."""

    # So many bikes -> how many orders of that size there are for those of the other sizes.
    orders_by_size: Annotated[
        Mapping[OrderSize, Count],
        Field(min_length=1),
        AfterValidator(FrozenMap),
        WrapSerializer(_thaw),
    ]
    percent_on_monday_morning: Percent  # of the orders. The others arrive at any moment of the week
    last_arrival: ClockTime  # of each day
    colours: Annotated[tuple[Name, ...], Field(min_length=1)]
    rush_percent: Annotated[float, Field(strict=True, ge=0, le=100)]
    due_after_working_days: DueAfter


class Score(_Record):
    """An order on time wins all its points, a late one less, a very late one none (D-027)."""

    rush_order_counts: Count  # points for a rush order; any other order counts 1
    late_order_wins: Annotated[float, Field(strict=True, ge=0, le=1)]  # at most, of its points
    hours_late_to_win_nothing: Count  # that share melts away evenly until then


class FactoryMap(_Record):
    """Where everything stands (D-036), as a drawing. rust/src/map.rs reads and checks it."""

    metres_per_square: Annotated[int, Field(strict=True, gt=0, le=1000)]
    metres_per_minute: Annotated[int, Field(strict=True, gt=0, le=1000)]  # the pace of a cart
    signs: Frozen[Name]  # letter in the drawing -> step
    # One text per row, one sign per square. How many spaces are between them means nothing.
    squares: Annotated[
        tuple[Annotated[str, AfterValidator(lambda row: " ".join(row.split()))], ...],
        Field(min_length=1),
    ]


class Carts(_Record):
    """They bring each bike to its next step, along the aisles of the map (D-035)."""

    number: Annotated[int, Field(strict=True, gt=0, le=1000)]


class Conversions(_Record):
    """A mechanic can turn a machine into one for another step (D-048). What it costs is in
    `Money`."""

    allowed: Annotated[bool, Field(strict=True)]
    # Steps whose machines can become each other. A machine of any other step stays what it is.
    families: tuple[Annotated[tuple[Name, ...], Field(min_length=2)], ...]
    minutes: Count  # of a mechanic, before the end of the shift
    # Not about what is possible: the expert rule misses a machine that is still broken for so many
    # opening hours. The published files learned from that, see rust/src/published.rs.
    missed_after_hours: Count


class ExpressParts(_Record):
    """When a broken machine waits for a part, a van can bring one sooner (D-051). What it costs is
    in `Money`."""

    allowed: Annotated[bool, Field(strict=True)]
    there_after_hours: Count  # day and night


class MechanicStays(_Record):
    """Whoever has a repair in hand when the shift ends can stay until it is done, if little is
    missing (D-051). What that costs is in `Money`."""

    allowed: Annotated[bool, Field(strict=True)]
    at_most_hours: Count  # if the rest takes longer, it waits for the next mechanic


class MechanicCalledIn(_Record):
    """For a broken machine that lacks no part, a mechanic who is at home can be called in (D-051).
    He does this repair and goes home. What an hour costs is in `Money`."""

    allowed: Annotated[bool, Field(strict=True)]
    there_after_minutes: Count
    paid_at_least_hours: Count  # also if the repair takes less
    # Between two days of work. Where this is allowed, whoever stays for a repair needs it too.
    hours_of_rest: Annotated[Count, Field(lt=24)]


def _in_whole_cents(amount: float) -> float:
    if round(amount, 2) != amount:
        raise ValueError(f"{amount} is not a whole number of cents")
    return amount


# In the currency of the file. The limit catches a slip of the keyboard, and keeps every sum exact.
Amount = Annotated[
    float,
    Field(strict=True, ge=0, le=1_000_000, allow_inf_nan=False),
    AfterValidator(_in_whole_cents),
]


class BikeMoney(_Record):
    """Of one bike of this model."""

    price: Annotated[Amount, Field(gt=0)]
    materials: Amount


class LatePenalty(_Record):
    """In percent of what the customer pays."""

    each_day: Percent  # a working day; one that has begun counts whole (D-071)
    at_most: Percent  # also what an order costs that is never finished


class Wages(_Record):
    """All that an hour of their shift costs the factory."""

    worker: Amount
    mechanic: Amount


class EachDay(_Record):
    rent: Amount
    wear_of_the_machines: Amount
    insurance_and_office: Amount


class Money(_Record):
    """What everything costs and brings (D-045)."""

    currency: Name  # as it stands before an amount: "$"
    # Comes in.
    bikes: Frozen[BikeMoney]  # of each model
    rush_order_pays_percent_more: Percent
    # Goes out, and depends on the choices.
    late_order_costs_percent: LatePenalty
    paint_for_a_colour_change: Amount  # it is thrown away
    energy_for_a_machine_hour: Amount  # of a machine at work
    repair_parts: FrozenOrEmpty[Amount]  # of each size of breakdown
    express_part: Amount  # on top of that, if a van brings the part
    hour_of_work_after_the_shift: Amount  # of a worker who ends a job, on top of the wages
    hour_of_a_mechanic_who_stays: Amount  # to end a repair, on top of the wages too
    hour_of_a_mechanic_called_in: Amount  # from home, on top of the wages too
    conversion_of_a_machine: Amount  # its parts
    # Goes out whatever happens.
    wages_an_hour: Wages
    each_day: EachDay
    # One for each entry above but the currency: "invented", or where it was found.
    where_from: Frozen[Name]


CubicMetres = Annotated[float, Field(strict=True, ge=0.000_001, le=1_000_000)]


class Material(_Record):
    """One kind of material (D-065), that a job at this step uses up."""

    step: Name
    only_for: tuple[Name, ...] | None = None  # models. None: all that need the step
    one_for_each_colour: Annotated[bool, Field(strict=True)] = False  # of `new_orders`: paint
    # Working days, from the morning when it is bought to the morning when it is there.
    normal_days: Count
    express_days: Count
    m3_for_a_bike: CubicMetres  # the average bike of those that need it
    # The materials of a bike cost what `Money` says. This is how that is shared out: with 25 and 5,
    # the first one costs 5 times as much as the second. Only those that the bike needs count.
    share_of_the_price: Count
    # The simple rule buys each morning until there is enough for so many usual days.
    buy_for_days: Count


class Stock(_Record):
    """Material has to be bought, and stands in a warehouse (D-065)."""

    warehouse_m3: CubicMetres
    express_costs_percent_more: Percent
    materials: Frozen[Material]
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class OrdersVary(_Record):
    """Orders go up and down (D-072), and `bikes_per_day` is the average. Each number goes as far up
    as down, so it stays the average. rust/src/seasons.rs draws them."""

    # A run is in one season: it brings up to so many percent more or less than usual.
    season_percent: Annotated[int, Field(strict=True, ge=0, le=90)]
    week_percent: Annotated[int, Field(strict=True, ge=0, le=90)]  # a week, more than its season
    # In a week a model is asked for up to so many times as often as usual, or as seldom.
    model_times: Annotated[float, Field(strict=True, ge=1, le=10)]
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class Reputation(_Record):
    """Late orders cost reputation, and with it future orders (D-066). In points: with 100 every
    customer orders, with 95 only 95%. rust/src/reputation.rs has the rules."""

    starts_at: Percent
    # After each week. The first one if as many bikes were late as a usual week brings
    # (`bikes_per_day` x 5): each late bike takes off the same part of it.
    falls_if_all_are_late: Percent
    rises_if_none_is_late: Annotated[int, Field(strict=True, gt=0, le=100)]
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class Factory(_Record):
    shifts: Frozen[Shift]
    bikes_per_day: Count
    new_orders: NewOrders | None = None  # without it, no days can be generated
    # These are not written out if they are not allowed, for the reason that
    # `waiting_places_per_machine` gives.
    conversions: Conversions | None = Field(
        default=None, exclude_if=lambda conversions: not (conversions and conversions.allowed)
    )
    express_parts: ExpressParts | None = Field(
        default=None, exclude_if=lambda express: not (express and express.allowed)
    )
    mechanic_stays: MechanicStays | None = Field(
        default=None, exclude_if=lambda stays: not (stays and stays.allowed)
    )
    mechanic_called_in: MechanicCalledIn | None = Field(
        default=None, exclude_if=lambda called: not (called and called.allowed)
    )
    # Whoever runs the factory may start nothing although a job or a repair could start
    # (rust/src/waiting.rs). Not written out if not allowed, as above.
    people_may_wait: Annotated[bool, Field(strict=True)] = Field(
        default=False, exclude_if=lambda may: not may
    )
    step_time_variation_percent: Annotated[float, Field(strict=True, ge=0, le=100)]
    paint_change: PaintChange
    steps: Annotated[tuple[Name, ...], Field(min_length=1)]  # in production order
    # Step -> how many bikes can wait before it, for each of its machines (D-030). A step left out
    # has no limit. Without any, the field is not written out: the fingerprint of such a factory
    # (rules.py) stays the one it had before this field existed.
    waiting_places_per_machine: FrozenOrEmpty[Count] = Field(
        default_factory=lambda: FrozenMap({}), exclude_if=lambda places: not places
    )
    machines: tuple[Machine, ...]
    # Without a map the field is not written out, for the same reason.
    map: FactoryMap | None = Field(default=None, exclude_if=lambda drawn: drawn is None)
    # Without carts a bike is at its next step as soon as there is a place for it, map or not.
    carts: Carts | None = Field(default=None, exclude_if=lambda carts: carts is None)
    models: Frozen[Model]
    workers: Frozen[Worker]
    mechanics: FrozenOrEmpty[Mechanic]
    breakdowns: FrozenOrEmpty[Breakdown]  # size -> how often in the whole factory, how long
    score: Score
    # Without it the factory plays all the same, and nobody can say what it earns. Not written out
    # then, as above.
    money: Money | None = Field(default=None, exclude_if=lambda money: money is None)
    # Without it all material is always there. Not written out then, as above.
    stock: Stock | None = Field(default=None, exclude_if=lambda stock: stock is None)
    # Without it every order comes, however late the others were. Not written out then, as above.
    reputation: Reputation | None = Field(default=None, exclude_if=lambda it: it is None)
    # Without it every week brings as many orders. Not written out then, as above.
    orders_vary: OrdersVary | None = Field(default=None, exclude_if=lambda it: it is None)
    # For the reader: where the numbers of an entry were found, or that they are invented. `money`,
    # `stock`, `reputation` and `orders_vary` have their own. Not written out if empty, as above.
    where_from: FrozenOrEmpty[Name] = Field(
        default_factory=lambda: FrozenMap({}), exclude_if=lambda said: not said
    )

    def models_that_need(self, material: Material) -> list[str]:
        return [
            name
            for name, model in self.models.items()
            if material.step in model.minutes and name in (material.only_for or self.models)
        ]

    @property
    def opens(self) -> str:
        return min(shift.start for shift in self.shifts.values())

    @property
    def machines_can_be_converted(self) -> bool:
        return self.conversions is not None and self.conversions.allowed

    @property
    def parts_can_come_by_van(self) -> bool:
        return self.express_parts is not None and self.express_parts.allowed

    @property
    def mechanics_can_stay(self) -> bool:
        return self.mechanic_stays is not None and self.mechanic_stays.allowed

    @property
    def mechanics_can_be_called_in(self) -> bool:
        return self.mechanic_called_in is not None and self.mechanic_called_in.allowed

    @property
    def has_sooner_for_money(self) -> bool:
        """Whether somebody can pay for a machine to work again sooner: for a van, or for a mechanic
        who comes from home or stays."""
        return (
            self.parts_can_come_by_van or self.mechanics_can_be_called_in or self.mechanics_can_stay
        )

    @property
    def has_large_machines(self) -> bool:
        return any(machine.is_large for machine in self.machines)

    @property
    def has_more_choices(self) -> bool:
        """Than which job and which repair comes next. Also where orders go up and down: whoever
        learned to see that has numbers for all of them."""
        buys = self.stock is not None
        return (
            self.machines_can_be_converted
            or self.has_sooner_for_money
            or buys
            or self.has_large_machines
            or self.people_may_wait
            or self.orders_vary is not None
        )

    def steps_of_a_job(self, machine_id: str, first: str, model: str) -> tuple[str, ...]:
        """The steps that a job does which begins with this one: several on a machine that does them
        in one go."""
        machine = next(machine for machine in self.machines if machine.id == machine_id)
        if not machine.in_one_go:
            return (first,)
        steps = self.steps[self.steps.index(first) :]
        return tuple(s for s in steps if s in machine.steps and s in self.models[model].minutes)

    def waiting_places(self, step: str) -> int | None:
        """How many bikes can wait before this step; None: no limit. A machine for several bikes has
        as many times the places, so that all that it can take have room before it."""
        per_machine = self.waiting_places_per_machine.get(step)
        if per_machine is None:
            return None
        return per_machine * sum(
            machine.bikes for machine in self.machines if step in machine.steps
        )

    @model_validator(mode="after")
    def _check_references(self) -> "Factory":
        errors = [
            *_duplicates("steps", self.steps),
            *_duplicates("machines", [machine.id for machine in self.machines]),
            *_people_sharing_a_name(self),
            *_unknown_steps(self),
            *_unknown_shifts(self),
            *_limits_that_change_nothing(self),
            *_bikes_that_cannot_be_built(self),
            *_repairs_without_mechanic(self),
            *_impossible_conversions(self),
            *_impossible_new_orders(self),
            *_wrong_map(self),
            *_wrong_money(self),
            *_wrong_stock(self),
            *_wrong_reputation(self),
            *_wrong_ups_and_downs(self),
        ]
        errors = errors or [*_wrong_large_machines(self), *_too_small_a_warehouse(self)]
        if errors:
            raise ValueError("\n".join(errors))
        return self


def _duplicates(field: str, ids: tuple[str, ...] | list[str]) -> list[str]:
    return [f"{field}: duplicate id '{i}'" for i, times in Counter(ids).items() if times > 1]


def _people_sharing_a_name(factory: Factory) -> list[str]:
    return [
        f"mechanics.{name}: a worker is already called '{name}'"
        for name in factory.mechanics
        if name in factory.workers
    ]


def _unknown_steps(factory: Factory) -> list[str]:
    used = [("paint_change.step", factory.paint_change.step)]
    used += [(f"waiting_places_per_machine.{s}", s) for s in factory.waiting_places_per_machine]
    used += [(f"machines.{n}.step", m.step) for n, m in enumerate(factory.machines)]
    used += [(f"machines.{n}.also", s) for n, m in enumerate(factory.machines) for s in m.also]
    for name, model in factory.models.items():
        used += [(f"models.{name}.minutes.{step}", step) for step in model.minutes]
    for name, worker in factory.workers.items():
        used += [(f"workers.{name}.speed.{step}", step) for step in worker.speed]
    return [f"{path}: unknown step '{step}'" for path, step in used if step not in factory.steps]


def _unknown_shifts(factory: Factory) -> list[str]:
    used = [(f"workers.{name}", worker.shift) for name, worker in factory.workers.items()]
    used += [(f"mechanics.{name}", mechanic.shift) for name, mechanic in factory.mechanics.items()]
    known = ", ".join(factory.shifts)
    return [
        f"{path}.shift: unknown shift '{shift}' (known: {known})"
        for path, shift in used
        if shift not in factory.shifts
    ]


def _limits_that_change_nothing(factory: Factory) -> list[str]:
    routes = [
        [step for step in factory.steps if step in model.minutes]
        for model in factory.models.values()
    ]
    reached = {step for route in routes for step in route[1:]}
    return [
        f"waiting_places_per_machine.{step}: no bike comes to '{step}' from another step, and an "
        "order waits on paper until its first job starts, so a limit would change nothing"
        for step in factory.waiting_places_per_machine
        if step in factory.steps and step not in reached
    ]


def _bikes_that_cannot_be_built(factory: Factory) -> list[str]:
    with_machine = {step for machine in factory.machines for step in machine.steps}
    with_worker = {step for worker in factory.workers.values() for step in worker.speed}
    errors = []
    for step in factory.steps:
        bikes = ", ".join(name for name, model in factory.models.items() if step in model.minutes)
        if bikes and step not in with_machine:
            errors.append(f"machines: no machine for step '{step}', needed to build {bikes}")
        if bikes and step not in with_worker:
            errors.append(f"workers: no worker can do step '{step}', needed to build {bikes}")
    return errors


def _repairs_without_mechanic(factory: Factory) -> list[str]:
    if factory.mechanics or not any(b.average_per_day for b in factory.breakdowns.values()):
        return []
    return ["mechanics: machines break down but there is no mechanic to repair them"]


def _impossible_conversions(factory: Factory) -> list[str]:
    if factory.conversions is None:
        return []
    steps = [step for family in factory.conversions.families for step in family]
    errors = _duplicates("conversions.families", steps)
    errors += [
        f"conversions.families: unknown step '{step}'"
        for step in steps
        if step not in factory.steps
    ]
    if factory.paint_change.step in steps:
        errors.append(
            f"conversions.families: a machine for '{factory.paint_change.step}' can't become "
            "another one, nor another one that"
        )
    if factory.conversions.allowed and not factory.mechanics:
        errors.append("mechanics: machines can be converted but there is no mechanic to do it")
    return errors


def _impossible_new_orders(factory: Factory) -> list[str]:
    new = factory.new_orders
    if new is None:
        return []
    errors = _duplicates("new_orders.colours", new.colours)
    if minute_of_day(new.last_arrival) <= minute_of_day(factory.opens):
        errors.append(
            f"new_orders.last_arrival: {new.last_arrival} is not after the opening at "
            f"{factory.opens}"
        )
    return errors


def _wrong_map(factory: Factory) -> list[str]:
    if factory.map is None:
        return ["carts: they need a map to drive on, and there is none"] if factory.carts else []
    signs = factory.map.signs
    errors = [
        f"map.signs.{sign}: a sign is one letter from A to Z"
        for sign in signs
        if not re.fullmatch("[A-Z]", sign)
    ]
    errors += [
        f"map.signs.{sign}: unknown step '{step}'"
        for sign, step in signs.items()
        if step not in factory.steps
    ]
    given = list(signs.values())
    errors += [
        f"map.signs: step '{step}' needs one letter, and has {given.count(step)}"
        for step in factory.steps
        if given.count(step) != 1
    ]
    if errors or any(machine.step not in factory.steps for machine in factory.machines):
        return errors  # the drawing can't be read without them
    try:
        floor_map(factory)
    except ValueError as error:
        return [f"map.squares: {mistake}" for mistake in str(error).splitlines()]
    return []


def _wrong_money(factory: Factory) -> list[str]:
    if factory.money is None:
        return []
    errors = []
    for field, given, needed, what in (
        ("bikes", factory.money.bikes, factory.models, "model"),
        ("repair_parts", factory.money.repair_parts, factory.breakdowns, "size of breakdown"),
    ):
        errors += [f"money.{field}.{name}: is missing" for name in needed if name not in given]
        errors += [f"money.{field}.{name}: unknown {what}" for name in given if name not in needed]
    numbers = [name for name in Money.model_fields if name not in ("currency", "where_from")]
    said = factory.money.where_from
    errors += [
        f"money.where_from.{name}: is missing. Say where it was found, or that it is invented"
        for name in numbers
        if name not in said
    ]
    errors += [f"money.where_from.{name}: unknown entry" for name in said if name not in numbers]
    if factory.money.paint_for_a_colour_change and not factory.paint_change.minutes:
        errors.append(
            "money.paint_for_a_colour_change: must be 0, because paint_change.minutes is 0: then "
            "nobody can see in a run that the colour was changed, and nothing would be paid"
        )
    return errors


def _wrong_stock(factory: Factory) -> list[str]:
    stock = factory.stock
    if stock is None:
        return []
    errors = []
    for name, material in stock.materials.items():
        where = f"stock.materials.{name}"
        users = factory.models_that_need(material)
        if material.step not in factory.steps:
            errors.append(f"{where}.step: unknown step '{material.step}'")
        errors += [
            f"{where}.only_for: unknown model '{model}', or one that skips the step"
            for model in material.only_for or ()
            if model not in users
        ]
        if factory.money and not any(
            factory.money.bikes[m].materials for m in users if m in factory.money.bikes
        ):
            errors.append(f"{where}: no bike pays for it, because none needs it")
        if material.express_days >= material.normal_days:
            errors.append(f"{where}.express_days: must be less than normal_days")
        if material.one_for_each_colour and factory.new_orders is None:
            errors.append(f"{where}.one_for_each_colour: needs the colours of `new_orders`")
    if factory.money is None:
        errors.append("stock: needs `money`, which says what the materials of a bike cost")
    else:
        errors += [
            f"stock.materials: '{model}' needs none of them, but its materials cost something"
            for model in factory.models
            if model in factory.money.bikes
            and factory.money.bikes[model].materials
            and not any(model in factory.models_that_need(m) for m in stock.materials.values())
        ]
    return errors + _unknown_sources("stock", stock)


def _wrong_reputation(factory: Factory) -> list[str]:
    if factory.reputation is None:
        return []
    errors = _unknown_sources("reputation", factory.reputation)
    if factory.money is None:
        errors.append("reputation: needs `money`, which says what a customer who stays away costs")
    return errors


def _wrong_ups_and_downs(factory: Factory) -> list[str]:
    if factory.orders_vary is None:
        return []
    errors = _unknown_sources("orders_vary", factory.orders_vary)
    if factory.new_orders is None:
        errors.append("orders_vary: needs `new_orders`, which says what the orders are like")
    return errors


def _unknown_sources(field: str, record: Stock | Reputation | OrdersVary) -> list[str]:
    numbers = [name for name in type(record).model_fields if name != "where_from"]
    if sorted(record.where_from) == sorted(numbers):
        return []
    return [f"{field}.where_from: needs one entry for each of {', '.join(numbers)}"]


def _wrong_large_machines(factory: Factory) -> list[str]:
    """rust/src/large.rs says what makes no sense."""
    from bikefactory.simulator import factory_for_rust  # here, because that module needs this one

    if not factory.has_large_machines:
        return []
    machines = [machine.id for machine in factory.machines]
    return bikefactory_core.wrong_large_machines(
        factory_for_rust(factory), list(factory.steps), machines
    )


def _too_small_a_warehouse(factory: Factory) -> list[str]:
    """Then the last material would never be bought, and no bike that needs it be built."""
    from bikefactory.stock import m3_when_full  # here, because that module needs this one

    if factory.stock is None:
        return []
    warehouse, full = factory.stock.warehouse_m3, m3_when_full(factory)
    if warehouse >= full:
        return []
    return [
        f"stock.warehouse_m3: {warehouse} is too small for all that is bought up to "
        f"buy_for_days: that takes {full}"
    ]


def floor_map(factory: Factory) -> bikefactory_core.FloorMap:
    """The map, ready to be asked for distances. ValueError without one, or if it has mistakes."""
    if factory.map is None:
        raise ValueError("this factory has no map")
    return bikefactory_core.FloorMap(map_for_rust(factory, factory.map))


def map_for_rust(factory: Factory, drawn: FactoryMap) -> "bikefactory_core._Drawing":
    letters = {step: letter for letter, step in drawn.signs.items()}
    return {
        "rows": drawn.squares,
        "metres_per_square": drawn.metres_per_square,
        "steps": [(letters[step], step) for step in factory.steps],
        "machines": [(m.id, factory.steps.index(m.step)) for m in factory.machines],
    }


class DataError(ValueError):
    """A data file is invalid; the message has one line per problem."""


class FactoryError(DataError):
    """The factory file is invalid."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    # json.loads would silently keep only the last of two equal keys.
    errors = _duplicates("json", [key for key, _ in pairs])
    if errors:
        raise ValueError("\n".join(errors))
    return dict(pairs)


def _describe(error: ValidationError) -> str:
    lines = []
    for problem in error.errors():
        # pydantic counts the items left after dropping the invalid ones, so a list whose
        # items are all wrong is also "too short". Only report a list that is really empty.
        if problem["type"] == "too_short" and problem["input"]:
            continue
        path = ".".join(str(part) for part in problem["loc"])
        message = problem["msg"].removeprefix("Value error, ")
        if problem["type"] == "too_short":
            message = "the list is empty, it needs at least 1 entry"
        # Errors from _check_references have no location: they carry their own.
        lines.append(f"{path}: {message}" if path else message)
    return "\n".join(lines)


def _read(path: str | Path) -> Any:
    # Not Path(path): that would rewrite "./x.json" to "x.json" in an OSError.
    with open(path, encoding="utf-8") as file:
        return json.loads(file.read(), object_pairs_hook=_reject_duplicate_keys)


def _load[R: _Record](
    path: str | Path,
    record: type[R],
    error_type: type[DataError],
    context: dict[str, Any] | None = None,
) -> R:
    """Read a JSON file into a record, raising error_type if it is invalid.

    The message names the file as `path` was given; so does the OSError of a missing one.
    """

    def invalid(problems: str) -> DataError:
        return error_type(f"{path}:\n{textwrap.indent(problems, '  ')}")

    try:
        data = _read(path)
        others: set[str] = set()
        while record is Factory and isinstance(data, dict) and "same_as" in data:
            # Beside this file, and it can name another one. What this one says itself goes first.
            other = str(data.pop("same_as"))
            if other in others:
                raise ValueError(f"same_as: '{other}' is the same as itself")
            others.add(other)
            data = _read(Path(path).parent / other) | data
        return record.model_validate(data, context=context)
    except ValidationError as error:
        raise invalid(_describe(error)) from error
    except ValueError as error:  # not UTF-8, not JSON, or a duplicate key
        raise invalid(str(error)) from error
    except RecursionError as error:
        raise invalid("JSON is nested too deeply") from error


def load_factory(path: str | Path) -> Factory:
    """Read and validate a factory file, raising FactoryError if it is invalid."""
    return _load(path, Factory, FactoryError)
