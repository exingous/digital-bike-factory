"""What the website should show at each minute of a run, worked out from Python's log."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import zip_longest
from typing import Any

from bikefactory.factory import Factory, Machine
from bikefactory.money import EVERY_DAY, Reason, cents
from bikefactory.orders import MINUTES_PER_DAY, Order, bikes_in_a_row, open_minutes, parse_time
from bikefactory.results import Visit, visits
from bikefactory.rules import Rule, RuleName, method_called
from bikefactory.runs import Run
from bikefactory.simulator import (
    BlockedEvent,
    BreakdownEvent,
    CallEvent,
    ConversionEvent,
    Event,
    ExpressEvent,
    JobEvent,
    RepairEvent,
    RideEvent,
    Simulation,
    WaitEvent,
)


@dataclass(frozen=True)
class Played:
    """A week, played by one method in Python."""

    name: str
    run: Run
    orders: list[Order]  # each bike as an order of its own, as Rust gets them
    simulation: Simulation
    journeys: list[list[Visit]]  # of each order


def play(run: Run, name: RuleName, rule: Rule | None = None) -> Played:
    """`rule`: another one of this kind, like a network from before its training was over."""
    orders = bikes_in_a_row(run.days)
    simulation = run.start()
    simulation.play(rule or method_called(name, run.factory).rule)
    own: dict[str, list[Event]] = {order.id: [] for order in orders}  # quicker than the whole log
    # Who and what comes to the next job of each machine: each of its bikes has to know that.
    comes_to: dict[str, list[Event]] = {}
    for event in simulation.log():
        match event:
            case JobEvent(what="choice" | "helps" | "goes in too", trio=about):
                if event.what == "choice":
                    comes_to[about.machine] = []
                comes_to[about.machine].append(event)
            case JobEvent(what="start", trio=about):
                own[about.order] += [*comes_to[about.machine], event]
            case JobEvent(trio=about) | RideEvent(ride=about):
                own[about.order].append(event)
            case BlockedEvent():
                own[event.order].append(event)
    journeys = [visits(order, own[order.id], simulation.factory) for order in orders]
    return Played(name, run, orders, simulation, journeys)


def numbers_at(this: Played, moments: list[tuple[int, int]]) -> list[dict[str, int]]:
    """What the page should count between each morning and this minute of the same day."""
    finished = this.simulation.finished()
    numbers = []
    ordered = [order for order in this.orders if order.id in finished]
    for morning, now in moments:
        here_today = [o for o in ordered if (finished[o.id] or now + 1) >= morning]
        late = [o for o in here_today if o.deadline < min(now, finished[o.id] or now)]
        done = [end for end in finished.values() if end and morning <= end <= now]
        waits = {  # the orders with a bike that nobody has started
            order.id.rpartition("-")[0] or order.id
            for order, journey in zip(this.orders, this.journeys, strict=True)
            if order.id in finished
            and order.release <= now
            and not (journey and journey[0].start <= now)
        }
        numbers.append({"late": len(late), "finished": len(done), "onPaper": len(waits)})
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

    # Wages and rent stop with the last bike, but not before the end of the last day with orders.
    last_day = max(number for number, day in enumerate(this.run.days, start=1) if day.orders)
    ends = [now if end is None else end for end in finished.values()]
    paid_until = min(now, max(last_day * MINUTES_PER_DAY, *ends))
    a_day = {entry.reason: entry.cents for entry in reversed(entries)}  # the first one is whole
    for entry in entries:
        end = None if entry.order is None else finished[entry.order]
        if entry.reason in EVERY_DAY:  # grows from the opening until the closing
            passed = min(max(paid_until - entry.minute, 0), open_each_day)
            totals[entry.reason] -= _nearest(-a_day[entry.reason] * passed, open_each_day)
        elif entry.reason == "materials":  # with the sale
            totals[entry.reason] += entry.cents if end is not None and end <= now else 0
        elif entry.reason != "late":
            totals[entry.reason] += entry.cents if entry.minute <= now else 0
    percent = money.late_order_costs_percent
    for order in this.orders:  # what its delay costs until now, each working day that has begun
        if order.id not in finished:
            continue  # it was never ordered
        end = finished[order.id]
        late = open_until(now if end is None else min(end, now)) - open_until(order.deadline)
        more = money.rush_order_pays_percent_more if order.rush else 0
        price = _nearest(cents(money.bikes[order.model].price) * (100 + more), 100)
        days = -(-max(late, 0) // open_each_day)
        penalty = _nearest(price * percent.each_day * days, 100)
        totals["late"] -= min(penalty, _nearest(price * percent.at_most, 100))
    return totals


def energy_of_steps(this: Played) -> Counter[str]:
    """In cents, each at the step that the job was for."""
    step_of = {
        (event.minute, event.trio.machine): event.trio.step
        for event in this.simulation.log()
        if isinstance(event, JobEvent) and event.what in ("end", "pause")
    }
    cents = Counter[str]()
    for entry in this.simulation.entries() or ():
        if entry.reason == "energy" and entry.machine:
            cents[step_of[entry.minute, entry.machine]] += entry.cents
    return cents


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
            is_over = states[person][minute] == "home" or states[person][minute].endswith("late")
            overtime = ", late" if is_over else ""
            states[person][minute] = f"at {machine}{overtime}"

    # The bikes, and with them the workers, the carts and the machines that don't break.
    states |= {f"machine {n}": ["idle"] * minutes for n in machines.values()}
    states |= {f"cart {n}": ["empty"] * minutes for n in range(factory.carts.number)}  # type: ignore[union-attr]
    on_paper, on_the_way, taken = ([[0] * minutes for _ in factory.steps] for _ in range(3))
    kept = _when_a_blocked_bike_got_its_place(simulation)
    paint_jobs: list[tuple[Visit, str]] = []
    riding: dict[tuple[int, int, int], list[str]] = {}  # together, from a large machine
    for number, (order, journey) in enumerate(zip(orders, journeys, strict=True)):
        bike = f"order {number}"
        states[bike] = [""] * minutes
        if order.id not in finished:
            continue  # it was never ordered, so it is never seen
        first = factory.steps.index(next(iter(factory.models[order.model].minutes)))
        for minute in range(order.release, journey[0].start if journey else minutes):
            on_paper[first][minute] += 1
        painted = minutes
        for visit, following in zip_longest(journey, journey[1:]):
            machine = machines[visit.machine]
            left = minutes if visit.left is None else visit.left
            during(f"machine {machine}", visit.start, visit.end, "works")
            during(f"machine {machine}", visit.end, left, "blocked")
            for name in (visit.worker, *visit.helpers):
                worker = f"worker {list(factory.workers).index(name)}"
                at_machine(worker, visit.start, visit.end, machine)
            during(bike, visit.start, left, f"on {machine}")
            if factory.paint_change.step in (visit.step, *visit.also):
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
                riding.setdefault((ride.cart - 1, ride.fetches, there), []).append(str(number))
                place_since = kept.get((order.id, visit.machine, ride.next_step), visit.end)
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

    for (cart, fetches, there), bikes in riding.items():
        during(f"cart {cart}", fetches, there, " ".join(bikes))

    colour_in: dict[str, str] = {}
    # All bikes of one job have its colour.
    one_each = {(visit.start, visit.machine): (visit, colour) for visit, colour in paint_jobs}
    for visit, colour in sorted(one_each.values(), key=lambda job: job[0].start):
        ready = visit.start + visit.paint_change_minutes
        if visit.paint_change_minutes:
            change = f"{colour_in[visit.machine]} to {colour}"
            during(f"machine {machines[visit.machine]}", visit.start, min(ready, visit.end), change)
        if not visit.broke or visit.end > ready:
            colour_in[visit.machine] = colour

    # A machine that breaks goes on with what it would do now as soon as it is repaired.
    after_repair: dict[str, list[str]] = {}
    unconverted: dict[str, list[str]] = {}  # the same for one that breaks during its conversion
    sent: dict[str, int] = {}
    for event in log:
        now = event.minute
        if isinstance(event, BreakdownEvent):
            machine = machines[event.breakdown.machine]
            after_repair[event.breakdown.machine] = states[f"machine {machine}"].copy()
            during(f"machine {machine}", now, minutes, "waits for mechanic")
            part_arrives = now + event.breakdown.wait_for_part_minutes
            during(f"machine {machine}", now, part_arrives, "waits for part")
        elif isinstance(event, ExpressEvent):
            if event.what == "express part":  # a van brings it sooner
                machine = machines[event.part.machine]
                during(f"machine {machine}", event.part.arrives, minutes, "waits for mechanic")
        elif isinstance(event, RepairEvent):
            machine = machines[event.repair.machine]
            mechanic = event.repair.mechanic
            if event.what in ("sent", "came in"):
                sent[mechanic] = now
                during(f"machine {machine}", now, minutes, "in repair")
                continue
            if event.what == "stays":  # after the shift: nothing changes until it is repaired
                continue
            someone = f"mechanic {list(factory.mechanics).index(mechanic)}"
            at_machine(someone, sent[mechanic], now, machine)
            during(f"machine {machine}", now, minutes, "waits for mechanic")
            if event.what == "repaired":
                states[f"machine {machine}"][now:] = after_repair[event.repair.machine][now:]
        elif isinstance(event, ConversionEvent):
            assert factory.conversions
            name, mechanic = event.conversion.machine, event.conversion.mechanic
            if event.what == "converting":
                sent[mechanic] = now
                ends = now + factory.conversions.minutes
                unconverted[name] = states[f"machine {machines[name]}"].copy()
                during(f"machine {machines[name]}", now, ends, "in conversion")
                continue
            someone = f"mechanic {list(factory.mechanics).index(mechanic)}"
            at_machine(someone, sent[mechanic], now, machines[name])
            if event.what == "not converted":  # it broke
                after_repair[name] = unconverted[name]

    for step, name in enumerate(factory.steps):
        # As many places for each machine of the step, and for one that takes several bikes, so many
        # times that.
        of_one = factory.waiting_places_per_machine.get(name)
        seats = sum(machine.bikes for machine in factory.machines if name in machine.steps)
        room = None if of_one is None else of_one * seats
        counts = zip(on_paper[step], on_the_way[step], taken[step], strict=True)
        states[f"area {step}"] = [
            f"{paper} {coming} {'true' if room is not None and there >= room else 'false'}"
            for paper, coming, there in counts
        ]
    return states


def _when_a_blocked_bike_got_its_place(
    simulation: Simulation,
) -> dict[tuple[str, str, str], int]:
    """Order, machine and next step -> the minute, of the bikes that found no place there. A bike
    can come back to a machine that was converted meanwhile."""
    since: dict[tuple[str, str, str], int] = {}
    blocked = set()
    for event in simulation.log():
        if isinstance(event, BlockedEvent):
            key = event.order, event.machine, event.next_step
            if event.what == "blocked":
                blocked.add(key)
            elif key in blocked:
                since.setdefault(key, event.minute)
    return since


def why_at_each_minute(this: Played, happened: dict[str, list[str]]) -> dict[str, list[str]]:
    """Machine, by its place in the factory file -> why it does what it does at each minute, as far
    as anybody could know it then."""
    factory, log = this.run.factory, this.simulation.log()
    minutes = len(this.run.days) * MINUTES_PER_DAY
    steps = list(factory.steps)
    machines = {machine.id: n for n, machine in enumerate(factory.machines)}
    step_of = [[steps.index(machine.step)] * minutes for machine in factory.machines]
    shifts = {
        name: [parse_time(time, factory.opens) for time in (shift.start, shift.end)]
        for name, shift in factory.shifts.items()
    }

    # What a machine knows of its own, minute by minute. The last thing that is written is true.
    planned: list[list[str]] = [[""] * minutes for _ in machines]
    stuck: list[list[str]] = [[""] * minutes for _ in machines]
    before = [[-1] * minutes for _ in machines]  # the step without a place for its bike
    broken: list[list[str]] = [[""] * minutes for _ in machines]
    comes: list[list[int | None]] = [[None] * minutes for _ in steps]  # the next cart with a bike
    # The bikes that can't leave each machine: do they wait for a cart, since when, their number and
    # their next step.
    since: list[dict[str, tuple[bool, int, int, int]]] = [{} for _ in machines]
    number_of = {order.id: number for number, order in enumerate(this.orders)}
    came_in: set[tuple[str, int]] = (
        set()
    )  # mechanic and day: then there is no rest left to stay too
    # Who waits on purpose, at each minute.
    waiters: dict[bool, list[set[str]]] = {
        is_worker: [set() for _ in range(minutes)] for is_worker in (True, False)
    }
    stay = factory.mechanic_stays if factory.mechanics_can_stay else None
    for event in log:
        now = event.minute
        match event:
            case JobEvent(what="start", trio=trio):
                until = now + trio.planned_minutes + trio.paint_change_minutes
                planned[machines[trio.machine]][now:] = [f"until {until}"] * (minutes - now)
            case WaitEvent():
                change = set.add if event.what == "waits" else set.discard
                for they_wait in waiters[event.is_worker][now:]:
                    change(they_wait, event.person)
            case BlockedEvent(what=what):
                machine, step = machines[event.machine], steps.index(event.next_step)
                _, start, *_ = since[machine].pop(event.order, (True, now, 0, 0))
                if what != "moved on":
                    number = number_of[event.order]
                    since[machine][event.order] = (what != "blocked", start, number, step)
                # One without a place says more than one that waits for a cart, then the earliest.
                for_cart, start, _, step = min(since[machine].values(), default=(True, 0, 0, -1))
                waits = f"since {start}, waitsFor {'cart' if for_cart else 'room'}"
                text = f"blocked, {waits}, nextStep {step}" if since[machine] else ""
                stuck[machine][now:] = [text] * (minutes - now)
                before[machine][now:] = [-1 if for_cart else step] * (minutes - now)
            case RideEvent(ride=ride):
                row = comes[steps.index(ride.next_step)]
                for minute in range(now, min(ride.arrives, minutes)):
                    row[minute] = min(row[minute] or ride.arrives, ride.arrives)
            case BreakdownEvent(breakdown=down):
                arrives = now + down.wait_for_part_minutes
                row_of = broken[machines[down.machine]]
                row_of[now:] = ["waits for mechanic"] * (minutes - now)
                for minute in range(now, min(arrives, minutes)):
                    row_of[minute] = f"waits for part, until {arrives}"
            case ExpressEvent(what="express part", part=part):
                row_of = broken[machines[part.machine]]
                row_of[now:] = ["waits for mechanic"] * (minutes - now)
                for minute in range(now, min(part.arrives, minutes)):
                    row_of[minute] = f"waits for part, until {part.arrives}"
            case CallEvent(what="called in", call=call):
                text = f"waits for mechanic, comesAt {call.arrives}"
                broken[machines[call.machine]][now:] = [text] * (minutes - now)
            case RepairEvent(repair=repair):
                row_of = broken[machines[repair.machine]]
                if event.what == "came in":  # and does this one repair, whatever the shifts are
                    came_in.add((repair.mechanic, now // MINUTES_PER_DAY))
                    text = f"in repair, until {now + repair.minutes_left}, isDone true"
                elif event.what == "sent":
                    morning = now // MINUTES_PER_DAY * MINUTES_PER_DAY
                    goes_home = morning + shifts[factory.mechanics[repair.mechanic].shift][1]
                    ends = now + repair.minutes_left
                    after = ends - goes_home
                    is_done = "true" if after <= 0 else "false"
                    text = f"in repair, until {min(ends, goes_home)}, isDone {is_done}"
                    can_stay = stay and (repair.mechanic, now // MINUTES_PER_DAY) not in came_in
                    last_closing = minutes - MINUTES_PER_DAY + open_minutes(factory)
                    if can_stay and stay and 0 < after <= 60 * stay.at_most_hours:
                        # It is asked then, except when nobody will use the machine any more.
                        text += ", mayStay true" * (goes_home < last_closing)
                elif event.what == "stays":
                    ends = now + repair.minutes_left
                    after = repair.minutes_left
                    text = f"in repair, until {ends}, isDone true, minutesAfterShift {after}"
                else:
                    text = "" if event.what == "repaired" else "waits for mechanic"
                row_of[now:] = [text] * (minutes - now)
            case ConversionEvent(conversion=conversion):
                assert factory.conversions
                machine = machines[conversion.machine]
                lost = event.what == "not converted"
                step = steps.index(conversion.old_step if lost else conversion.new_step)
                step_of[machine][now:] = [step] * (minutes - now)
                if event.what == "converting":
                    ends = now + factory.conversions.minutes
                    text = f"in conversion, until {ends}"
                    planned[machine][now:ends] = [text] * (ends - now)

    waiting = [[0] * minutes for _ in steps]  # bikes that could start this step
    for thing, states in happened.items():
        if not thing.startswith("order"):
            continue
        for minute, state in enumerate(states):
            if state.startswith("in "):
                waiting[int(state.split()[1])][minute] += 1
    workers = [
        (
            happened[f"worker {n}"],
            shifts[worker.shift],
            {steps.index(step) for step in worker.speed},
        )
        for n, worker in enumerate(factory.workers.values())
    ]

    def why_free(machine: Machine, step: int, minute: int) -> str:
        together = [steps.index(it) for it in machine.also] if machine.in_one_go else []
        here = [
            (states[minute], knows)
            for states, (start, end), knows in workers
            if start <= minute % MINUTES_PER_DAY < end
        ]
        if not here:
            return "closed"
        on_paper, on_the_way, _ = happened[f"area {step}"][minute].split()
        if int(on_paper) + waiting[step][minute] > 0:
            able = [state for state, knows in here if knows >= {step, *together}]
            if any(steps[step] in factory.workers[one].speed for one in waiters[True][minute]):
                return "on purpose"
            free = able.count("free")
            if 0 < free < machine.people:
                return f"too few, know {len(able)}, free {free}, needs {machine.people}"
            assert free == 0  # nobody leaves a job undone that can start (D-021)
            return f"nobody, know {len(able)}"
        cart = comes[step][minute]
        return f"no bike, onTheWay {on_the_way}" + ("" if cart is None else f", comes {cart}")

    def chain(step: int, minute: int) -> list[int]:
        """The steps that a jam before this one goes through."""
        found = {step}
        for machine, own in enumerate(step_of):
            farther = before[machine][minute]
            if own[minute] == step and farther >= 0 and not broken[machine][minute]:
                found |= set(chain(farther, minute))
        return sorted(found)

    reasons: dict[str, list[str]] = {}
    for machine, step_at in enumerate(step_of):
        reasons[f"why {machine}"] = []
        for minute, state in enumerate(happened[f"machine {machine}"]):
            if state == "waits for mechanic" and "comesAt" in broken[machine][minute]:
                reason = broken[machine][minute]
            elif state == "waits for mechanic" and waiters[False][minute]:
                reason = state + ", waits true"
            elif state == "waits for mechanic":
                they = [happened[f"mechanic {n}"][minute] for n in range(len(factory.mechanics))]
                on_shift = [it.split()[1] for it in they if it.startswith("at") and "," not in it]
                stay_at = [it.split()[1].strip(",") for it in they if it.endswith(", late")]
                reason = state + "".join(f", busyAt {n}" for n in on_shift)
                if not on_shift:
                    reason += "".join(f", lastAt {n}" for n in stay_at)
            elif broken[machine][minute]:
                reason = broken[machine][minute]
            elif state == "blocked":
                reason = stuck[machine][minute]
                if before[machine][minute] >= 0:
                    steps_of_jam = chain(before[machine][minute], minute)
                    reason += f", chain {' '.join(map(str, steps_of_jam))}"
            elif state == "idle":
                reason = why_free(factory.machines[machine], step_at[minute], minute)
            elif state == "in conversion":
                reason = planned[machine][minute]
            else:
                colour = " to " in state
                reason = f"{'changes colour' if colour else 'works'}, {planned[machine][minute]}"
            reasons[f"why {machine}"].append(reason)
    return reasons


def late_orders_at(
    this: Played, log: Sequence[Event], happened: dict[str, list[str]], now: int
) -> list[tuple[int, Fraction]]:
    """Of each step: the late orders that wait for it, in its area or on a machine because the area
    is full, and what one more working day costs for them, in cents."""
    factory = this.run.factory
    money = factory.money
    assert money is not None
    percent = money.late_order_costs_percent
    open_each_day = open_minutes(factory)
    blocked: dict[str, str] = {}
    for event in log:
        if event.minute <= now and isinstance(event, BlockedEvent):
            blocked[event.order] = event.next_step if event.what == "blocked" else ""
    found = [(0, Fraction(0)) for _ in factory.steps]
    for number, order in enumerate(this.orders):
        state = happened[f"order {number}"][now]
        if "late" not in state:
            continue
        if state.startswith("in "):
            step = int(state.split()[1])
        elif state.startswith("on ") and blocked.get(order.id):
            step = list(factory.steps).index(blocked[order.id])
        else:
            continue
        nights = now // MINUTES_PER_DAY - order.deadline // MINUTES_PER_DAY
        late = now - order.deadline - nights * (MINUTES_PER_DAY - open_each_day)
        days = -(-late // open_each_day)  # each one that has begun
        price = Fraction(cents(money.bikes[order.model].price))
        if order.rush:
            price *= Fraction(100 + money.rush_order_pays_percent_more, 100)
        a_day = price * percent.each_day / 100 if days * percent.each_day < percent.at_most else 0
        orders, cost = found[step]
        found[step] = (orders + 1, cost + a_day)
    return found


def route_at(
    factory: Factory, order: Order, journey: Sequence[Visit], now: int
) -> list[dict[str, Any]]:
    """Each step of the factory, and what this order did there until now."""
    machines = [machine.id for machine in factory.machines]
    steps = list(factory.steps)
    needed = [n for n, step in enumerate(steps) if step in factory.models[order.model].minutes]
    route: list[dict[str, Any]] = [
        {"step": n, "is": "to come" if n in needed else "skipped"} for n in range(len(steps))
    ]
    if order.release > now:
        return route
    route[needed[0]] = {"step": needed[0], "is": "waits", "since": order.release}
    for visit in journey:
        if visit.start > now:
            break
        step, machine = steps.index(visit.step), machines.index(visit.machine)
        in_one_go = [step, *map(steps.index, visit.also)]
        if visit.end > now:
            work = {"is": "in work", "machine": machine, "since": visit.start}
            for one in in_one_go:
                route[one] = {"step": one, **work}
        elif visit.broke:
            for one in in_one_go:
                route[one] = {"step": one, "is": "to come"}
            route[step] = {"step": step, "is": "waits", "since": visit.end}
        else:
            done = {"machine": machine, "from": visit.start, "until": visit.end}
            for one in in_one_go:
                route[one] = {"step": one, "is": "done", **done}
            following = [n for n in needed if n > in_one_go[-1]]
            if not following:
                break
            route[following[0]] = {"step": following[0], "is": "on its way", "since": visit.end}
            if visit.ride is not None and visit.ride.arrives <= now:
                arrived = {"is": "waits", "since": visit.ride.arrives}
                route[following[0]] = {"step": following[0], **arrived}
    return route
