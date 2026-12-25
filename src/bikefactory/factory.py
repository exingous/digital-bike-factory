"""Load a factory file (data/*.json) into validated, immutable objects (D-008)."""

import json
import re
import textwrap
import unicodedata
from collections.abc import Iterator, Mapping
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


class Machine(_Record):
    id: Name
    step: Name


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


class Range(_FromShortestToLongest):
    shortest: Count
    longest: Count


class TimesTheWork(_FromShortestToLongest):
    """How long a customer waits, as a multiple of the work: 2 means twice the base minutes."""

    shortest: Factor
    longest: Factor


class Breakdown(_Record):
    """One size of breakdown (D-023). The mechanic is free during the wait for a part."""

    average_per_day: Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
    hands_on_minutes: Range
    # On top of the hands-on time. Clock hours: the wait goes on while the factory is closed.
    wait_for_part_hours: Range | None = None


class Deadlines(_Record):
    """When orders are due, on a calm, normal or hard day. Rush orders are the same on all."""

    calm: TimesTheWork
    normal: TimesTheWork
    hard: TimesTheWork
    rush: TimesTheWork


class NewOrders(_Record):
    """What the orders of a generated day look like (D-028)."""

    waiting_at_opening: Annotated[int, Field(strict=True, ge=0)]
    last_arrival: ClockTime  # the others arrive at any minute from the opening until then
    colours: Annotated[tuple[Name, ...], Field(min_length=1)]
    rush_percent: Annotated[float, Field(strict=True, ge=0, le=100)]
    deadline_times_the_work: Deadlines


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
    # What a customer is told: a made-up deadline counts this for each ride, as part of the work.
    promised_minutes_per_ride: Annotated[int, Field(strict=True, ge=0)]


class Conversions(_Record):
    """A mechanic can turn a machine into one for another step (D-048), while that step misses a
    machine: one is broken for long, or was converted itself. What it costs is in `Money`."""

    allowed: Annotated[bool, Field(strict=True)]
    # Steps whose machines can become each other. A machine of any other step stays what it is.
    families: tuple[Annotated[tuple[Name, ...], Field(min_length=2)], ...]
    minutes: Count  # of a mechanic, before the end of the shift
    missed_after_hours: Count  # a machine that is still broken for so many opening hours


class ExpressParts(_Record):
    """When a machine breaks and waits for a part, a van can bring one sooner (D-051). What it costs
    is in `Money`. Nobody is asked if the other machines of the step can do the usual work alone."""

    allowed: Annotated[bool, Field(strict=True)]
    there_after_hours: Count  # day and night
    least_hours_won: Count  # that the factory is open: if the van wins less, nobody is asked


class MechanicStays(_Record):
    """Whoever has a repair in hand when the shift ends stays until it is done, if little is missing
    (D-051). What that costs is in `Money`. A rule of the factory: nobody is asked."""

    allowed: Annotated[bool, Field(strict=True)]
    at_most_hours: Count  # if the rest takes longer, it waits for the next mechanic


class MechanicCalledIn(_Record):
    """When a machine breaks, no part is missing and the mechanic on shift has other repairs to do
    first, one who is at home can be called in (D-051). He does this repair and goes home. What an
    hour costs is in `Money`."""

    allowed: Annotated[bool, Field(strict=True)]
    there_after_minutes: Count
    least_hours_won: Count  # that the factory is open: if a call wins less, nobody is asked
    paid_at_least_hours: Count  # also if the repair takes less
    # Between two days of work. Where this is allowed, whoever stays for a repair needs it too.
    hours_of_rest: Annotated[Count, Field(lt=24)]


def _in_whole_cents(amount: float) -> float:
    if round(amount, 2) != amount:
        raise ValueError(f"{amount} is not a whole number of cents")
    return amount


Percent = Annotated[int, Field(strict=True, ge=0, le=100)]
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

    each_hour: Percent  # that the factory is open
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


class Factory(_Record):
    shifts: Frozen[Shift]
    orders_per_day: Count
    new_orders: NewOrders | None = None  # without it, no days can be generated
    # Each order is accepted or refused when it arrives (D-048). If not, the field is not written
    # out, for the reason that `waiting_places_per_machine` gives.
    orders_can_be_refused: bool = Field(default=False, strict=True, exclude_if=lambda can: not can)
    # The same for these, if they are not allowed.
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
        """Whether somebody can pay for a machine to work again sooner: by a van, or by a call."""
        return self.parts_can_come_by_van or self.mechanics_can_be_called_in

    @property
    def has_more_choices(self) -> bool:
        """Than which job and which repair comes next."""
        return (
            self.orders_can_be_refused
            or self.machines_can_be_converted
            or self.has_sooner_for_money
        )

    def waiting_places(self, step: str) -> int | None:
        """How many bikes can wait before this step; None: no limit."""
        per_machine = self.waiting_places_per_machine.get(step)
        if per_machine is None:
            return None
        return per_machine * sum(machine.step == step for machine in self.machines)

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
        ]
        if errors:
            raise ValueError("\n".join(errors))
        return self


def _duplicates(field: str, ids: tuple[str, ...] | list[str]) -> list[str]:
    repeated = dict.fromkeys(i for i in ids if ids.count(i) > 1)
    return [f"{field}: duplicate id '{i}'" for i in repeated]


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
    with_machine = {machine.step for machine in factory.machines}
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
    if new.waiting_at_opening > factory.orders_per_day:
        errors.append(
            f"new_orders.waiting_at_opening: {new.waiting_at_opening} orders wait, but there are "
            f"only {factory.orders_per_day} orders per day"
        )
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
        # Not Path(path): that would rewrite "./x.json" to "x.json" in an OSError.
        with open(path, encoding="utf-8") as file:
            text = file.read()
        data = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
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
