"""What happened in a run: its score, its orders, who was busy, the jams, the rides, the repairs and
the journey of one order. Numbers only; report.py writes them out. Score and lateness come from the
simulator."""

import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from bikefactory.factory import Factory
from bikefactory.orders import (
    MINUTES_PER_DAY,
    WORKING_DAYS,
    Day,
    Order,
    bikes_in_a_row,
    open_minutes,
    parse_time,
)
from bikefactory.simulator import (
    AskedForEvent,
    BlockedEvent,
    BreakdownEvent,
    CallEvent,
    ConversionEvent,
    DeliveryEvent,
    Event,
    ExpressEvent,
    IllEvent,
    JobEvent,
    LessonEvent,
    MachineEvent,
    MissingEvent,
    RepairEvent,
    Ride,
    RideEvent,
    Simulation,
    Summary,
    UsedEvent,
    WaitEvent,
    Week,
)
from bikefactory.stock import kinds

Span = tuple[int, int]  # from this minute to that one


@dataclass(frozen=True)
class Visit:
    """One time an order was on a machine."""

    step: str
    machine: str
    worker: str
    waited: int  # since the order arrived, the step before ended or the machine broke
    start: int
    end: int
    left: int | None  # later than `end` if the bike was blocked; None: still there at the end
    paint_change_minutes: int  # part of the time from start to end
    broke: bool  # the machine broke, so the step is not done
    rest: bool  # goes on with work that an earlier visit began
    # At a large machine (D-063): the later steps of the same job, who helped, and how many bikes
    # were on it together.
    also: tuple[str, ...] = ()
    helpers: tuple[str, ...] = ()
    bikes: int = 1
    learner: str | None = None  # who learned along (D-069)
    ride: Ride | None = None  # from here to the next step
    missed: tuple[MissingEvent, ...] = ()  # the material that it had to wait for before
    # Since when it waited beside the machine, and until when (D-075). None: not yet a place there.
    beside: tuple[int, int | None] | None = None


@dataclass(frozen=True)
class BikeResult:
    bike: Order
    finished: int | None
    on_time: bool
    minutes_late: int  # opening hours only; for an unfinished order, until the end of the run


@dataclass(frozen=True)
class Downtime:
    """One breakdown. `part_wait + mechanic_wait + work` is the whole time the machine was out,
    until it was repaired or the run ended."""

    machine: str
    size: str
    broke: int
    came: int | None  # when a mechanic first arrived
    repaired: int | None
    part_wait: int
    mechanic_wait: int  # part is there, but no mechanic on it: also after a shift ended
    work: int  # hands-on work done
    work_needed: int
    visits: int

    @property
    def span(self) -> Span:
        return self.broke, self.broke + self.part_wait + self.mechanic_wait + self.work


@dataclass(frozen=True)
class Converted:
    """A machine that became one for another step (D-048), or broke while it was being converted."""

    machine: str
    old_step: str
    new_step: str
    began: int
    ready: int | None  # None: it broke first


@dataclass(frozen=True)
class MachineTime:
    """What the machines of one step did, as shares of the shift hours. A converted machine counts
    for the step that it is at, and nowhere while it is being converted."""

    busy: float
    blocked: float  # done, but the bike had no place to go; broken ones don't count here
    broken: float

    @property
    def idle(self) -> float:
        return 1 - self.busy - self.blocked - self.broken


@dataclass(frozen=True)
class Busy:
    """Shares of the shift hours spent on jobs, from the first day to the last one that brought
    new orders. The days after it only finish what is left, so they would make all look idle."""

    days: int
    machines: float
    workers: float
    steps: Mapping[str, MachineTime]  # the machines of each step


@dataclass(frozen=True)
class Jam:
    """Bikes that had no place before the same step, together or one after the other, without a
    minute in between. Or bikes that could not leave their machine because no cart had come for the
    one before them, on any machine."""

    before: str | None  # None: carts were missing
    start: int
    end: int
    # Machine -> shift minutes that it stood still, without those when it was broken.
    lost: Mapping[str, int]

    @property
    def all_lost(self) -> int:
        return sum(self.lost.values())


@dataclass(frozen=True)
class Travel:
    """The rides of the whole run."""

    rides: int
    bikes: int  # that they brought to their next step: more, if some rode together
    loaded_metres: int
    empty_metres: int
    metres_of_a_bike: float  # from its first machine to its last, average of the finished bikes
    waited: float  # minutes on an exit spot until a cart came, average per ride
    longest_wait: int
    busy: float  # share of the shift hours that the carts were driving, on the days of `Busy`


@dataclass(frozen=True)
class RanOut:
    """A material that jobs had to wait for (D-065)."""

    material: str
    spans: tuple[Span, ...]  # each time, until enough of it came or the run ended
    minutes: int  # all of them together, opening hours only
    bikes: int  # that waited for it


@dataclass(frozen=True)
class Warehouse:
    ran_out: tuple[RanOut, ...]  # the longest first
    purchases: int
    by_express: int  # of these
    paid: int  # in cents
    express_paid: int  # of this, only what the hurry cost
    # In m3, when the factory opens and has bought, on the days of `Busy`.
    average: float  # with what is on its way: its place is kept free
    fullest: float
    average_there: float  # only what is there


@dataclass(frozen=True)
class Waited:
    """How often and how long somebody waited on purpose, all workers or all mechanics together."""

    times: int
    minutes: int


@dataclass(frozen=True)
class WeekOfBikes:
    ordered: int
    built: int
    left: int  # when the week is over: ordered by then, and not built


@dataclass(frozen=True)
class RunNumbers:
    summary: Summary | None  # None: no orders
    bikes: tuple[BikeResult, ...]  # without those that were never ordered
    weeks: tuple[WeekOfBikes, ...]  # until no bike is left, or the run is over
    average_minutes_late: float  # over all bikes: 0 for one on time
    busy: Busy
    jams: tuple[Jam, ...]  # the one that cost the most first
    travel: Travel | None  # None: no carts, or not one ride
    downtimes: tuple[Downtime, ...]  # by the time of the breakdown
    converted: tuple[Converted, ...]
    vans: tuple[ExpressEvent, ...]  # each one that was ordered
    stays: tuple[RepairEvent, ...]  # each time a mechanic stayed after the shift
    calls: tuple[CallEvent, ...]  # each one that was made
    warehouse: Warehouse | None  # None: all material is always there
    reputation: tuple[Week, ...] | None  # until it is back at 100. None: it can't be lost


def _weeks(
    days: int, bikes: Sequence[Order], finished: Mapping[str, int | None]
) -> list[WeekOfBikes]:
    """Of a run of so many days."""
    a_week = WORKING_DAYS * MINUTES_PER_DAY
    ordered = Counter(bike.release // a_week for bike in bikes)
    # Midnight between two weeks is the end of the first one, where the factory never closes.
    built = Counter((end - 1) // a_week for end in finished.values() if end is not None)
    weeks: list[WeekOfBikes] = []
    left = 0
    for week in range(math.ceil(days / WORKING_DAYS)):
        if left == 0 and week > max(ordered, default=0):
            break
        left += ordered[week] - built[week]
        weeks.append(WeekOfBikes(ordered[week], built[week], left))
    return weeks


def run_numbers(factory: Factory, days: Sequence[Day], run: Simulation) -> RunNumbers:
    """Count a run that is over."""
    planned = bikes_in_a_row(days)
    log, finished, on_time, late = run.log(), run.finished(), run.on_time(), run.minutes_late()
    bikes = [bike for bike in planned if bike.id in finished]
    weeks = run.reputation()
    end = (len(days) - 1) * MINUTES_PER_DAY + open_minutes(factory)  # last closing time
    last_new_order = max((bike.release for bike in planned), default=end)
    busy_days = min(last_new_order // MINUTES_PER_DAY + 1, len(days))
    downtimes = _downtimes(end, log)
    blocks = _blocks(end, log, downtimes)
    return RunNumbers(
        run.summary(),
        tuple(
            BikeResult(bike, finished[bike.id], on_time[bike.id], late[bike.id]) for bike in bikes
        ),
        tuple(_weeks(len(days), bikes, finished)),
        sum(late.values()) / max(len(bikes), 1),
        _busy_shares(factory, busy_days, log, blocks, downtimes, end),
        _jams(factory, len(days), blocks),
        _travel(factory, busy_days, log, finished),
        downtimes,
        _converted(log),
        tuple(event for event in log if isinstance(event, ExpressEvent)),
        tuple(event for event in log if isinstance(event, RepairEvent) and event.what == "stays"),
        tuple(event for event in log if isinstance(event, CallEvent)),
        _warehouse(factory, len(days), busy_days, log, end) if factory.stock else None,
        None if weeks is None else tuple(weeks),
    )


def visits(bike: Order, log: Sequence[Event], factory: Factory | None = None) -> list[Visit]:
    """Where the bike went, in order. Without the factory it knows no large machines."""
    large = {machine.id for machine in factory.machines if machine.is_large} if factory else set()
    # Machine -> who and what comes to the job that was started last.
    helpers: dict[str, list[str]] = {}
    together = Counter[str]()
    journey: list[Visit] = []
    ready = bike.release
    started: JobEvent | None = None
    begun: tuple[str, ...] | None = None  # the steps of a job that was stopped in the middle
    missed: list[MissingEvent] = []
    learner: str | None = None  # in the job that starts next, or goes on
    for event in log:
        if isinstance(event, LessonEvent) and event.trio.order == bike.id:
            learner = event.learner if event.what == "lesson" else None
        if isinstance(event, MissingEvent) and event.order == bike.id:
            missed.append(event)
        if isinstance(event, BlockedEvent) and event.order == bike.id:
            visit = journey[-1]
            if event.what == "put beside":  # it is off the machine, without a place (D-075)
                journey[-1] = replace(visit, left=event.minute, beside=(event.minute, None))
            elif event.what == "moved on" and visit.beside:  # now it has its place
                journey[-1] = replace(visit, beside=(visit.beside[0], event.minute))
            else:
                left = event.minute if event.what == "moved on" else None
                journey[-1] = replace(visit, left=left)
        if isinstance(event, RideEvent) and event.ride.order == bike.id:
            journey[-1] = replace(journey[-1], ride=event.ride)
        if isinstance(event, JobEvent) and event.trio.machine in large:
            if event.what == "choice":
                helpers[event.trio.machine], together[event.trio.machine] = [], 1
            elif event.what == "helps":
                helpers[event.trio.machine].append(event.trio.worker)
            elif event.what == "goes in too":
                together[event.trio.machine] += 1
        if not isinstance(event, JobEvent) or event.trio.order != bike.id:
            continue
        if event.what == "start":
            started = event
        elif event.what in ("pause", "end") and started is not None:
            trio = started.trio
            broke = event.what == "pause"
            steps = factory.steps_of_a_job(trio.machine, trio.step, bike.model) if factory else ()
            journey.append(
                Visit(
                    trio.step,
                    trio.machine,
                    trio.worker,
                    waited=started.minute - ready,
                    start=started.minute,
                    end=event.minute,
                    left=event.minute,
                    paint_change_minutes=trio.paint_change_minutes,
                    broke=broke,
                    rest=begun == steps,  # else it begins again, see rust/src/large.rs
                    also=steps[1:],
                    helpers=tuple(helpers.get(trio.machine, ())),
                    bikes=together.get(trio.machine, 1),
                    learner=learner,
                    missed=tuple(missed),
                )
            )
            missed, learner = [], None
            # A machine that breaks during the colour change leaves the step as it was (D-026).
            if not broke:
                begun = None
            elif event.minute > started.minute + trio.paint_change_minutes:
                begun = steps
            ready = event.minute
    return journey


def _converted(log: Sequence[Event]) -> tuple[Converted, ...]:
    began: dict[str, int] = {}
    converted = []
    for event in log:
        if not isinstance(event, ConversionEvent):
            continue
        this = event.conversion
        if event.what == "converting":
            began[this.machine] = event.minute
        else:
            ready = event.minute if event.what == "converted" else None
            start = began.pop(this.machine)
            converted.append(Converted(this.machine, this.old_step, this.new_step, start, ready))
    return tuple(converted)


def _steps_of_machines(
    factory: Factory, log: Sequence[Event], end_of_run: int
) -> Mapping[str, Sequence[tuple[str | None, Span]]]:
    """Which step each machine is at, from when until when. None while it is being converted, and
    nothing at all while it is moved or not there."""
    news = [event for event in log if isinstance(event, MachineEvent)]
    bought = {event.machine for event in news if event.what == "machine ordered"}
    its_step: dict[str, str | None] = {machine.id: machine.step for machine in factory.machines}
    since = {machine: (step, 0) for machine, step in its_step.items() if machine not in bought}
    steps: dict[str, list[tuple[str | None, Span]]] = {machine: [] for machine in its_step}
    for event in log:
        if isinstance(event, MachineEvent):
            if event.what in ("machine delivered", "machine moved"):
                since[event.machine] = its_step[event.machine], event.minute
            elif event.what in ("machine taken down", "machine sold"):
                its_step[event.machine], start = since.pop(event.machine)
                steps[event.machine].append((its_step[event.machine], (start, event.minute)))
        if isinstance(event, ConversionEvent):
            this = event.conversion
            step, start = since[this.machine]
            steps[this.machine].append((step, (start, event.minute)))
            now = {"converting": None, "converted": this.new_step, "not converted": this.old_step}
            since[this.machine] = now[event.what], event.minute
    for machine, (step, start) in since.items():
        steps[machine].append((step, (start, end_of_run)))
    return steps


def _shift_hours(factory: Factory) -> list[Span]:
    """When somebody is on shift on one day, in minutes since the factory opened."""
    opens = factory.opens
    return _merged(
        (parse_time(shift.start, opens), parse_time(shift.end, opens))
        for shift in factory.shifts.values()
    )


def _merged(spans: Iterable[Span]) -> list[Span]:
    """In order, and those that follow or overlap each other made one."""
    merged: list[Span] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def _busy_shares(
    factory: Factory,
    days: int,
    log: Sequence[Event],
    blocks: Sequence["_Block"],
    downtimes: Sequence[Downtime],
    end_of_run: int,
) -> Busy:
    """Colour changes count as busy, and so does a job until its machine breaks. Only shift
    hours count: a job finished after the shift has left counts up to then."""
    somebody_here = _shift_hours(factory)
    opens = factory.opens
    own_hours = {
        name: (parse_time(shift.start, opens), parse_time(shift.end, opens))
        for name, shift in factory.shifts.items()
    }
    workers = 0
    steps_of = _steps_of_machines(factory, log, end_of_run)

    def step_at(machine: str, minute: int) -> str:
        """The last one that it was ready for by then. A job can end after the end of the run."""
        return next(
            step for step, (start, _) in reversed(steps_of[machine]) if step and start <= minute
        )

    busy, blocked, broken = Counter[str](), Counter[str](), Counter[str]()  # minutes, by step
    # One for several steps counts for the first one in the file, busy or not.
    counts_for = {machine.id: machine.step for machine in factory.machines if machine.also}
    started: dict[str, int] = {}  # machine -> start of its job
    people: dict[str, list[str]] = {}  # machine -> all who are at its job
    for event in log:
        if isinstance(event, LessonEvent) and event.what == "lesson":
            people[event.trio.machine].append(event.learner)
        if not isinstance(event, JobEvent):
            continue
        trio = event.trio
        if event.what == "choice":
            people[trio.machine] = [trio.worker]
        elif event.what == "helps":
            people[trio.machine].append(trio.worker)
        elif event.what == "start":
            started[trio.machine] = event.minute
        # Of several bikes that end together the first one says it.
        elif event.what in ("pause", "end") and trio.machine in started:
            job = (started.pop(trio.machine), event.minute)
            busy[counts_for.get(trio.machine, trio.step)] += _minutes_within(
                job, somebody_here, days
            )
            for worker in people[trio.machine]:
                shift = factory.workers[worker].shift
                workers += _minutes_within(job, [own_hours[shift]], days)
    for block in blocks:
        for span in block.stood_still:
            blocked[step_at(block.machine, span[0])] += _minutes_within(span, somebody_here, days)
    for down in downtimes:
        broken[step_at(down.machine, down.broke)] += _minutes_within(down.span, somebody_here, days)
    seasonal = [name for shift in factory.shifts for name in factory.seasonal_in(shift)]
    on_shift = days * sum(
        factory.shifts[worker.shift].minutes
        for name, worker in factory.workers.items()
        if name not in seasonal
    )
    for event in log:
        if isinstance(event, AskedForEvent):  # they are only there in the weeks when they come
            days_there = min(max(days - (event.week - 1) * WORKING_DAYS, 0), WORKING_DAYS)
            on_shift += event.people * days_there * factory.shifts[event.shift].minutes
        elif isinstance(event, IllEvent) and event.minute < days * MINUTES_PER_DAY:
            on_shift -= factory.shifts[factory.workers[event.worker].shift].minutes
    at_step = Counter[str | None]()  # minutes, of all its machines
    for steps in steps_of.values():
        for step, span in steps:
            at_step[step] += _minutes_within(span, somebody_here, days)
    return Busy(
        days,
        machines=busy.total() / at_step.total(),
        workers=workers / on_shift,
        steps={
            step: MachineTime(*(did[step] / at_step[step] for did in (busy, blocked, broken)))
            for step in factory.steps
            if at_step[step]
        },
    )


def _minutes_within(span: Span, hours: Sequence[Span], days: int) -> int:
    """How much of the span falls in these hours of the first `days` days."""
    start, end = span
    return sum(
        max(min(end, day * MINUTES_PER_DAY + closes) - max(start, day * MINUTES_PER_DAY + opens), 0)
        for day in range(days)
        for opens, closes in hours
    )


@dataclass(frozen=True)
class _Block:
    """One bike that stayed on its machine because the area before its next step was full, or the
    exit spot was taken."""

    machine: str
    no_place_before: str | None  # None: it had a place, but the exit spot was taken
    span: Span
    # The span without the times when the machine was broken, or when another bike that was on it
    # together with this one counts already.
    stood_still: tuple[Span, ...]


def _blocks(end_of_run: int, log: Sequence[Event], downtimes: Sequence[Downtime]) -> list[_Block]:
    since: dict[str, BlockedEvent] = {}  # by order
    spans: list[tuple[BlockedEvent, int]] = []
    for event in log:
        if isinstance(event, BlockedEvent):
            if event.order in since:
                spans.append((since.pop(event.order), event.minute))
            if event.what in ("blocked", "spot taken"):  # else the machine is free of it
                since[event.order] = event
    spans += [(event, end_of_run) for event in since.values()]
    counted: dict[str, list[Span]] = {}  # machine -> when it was broken, or counts already
    for down in downtimes:
        counted.setdefault(down.machine, []).append(down.span)
    blocks = []
    for event, end in spans:
        span = event.minute, end
        # Not one that got a place in the same minute, nor a job that ended after the last closing.
        if end <= event.minute:
            continue
        others = _merged(counted.get(event.machine, ()))
        before = event.next_step if event.what == "blocked" else None
        blocks.append(_Block(event.machine, before, span, _outside(span, others)))
        counted[event.machine] = _merged([*others, span])
    return blocks


def _outside(span: Span, holes: Sequence[Span]) -> tuple[Span, ...]:
    """What is left of the span. The holes are in order and don't overlap, see `_merged`."""
    left = []
    start, end = span
    for hole_start, hole_end in holes:
        if hole_start < end and hole_end > start:
            left.append((start, hole_start))
            start = hole_end
    left.append((start, end))
    return tuple((start, end) for start, end in left if start < end)


def _jams(factory: Factory, days: int, blocks: Sequence[_Block]) -> tuple[Jam, ...]:
    together: list[list[_Block]] = []
    latest: dict[str | None, list[_Block]] = {}  # the last jam before each step, and when it ends
    until: dict[str | None, int] = {}
    for block in sorted(blocks, key=lambda block: block.span):
        step, (start, end) = block.no_place_before, block.span
        if start > until.get(step, -1):
            latest[step] = []
            together.append(latest[step])
        latest[step].append(block)
        until[step] = max(until.get(step, -1), end)
    jams = []
    for jam in together:
        lost = Counter[str]()
        for block in jam:
            for span in block.stood_still:
                lost[block.machine] += _minutes_within(span, _shift_hours(factory), days)
        if lost.total():  # a jam that only lasts a night costs nothing
            end = max(block.span[1] for block in jam)
            # `+` leaves out the machines that lost nothing: blocked at night, or broken too.
            jams.append(Jam(jam[0].no_place_before, jam[0].span[0], end, +lost))
    return tuple(sorted(jams, key=lambda jam: -jam.all_lost))


def _travel(
    factory: Factory, days: int, log: Sequence[Event], finished: Mapping[str, int | None]
) -> Travel | None:
    rides = [event for event in log if isinstance(event, RideEvent)]
    if factory.carts is None or not rides:
        return None
    left_machine: dict[str, int] = {}  # order -> since when it stands on an exit spot
    waits = []
    by_order = Counter[str]()
    # Several bikes of a large machine can ride together: a cart sets out once in a minute.
    of_the_carts = {(event.minute, event.ride.cart): event.ride for event in rides}
    driving = sum(
        _minutes_within((minute, ride.arrives), _shift_hours(factory), days)
        for (minute, _), ride in of_the_carts.items()
    )
    somebody_here = _shift_hours(factory)
    for event in log:
        if isinstance(event, JobEvent) and event.what == "end":
            left_machine[event.trio.order] = event.minute
        elif isinstance(event, BlockedEvent) and event.what == "moved on":
            left_machine[event.order] = event.minute
        elif isinstance(event, RideEvent):
            ride = event.ride
            waits.append(ride.fetches - left_machine[ride.order])
            by_order[ride.order] += ride.loaded_metres
    whole_way = [by_order[order] for order, minute in finished.items() if minute is not None]
    on_shift = days * sum(end - start for start, end in somebody_here)
    return Travel(
        rides=len(of_the_carts),
        bikes=len(rides),
        loaded_metres=sum(ride.loaded_metres for ride in of_the_carts.values()),
        empty_metres=sum(ride.empty_metres for ride in of_the_carts.values()),
        metres_of_a_bike=sum(whole_way) / max(len(whole_way), 1),
        waited=sum(waits) / len(waits),
        longest_wait=max(waits),
        busy=driving / (factory.carts.number * on_shift),
    )


def _warehouse(
    factory: Factory, days: int, busy_days: int, log: Sequence[Event], end_of_run: int
) -> Warehouse:
    m3 = {kind.name: kind.m3_for_1 for kind in kinds(factory)}
    bought = [e for e in log if isinstance(e, DeliveryEvent) and e.what == "bought"]
    used = [(e.minute, e.amount * m3[e.material]) for e in log if isinstance(e, UsedEvent)]
    there, on_the_way = [], []
    for day in range(busy_days):
        morning = day * MINUTES_PER_DAY
        came, coming = 0.0, 0.0
        for one in (event.delivery for event in bought if event.minute <= morning):
            size = one.amount * m3[one.material]
            if one.arrives <= morning:
                came += size
            else:
                coming += size
        # The first jobs of this morning start after the delivery.
        there.append(came - sum(size for minute, size in used if minute < morning))
        on_the_way.append(coming)
    everything = [sum(both) for both in zip(there, on_the_way, strict=True)]
    paid = [event.delivery for event in bought]
    return Warehouse(
        _ran_out(factory, days, log, end_of_run),
        purchases=len(paid),
        by_express=sum(one.express for one in paid),
        paid=sum(one.paid for one in paid),
        express_paid=sum(one.paid - one.amount for one in paid),
        average=sum(everything) / busy_days,
        fullest=max(everything),
        average_there=sum(there) / busy_days,
    )


def _ran_out(
    factory: Factory, days: int, log: Sequence[Event], end_of_run: int
) -> tuple[RanOut, ...]:
    since: dict[str, int] = {}
    spans: dict[str, list[Span]] = {}
    bikes: dict[str, set[str | None]] = {}
    for event in log:
        if not isinstance(event, MissingEvent):
            continue
        name = event.material
        if event.what == "missing":
            since.setdefault(name, event.minute)
            bikes.setdefault(name, set()).add(event.order)
        else:
            _add_span(spans.setdefault(name, []), (since.pop(name), event.minute))
    for name, start in since.items():
        _add_span(spans.setdefault(name, []), (start, end_of_run))
    open_each_day = [(0, open_minutes(factory))]
    ran_out = [
        RanOut(
            name,
            tuple(times),
            sum(_minutes_within(span, open_each_day, days) for span in times),
            len(bikes[name]),
        )
        for name, times in spans.items()
    ]
    return tuple(sorted(ran_out, key=lambda one: -one.minutes))


def waited_on_purpose(log: Sequence[Event], workers: bool) -> Waited:
    """Of the workers, or else of the mechanics."""
    waits = [event for event in log if isinstance(event, WaitEvent) and event.is_worker == workers]
    begins = [event.minute for event in waits if event.what == "waits"]
    # Every wait ends, at the latest when the shift does.
    return Waited(len(begins), sum(event.minute for event in waits) - 2 * sum(begins))


def _add_span(spans: list[Span], span: Span) -> None:
    """A delivery that was too small ends one time and begins the next in the same minute: that is
    one time."""
    if spans and spans[-1][1] == span[0]:
        span = spans.pop()[0], span[1]
    spans.append(span)


def _downtimes(end_of_run: int, log: Sequence[Event]) -> tuple[Downtime, ...]:
    # A machine can't break while broken, so each repair event belongs to its last breakdown.
    stories: list[list[Event]] = []
    latest: dict[str, list[Event]] = {}
    for event in log:
        if isinstance(event, BreakdownEvent):
            latest[event.breakdown.machine] = [event]
            stories.append(latest[event.breakdown.machine])
        elif isinstance(event, RepairEvent):
            latest[event.repair.machine].append(event)
        elif isinstance(event, ExpressEvent):
            latest[event.part.machine].append(event)
    return tuple(_downtime(story, end_of_run) for story in stories)


def _downtime(story: Sequence[Event], end_of_run: int) -> Downtime:
    first = story[0]
    assert isinstance(first, BreakdownEvent)
    breakdown = first.breakdown
    part_there = breakdown.minute + breakdown.wait_for_part_minutes
    for event in story[1:]:
        if isinstance(event, ExpressEvent):
            part_there = event.part.arrives
    came = [event.minute for event in story[1:] if event.what in ("sent", "came in")]
    left = [event.minute for event in story[1:] if event.what in ("stopped", "repaired")]
    repaired = story[-1].minute if story[-1].what == "repaired" else None
    out = (end_of_run if repaired is None else repaired) - breakdown.minute
    part_wait = min(part_there - breakdown.minute, out)
    work = sum(end - start for start, end in zip(came, left, strict=True))
    return Downtime(
        breakdown.machine,
        breakdown.size,
        broke=breakdown.minute,
        came=came[0] if came else None,
        repaired=repaired,
        part_wait=part_wait,
        mechanic_wait=out - part_wait - work,
        work=work,
        work_needed=breakdown.hands_on_minutes,
        visits=len(came),
    )
