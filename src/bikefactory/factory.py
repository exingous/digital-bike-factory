"""Load a factory file (data/*.json) into immutable objects (D-008).

Here are the names and the types of the entries, for the rest of the code. Whether a factory can
work is asked in Rust (`Factory._ask_rust`): rust/src/format.rs has the limits of every number, and
rust/src/check.rs all the other rules (D-068).
"""

import json
import textwrap
import unicodedata
from collections import Counter
from collections.abc import Iterator, Mapping
from functools import cache
from pathlib import Path
from typing import Annotated, Any, TypeVar

import bikefactory_core
from pydantic import (
    AfterValidator,
    BaseModel,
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


# Every name that is a key or a reference, also in a day file. NFC, so that two spellings of "é" are
# one name; min_length also makes pydantic reject lone surrogates.
Name = Annotated[str, Field(min_length=1), AfterValidator(_check_name)]


# A mapping in the file, a FrozenMap once loaded.
Frozen = Annotated[Mapping[Name, V], AfterValidator(FrozenMap), WrapSerializer(_thaw)]
CLOCK_PATTERN = r"^(([01][0-9]|2[0-3]):[0-5][0-9]|24:00)$"
ClockTime = Annotated[str, Field(pattern=CLOCK_PATTERN)]  # "HH:MM"; midnight at closing is 24:00


@cache  # asked for each order of each week, always with the same few times
def minute_of_day(clock: str) -> int:
    """From midnight. rust/src/orders.rs reads it."""
    return bikefactory_core.minute_of_day(clock)


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Shift(_Record):
    start: ClockTime
    end: ClockTime

    @property
    def minutes(self) -> int:
        return minute_of_day(self.end) - minute_of_day(self.start)


class Machine(_Record):
    """One that only says its step does it for 1 bike, with 1 person, in the minutes of the bike.

    What it says besides makes it a large machine (D-063): rust/src/large.rs has the rules. None of
    that is written out if it isn't there, for the reason that `waiting_places_per_machine` gives.
    """

    id: Name
    step: Name
    also: tuple[Name, ...] = Field(default=(), exclude_if=lambda also: not also)  # other steps
    # All of these steps for the same bike in one job, `step` first. If not, a job is one of them.
    in_one_go: bool = Field(default=False, exclude_if=lambda in_one_go: not in_one_go)
    # They go in together and come out together. Those that are painted all get one colour.
    bikes: int = Field(default=1, exclude_if=lambda bikes: bikes == 1)
    # All of them stay until the job ends, and the slowest sets the speed.
    people: int = Field(default=1, exclude_if=lambda people: people == 1)
    # Of a job at speed 1.0, however many bikes are in. None: those of the model, as on any machine.
    minutes: int | None = Field(default=None, exclude_if=lambda minutes: minutes is None)
    # None: that of `paint_change`.
    colour_change_minutes: int | None = Field(
        default=None, exclude_if=lambda minutes: minutes is None
    )

    @property
    def steps(self) -> tuple[str, ...]:
        """All that it does. In the order of the file, not always that of the production."""
        return self.step, *self.also

    @property
    def is_large(self) -> bool:
        """rust/src/check.rs says which one is."""
        return bikefactory_core.is_large(self.model_dump(mode="json"))


class Offer(Machine):
    """A machine that can be bought, or sold if the factory has such a one (D-058). `id` is what a
    reader calls it."""

    price: float
    sold_for: float  # what one gets for such a machine
    there_after_working_days: int
    moving_takes_hours: int  # that it stands still, also for one that is in the factory already
    where_from: Name  # these numbers: "invented", or where they were found

    @property
    def machine(self) -> Machine:
        """As it would stand in the factory."""
        return Machine(**self.model_dump(include=set(Machine.model_fields)))


class Model(_Record):
    minutes: Frozen[int]  # step -> base minutes for one bike; a step left out is skipped


class Worker(_Record):
    shift: Name
    speed: Frozen[float]  # step -> speed factor; a step left out is one they cannot do


class Mechanic(_Record):
    shift: Name


class PaintChange(_Record):
    """Time a machine of this step loses when the next bike has another colour."""

    step: Name
    minutes: int


class Range(_Record):
    shortest: int
    longest: int


class WorkingDays(_Record):
    """How long a customer waits, in days on which the factory is open: 10 means two weeks."""

    shortest: float
    longest: float


class Breakdown(_Record):
    """One size of breakdown (D-023). The mechanic is free during the wait for a part."""

    average_per_day: float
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
    orders_by_size: Annotated[Mapping[int, int], AfterValidator(FrozenMap), WrapSerializer(_thaw)]
    percent_on_monday_morning: int  # of the orders. The others arrive at any moment of the week
    last_arrival: ClockTime  # of each day
    colours: tuple[Name, ...]
    rush_percent: float
    due_after_working_days: DueAfter


class Score(_Record):
    """An order on time wins all its points, a late one less, a very late one none (D-027)."""

    rush_order_counts: int  # points for a rush order; any other order counts 1
    late_order_wins: float  # at most, of its points
    hours_late_to_win_nothing: int  # that share melts away evenly until then


class FactoryMap(_Record):
    """Where everything stands (D-036), as a drawing. rust/src/map.rs reads and checks it."""

    metres_per_square: int
    metres_per_minute: int  # the pace of a cart
    signs: Frozen[Name]  # letter in the drawing -> step
    # One text per row, one sign per square. How many spaces are between them means nothing.
    squares: tuple[Annotated[str, AfterValidator(lambda row: " ".join(row.split()))], ...]


class Carts(_Record):
    """They bring each bike to its next step, along the aisles of the map (D-035)."""

    number: int


class Conversions(_Record):
    """A mechanic can turn a machine into one for another step (D-048). What it costs is in
    `Money`."""

    allowed: bool
    # Steps whose machines can become each other. A machine of any other step stays what it is.
    families: tuple[tuple[Name, ...], ...]
    minutes: int  # of a mechanic, before the end of the shift
    # Not about what is possible: the expert rule misses a machine that is still broken for so many
    # opening hours. The published files learned from that, see rust/src/published.rs.
    missed_after_hours: int


class ExpressParts(_Record):
    """When a broken machine waits for a part, a van can bring one sooner (D-051). What it costs is
    in `Money`."""

    allowed: bool
    there_after_hours: int  # day and night


class MechanicStays(_Record):
    """Whoever has a repair in hand when the shift ends can stay until it is done, if little is
    missing (D-051). What that costs is in `Money`."""

    allowed: bool
    at_most_hours: int  # if the rest takes longer, it waits for the next mechanic


class MechanicCalledIn(_Record):
    """For a broken machine that lacks no part, a mechanic who is at home can be called in (D-051).
    He does this repair and goes home. What an hour costs is in `Money`."""

    allowed: bool
    there_after_minutes: int
    paid_at_least_hours: int  # also if the repair takes less
    # Between two days of work. Where this is allowed, whoever stays for a repair needs it too.
    hours_of_rest: int


class BikeMoney(_Record):
    """Of one bike of this model."""

    price: float
    materials: float


class LatePenalty(_Record):
    """In percent of what the customer pays."""

    each_day: int  # a working day; one that has begun counts whole (D-071)
    at_most: int  # also what an order costs that is never finished


class Wages(_Record):
    """All that an hour of their shift costs the factory."""

    worker: float
    mechanic: float


class EachDay(_Record):
    rent: float
    wear_of_the_machines: float
    insurance_and_office: float


class Money(_Record):
    """What everything costs and brings (D-045)."""

    currency: Name  # as it stands before an amount: "$"
    # Comes in.
    bikes: Frozen[BikeMoney]  # of each model
    rush_order_pays_percent_more: int
    # Goes out, and depends on the choices.
    late_order_costs_percent: LatePenalty
    paint_for_a_colour_change: float  # it is thrown away
    energy_for_a_machine_hour: float  # of a machine at work
    repair_parts: Frozen[float]  # of each size of breakdown
    express_part: float  # on top of that, if a van brings the part
    hour_of_work_after_the_shift: float  # of a worker who ends a job, on top of the wages
    hour_of_a_mechanic_who_stays: float  # to end a repair, on top of the wages too
    hour_of_a_mechanic_called_in: float  # from home, on top of the wages too
    conversion_of_a_machine: float  # its parts
    # Goes out whatever happens.
    wages_an_hour: Wages
    each_day: EachDay
    # One for each entry above but the currency: "invented", or where it was found.
    where_from: Frozen[Name]


class Material(_Record):
    """One kind of material (D-065), that a job at this step uses up."""

    step: Name
    # The part that this is one kind of, like "Wheels" (D-080). Not written out if there is none.
    kind_of: Name | None = Field(default=None, exclude_if=lambda part: part is None)
    only_for: tuple[Name, ...] | None = None  # models. None: all that need the step
    one_for_each_colour: bool = False  # of `new_orders`: paint
    # Working days, from the morning when it is bought to the morning when it is there.
    normal_days: int
    express_days: int
    m3_for_a_bike: float  # the average bike of those that need it
    # The materials of a bike cost what `Money` says. This is how that is shared out: with 25 and 5,
    # the first one costs 5 times as much as the second. Only those that the bike needs count.
    share_of_the_price: int
    # The simple rule buys each morning until there is enough for so many usual days.
    buy_for_days: int


class Stock(_Record):
    """Material has to be bought, and stands in a warehouse (D-065)."""

    warehouse_m3: float
    express_costs_percent_more: int
    materials: Frozen[Material]
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class TimeOfTheYear(_Record):
    """A model is asked for more around a week of the year, `times` as often in that week."""

    week: int
    times: float


class SlowWishes(_Record):
    """What customers want moves slowly from week to week and through the year (D-080).
    rust/src/seasons.rs has the rules."""

    # So much of how far from usual a model was last week it still is this week.
    like_last_week_percent: int
    # The week of the year in which the season brings the most: it says when in the year a run is.
    busiest_week_of_the_year: int
    # So many weeks before its week of the year a model begins to be asked for more.
    weeks_before_and_after: int
    times_of_the_year: Frozen[TimeOfTheYear]
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class OrdersVary(_Record):
    """Orders go up and down (D-072), and `bikes_per_day` is the average. Each number goes as far up
    as down, so it stays the average. rust/src/seasons.rs draws them."""

    # A run is in one season: it brings up to so many percent more or less than usual.
    season_percent: int
    week_percent: int  # a week, more than its season
    # In a week a model is asked for up to so many times as often as usual, or as seldom.
    model_times: float
    # None: each week draws that anew.
    slow_wishes: SlowWishes | None = Field(default=None, exclude_if=lambda it: it is None)
    # One for each number above: "invented", or where it was found.
    where_from: Frozen[Name]


class PercentNowAndThen(_Record):
    once_in_weeks: int  # on average
    from_percent: int  # below 0 is a fall
    to_percent: int


class DaysNowAndThen(_Record):
    once_in_weeks: int
    from_days: int
    to_days: int


class Surprises(_Record):
    """The world changes without a word (D-077), in a long run. rust/src/world.rs has the rules."""

    demand_jumps: PercentNowAndThen  # for good
    part_prices: PercentNowAndThen  # of one part, for good
    wage_rises: PercentNowAndThen
    large_orders: DaysNowAndThen  # so many days of the usual orders at once
    # The orders of so many weeks are compared with what was expected of them, and a difference of
    # up to so many percent is taken for chance.
    orders_watched_weeks: int
    taken_for_chance_percent: int
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class SeasonalPeople(_Record):
    """Some workers only come in the weeks when they are asked for (D-073). rust/src/seasonal.rs has
    the rules."""

    people: tuple[Name, ...]  # the first ones come first
    wage_an_hour: float
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class LearnedSpeeds(_Record):
    """Nobody knows how fast each person is: it is found out from finished jobs (E20).
    rust/src/learned_speeds.rs has the rules. `Worker.speed` then only says when a job ends."""

    # As if everybody had done so many jobs of each step before the first one, in the usual time.
    usual_jobs_at_the_start: int
    jobs_that_count: int  # a new job counts at least one part in so many
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class Illness(_Record):
    """Everybody is ill now and then (D-070). rust/src/illness.rs has the rules."""

    days_a_year: float  # working days, for each person, on average
    working_days: Range  # each time
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class Lessons(_Record):
    """One person teaches another (D-069). rust/src/lessons.rs has the rules."""

    lessons_needed: int  # then the learner may do the step alone
    takes_percent_longer: int  # a job with a learner
    first_speed: float  # of the first job alone
    jobs_to_usual_speed: int  # alone
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class Patience(_Record):
    """Nobody is hired and let go week after week (D-081). rust/src/hiring.rs has the rules."""

    weeks: int  # after letting go, no hire for so long, and the other way round
    weeks_between_looks: int  # the director is asked about people in one week of so many
    many_leave: int  # with so many let go within_weeks, each is paid weeks_of_wages_if_many
    within_weeks: int
    weeks_of_wages_if_many: int


class Hiring(_Record):
    """People can be hired during a run (D-078). rust/src/hiring.rs has the rules."""

    cost_to_hire: float  # for each person, paid when asked
    weeks_until_start: int
    other_steps: int  # that somebody new knows, beside the one asked for
    weeks_of_wages_to_leave: int  # that somebody who is let go is paid
    patience: Patience | None = None
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class Reputation(_Record):
    """Late orders cost reputation, and with it future orders (D-066). In points: with 100 every
    customer orders, with 95 only 95%. rust/src/reputation.rs has the rules."""

    starts_at: int
    # After each week. The first one if as many bikes were late as a usual week brings
    # (`bikes_per_day` x 5): each late bike takes off the same part of it.
    falls_if_all_are_late: int
    rises_if_none_is_late: int
    # One for each entry above: "invented", or where it was found.
    where_from: Frozen[Name]


class Factory(_Record):
    shifts: Frozen[Shift]
    bikes_per_day: int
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
    people_may_wait: bool = Field(default=False, exclude_if=lambda may: not may)
    # Each morning somebody says whether a finished bike may wait beside its machine when the area
    # before its next step is full (rust/src/beside.rs). Not written out if not, as above.
    bikes_may_wait_beside: bool = Field(default=False, exclude_if=lambda may: not may)
    step_time_variation_percent: float
    paint_change: PaintChange
    steps: tuple[Name, ...]  # in production order
    # Step -> how many bikes can wait before it, for each of its machines (D-030). A step left out
    # has no limit. Without any, the field is not written out: the fingerprint of such a factory
    # (rules.py) stays the one it had before this field existed.
    waiting_places_per_machine: Frozen[int] = Field(
        default_factory=lambda: FrozenMap({}), exclude_if=lambda places: not places
    )
    machines: tuple[Machine, ...]
    # Examples, or the offers that the factory really got. Not written out if empty, as above.
    machines_to_buy: tuple[Offer, ...] = Field(default=(), exclude_if=lambda offers: not offers)
    # What the boss can spend on them in a run (rust/src/changes.rs). Not written out if left out.
    money_to_invest: float | None = Field(default=None, exclude_if=lambda money: money is None)
    # What the boss buys, moves and sells in each run: "day 6: sell weld-2". Not written if empty.
    planned_changes: tuple[Name, ...] = Field(default=(), exclude_if=lambda lines: not lines)
    # Without a map the field is not written out, for the same reason.
    map: FactoryMap | None = Field(default=None, exclude_if=lambda drawn: drawn is None)
    # Without carts a bike is at its next step as soon as there is a place for it, map or not.
    carts: Carts | None = Field(default=None, exclude_if=lambda carts: carts is None)
    models: Frozen[Model]
    workers: Frozen[Worker]
    mechanics: Frozen[Mechanic]
    breakdowns: Frozen[Breakdown]  # size -> how often in the whole factory, how long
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
    # Without it the world stays as it is. Not written out then, as above.
    surprises: Surprises | None = Field(default=None, exclude_if=lambda it: it is None)
    # Without it everybody always works. Not written out then, as above.
    seasonal_people: SeasonalPeople | None = Field(default=None, exclude_if=lambda it: it is None)
    # Without it everybody knows how fast each person is. Not written out then, as above.
    learned_speeds: LearnedSpeeds | None = Field(default=None, exclude_if=lambda it: it is None)
    # Without it nobody is ever ill. Not written out then, as above.
    illness: Illness | None = Field(default=None, exclude_if=lambda it: it is None)
    # Without it what people can do never changes. Not written out then, as above.
    lessons: Lessons | None = Field(default=None, exclude_if=lambda it: it is None)
    # Without it nobody can be hired. Not written out then, as above.
    hiring: Hiring | None = Field(default=None, exclude_if=lambda it: it is None)
    # For the reader: where the numbers of an entry were found, or that they are invented. `money`,
    # `stock` and the three after it have their own. Not written out if empty, as above.
    where_from: Frozen[Name] = Field(
        default_factory=lambda: FrozenMap({}), exclude_if=lambda said: not said
    )

    @property
    def opens(self) -> str:
        """When its first shift starts."""
        return bikefactory_core.opens([shift.start for shift in self.shifts.values()])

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

    def seasonal_in(self, shift: str) -> tuple[str, ...]:
        """The seasonal people of this shift, in the order in which they come."""
        people = self.seasonal_people.people if self.seasonal_people else ()
        return tuple(name for name in people if self.workers[name].shift == shift)

    def steps_of_a_job(self, machine_id: str, first: str, model: str) -> tuple[str, ...]:
        """The steps that a job does which begins with this one (rust/src/large.rs)."""
        machine = next(machine for machine in self.machines if machine.id == machine_id)
        of_model = list(self.models[model].minutes)
        steps = bikefactory_core.steps_of_a_job(
            self.steps, machine.steps, machine.in_one_go, of_model, first
        )
        return tuple(steps)

    @model_validator(mode="before")
    @classmethod
    def _ask_rust(cls, data: Any) -> Any:
        """All that is wrong, one line for each. The website asks the same (rust/src/check.rs)."""
        mistakes = bikefactory_core.factory_mistakes(data)
        if mistakes:
            lines = [f"{place}: {why}" if place else why for place, why in mistakes]
            raise ValueError("\n".join(lines))
        return data


def _duplicates(field: str, ids: tuple[str, ...] | list[str]) -> list[str]:
    return [f"{field}: duplicate id '{i}'" for i, times in Counter(ids).items() if times > 1]


def floor_map(factory: Factory) -> bikefactory_core.FloorMap:
    """The map, ready to be asked for distances. ValueError without one, or if it has mistakes."""
    if factory.map is None:
        raise ValueError("this factory has no map")
    return bikefactory_core.FloorMap(factory.model_dump(mode="json"))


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


def read_factory_file(path: str | Path) -> Any:
    """What a factory file says, with all that it builds on. `same_as` names a file beside it, or a
    list of them: what a file doesn't say itself is as there. Each file counts once, after those
    that it builds on. Where two of a list say the same entry, the later one goes."""
    counted: dict[str, dict[str, Any]] = {}  # in the order in which they count

    def count(name: str, data: Any, above: frozenset[str]) -> None:
        if not isinstance(data, dict):
            raise ValueError(f"same_as: '{name}' is no factory")
        others = data.pop("same_as", [])
        for other in others if isinstance(others, list) else [others]:
            other = str(other)
            if other in above:
                raise ValueError(f"same_as: '{other}' is the same as itself")
            if other not in counted:  # all of them stand beside the first one
                count(other, _read(Path(path).parent / other), above | {other})
        counted[name] = data

    data = _read(path)
    if not isinstance(data, dict):
        return data  # the check says what is wrong with it
    count("", data, frozenset())
    return {name: value for one in counted.values() for name, value in one.items()}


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
        data = read_factory_file(path) if record is Factory else _read(path)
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
