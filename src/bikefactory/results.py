"""What happened in a run, counted from its log: orders, busy steps, repairs and the journey of
one order. Numbers only; report.py writes them out."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from bikefactory.factory import Factory, minute_of_day
from bikefactory.orders import MINUTES_PER_DAY, Order, parse_time
from bikefactory.simulator import BreakdownEvent, Event, JobEvent


@dataclass(frozen=True)
class Visit:
    """One time an order was on a machine."""

    step: str
    machine: str
    worker: str
    waited: int  # since the order arrived, the step before ended or the machine broke
    start: int
    end: int
    paint_change_minutes: int  # part of the time from start to end
    broke: bool  # the machine broke, so the step is not done
    rest: bool  # goes on with work that an earlier visit began


@dataclass(frozen=True)
class OrderResult:
    order: Order
    finished: int | None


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


@dataclass(frozen=True)
class RunNumbers:
    orders: tuple[OrderResult, ...]
    busy: Mapping[str, float]  # step -> share of the shift hours of its machines spent on jobs
    downtimes: tuple[Downtime, ...]  # by the time of the breakdown
    end: int  # closing time of the last day


def open_minutes(factory: Factory) -> int:
    """How long the factory is open each day: from the first shift to midnight."""
    return MINUTES_PER_DAY - minute_of_day(factory.opens)


def run_numbers(
    factory: Factory,
    orders: Sequence[Order],
    days: int,
    log: Sequence[Event],
    finished: Mapping[str, int | None],
) -> RunNumbers:
    """Count a run that is over."""
    end = (days - 1) * MINUTES_PER_DAY + open_minutes(factory)
    return RunNumbers(
        tuple(OrderResult(order, finished[order.id]) for order in orders),
        _busy_shares(factory, days, log),
        _downtimes(end, log),
        end,
    )


def visits(order: Order, log: Sequence[Event]) -> list[Visit]:
    """Where the order went, in order."""
    journey: list[Visit] = []
    ready = order.release
    started: JobEvent | None = None
    begun = False  # some work of the current step is done
    for event in log:
        if not isinstance(event, JobEvent) or event.trio.order != order.id:
            continue
        if event.what == "start":
            started = event
        elif event.what in ("pause", "end") and started is not None:
            trio = started.trio
            broke = event.what == "pause"
            journey.append(
                Visit(
                    trio.step,
                    trio.machine,
                    trio.worker,
                    waited=started.minute - ready,
                    start=started.minute,
                    end=event.minute,
                    paint_change_minutes=trio.paint_change_minutes,
                    broke=broke,
                    rest=begun,
                )
            )
            # A machine that breaks during the colour change leaves the step as it was (D-026).
            worked = event.minute > started.minute + trio.paint_change_minutes
            begun = broke and (begun or worked)
            ready = event.minute
    return journey


def _shift_hours(factory: Factory) -> list[tuple[int, int]]:
    """When somebody is on shift on one day, in minutes since the factory opened."""
    opens = factory.opens
    hours: list[tuple[int, int]] = []
    for start, end in sorted(
        (parse_time(shift.start, opens), parse_time(shift.end, opens))
        for shift in factory.shifts.values()
    ):
        if hours and start <= hours[-1][1]:  # it follows or overlaps the one before
            hours[-1] = (hours[-1][0], max(end, hours[-1][1]))
        else:
            hours.append((start, end))
    return hours


def _busy_shares(factory: Factory, days: int, log: Sequence[Event]) -> dict[str, float]:
    """Colour changes count as busy, and so does a job until its machine breaks. Only shift
    hours count: a job finished after the last shift has left counts up to then."""
    hours = [
        (day * MINUTES_PER_DAY + start, day * MINUTES_PER_DAY + end)
        for day in range(days)
        for start, end in _shift_hours(factory)
    ]
    busy = dict.fromkeys(factory.steps, 0)
    started: dict[str, int] = {}  # machine -> start of its job
    for event in log:
        if not isinstance(event, JobEvent):
            continue
        if event.what == "start":
            started[event.trio.machine] = event.minute
        elif event.what in ("pause", "end"):
            start = started.pop(event.trio.machine)
            for opens, closes in hours:
                busy[event.trio.step] += max(min(event.minute, closes) - max(start, opens), 0)
    machines = [machine.step for machine in factory.machines]
    each_machine = sum(closes - opens for opens, closes in hours)
    return {
        step: busy[step] / (machines.count(step) * each_machine)
        for step in factory.steps
        if step in machines
    }


def _downtimes(end_of_run: int, log: Sequence[Event]) -> tuple[Downtime, ...]:
    # A machine can't break while broken, so each repair event belongs to its last breakdown.
    stories: list[list[Event]] = []
    latest: dict[str, list[Event]] = {}
    for event in log:
        if isinstance(event, BreakdownEvent):
            latest[event.breakdown.machine] = [event]
            stories.append(latest[event.breakdown.machine])
        elif not isinstance(event, JobEvent):
            latest[event.repair.machine].append(event)
    return tuple(_downtime(story, end_of_run) for story in stories)


def _downtime(story: Sequence[Event], end_of_run: int) -> Downtime:
    first = story[0]
    assert isinstance(first, BreakdownEvent)
    breakdown = first.breakdown
    came = [event.minute for event in story[1:] if event.what == "sent"]
    left = [event.minute for event in story[1:] if event.what in ("stopped", "repaired")]
    repaired = story[-1].minute if story[-1].what == "repaired" else None
    out = (end_of_run if repaired is None else repaired) - breakdown.minute
    part_wait = min(breakdown.wait_for_part_minutes, out)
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
