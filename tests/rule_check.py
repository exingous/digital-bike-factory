"""Checks a finished run against the rules of the floor (D-021 to D-023, D-025, D-030, D-035,
D-048, D-051, D-063), and against those of waiting on purpose.

Independent of the simulator: it reads only what was asked and offered at each choice, the log, the
factory, the orders, the variation and the breakdowns, and works everything out again, slowly:
also the metres, from the drawing.
It replays the log minute by minute, so `Replay` always holds what the lines before say.
"""

import copy
import math
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import NamedTuple

from bikefactory.factory import Factory, Machine
from bikefactory.orders import Day, Order, parse_time
from bikefactory.simulator import (
    BlockedEvent,
    Breakdown,
    BreakdownEvent,
    Call,
    CallEvent,
    Conversion,
    ConversionEvent,
    Event,
    ExpressEvent,
    ExpressPart,
    JobEvent,
    Repair,
    RepairEvent,
    Ride,
    RideEvent,
    Trio,
    Variation,
    WaitEvent,
)

DAY = 24 * 60

# What the simulator said at one choice: the minute, and what could start.
Offer = tuple[int, Sequence[Trio] | Sequence[Repair] | Sequence[Conversion]]
# Help that it asked about for a broken machine, a part by van, a mechanic from home, or one who
# stays for this repair: the minute, what was offered, and whether it was paid for.
Help = tuple[int, ExpressPart | Call | Repair, bool]


def check_run(
    factory: Factory,
    days: list[Day],
    variation: Variation,
    breakdowns: Sequence[Breakdown],
    offers: list[Offer],
    help_offered: list[Help],
    log: list[Event],
    finished: Mapping[str, int | None],
) -> "Replay":
    """Fails at the first minute that breaks a rule."""
    replay = Replay(factory, days, variation, breakdowns, iter(help_offered))
    waits = [event for event in log if isinstance(event, WaitEvent)]
    log = [event for event in log if not isinstance(event, WaitEvent)]
    offers_left = iter(offers)
    # Every minute when something may have become possible.
    minutes = {event.minute for event in log} | {b.minute for b in breakdowns}
    minutes |= {b.minute + b.wait_for_part_minutes for b in breakdowns}
    minutes |= {help.arrives for _, help, _ in help_offered if not isinstance(help, Repair)}
    minutes |= {order.release for order in replay.orders.values()}
    # `without_a_choice` checks these two, for each ride.
    rides = [event.ride for event in log if isinstance(event, RideEvent)]
    minutes |= {ride.fetches for ride in rides} | {ride.arrives for ride in rides}
    for shift in factory.shifts.values():
        for clock in (shift.start, shift.end):
            minutes |= {parse_time(clock, factory.opens) + n * DAY for n in range(len(days))}
    assert [event.minute for event in log] == sorted(event.minute for event in log)
    position = 0
    for minute in sorted(minutes):
        # What nobody chooses comes first.
        happened: list[Event] = []
        while position < len(log) and log[position].minute == minute:
            if log[position].what in ("choice", "sent", "converting"):
                break
            if isinstance(log[position], ExpressEvent | CallEvent):
                break
            happened.append(log[position])
            position += 1
        if replay.asks_again(minute):
            replay.no_more = set()
        expected = list(replay.without_a_choice(minute))
        assert Counter(happened) == Counter(expected), f"expected {expected}, got {happened}"
        position += replay.check_help(minute, log[position:])  # before all other choices
        while True:
            position += replay.check_help(minute, log[position:])  # again as soon as one is busy
            if replay.is_time_to_convert(minute):  # before the repairs and the jobs
                now, options = next(offers_left)
                assert now == minute, f"minute {minute}: asked about conversions at {now}"
                conversions = [option for option in options if isinstance(option, Conversion)]
                replay.check_conversions(minute, conversions)
                begins = log[position] if position < len(log) else None
                if isinstance(begins, ConversionEvent) and begins.minute == minute:
                    assert begins.what == "converting" and begins.options == len(options)
                    assert begins.conversion in options, f"was not offered: {begins}"
                    replay.convert(minute, begins.conversion)
                    position += 1
                else:
                    # All machines were left as they are.
                    kinds = {replay.kind(*one) for one in replay.possible_conversions(minute)}
                    replay.not_wanted |= kinds
                continue
            is_more = position < len(log) and log[position].minute == minute
            if replay.says_no(minute, log[position] if is_more else None):
                replay.wait(minute, *next(offers_left))
                continue
            if not is_more:
                break
            event = log[position]
            now, options = next(offers_left)
            assert now == minute, f"the clock said {now}: {event}"
            if isinstance(event, RepairEvent):
                assert event.what == "sent", f"after a choice of the same minute: {event}"
                replay.check_repairs(minute, [o for o in options if isinstance(o, Repair)])
                assert event.repair in options, f"was not offered: {event}"
                replay.repairs[event.repair.machine] = (event.repair, minute)
                replay.looked_at.clear()
                replay.wait_no_more(minute, {event.repair.mechanic})
                position += 1
            else:  # a choice, the start of what was chosen, who gets the free place, and its cart
                assert isinstance(event, JobEvent) and event.what == "choice", event
                mechanics_wait = "repairs" in replay.no_more
                assert mechanics_wait or not replay.possible_repairs(minute), (
                    f"the mechanic comes first: {event}"
                )
                replay.check_trios(minute, [o for o in options if isinstance(o, Trio)])
                assert event.trio in options, f"was not offered: {event}"
                position += 1
                people, bikes = [event.trio.worker], [event.trio.order]
                # At a large machine, who and what comes to the job before it starts.
                while added := replay.can_be_added(minute, event.trio, people, bikes):
                    now, offered = next(offers_left)
                    assert (now, offered) == (minute, added), f"minute {minute}: {added}, {offered}"
                    asks_for_people = len(people) < replay.machines[event.trio.machine].people
                    what = "helps" if asks_for_people else "goes in too"
                    comes = log[position] if position < len(log) else None
                    if not isinstance(comes, JobEvent) or comes.what != what:
                        assert not asks_for_people, f"too few people: {event}"
                        replay.seen["started with room for a bike that was there"] += 1
                        break
                    assert comes.minute == minute and comes.trio in added, comes
                    assert comes.options == len(added), comes
                    if asks_for_people:
                        people.append(comes.trio.worker)
                    else:
                        bikes.append(comes.trio.order)
                    position += 1
                replay.wait_no_more(minute, set(people))
                follows = replay.start(minute, event.trio, people, bikes)
                follows += replay.send_carts(minute)
                assert log[position : position + len(follows)] == follows
                position += len(follows)
            assert event.options == len(options), f"{len(options)} were offered: {event}"
        replay.check_room(minute)
        # D-021: never wait while a job or a repair could start, but for a no since the last change.
        if "repairs" not in replay.no_more:
            assert not replay.possible_repairs(minute), f"minute {minute}: a mechanic is idle"
            replay.wait_no_more(minute, set(factory.mechanics))
        if "jobs" not in replay.no_more:
            assert not replay.possible_trios(minute), f"minute {minute}: a job could still start"
            replay.wait_no_more(minute, set(factory.workers))
    assert position == len(log)
    wrong = (Counter(waits) - Counter(replay.waits)) + (Counter(replay.waits) - Counter(waits))
    assert not wrong, f"only in one of the two: {min(wrong, key=lambda event: event.minute)}"
    assert next(offers_left, None) is None, "a choice is missing in the log"
    assert next(replay.help_left, None) is None, "it asked about help that is not possible"
    assert not replay.jobs, "a started job was not finished"
    assert not replay.on_the_way, "the carts stopped before every bike with a place was there"
    assert finished == replay.finished
    return replay


@dataclass
class Job:
    """What is done to one bike. Those of several bikes on one machine only differ by the order."""

    trio: Trio
    people: list[str]
    steps: int  # so many of its steps_left are done with it
    work_starts: int  # after the change of colour
    end: int
    minutes: int  # that it would take with this bike alone
    colour_before: str | None
    from_paper: bool  # its first job: until then the order took no place anywhere


class Rest(NamedTuple):
    """What is left of a job that was stopped. All of it can be seen."""

    minutes: int  # for him, at that machine
    slowest: str
    machine: str | None  # None: an ordinary one, it doesn't matter which
    share: Fraction  # of the whole job
    steps: list[str]  # that the job was about


@dataclass
class Cart:
    where: str  # a sign of the map
    ride: Ride | None = None
    orders: list[str] = field(default_factory=list)  # all that are on it, that of the ride first


@dataclass
class Broken:
    breakdown: Breakdown
    minutes_left: int
    part_arrives: int


class Replay:
    def __init__(
        self,
        factory: Factory,
        days: list[Day],
        variation: Variation,
        breakdowns: Sequence[Breakdown],
        help_offered: Iterator[Help],
    ) -> None:
        self.factory = factory
        self.help_left = help_offered
        self.variation = variation
        self.breakdowns = breakdowns
        midnight = parse_time("24:00", factory.opens)
        self.last_midnight = (len(days) - 1) * DAY + midnight
        last_with_orders = max(
            (n for n, day in enumerate(days) if day.orders), default=len(days) - 1
        )
        self.orders_end = last_with_orders * DAY + midnight
        self.orders: dict[str, Order] = {}  # each bike goes its own way (D-061)
        for n, day in enumerate(days):
            for order in day.orders:
                name = order.id if len(days) == 1 else f"day {n + 1} {order.id}"
                times = {"release": order.release + n * DAY, "deadline": order.deadline + n * DAY}
                bike = order.model_copy(update=times | {"quantity": 1})
                alone = order.quantity == 1
                for place in range(1, order.quantity + 1):
                    self.orders[name if alone else f"{name}-{place}"] = bike
        self.steps_left = {
            name: [s for s in factory.steps if s in factory.models[order.model].minutes]
            for name, order in self.orders.items()
        }
        # Orders of the same minute arrive in the order of the file.
        by_arrival = sorted(self.orders, key=lambda name: self.orders[name].release)
        self.arrival = {name: place for place, name in enumerate(by_arrival)}
        self.machines = {machine.id: machine for machine in factory.machines}
        self.places = {
            step: per_machine
            * sum(it.bikes for it in factory.machines if step in (it.step, *it.also))
            for step, per_machine in factory.waiting_places_per_machine.items()
        }
        self.waiting: set[str] = set()  # the orders that stand before the first of their steps_left
        self.put_aside: set[str] = set()  # those of them whose machine broke
        self.blocked: dict[str, tuple[int, str]] = {}  # order -> since when, on which machine
        # With carts (D-035): the orders that have a place before the first of their steps_left, but
        # are not there yet. Then those of them that are still on their machine or its exit spot.
        self.on_the_way: set[str] = set()
        self.behind_the_spot: dict[str, str] = {}  # order -> machine
        self.on_the_spot: dict[str, tuple[int, str]] = {}  # order -> since when, beside which one
        self.carts: list[Cart] = []
        if factory.carts and factory.map:
            self.carts = [Cart("IN") for _ in range(factory.carts.number)]
            self.pace = factory.map.metres_per_minute
            self.metres = metres_between(factory)
            self.area_of = {step: sign.lower() for sign, step in factory.map.signs.items()}
            number = Counter[str]()
            self.sign_of: dict[str, str] = {}
            for machine in factory.machines:
                number[machine.step] += 1
                letter = self.area_of[machine.step].upper()
                self.sign_of[machine.id] = f"{letter}{number[machine.step]}"
        self.step_of = {machine.id: machine.step for machine in factory.machines}
        self.large = {it.id for it in factory.machines if it != Machine(id=it.id, step=it.step)}
        self.jobs: dict[str, Job] = {}  # by order
        self.rests: dict[str, Rest] = {}  # paused order -> what is left of its job
        self.broken: dict[str, Broken] = {}  # by machine
        self.ours_comes: dict[tuple[int, str], int] = {}  # what was said in a minute for a machine
        self.looked_at: set[str] = set()  # of them, those that were asked about: see `next_help`
        # Machine -> the repair going on and its start, which is still to come for a mechanic who
        # was called and is on the way.
        self.repairs: dict[str, tuple[Repair, int]] = {}
        self.until_done: set[str] = set()  # of them, those whose mechanic stays or was called in
        # Mechanic -> each time that he worked outside the shift, from when to when.
        self.extra_work: dict[str, list[tuple[int, int]]] = {name: [] for name in factory.mechanics}
        self.conversions: dict[str, tuple[Conversion, int]] = {}  # going on: machine -> its end
        self.not_wanted: set[tuple[str, str, str]] = set()  # kinds of conversions
        self.colours: dict[str, str | None] = {}  # machine -> the last colour painted
        self.no_more: set[str] = set()  # "jobs" and "repairs", since the last change
        self.wait_now: set[str] = set()  # the people who wait on purpose
        self.waits: list[WaitEvent] = []
        self.finished: dict[str, int | None] = dict.fromkeys(self.orders)
        self.seen: Counter[str] = Counter()  # rare situations, to know that they were met

    def is_present(self, shift_name: str, minute: int) -> bool:
        """At the same hours every day of the run, and never after the last midnight."""
        shift, opens = self.factory.shifts[shift_name], self.factory.opens
        hours = range(parse_time(shift.start, opens), parse_time(shift.end, opens))
        return minute < self.last_midnight and minute % DAY in hours

    def end_of_shift(self, mechanic: str, minute: int) -> int:
        """When the shift that is going on at `minute` ends. One until 24:00 ends at midnight,
        even if the next one starts right then, at 00:00."""
        shift, opens = (
            self.factory.shifts[self.factory.mechanics[mechanic].shift],
            self.factory.opens,
        )
        return minute // DAY * DAY + parse_time(shift.end, opens)

    # Waiting on purpose.

    def asks_again(self, minute: int) -> bool:
        """Has anything changed, for anybody?"""
        shift_of = {name: it.shift for name, it in self.factory.workers.items()}
        shift_of |= {name: it.shift for name, it in self.factory.mechanics.items()}
        rides = [cart.ride for cart in self.carts if cart.ride]
        return (
            self.something_changes(minute)
            or any(job.end == minute for job in self.jobs.values())
            or any(order.release == minute for order in self.orders.values())
            or any(breakdown.minute == minute for breakdown in self.breakdowns)
            or any(minute in (ride.fetches, ride.arrives) for ride in rides)
            or any(minute % DAY == self.hours(shift).start for shift in shift_of.values())
            # And whoever waited is not there any more.
            or any(minute % DAY == self.hours(shift_of[one]).stop for one in self.wait_now)
        )

    def says_no(self, minute: int, event: Event | None) -> bool:
        """Something could start, and this event is not about it."""
        if not self.factory.people_may_wait:
            return False
        if "repairs" not in self.no_more and self.possible_repairs(minute):
            return not isinstance(event, RepairEvent)
        return event is None and "jobs" not in self.no_more and bool(self.possible_trios(minute))

    def wait(self, minute: int, now: int, options: Sequence[Trio | Repair | Conversion]) -> None:
        assert now == minute, f"minute {minute}: asked at {now}"
        if trios := [option for option in options if isinstance(option, Trio)]:
            self.check_trios(minute, trios)
            self.no_more.add("jobs")
            could, all_of_them = {trio.worker for trio in trios}, set(self.factory.workers)
        else:
            self.check_repairs(minute, [it for it in options if isinstance(it, Repair)])
            self.no_more.add("repairs")
            all_of_them = set(self.factory.mechanics)
            could = {
                name
                for name in all_of_them - self.mechanics_at_work()
                if self.is_present(self.factory.mechanics[name].shift, minute)
            }
            self.seen["a mechanic waits, and is asked about jobs"] += bool(
                self.possible_trios(minute)
            )
        self.seen["waits on, after a change"] += bool(could & self.wait_now)
        self.wait_no_more(minute, all_of_them - could)
        for person in could - self.wait_now:
            self.waits.append(WaitEvent(minute, "waits", person, bool(trios)))
        self.wait_now |= could

    def wait_no_more(self, minute: int, people: set[str]) -> None:
        for person in people & self.wait_now:
            is_worker = person in self.factory.workers
            self.waits.append(WaitEvent(minute, "waits no more", person, is_worker))
            self.seen["waited in vain"] += minute >= self.last_midnight
        self.wait_now -= people

    # What money can do for a broken machine (D-051).

    def is_paid(self, minute: int, help: ExpressPart | Call | Repair) -> bool:
        """The simulator must have asked about it now."""
        asked_at, offered, paid = next(self.help_left)
        assert (asked_at, offered) == (minute, help)
        return paid

    def may_stay(self, mechanic: str, goes_home: int, done: int) -> bool:
        """Is it short enough, and over when his next shift begins?"""
        rules = self.factory.mechanic_stays
        if not rules or not rules.allowed:
            return False
        if done - goes_home > 60 * rules.at_most_hours:
            self.seen["too much is missing to stay"] += 1
            return False
        shift = self.hours(self.factory.mechanics[mechanic].shift)
        is_back = any(minute % DAY in shift for minute in range(goes_home, done))
        self.seen["the next shift begins before he could be done"] += is_back
        if is_back:
            return False
        if self.factory.mechanics_can_be_called_in and not self.has_rest(mechanic, goes_home, done):
            self.seen["he goes home to get his rest"] += 1
            return False
        return True

    def open_minutes(self, start: int, end: int) -> int:
        closes = parse_time("24:00", self.factory.opens)
        return sum(minute % DAY < closes for minute in range(start, end))

    # Machines that can be converted (D-048).

    def possible_conversions(self, minute: int) -> set[tuple[str, str, str]]:
        """Mechanic, machine and new step: every free machine, to each other step of its family. The
        mechanic must be done before the own shift ends."""
        rules = self.factory.conversions
        if not rules or not rules.allowed:
            return set()
        mechanics = {
            name
            for name, mechanic in self.factory.mechanics.items()
            if name not in self.mechanics_at_work() and self.is_present(mechanic.shift, minute)
            if minute + rules.minutes <= self.end_of_shift(name, minute)
        }
        return {
            (mechanic, machine, step)
            for mechanic in mechanics
            for machine, its in self.step_of.items()
            if machine not in self.busy() | self.large  # a large one stays what it is (D-063)
            for family in rules.families
            if its in family
            for step in family
            if step != its
        }

    def is_time_to_convert(self, minute: int) -> bool:
        """When something has changed for the mechanics or a machine has broken, or when one of
        another kind is possible than those that nobody wanted. And again after each yes."""
        possible = self.possible_conversions(minute) if minute < self.last_midnight else set()
        return any(self.kind(*one) not in self.not_wanted for one in possible)

    def kind(self, _: str, machine: str, new_step: str) -> tuple[str, str, str]:
        [made_for] = [it.step for it in self.factory.machines if it.id == machine]
        return self.step_of[machine], made_for, new_step

    def check_conversions(self, minute: int, conversions: Sequence[Conversion]) -> None:
        """Every possible one, or another one that is the same for whoever chooses."""

        def what_counts(mechanic: str, *others: str) -> tuple[object, ...]:
            shift = self.hours(self.factory.mechanics[mechanic].shift)
            return shift.stop, *self.kind(mechanic, *others)

        offered = [(one.mechanic, one.machine, one.new_step) for one in conversions]
        possible = self.possible_conversions(minute)
        assert set(offered) <= possible
        kinds = Counter(what_counts(*one) for one in offered)
        assert kinds.keys() == {what_counts(*one) for one in possible}
        assert max(kinds.values()) == 1, "the same one twice"
        self.seen["conversions of another kind, later"] += bool(self.not_wanted)
        works = Counter(
            step
            for machine, step in self.step_of.items()
            if machine not in self.broken and machine not in self.conversions
        )
        self.seen["the last machine of a step can be converted"] += any(
            works[self.step_of[machine]] == 1 for _, machine, _ in offered
        )
        self.seen["converted instead of a repair"] += bool(self.possible_repairs(minute))

    def convert(self, minute: int, conversion: Conversion) -> None:
        assert self.factory.conversions
        machine = conversion.machine
        self.wait_no_more(minute, {conversion.mechanic})
        self.conversions[machine] = (conversion, minute + self.factory.conversions.minutes)
        self.looked_at.clear()
        self.step_of[machine] = conversion.new_step
        usual = {machine.id: machine.step for machine in self.factory.machines}
        self.seen["machine converted"] += 1
        self.seen["machine converted back"] += usual[machine] == conversion.new_step

    # Help for a machine that broke, for money: a part by van, or a mechanic from home (D-051).

    def ask_again(self) -> None:
        """Something has changed for the mechanics or a machine breaks."""
        self.looked_at.clear()
        self.not_wanted.clear()

    def next_help(self, minute: int) -> ExpressPart | Call | None:
        """For the machines that nobody repairs yet, one after the other. All of them again when
        something has changed for the mechanics, and as soon as one is sent to a repair or a
        conversion or help is paid for: then the others may have to wait longer."""
        for machine, broken in self.in_order(self.broken):
            if minute >= self.last_midnight or machine in self.looked_at | self.repairs.keys():
                continue
            self.looked_at.add(machine)
            part_is_missing = broken.part_arrives > minute
            find = self.part_by_van if part_is_missing else self.mechanic_from_home
            help = find(minute, machine)
            if help:
                self.seen["help offered again, later"] += broken.breakdown.minute < minute
                if isinstance(help, Call):
                    ours = help.instead_of
                    is_later = self.ours_comes.get((minute, machine), ours) < ours
                    self.seen["call offered again at once: ours is busy now"] += is_later
                    self.ours_comes[minute, machine] = ours
                return help
        return None

    def check_help(self, minute: int, log: Sequence[Event]) -> int:
        """The questions that come now, and how many events the answers take in the log."""
        paid = 0
        while help := self.next_help(minute):
            if self.is_paid(minute, help):  # a no is not in the log
                self.gets_help(help)
                if isinstance(help, ExpressPart):
                    assert log[paid] == ExpressEvent(minute, "express part", help)
                else:
                    assert log[paid] == CallEvent(minute, "called in", help)
                paid += 1
        return paid

    def in_order(self, machines: Mapping[str, Broken]) -> list[tuple[str, Broken]]:
        """Of the factory file."""
        return [(machine, machines[machine]) for machine in self.step_of if machine in machines]

    def gets_help(self, help: ExpressPart | Call) -> None:
        broken = self.broken[help.machine]
        self.looked_at.clear()
        if isinstance(help, ExpressPart):
            broken.part_arrives = help.arrives
            self.seen["express part ordered"] += 1
            return
        breakdown = broken.breakdown
        repair = Repair(
            help.machine, help.mechanic, breakdown.size, breakdown.minute, broken.minutes_left
        )
        self.repairs[help.machine] = (repair, help.arrives)
        self.until_done.add(help.machine)
        self.extra_work[help.mechanic].append((help.arrives, help.arrives + help.repair_minutes))
        self.seen["mechanic called in"] += 1

    def part_by_van(self, minute: int, machine: str) -> ExpressPart | None:
        rules = self.factory.express_parts
        if not rules or not rules.allowed:
            return None
        by_van = minute + 60 * rules.there_after_hours
        by_mail = self.broken[machine].part_arrives
        self.seen["no van: the usual part comes as soon"] += by_mail <= by_van
        if by_mail <= by_van:
            return None
        usual = {machine.id: machine.step for machine in self.factory.machines}
        self.seen["van for a converted machine"] += self.step_of[machine] != usual[machine]
        self.seen["van comes while the factory is closed"] += (
            self.open_minutes(by_van, by_van + 1) == 0
        )
        return ExpressPart(machine, by_van, by_mail)

    def mechanic_from_home(self, minute: int, machine: str) -> Call | None:
        """Whoever can be there first and be done today, if that is early enough."""
        rules = self.factory.mechanic_called_in
        if not rules or not rules.allowed:
            return None
        repair = self.broken[machine].minutes_left
        closes = minute // DAY * DAY + parse_time("24:00", self.factory.opens)
        soonest = minute + rules.there_after_minutes
        arrivals = {}
        for name in self.factory.mechanics:
            if self.is_at_work(name, minute):
                continue
            # Whoever is called before the own shift doesn't come after it.
            begins = self.hours(self.factory.mechanics[name].shift).start
            next_shift = minute + (begins - minute) % DAY
            for arrives in range(soonest, min(closes, next_shift) - repair + 1):
                if self.has_rest(name, arrives, arrives + repair):
                    arrivals[name] = arrives
                    break
            else:
                self.seen["nobody called: no rest, or not done today"] += 1
        if not arrivals:
            return None
        mechanic = min(arrivals, key=lambda name: arrivals[name])  # of equal ones, the first
        arrives = arrivals[mechanic]
        ours = self.if_nothing_else_happens(minute)[0][machine]
        self.seen["call: our own one is free"] += ours == minute
        self.seen["call: he needs to rest first"] += arrives > soonest
        self.seen["call: he worked today already"] += self.worked_today(mechanic, minute)
        self.seen["call: he comes before his shift"] += not self.worked_today(mechanic, minute)
        self.seen["call: ours only comes the next day"] += ours >= closes
        self.seen["call: while another one is on the way"] += any(
            start > minute for _, start in self.repairs.values()
        )
        return Call(machine, mechanic, arrives, ours, repair)

    def if_nothing_else_happens(self, minute: int) -> tuple[dict[str, int], dict[str, int]]:
        """For each machine that is out: when our own mechanics begin with it, and when it works
        again. Nothing else breaks and nobody helps or stays. Whoever is free takes the shortest
        repair."""
        later = copy.copy(self)  # with its own lists of all that changes from now on
        later.broken = {machine: replace(broken) for machine, broken in self.broken.items()}
        later.repairs, later.conversions = dict(self.repairs), dict(self.conversions)
        later.until_done = set(self.until_done)
        later.extra_work = {name: list(work) for name, work in self.extra_work.items()}
        later.seen = Counter()
        comes: dict[str, int] = {}
        works_again: dict[str, int] = {}
        while later.broken or later.conversions:
            for machine, (repair, start) in list(later.repairs.items()):
                if minute == start + repair.minutes_left:
                    del later.repairs[machine], later.broken[machine]
                    works_again[machine] = minute
            for machine, (_, end) in list(later.conversions.items()):
                if minute == end:
                    del later.conversions[machine]
                    works_again[machine] = minute
            for _ in later.end_shifts_of_mechanics(minute, somebody_is_asked=False):
                pass  # all of them go home: `later` knows it now
            waiting = sorted(
                (broken.minutes_left, broken.breakdown.minute, list(self.step_of).index(machine))
                for machine, broken in later.broken.items()
                if machine not in later.repairs and broken.part_arrives <= minute
            )
            for name, mechanic in self.factory.mechanics.items():
                is_free = name not in later.mechanics_at_work()
                if waiting and is_free and minute % DAY in self.hours(mechanic.shift):
                    left, since, place = waiting.pop(0)
                    machine = list(self.step_of)[place]
                    size = later.broken[machine].breakdown.size
                    later.repairs[machine] = (Repair(machine, name, size, since, left), minute)
                    comes.setdefault(machine, minute)
            minute += 1
        return comes, works_again

    def hours(self, shift_name: str) -> range:
        shift, opens = self.factory.shifts[shift_name], self.factory.opens
        return range(parse_time(shift.start, opens), parse_time(shift.end, opens))

    def is_at_work(self, mechanic: str, minute: int) -> bool:
        """On shift, or he stays, or he was called and is not done yet."""
        on_shift = minute % DAY in self.hours(self.factory.mechanics[mechanic].shift)
        return on_shift or any(end > minute for _, end in self.extra_work[mechanic])

    def worked_today(self, mechanic: str, minute: int) -> bool:
        return self.hours(self.factory.mechanics[mechanic].shift).stop <= minute % DAY

    def has_rest(self, mechanic: str, start: int, end: int) -> bool:
        """May he work from `start` to `end`, besides his shift of every day?"""
        rules = self.factory.mechanic_called_in
        assert rules
        return enough_rest(
            [*self.extra_work[mechanic], (start, end)],
            self.hours(self.factory.mechanics[mechanic].shift),
            60 * rules.hours_of_rest,
        )

    # What happens without a choice.

    def without_a_choice(self, minute: int) -> Iterator[Event]:
        """Jobs and repairs that end now come before a breakdown of the same minute. Carts that
        arrive come first, and they leave again last."""
        if self.something_changes(minute):
            self.ask_again()
        yield from self.move_carts(minute)
        ended = {}
        for order, job in list(self.jobs.items()):
            if job.end == minute:
                del self.jobs[order]
                del self.steps_left[order][: job.steps]
                self.rests.pop(order, None)
                if not self.steps_left[order]:
                    self.finished[order] = minute
                else:
                    ended[order] = job.trio.machine
                self.seen["job ends as its machine breaks"] += any(
                    (b.minute, b.machine) == (minute, job.trio.machine) for b in self.breakdowns
                )
                self.seen["job ends after 08:00 of the next day"] += minute // DAY > (
                    job.work_starts // DAY
                )
                yield JobEvent(minute, "end", job.trio, None)
        yield from self.look_for_places(minute, ended)
        for machine in self.step_of:  # one after the other, in the order of the factory file
            if machine not in self.repairs:
                continue
            repair, start = self.repairs[machine]
            if minute - start == repair.minutes_left:
                del self.repairs[machine], self.broken[machine]
                self.until_done.discard(machine)
                still_blocked = any(on == machine for _, on in self.blocked.values())
                still_blocked |= machine in self.behind_the_spot.values()
                self.seen["machine blocked again after its repair"] += still_blocked
                yield RepairEvent(minute, "repaired", replace(repair, minutes_left=0), None)
        for machine, (conversion, end) in list(self.conversions.items()):
            if end == minute:
                del self.conversions[machine]
                yield ConversionEvent(minute, "converted", conversion, None)
        yield from self.end_shifts_of_mechanics(minute)  # now it is known who is free
        for repair, start in self.repairs.values():
            if start == minute:  # the others were sent later than this
                yield RepairEvent(minute, "came in", repair, None)
        for breakdown in self.breakdowns:
            if breakdown.minute == minute and breakdown.machine not in self.broken:
                self.ask_again()
                part_arrives = minute + breakdown.wait_for_part_minutes
                self.broken[breakdown.machine] = Broken(
                    breakdown, breakdown.hands_on_minutes, part_arrives
                )
                yield BreakdownEvent(minute, "breakdown", breakdown)
                if breakdown.machine in self.conversions:
                    lost, _ = self.conversions.pop(breakdown.machine)
                    self.step_of[breakdown.machine] = lost.old_step
                    self.seen["machine breaks while it is converted"] += 1
                    yield ConversionEvent(minute, "not converted", lost, None)
                yield from self.pause(minute, breakdown.machine)
        yield from self.send_carts(minute)

    def something_changes(self, minute: int) -> bool:
        """For the mechanics, if nothing breaks: one of them comes to work, begins, is done or has
        to go home, also from waiting on purpose, or a part is there."""
        shifts = (self.hours(mechanic.shift) for mechanic in self.factory.mechanics.values())
        changes = {minute // DAY * DAY + shift.start for shift in shifts}
        changes |= {end for _, end in self.conversions.values()}
        who_wait = self.wait_now & self.factory.mechanics.keys()
        changes |= {self.end_of_shift(mechanic, minute - 1) for mechanic in who_wait}
        for machine, broken in self.broken.items():
            if machine not in self.repairs:
                changes.add(broken.part_arrives)
                continue
            repair, start = self.repairs[machine]
            changes |= {start, start + repair.minutes_left}
            if machine not in self.until_done:
                changes.add(self.end_of_shift(repair.mechanic, start))
        return minute in changes

    def end_shifts_of_mechanics(
        self, minute: int, somebody_is_asked: bool = True
    ) -> Iterator[Event]:
        for machine in self.step_of:
            if machine not in self.repairs or machine in self.until_done:
                continue
            repair, start = self.repairs[machine]
            if minute != self.end_of_shift(repair.mechanic, start):
                continue
            left = repair.minutes_left - (minute - start)
            rest = replace(repair, minutes_left=left)
            is_asked = minute < self.last_midnight and self.may_stay(
                repair.mechanic, minute, minute + left
            )
            if somebody_is_asked and is_asked and self.is_paid(minute, rest):
                self.until_done.add(machine)
                self.extra_work[repair.mechanic].append((minute, minute + left))
                self.seen["he stays"] += 1
                yield RepairEvent(minute, "stays", rest, None)
            else:
                del self.repairs[machine]
                self.broken[machine].minutes_left = left
                self.seen["repair stops at the end of a shift"] += 1
                self.seen["he could stay and goes home"] += is_asked
                yield RepairEvent(minute, "stopped", rest, None)

    def pause(self, minute: int, machine: str) -> Iterator[Event]:
        for order, job in list(self.jobs.items()):
            if job.trio.machine == machine:
                del self.jobs[order]
                self.seen["large machine breaks during a job"] += machine in self.large
                if minute > job.work_starts:
                    self.seen["job paused again"] += order in self.rests
                    # Its own minutes go by as evenly as those of the job.
                    part = Fraction(job.end - minute, job.end - job.work_starts)
                    left = math.ceil(job.minutes * part)
                    slowest = max(
                        job.people, key=lambda one: self.exact_minutes(machine, one, order)
                    )
                    self.rests[order] = Rest(
                        left,
                        slowest,
                        machine if machine in self.large else None,
                        left / self.exact_minutes(machine, slowest, order),
                        self.bike_steps(machine, order),
                    )
                else:  # nothing painted yet: as if it had never begun
                    self.seen["paused during the change of colour"] += 1
                    self.colours[machine] = job.colour_before
                if minute > job.work_starts or not job.from_paper:
                    self.waiting.add(order)
                    self.put_aside.add(order)
                    step = job.trio.step
                    over = step in self.places and self.bikes_before(step) > self.places[step]
                    self.seen["area above its places"] += over
                yield JobEvent(minute, "pause", job.trio, None)

    # Room to wait (D-030).

    def bikes_before(self, step: str) -> int:
        """There, or on their way with a place kept."""
        return sum(self.steps_left[order][0] == step for order in self.waiting | self.on_the_way)

    def is_full(self, step: str) -> bool:
        return step in self.places and self.bikes_before(step) >= self.places[step]

    def look_for_places(self, minute: int, ended: Mapping[str, str]) -> Iterator[Event]:
        """Each of these orders goes to wait for its next step, first come, first served. One that
        finds no place stays on its machine."""
        stuck = set()
        for order in sorted(ended, key=self.arrival.__getitem__):
            step = self.steps_left[order][0]
            place_of = self.factory.steps.index
            does = self.step_of[ended[order]], *self.machines[ended[order]].also
            still_does = place_of(step) <= max(map(place_of, does))
            if self.is_full(step) and still_does:  # else it could wait for itself, for ever
                self.seen["put aside by a machine that has to empty the area"] += 1
                self.put_aside.add(order)
            elif self.is_full(step):
                stuck.add(order)
                self.blocked[order] = (minute, ended[order])
                yield BlockedEvent(minute, "blocked", order, ended[order], step)
                continue
            if not self.carts:
                self.waiting.add(order)
            else:
                yield from self.set_off(minute, order, ended[order], was_stuck=False)
        # Of several bikes on one machine, did some leave it and others not?
        for left in {ended[order] for order in stuck}:
            self.seen["blocked by some of its bikes"] += any(
                on == left and order not in stuck for order, on in ended.items()
            )
        # Did it matter that they were sorted? `ended` is in the order in which the jobs started.
        for step in {self.steps_left[order][0] for order in stuck}:
            got_in = [o not in stuck for o in ended if self.steps_left[o][0] == step]
            self.seen["last place for the one that arrived first"] += got_in != sorted(
                got_in, reverse=True
            )

    def give_free_places(self, minute: int, step: str) -> Iterator[Event]:
        """To those blocked the longest; of the same minute, to the one that arrived first."""
        line = sorted(
            (since, self.arrival[order], order, machine)
            for order, (since, machine) in self.blocked.items()
            if self.steps_left[order][0] == step
        )
        for since, _, order, machine in line:
            if self.is_full(step):
                break
            del self.blocked[order]
            self.seen["two blocked since the same minute"] += (
                sum(other == since for other, *_ in line) > 1
            )
            self.seen["blocked bike leaves a broken machine"] += machine in self.broken
            if self.carts:
                yield from self.set_off(minute, order, machine, was_stuck=True)
            else:
                self.waiting.add(order)
                yield BlockedEvent(minute, "moved on", order, machine, step)

    def check_room(self, minute: int) -> None:
        for step, places in self.places.items():
            in_order = (self.waiting | self.on_the_way) - self.put_aside
            in_order = {o for o in in_order if self.steps_left[o][0] == step}
            assert len(in_order) <= places, f"minute {minute}: no room before {step}: {in_order}"

    # Carts (D-035).

    def set_off(self, minute: int, order: str, machine: str, was_stuck: bool) -> Iterator[Event]:
        """It has a place before its next step now. It waits for a cart on the exit spot of its
        machine, or on the machine if the spot is taken."""
        step = self.steps_left[order][0]
        self.on_the_way.add(order)
        beside = sum(where == machine for _, where in self.on_the_spot.values())
        if beside == self.machines[machine].bikes:
            behind = sum(where == machine for where in self.behind_the_spot.values())
            assert behind < self.machines[machine].bikes, f"minute {minute}: too many on {machine}"
            self.behind_the_spot[order] = machine
            self.seen["exit spot taken"] += 1
            self.seen["place before the spot is empty"] += was_stuck
            yield BlockedEvent(minute, "spot taken", order, machine, step)
        else:
            self.on_the_spot[order] = (minute, machine)
            if was_stuck:
                yield BlockedEvent(minute, "moved on", order, machine, step)

    def send_carts(self, minute: int) -> Iterator[Event]:
        """The nearest idle cart to each bike, the nearest bike to each cart. The others that stand
        beside the same machine for the same step ride along."""
        fetched = {order for cart in self.carts for order in cart.orders}
        while True:
            pairs = [
                # Of equal ones: the longest wait, the order of arrival, the order of the carts.
                (
                    self.metres[cart.where][self.sign_of[machine]],
                    since,
                    self.arrival[order],
                    number,
                    order,
                )
                for number, cart in enumerate(self.carts)
                if cart.ride is None
                for order, (since, machine) in self.on_the_spot.items()
                if order not in fetched
            ]
            if not pairs:
                return
            empty, since, _, number, order = min(pairs)
            for name, place in {"wait": 1, "arrival": 2, "cart": 3}.items():
                self.seen[f"cart sent by {name}"] += any(
                    pair[:place] == min(pairs)[:place] and pair[place] != min(pairs)[place]
                    for pair in pairs
                )
            machine = self.on_the_spot[order][1]
            step = self.steps_left[order][0]
            loaded = self.metres[self.sign_of[machine]][self.area_of[step]]
            fetches, arrives = (
                minute + math.ceil(Fraction(way, self.pace)) for way in (empty, empty + loaded)
            )
            assert minute < fetches <= arrives
            ride = Ride(order, number + 1, machine, step, empty, loaded, fetches, arrives)
            along = [
                other
                for other, (_, where) in self.on_the_spot.items()
                if where == machine and self.steps_left[other][0] == step
                if other != order and other not in fetched
            ]
            self.carts[number].ride = ride
            self.carts[number].orders = [order, *along]
            fetched |= {order, *along}
            self.seen["cart sent after closing"] += not self.somebody_is_here(minute)
            self.seen["cart sent after the last closing"] += minute >= self.last_midnight
            if self.large:
                self.seen["several bikes on one cart"] += bool(along)
            yield from (
                RideEvent(minute, "cart sent", replace(ride, order=one)) for one in [order, *along]
            )

    def move_carts(self, minute: int) -> Iterator[Event]:
        for cart in self.carts:
            ride = cart.ride
            if ride and ride.fetches == minute:
                for order in cart.orders:
                    assert self.on_the_spot.pop(order)[1] == ride.machine
                self.seen["bike fetched from a broken machine"] += ride.machine in self.broken
                ends_now = any(
                    job.trio.machine == ride.machine and job.end == minute
                    for job in self.jobs.values()
                )
                self.seen["spot is emptied as the next job ends"] += ends_now
                behind = [o for o, on in self.behind_the_spot.items() if on == ride.machine]
                behind.sort(key=self.arrival.__getitem__)
                for order in behind[: len(cart.orders)]:
                    del self.behind_the_spot[order]
                    self.on_the_way.discard(order)
                    yield from self.set_off(minute, order, ride.machine, was_stuck=True)
            if ride and ride.arrives == minute:
                self.on_the_way -= set(cart.orders)
                self.waiting |= set(cart.orders)
                cart.where, cart.ride, cart.orders = self.area_of[ride.next_step], None, []

    def somebody_is_here(self, minute: int) -> bool:
        return any(self.is_present(shift, minute) for shift in self.factory.shifts)

    # What can be chosen.

    def mechanics_at_work(self) -> set[str]:
        converting = {conversion.mechanic for conversion, _ in self.conversions.values()}
        return converting | {repair.mechanic for repair, _ in self.repairs.values()}

    def possible_repairs(self, minute: int) -> set[tuple[str, str]]:
        """Each machine to repair, with each hour at which a free mechanic goes home."""
        at_work = self.mechanics_at_work()
        goes_home = {
            self.factory.shifts[mechanic.shift].end
            for name, mechanic in self.factory.mechanics.items()
            if name not in at_work and self.is_present(mechanic.shift, minute)
        }
        return {
            (machine, end)
            for machine, broken in self.broken.items()
            if machine not in self.repairs and broken.part_arrives <= minute
            for end in goes_home
        }

    def check_repairs(self, minute: int, repairs: list[Repair]) -> None:
        """Exactly the repairs that are possible, each one once and with the right minutes."""
        at_work = self.mechanics_at_work()
        offered = []
        for repair in repairs:
            assert repair.mechanic not in at_work, f"minute {minute}: in two places: {repair}"
            shift = self.factory.mechanics[repair.mechanic].shift
            assert self.is_present(shift, minute), f"minute {minute}: not there: {repair}"
            offered.append((repair.machine, self.factory.shifts[shift].end))
            broken = self.broken[repair.machine]
            assert (repair.size, repair.broken_since, repair.minutes_left) == (
                broken.breakdown.size,
                broken.breakdown.minute,
                broken.minutes_left,
            ), f"minute {minute}: {broken} but {repair}"
        assert len(offered) == len(set(offered)), f"minute {minute}: a repair is offered twice"
        possible = self.possible_repairs(minute)
        assert set(offered) == possible, f"minute {minute}: {set(offered) ^ possible}"
        self.seen["choice between broken machines"] += len({machine for machine, _ in offered}) > 1

    def busy(self) -> set[str]:
        """Workers and machines in a job, and machines that are broken, blocked by a bike or being
        converted."""
        in_a_job = {n for job in self.jobs.values() for n in (*job.people, job.trio.machine)}
        in_the_way = {machine for _, machine in self.blocked.values()}
        in_the_way |= set(self.behind_the_spot.values())
        return in_a_job | set(self.broken) | in_the_way | set(self.conversions)

    def possible_trios(self, minute: int) -> set[tuple[str, str, str | None, str]]:
        """Each order that can go on, with each worker and each last colour and kind of machine. Of
        several that look the same, only the one that arrived first."""
        busy = self.busy()
        workers = [
            (name, worker.speed)
            for name, worker in self.factory.workers.items()
            if name not in busy and self.is_present(worker.shift, minute)
        ]
        machines = {
            (step, self.colours.get(machine), self.looks_of(machine)): machine
            for machine, own_step in self.step_of.items()
            if machine not in busy
            for step in (own_step, *self.machines[machine].also)
        }
        can_go_on = self.can_go_on(minute)
        # What can be seen of an order that waits -> the first one that looks like this. How long
        # its jobs will really take can't be seen.
        different: dict[str, str] = {}
        for order in can_go_on:
            looks = self.looks_of_bike(order)
            self.seen["equal bike waits"] += looks in different
            different.setdefault(looks, order)
        possible = set()
        for order in different.values():
            for (step, colour, looks), machine in machines.items():
                if step != self.steps_left[order][0]:
                    continue
                needed = self.steps_of_job(machine, step)
                able = [name for name, speed in workers if set(needed) <= speed.keys()]
                enough = len(able) >= self.machines[machine].people
                if machine in self.large:
                    self.seen["too few people for a large machine"] += bool(able) and not enough
                if enough:
                    possible |= {(order, worker, colour, looks) for worker in able}
        return possible

    def looks_of(self, machine: str) -> str:
        """All that the factory file says of it, but its name. Its steps in any order."""
        it = self.machines[machine]
        if machine not in self.large:
            return ""
        steps = {"steps": sorted((it.step, *it.also))}
        return repr(it.model_dump(exclude={"id", "step", "also"}) | steps)

    def looks_of_bike(self, order: str) -> str:
        on_paper = self.orders[order].model_dump(exclude={"id"})
        return repr((on_paper, self.steps_left[order], self.rests.get(order)))

    def can_go_on(self, minute: int) -> list[str]:
        return [
            order
            for order in self.arrival  # these are in order of arrival
            if self.steps_left[order] and order not in self.jobs and order not in self.blocked
            if order not in self.on_the_way
            if self.orders[order].release <= minute
        ]

    def check_trios(self, minute: int, trios: list[Trio]) -> None:
        """Exactly the trios that are possible, each one once and with the right minutes."""
        offered = [
            (trio.order, trio.worker, self.colours.get(trio.machine), self.looks_of(trio.machine))
            for trio in trios
        ]
        assert len(offered) == len(set(offered)), f"minute {minute}: a trio is offered twice"
        # Released, not in work, a worker who is there, free and able, a free machine that works.
        possible = self.possible_trios(minute)
        assert set(offered) == possible, f"minute {minute}: {set(offered) ^ possible}"
        busy = self.busy()
        for trio in trios:
            assert trio.machine not in busy, f"minute {minute}: busy or broken machine: {trio}"
            assert trio.step == self.steps_left[trio.order][0], trio
            assert trio.step in (self.step_of[trio.machine], *self.machines[trio.machine].also)
            planned, cost = self.planned_minutes(trio), self.colour_minutes(trio)
            assert trio.planned_minutes == planned, f"{planned} minutes expected: {trio}"
            assert trio.paint_change_minutes == cost, f"{cost} for the colour expected: {trio}"

    # Large machines (D-063).

    def steps_of_job(self, machine: str, first: str) -> list[str]:
        """All that whoever does it must know."""
        it = self.machines[machine]
        if not it.in_one_go:
            return [first]
        return [step for step in self.factory.steps if step in (it.step, *it.also)]

    def bike_steps(self, machine: str, order: str) -> list[str]:
        """What such a job does to this bike."""
        job = self.steps_of_job(machine, self.steps_left[order][0])
        return [step for step in self.steps_left[order] if step in job]

    def exact_minutes(self, machine: str, worker: str, order: str) -> Fraction:
        """Of the whole job with this bike alone, not rounded yet. The speed's decimal text counts,
        not its binary float: 21 / 0.7 must be 30, not 30.000...04. In one go his slowest step
        counts."""
        first = self.steps_left[order][0]
        job = self.steps_of_job(machine, first)
        speeds = self.factory.workers[worker].speed
        speed = min(Fraction(str(speeds[step])) for step in job[job.index(first) :])
        base = self.factory.models[self.orders[order].model].minutes
        in_all = sum(base[step] for step in self.bike_steps(machine, order))
        return (self.machines[machine].minutes or in_all) / speed

    def goes_on(self, machine: str, order: str) -> bool:
        """With what is left of a stopped job. A job about other steps begins again."""
        return order in self.rests and self.rests[order].steps == self.bike_steps(machine, order)

    def minutes_of_job(self, machine: str, people: Sequence[str], bikes: Sequence[str]) -> int:
        """The slowest of these people, with the bike that takes the longest. Rounded up (D-009)."""
        return max(
            math.ceil(
                self.exact_minutes(machine, worker, bike)
                * (self.rests[bike].share if self.goes_on(machine, bike) else 1)
            )
            for worker in people
            for bike in bikes
        )

    def colour_given(self, machine: str, order: str) -> str | None:
        """None if it isn't painted there, or if any colour will do."""
        paint = self.factory.paint_change.step
        return self.orders[order].colour if paint in self.bike_steps(machine, order) else None

    def can_be_added(
        self, minute: int, first: Trio, people: Sequence[str], bikes: Sequence[str]
    ) -> list[Trio]:
        """Who can still come to this job, until there are enough. Then which bike can go in too:
        one that waits here for the same step, for the same colour. Of equal ones the first."""
        machine = self.machines[first.machine]
        planned = self.minutes_of_job
        if len(people) < machine.people:
            taken = self.busy() | set(people)
            needed = set(self.steps_of_job(machine.id, first.step))
            return [
                replace(
                    first, worker=name, planned_minutes=planned(machine.id, [*people, name], bikes)
                )
                for name, worker in self.factory.workers.items()
                if name not in taken and self.is_present(worker.shift, minute)
                if needed <= worker.speed.keys()
            ]
        if len(bikes) == machine.bikes:
            return []
        fits: dict[str, str] = {}
        for order in self.can_go_on(minute):
            if order in bikes or self.steps_left[order][0] != first.step:
                continue
            if self.colour_given(machine.id, order) != self.colour_given(machine.id, bikes[0]):
                self.seen["another colour can't go in"] += 1
                continue
            fits.setdefault(self.looks_of_bike(order), order)
        return [
            replace(
                first, order=order, planned_minutes=planned(machine.id, people, [*bikes, order])
            )
            for order in fits.values()
        ]

    def planned_minutes(self, trio: Trio) -> int:
        return self.minutes_of_job(trio.machine, [trio.worker], [trio.order])

    def colour_minutes(self, trio: Trio) -> int:
        last = self.colours.get(trio.machine)
        next = self.colour_given(trio.machine, trio.order)
        changes = None not in (last, next) and last != next
        its_own = self.machines[trio.machine].colour_change_minutes
        return (its_own or self.factory.paint_change.minutes) if changes else 0

    def start(
        self, minute: int, first: Trio, people: Sequence[str], bikes: Sequence[str]
    ) -> list[Event]:
        """Their places get free, and somebody may take them at once."""
        machine = first.machine
        if machine in self.large:
            planned = self.minutes_of_job(machine, people, bikes)
            first = replace(first, planned_minutes=planned)
            self.look_at_large_job(minute, first, people, bikes)
        # The luck is that of the first bike that is new. The rest of a stopped job has none.
        alone = {bike: self.minutes_of_job(machine, people, [bike]) for bike in bikes}
        new = [bike for bike in bikes if not self.goes_on(machine, bike)]
        for bike in bikes:
            if rest := self.rests.get(bike):
                here = machine if machine in self.large else None
                kinds = {here, rest.machine} - {None}
                self.seen["a stopped job begins again: about other steps"] += bike in new
                self.seen["a stopped job goes on at another kind of machine"] += (
                    bike not in new and here != rest.machine and bool(kinds)
                )
                self.seen["a stopped job and a new one together"] += 0 < len(new) < len(bikes)
        for bike in new:
            percent = self.variation[new[0]][first.step]
            alone[bike] = max((alone[bike] * percent + 50) // 100, 1)
        work_starts = minute + first.paint_change_minutes
        before = self.colours.get(machine)
        happens: list[Event] = []
        for order in bikes:
            trio = replace(first, order=order)
            self.jobs[order] = Job(
                trio,
                list(people),
                len(self.bike_steps(machine, order)),
                work_starts,
                work_starts + max(alone.values()),
                alone[order],
                before,
                from_paper=order not in self.waiting,
            )
            self.waiting.discard(order)
            self.put_aside.discard(order)
            happens.append(JobEvent(minute, "start", trio, None))
        self.colours[machine] = self.colour_given(machine, first.order) or before
        return [*happens, *self.give_free_places(minute, first.step)]

    def look_at_large_job(
        self, minute: int, trio: Trio, people: Sequence[str], bikes: Sequence[str]
    ) -> None:
        machine = self.machines[trio.machine]
        steps = self.bike_steps(machine.id, trio.order)
        ends = {self.factory.shifts[self.factory.workers[one].shift].end for one in people}
        rare = {
            "several bikes in one job": len(bikes) > 1,
            "several people at one job": len(people) > 1,
            "people of two shifts at one job": len(ends) > 1,
            "several steps in one go": len(steps) > 1,
            "a later step alone at a machine for several in one go": (
                machine.in_one_go and trio.step != machine.step
            ),
            "one of several steps that are not done in one go": (
                bool(machine.also) and not machine.in_one_go
            ),
            "its own time for a change of colour": (
                trio.paint_change_minutes == machine.colour_change_minutes
            ),
        }
        self.seen.update(name for name, is_so in rare.items() if is_so)


def enough_rest(extra_work: Sequence[tuple[int, int]], shift: range, rest: int) -> bool:
    """Pieces of work with less than the rest between them are one day of work: the shift of every
    day, and what a mechanic does outside it. Such a day may have one piece outside the shift, and
    the rest must still fit into its 24 hours. All in minutes."""
    last_day = max((end for _, end in extra_work), default=0) // DAY + 2
    own = [(n * DAY + shift.start, n * DAY + shift.stop) for n in range(-2, last_day)]
    day_of_work: list[tuple[int, int]] = []
    for piece in [*sorted([*own, *extra_work]), (last_day * DAY * 2, last_day * DAY * 2)]:
        if day_of_work and piece[0] - max(end for _, end in day_of_work) >= rest:
            extra = sum(this in extra_work for this in day_of_work)
            hours = max(end for _, end in day_of_work) - day_of_work[0][0]
            if extra > 1 or (extra and hours > DAY - rest):
                return False
            day_of_work = []
        if any(piece[0] < end for _, end in day_of_work):
            return False  # in two places at once
        day_of_work.append(piece)
    return True


def follow_the_mechanics(
    factory: Factory, log: Sequence[Event]
) -> dict[str, list[tuple[int, int]]]:
    """Each mechanic through the whole log, by what it says happened, not by what should: one thing
    at a time, and outside the shift only if he stays or was called in. Returns that work."""
    at_work: dict[str, tuple[str, int]] = {}  # mechanic -> machine, since when
    on_the_way: dict[str, tuple[str, int]] = {}
    outside: dict[str, list[tuple[int, int]]] = {name: [] for name in factory.mechanics}
    until_done: set[str] = set()
    opens = factory.opens

    def shift(mechanic: str) -> range:
        hours = factory.shifts[factory.mechanics[mechanic].shift]
        return range(parse_time(hours.start, opens), parse_time(hours.end, opens))

    for event in log:
        if isinstance(event, CallEvent) and event.what == "called in":
            call = event.call
            assert call.mechanic not in at_work and call.mechanic not in on_the_way, event
            assert event.minute % DAY not in shift(call.mechanic), f"he is here: {event}"
            on_the_way[call.mechanic] = (call.machine, call.arrives)
        elif isinstance(event, RepairEvent | ConversionEvent):
            about = event.repair if isinstance(event, RepairEvent) else event.conversion
            name, here = about.mechanic, (about.machine, event.minute)
            if event.what in ("sent", "converting", "came in"):
                assert name not in at_work, f"in two places: {event}"
                assert on_the_way.pop(name, None) == (here if event.what == "came in" else None)
                assert (event.minute % DAY in shift(name)) == (event.what != "came in"), event
                at_work[name] = here
                if event.what == "came in":
                    until_done.add(name)
                continue
            machine, since = at_work[name]
            assert machine == about.machine, f"he is at {machine}: {event}"
            if event.what == "stays":
                assert event.minute % DAY == shift(name).stop % DAY, event
                at_work[name] = here
                until_done.add(name)
                continue
            del at_work[name]
            if name in until_done:
                until_done.discard(name)
                outside[name].append((since, event.minute))
            else:
                assert event.minute <= since // DAY * DAY + shift(name).stop, f"too late: {event}"
    assert not until_done and not on_the_way, "whoever stays or was called in ends the repair"
    return outside


def metres_between(factory: Factory) -> dict[str, dict[str, int]]:
    """From each sign of the map to all the others, along the aisles (D-036)."""
    assert factory.map is not None
    squares = {
        (row, column): sign
        for row, line in enumerate(factory.map.squares)
        for column, sign in enumerate(line.split())
    }

    def beside(square: tuple[int, int]) -> Iterator[tuple[int, int]]:
        row, column = square
        yield from ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1))

    metres: dict[str, dict[str, int]] = {}
    for start, sign in squares.items():
        if sign in "#.":
            continue
        # The aisles that can be reached with one more square each time, until none is new.
        metres[sign] = {sign: 0}
        reached = {square for square in beside(start) if squares.get(square) == "."}
        seen, squares_away = set(reached), 1
        while reached:
            squares_away += 1
            around = {square for aisle in reached for square in beside(aisle) if square in squares}
            for square in around:
                if squares[square] not in "#.":
                    far = squares_away * factory.map.metres_per_square
                    metres[sign].setdefault(squares[square], far)
            reached = {square for square in around - seen if squares[square] == "."}
            seen |= reached
    return metres
