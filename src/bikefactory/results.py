"""What happened in a run: its score, its orders, who was busy, the jams, the rides, the repairs and
the journey of one order. Numbers only; report.py writes them out. Score and lateness come from the
simulator."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from bikefactory.factory import Factory
from bikefactory.orders import (
    Day,
    Order,
    bikes_in_a_row,
)
from bikefactory.simulator import (
    BlockedEvent,
    CallEvent,
    ConversionEvent,
    Event,
    ExpressEvent,
    JobEvent,
    LessonEvent,
    MissingEvent,
    RepairEvent,
    Ride,
    RideEvent,
    Simulation,
    Summary,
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


def run_numbers(factory: Factory, days: Sequence[Day], run: Simulation) -> RunNumbers:
    """What rust/src/counted.rs counts of a run that is over, with the names of the file."""
    log, finished, on_time, late = run.log(), run.finished(), run.on_time(), run.minutes_late()
    bikes = [bike for bike in bikes_in_a_row(days) if bike.id in finished]
    weeks = run.reputation()
    counted = run.counted()
    steps, machines = factory.steps, [machine.id for machine in factory.machines]
    sizes, busy = list(factory.breakdowns), counted["busy"]
    jams = (
        Jam(
            None if jam["before"] is None else steps[jam["before"]],
            jam["start"],
            jam["end"],
            {machines[machine]: minutes for machine, minutes in jam["lost"]},
        )
        for jam in counted["jams"]
    )
    downtimes = (
        Downtime(**down | {"machine": machines[down["machine"]], "size": sizes[down["size"]]})
        for down in counted["downtimes"]
    )
    warehouse = counted["warehouse"]
    if warehouse:
        materials = [kind.name for kind in kinds(factory)]
        ran_out = (RanOut(materials[one], *rest) for one, *rest in warehouse["ran_out"])
        warehouse = Warehouse(**warehouse | {"ran_out": tuple(ran_out)})
    return RunNumbers(
        run.summary(),
        tuple(
            BikeResult(bike, finished[bike.id], on_time[bike.id], late[bike.id]) for bike in bikes
        ),
        tuple(WeekOfBikes(*week) for week in counted["weeks"]),
        sum(late.values()) / max(len(bikes), 1),
        Busy(
            busy["days"],
            busy["machines"],
            busy["workers"],
            {steps[step]: MachineTime(*shares) for step, *shares in busy["steps"]},
        ),
        tuple(jams),
        counted["travel"] and Travel(**counted["travel"]),
        tuple(downtimes),
        _converted(log),
        tuple(event for event in log if isinstance(event, ExpressEvent)),
        tuple(event for event in log if isinstance(event, RepairEvent) and event.what == "stays"),
        tuple(event for event in log if isinstance(event, CallEvent)),
        warehouse,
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


def waited_on_purpose(log: Sequence[Event], workers: bool) -> Waited:
    """Of the workers, or else of the mechanics."""
    waits = [event for event in log if isinstance(event, WaitEvent) and event.is_worker == workers]
    begins = [event.minute for event in waits if event.what == "waits"]
    # Every wait ends, at the latest when the shift does.
    return Waited(len(begins), sum(event.minute for event in waits) - 2 * sum(begins))
