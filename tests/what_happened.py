"""What the website should show at each minute of a run, worked out from Python's log."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from bikefactory.factory import Factory
from bikefactory.money import EVERY_DAY, Reason, cents
from bikefactory.orders import MINUTES_PER_DAY, Order, open_minutes, orders_in_a_row, parse_time
from bikefactory.results import Visit, visits
from bikefactory.rules import RuleName, method_called
from bikefactory.runs import Run
from bikefactory.simulator import (
    BlockedEvent,
    BreakdownEvent,
    Event,
    JobEvent,
    RepairEvent,
    RideEvent,
    Simulation,
)


@dataclass(frozen=True)
class Played:
    """A week, played by one method in Python."""

    name: str
    run: Run
    orders: list[Order]
    simulation: Simulation
    journeys: list[list[Visit]]  # of each order


def play(run: Run, name: RuleName) -> Played:
    orders = orders_in_a_row(run.days)
    simulation = run.start()
    simulation.play(method_called(name).rule)
    own: dict[str, list[Event]] = {order.id: [] for order in orders}  # quicker than the whole log
    for event in simulation.log():
        match event:
            case JobEvent(trio=about) | RideEvent(ride=about):
                own[about.order].append(event)
            case BlockedEvent():
                own[event.order].append(event)
    journeys = [visits(order, own[order.id]) for order in orders]
    return Played(name, run, orders, simulation, journeys)


def numbers_at(this: Played, moments: list[tuple[int, int]]) -> list[dict[str, int]]:
    """What the page should count between each morning and this minute of the same day."""
    finished = this.simulation.finished()
    numbers = []
    for morning, now in moments:
        here_today = [o for o in this.orders if (finished[o.id] or now + 1) >= morning]
        late = [o for o in here_today if o.deadline < min(now, finished[o.id] or now)]
        done = [end for end in finished.values() if end and morning <= end <= now]
        numbers.append({"late": len(late), "finished": len(done)})
    return numbers


def money_at(this: Played, now: int) -> Counter[Reason]:
    """What the page should have counted until this minute of the week, in cents: from what Python
    says about the whole week, without anything that comes later."""
    factory, finished = this.run.factory, this.simulation.finished()
    entries, money = this.simulation.entries(), factory.money
    assert entries is not None
    assert money is not None
    totals = Counter[Reason]()
    open_each_day = open_minutes(factory)
    if now >= (len(this.run.days) - 1) * MINUTES_PER_DAY + open_each_day:  # the week is over
        for entry in entries:
            totals[entry.reason] += entry.cents
        return totals

    def open_until(minute: int) -> int:
        return minute // MINUTES_PER_DAY * open_each_day + min(
            minute % MINUTES_PER_DAY, open_each_day
        )

    for entry in entries:
        end = None if entry.order is None else finished[entry.order]
        if entry.reason in EVERY_DAY:  # grows from the opening until the closing
            passed = min(max(now - entry.minute, 0), open_each_day)
            totals[entry.reason] -= _nearest(-entry.cents * passed, open_each_day)
        elif entry.reason == "materials":  # with the sale
            totals[entry.reason] += entry.cents if end is not None and end <= now else 0
        elif entry.reason != "late":
            totals[entry.reason] += entry.cents if entry.minute <= now else 0
    percent = money.late_order_costs_percent
    for order in this.orders:  # what its delay costs until now, each hour that has begun
        end = finished[order.id]
        late = open_until(now if end is None else min(end, now)) - open_until(order.deadline)
        more = money.rush_order_pays_percent_more if order.rush else 0
        price = _nearest(cents(money.bikes[order.model].price) * order.quantity * (100 + more), 100)
        hours = -(-max(late, 0) // 60)
        penalty = _nearest(price * percent.each_hour * hours, 100)
        totals["late"] -= min(penalty, _nearest(price * percent.at_most, 100))
    return totals


def _nearest(number: int, by: int) -> int:
    return (2 * number + by) // (2 * by)  # a half goes up


def what_happened(
    factory: Factory,
    orders: Sequence[Order],
    simulation: Simulation,
    journeys: Sequence[Sequence[Visit]],
    minutes: int,
) -> dict[str, list[str]]:
    """Machine, order, waiting area, worker, mechanic or cart, by its place in its list -> what it
    does at each minute."""
    machines = {machine.id: n for n, machine in enumerate(factory.machines)}
    log, finished = simulation.log(), simulation.finished()
    states: dict[str, list[str]] = {}

    def during(thing: str, start: int, end: int, state: str) -> None:
        end = min(end, minutes)
        states[thing][start:end] = [state] * (end - start)

    # Everybody on shift is free, until we know better.
    works_in = {f"worker {n}": it.shift for n, it in enumerate(factory.workers.values())}
    works_in |= {f"mechanic {n}": it.shift for n, it in enumerate(factory.mechanics.values())}
    for someone, name in works_in.items():
        states[someone] = ["home"] * minutes
        shift = factory.shifts[name]
        start, end = (parse_time(time, factory.opens) for time in (shift.start, shift.end))
        for morning in range(0, minutes, MINUTES_PER_DAY):
            during(someone, morning + start, morning + end, "free")

    def at_machine(person: str, start: int, end: int, machine: int) -> None:
        for minute in range(start, min(end, minutes)):
            overtime = ", late" if states[person][minute] == "home" else ""
            states[person][minute] = f"at {machine}{overtime}"

    # The bikes, and with them the workers, the carts and the machines that don't break.
    states |= {f"machine {n}": ["idle"] * minutes for n in machines.values()}
    states |= {f"cart {n}": ["empty"] * minutes for n in range(factory.carts.number)}  # type: ignore[union-attr]
    on_paper, on_the_way, taken = ([[0] * minutes for _ in factory.steps] for _ in range(3))
    kept = _when_a_blocked_bike_got_its_place(simulation)
    paint_jobs: list[tuple[Visit, str]] = []
    for number, (order, journey) in enumerate(zip(orders, journeys, strict=True)):
        bike = f"order {number}"
        states[bike] = [""] * minutes
        first = factory.steps.index(next(iter(factory.models[order.model].minutes)))
        for minute in range(order.release, journey[0].start if journey else minutes):
            on_paper[first][minute] += 1
        painted = minutes
        for visit, following in zip(journey, [*journey[1:], None], strict=True):
            machine = machines[visit.machine]
            left = minutes if visit.left is None else visit.left
            during(f"machine {machine}", visit.start, visit.end, "works")
            during(f"machine {machine}", visit.end, left, "blocked")
            at_machine(
                f"worker {list(factory.workers).index(visit.worker)}",
                visit.start,
                visit.end,
                machine,
            )
            during(bike, visit.start, left, f"on {machine}")
            if visit.step == factory.paint_change.step:
                paint_jobs.append((visit, str(order.colour)))
                painted = minutes if visit.broke else visit.end
            started_again = following.start if following else minutes
            place_since = visit.end
            if visit.broke:  # put aside before the same step
                step, there = factory.steps.index(visit.step), visit.end
            elif visit.ride is not None:
                ride = visit.ride
                step, there = factory.steps.index(ride.next_step), ride.arrives
                during(bike, left, ride.fetches, f"beside {machine}")
                during(bike, ride.fetches, there, "")  # the page tells it with the cart
                during(f"cart {ride.cart - 1}", ride.fetches, there, str(number))
                place_since = kept.get((order.id, visit.machine), visit.end)
            else:
                continue
            during(bike, there, started_again, f"in {step}")
            for minute in range(place_since, min(started_again, minutes)):
                taken[step][minute] += 1
                on_the_way[step][minute] += minute < there
        gone = finished[order.id] or minutes
        for minute in range(order.release, min(gone, minutes)):
            if states[bike][minute]:
                look = [str(order.colour) if minute >= painted else "bare"]
                look += ["rush"] * order.rush + ["late"] * (minute > order.deadline)
                states[bike][minute] += " " + " ".join(look)

    colour_in: dict[str, str] = {}
    for visit, colour in sorted(paint_jobs, key=lambda job: job[0].start):
        ready = visit.start + visit.paint_change_minutes
        if visit.paint_change_minutes:
            change = f"{colour_in[visit.machine]} to {colour}"
            during(f"machine {machines[visit.machine]}", visit.start, min(ready, visit.end), change)
        if not visit.broke or visit.end > ready:
            colour_in[visit.machine] = colour

    # A machine that breaks goes on with what it would do now as soon as it is repaired.
    after_repair: dict[str, list[str]] = {}
    sent: dict[str, int] = {}
    for event in log:
        now = event.minute
        if isinstance(event, BreakdownEvent):
            machine = machines[event.breakdown.machine]
            after_repair[event.breakdown.machine] = states[f"machine {machine}"].copy()
            during(f"machine {machine}", now, minutes, "waits for mechanic")
            part_arrives = now + event.breakdown.wait_for_part_minutes
            during(f"machine {machine}", now, part_arrives, "waits for part")
        elif isinstance(event, RepairEvent):
            machine = machines[event.repair.machine]
            mechanic = event.repair.mechanic
            if event.what == "sent":
                sent[mechanic] = now
                during(f"machine {machine}", now, minutes, "in repair")
                continue
            someone = f"mechanic {list(factory.mechanics).index(mechanic)}"
            at_machine(someone, sent[mechanic], now, machine)
            during(f"machine {machine}", now, minutes, "waits for mechanic")
            if event.what == "repaired":
                states[f"machine {machine}"][now:] = after_repair[event.repair.machine][now:]

    for step, name in enumerate(factory.steps):
        room = factory.waiting_places(name)
        counts = zip(on_paper[step], on_the_way[step], taken[step], strict=True)
        states[f"area {step}"] = [
            f"{paper} {coming} {'true' if room is not None and there >= room else 'false'}"
            for paper, coming, there in counts
        ]
    return states


def _when_a_blocked_bike_got_its_place(simulation: Simulation) -> dict[tuple[str, str], int]:
    """Order and machine -> the minute, of the bikes that found no place before their next step."""
    since: dict[tuple[str, str], int] = {}
    blocked = set()
    for event in simulation.log():
        if isinstance(event, BlockedEvent):
            key = event.order, event.machine
            if event.what == "blocked":
                blocked.add(key)
            elif key in blocked:
                since.setdefault(key, event.minute)
    return since
