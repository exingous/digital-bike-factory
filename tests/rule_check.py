"""Checks a finished run against the rules of the floor (D-021 to D-023, D-025, D-030, D-035,
D-048, D-051).

Independent of the simulator: it reads only what was asked and offered at each choice, the log, the
factory, the orders, the variation and the breakdowns, and works everything out again, slowly:
also the metres, from the drawing.
It replays the log minute by minute, so `Replay` always holds what the lines before say.
"""

import copy
import math
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction

from bikefactory.factory import Factory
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
    OrderEvent,
    Repair,
    RepairEvent,
    Ride,
    RideEvent,
    Trio,
    Variation,
)

DAY = 24 * 60

# What the simulator said at one choice: the minute, and what could start.
Offer = tuple[int, Sequence[Trio] | Sequence[Repair] | Sequence[Conversion]]
# An order that it asked about: the minute, its name, and whether it was accepted.
Answer = tuple[int, str, bool]
# Help that it asked about for a machine that broke, a part by van or a mechanic from home: the
# minute, what was offered, and whether it was paid for.
Help = tuple[int, ExpressPart | Call, bool]


def check_run(
    factory: Factory,
    days: list[Day],
    variation: Variation,
    breakdowns: Sequence[Breakdown],
    offers: list[Offer],
    answers: list[Answer],
    help_offered: list[Help],
    log: list[Event],
    finished: Mapping[str, int | None],
) -> "Replay":
    """Fails at the first minute that breaks a rule."""
    replay = Replay(factory, days, variation, breakdowns)
    offers_left, answers_left, help_left = iter(offers), iter(answers), iter(help_offered)
    # Every minute when something may have become possible.
    minutes = {event.minute for event in log} | {b.minute for b in breakdowns}
    minutes |= {b.minute + b.wait_for_part_minutes for b in breakdowns}
    minutes |= {help.arrives for _, help, _ in help_offered}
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
            if log[position].what in ("refused", "choice", "sent", "converting"):
                break
            if isinstance(log[position], ExpressEvent | CallEvent):
                break
            happened.append(log[position])
            position += 1
        expected = list(replay.without_a_choice(minute))
        assert Counter(happened) == Counter(expected), f"expected {expected}, got {happened}"
        for help in replay.help_for_the_broken(minute):  # before all other choices
            asked_at, offered, paid = next(help_left)
            assert (asked_at, offered) == (minute, help)
            said = log[position]
            assert said.minute == minute
            if isinstance(help, ExpressPart):
                assert isinstance(said, ExpressEvent) and said.part == help
                assert said.what == ("express part" if paid else "usual part")
            else:
                assert isinstance(said, CallEvent) and said.call == help
                assert said.what == ("called in" if paid else "not called in")
            if paid:
                replay.gets_help(help)
            position += 1
        for order in replay.to_answer(minute):
            asked_at, name, accepted = next(answers_left)
            assert (asked_at, name) == (minute, order), "asked too late, or not in order of arrival"
            if not accepted:
                replay.refuse(minute, order)
                assert log[position] == OrderEvent(minute, "refused", order)
                position += 1
        while True:
            if replay.is_time_to_convert(minute):  # after the repairs, before each job
                now, options = next(offers_left)
                assert now == minute, f"minute {minute}: asked about conversions at {now}"
                conversions = [option for option in options if isinstance(option, Conversion)]
                replay.check_conversions(minute, conversions)
                begins = log[position] if position < len(log) else None
                if isinstance(begins, ConversionEvent) and begins.minute == minute:
                    assert begins.what == "converting" and begins.options == len(options)
                    assert begins.conversion in options, f"was not offered: {begins}"
                    replay.convert(minute, begins.conversion)
                    position += 1  # else all machines were left as they are
            if position == len(log) or log[position].minute > minute:
                break
            event = log[position]
            now, options = next(offers_left)
            assert now == minute, f"the clock said {now}: {event}"
            if isinstance(event, RepairEvent):
                assert event.what == "sent", f"after a choice of the same minute: {event}"
                replay.check_repairs(minute, [o for o in options if isinstance(o, Repair)])
                assert event.repair in options, f"was not offered: {event}"
                replay.repairs[event.repair.machine] = (event.repair, minute)
                position += 1
            else:  # a choice, the start of what was chosen, who gets the free place, and its cart
                assert isinstance(event, JobEvent) and event.what == "choice", event
                assert not replay.possible_repairs(minute), f"the mechanic comes first: {event}"
                replay.check_trios(minute, [o for o in options if isinstance(o, Trio)])
                assert event.trio in options, f"was not offered: {event}"
                follows: list[Event] = [JobEvent(minute, "start", event.trio, None)]
                follows += replay.start(minute, event.trio)
                follows += replay.send_carts(minute)
                position += 1
                assert log[position : position + len(follows)] == follows
                position += len(follows)
            assert event.options == len(options), f"{len(options)} were offered: {event}"
        replay.check_room(minute)
        # D-021: never wait while a job or a repair could start.
        assert not replay.possible_repairs(minute), f"minute {minute}: a mechanic is idle"
        assert not replay.possible_trios(minute), f"minute {minute}: a job could still start"
    assert position == len(log)
    assert next(offers_left, None) is None, "a choice is missing in the log"
    assert next(answers_left, None) is None, "it asked about an order that nobody can refuse"
    assert next(help_left, None) is None, "it asked about help that wins nothing"
    assert not replay.jobs, "a started job was not finished"
    assert not replay.on_the_way, "the carts stopped before every bike with a place was there"
    assert finished == replay.finished
    return replay


@dataclass
class Job:
    trio: Trio
    work_starts: int  # after the change of colour
    end: int
    colour_before: str | None
    from_paper: bool  # its first job: until then the order took no place anywhere


@dataclass
class Cart:
    where: str  # a sign of the map
    ride: Ride | None = None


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
    ) -> None:
        self.factory = factory
        self.variation = variation
        self.breakdowns = breakdowns
        midnight = parse_time("24:00", factory.opens)
        self.last_midnight = (len(days) - 1) * DAY + midnight
        last_with_orders = max(
            (n for n, day in enumerate(days) if day.orders), default=len(days) - 1
        )
        self.orders_end = last_with_orders * DAY + midnight
        self.orders: dict[str, Order] = {}
        for n, day in enumerate(days):
            for order in day.orders:
                name = order.id if len(days) == 1 else f"day {n + 1} {order.id}"
                times = {"release": order.release + n * DAY, "deadline": order.deadline + n * DAY}
                self.orders[name] = order.model_copy(update=times)
        self.steps_left = {
            name: [s for s in factory.steps if s in factory.models[order.model].minutes]
            for name, order in self.orders.items()
        }
        # Orders of the same minute arrive in the order of the file.
        by_arrival = sorted(self.orders, key=lambda name: self.orders[name].release)
        self.arrival = {name: place for place, name in enumerate(by_arrival)}
        self.places = {
            step: per_machine * sum(machine.step == step for machine in factory.machines)
            for step, per_machine in factory.waiting_places_per_machine.items()
        }
        self.waiting: set[str] = set()  # the orders that stand before the first of their steps_left
        self.put_aside: set[str] = set()  # those of them whose machine broke
        self.blocked: dict[str, tuple[int, str]] = {}  # order -> since when, on which machine
        # With carts (D-035): the orders that have a place before the first of their steps_left, but
        # are not there yet. Then those of them that are still on their machine or its exit spot.
        self.on_the_way: set[str] = set()
        self.behind_the_spot: dict[str, str] = {}  # machine -> order
        self.on_the_spot: dict[str, tuple[int, str]] = {}  # machine -> since when, order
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
        self.jobs: dict[str, Job] = {}  # by order
        self.rests: dict[str, tuple[int, str]] = {}  # paused order -> minutes left, for whom
        self.broken: dict[str, Broken] = {}  # by machine
        self.broke_now: list[str] = []
        self.asked_now = False  # about a van, in this minute
        # Machine -> the repair going on and its start, which is still to come for a mechanic who
        # was called and is on the way.
        self.repairs: dict[str, tuple[Repair, int]] = {}
        self.until_done: set[str] = set()  # of them, those whose mechanic stays or was called in
        # Mechanic -> each time that he worked outside the shift, from when to when.
        self.extra_work: dict[str, list[tuple[int, int]]] = {name: [] for name in factory.mechanics}
        self.conversions: dict[str, tuple[Conversion, int]] = {}  # going on: machine -> its end
        self.may_convert = False  # is somebody still to be asked?
        self.asked_since = 0
        self.colours: dict[str, str | None] = {}  # machine -> the last colour painted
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

    # Machines that can be converted (D-048).

    def ask_about_conversions(self, minute: int) -> None:
        self.may_convert = self.factory.machines_can_be_converted
        self.asked_since = minute

    def misses_a_machine(self, minute: int) -> list[str]:
        """The steps with fewer machines than in the factory file. One that stays broken for long
        counts as gone."""
        rules = self.factory.conversions
        assert rules
        there = Counter(
            step
            for machine, step in self.step_of.items()
            if self.works_again_in(minute, machine) < rules.missed_after_hours * 60
        )
        usual = Counter(machine.step for machine in self.factory.machines)
        return [step for step in self.factory.steps if there[step] < usual[step]]

    def works_again_in(self, minute: int, machine: str) -> int:
        """In so many minutes that the factory is open: until midnight, whoever is there."""
        if machine in self.conversions:
            return self.conversions[machine][1] - minute
        if machine not in self.broken:
            return 0
        left = self.broken[machine].minutes_left
        if machine in self.repairs:
            repair, start = self.repairs[machine]
            done = start + left
            left = min(left, done - minute)
            goes_home = self.end_of_shift(repair.mechanic, start)
            # Everybody knows in the evening who will stay at midnight. That part doesn't count.
            is_late = goes_home % DAY == parse_time("24:00", self.factory.opens)
            stays = is_late and self.may_stay(repair.mechanic, goes_home, done)
            if stays or machine in self.until_done:
                self.seen["it is known that a repair will end in the night"] += done > goes_home
                left = self.open_minutes(minute, done)
        return left + self.open_minutes(minute, self.broken[machine].part_arrives)

    # Mechanics who stay after the shift to end a repair (D-051).

    def may_stay(self, mechanic: str, goes_home: int, done: int) -> bool:
        """Is it short enough, and over when his next shift begins?"""
        rules = self.factory.mechanic_stays
        if not rules or not rules.allowed:
            return False
        if done - goes_home > 60 * rules.at_most_hours:
            self.seen["too much is missing to stay"] += 1
            return False
        shift = self.factory.mechanics[mechanic].shift
        is_back = any(self.is_present(shift, minute) for minute in range(goes_home, done))
        self.seen["the next shift begins before he could be done"] += is_back
        if is_back:
            return False
        if self.factory.mechanics_can_be_called_in and not self.has_rest(mechanic, goes_home, done):
            self.seen["he goes home to get his rest"] += 1
            return False
        return True

    def stays(self, minute: int, mechanic: str, left: int) -> bool:
        if not self.may_stay(mechanic, minute, minute + left):
            return False
        if minute + left > self.last_midnight:
            self.seen["nobody stays when the run is over"] += 1
            return False
        free = sum(
            self.is_present(other.shift, minute) and name not in self.mechanics_at_work()
            for name, other in self.factory.mechanics.items()
        )
        waiting = sum(
            machine not in self.repairs and broken.part_arrives <= minute
            for machine, broken in self.broken.items()
        )
        # If he leaves, one more waits. Nobody is paid to stay if there are enough for them all.
        enough = free >= waiting + 1
        self.seen["he goes home, another one goes on with it"] += enough
        self.seen["he goes home, enough others for all that waits"] += enough and waiting > 0
        self.seen["he stays, because another repair waits"] += free > 0 and not enough
        self.seen["he stays, because nobody is free to go on"] += free == 0
        return not enough

    def open_minutes(self, start: int, end: int) -> int:
        closes = parse_time("24:00", self.factory.opens)
        return sum(minute % DAY < closes for minute in range(start, end))

    def can_give(self, step: str) -> list[str]:
        """The free machines of a step, if another one stays there that works: not a broken one, nor
        one that is still being converted."""
        all_there = [machine for machine, its in self.step_of.items() if its == step]
        that_work = [m for m in all_there if m not in self.broken and m not in self.conversions]
        free = [machine for machine in that_work if machine not in self.busy()]
        if len(that_work) > 1:
            return free
        is_converted = any(machine in self.conversions for machine in all_there)
        self.seen["last machine stays while another is converted"] += bool(free) and is_converted
        return []

    def possible_conversions(self, minute: int) -> dict[str, dict[str, list[str]]]:
        """For each step that misses a machine: which ones of each other step could become one."""
        rules = self.factory.conversions
        assert rules
        possible = {}
        for step in self.misses_a_machine(minute):
            family = next((family for family in rules.families if step in family), ())
            from_steps = {old: self.can_give(old) for old in family if old != step}
            if any(from_steps.values()):
                possible[step] = {old: free for old, free in from_steps.items() if free}
        return possible

    def mechanics_with_time_to_convert(self, minute: int) -> set[str]:
        assert self.factory.conversions
        return {
            name
            for name, mechanic in self.factory.mechanics.items()
            if name not in self.mechanics_at_work() and self.is_present(mechanic.shift, minute)
            if minute + self.factory.conversions.minutes <= self.end_of_shift(name, minute)
        }

    def is_time_to_convert(self, minute: int) -> bool:
        """Once each morning and after each breakdown, as soon as something is possible."""
        if not self.may_convert or self.possible_repairs(minute) or minute >= self.last_midnight:
            return False
        self.may_convert = bool(self.misses_a_machine(minute))
        possible = self.may_convert and self.possible_conversions(minute)
        return bool(possible and self.mechanics_with_time_to_convert(minute))

    def busy_without_one(self, minute: int, step: str) -> float:
        """The work to come at a step, against what its machines but one can do in 12 hours."""
        work = 0.0
        for order, steps in self.steps_left.items():
            if step not in steps or self.orders[order].release > minute:
                continue
            if step == steps[0] and order in self.jobs:
                trio = self.jobs[order].trio  # somebody is at it: the rest, if all goes as planned
                planned_end = self.jobs[order].work_starts + trio.planned_minutes
                speed = self.factory.workers[trio.worker].speed[step]
                work += max(planned_end - minute, 0) * speed
                continue
            if step == steps[0] and order in self.rests:
                left, worker = self.rests[order]
                work += left * self.factory.workers[worker].speed[step]
            else:
                model = self.factory.models[self.orders[order].model]
                work += self.orders[order].quantity * model.minutes[step]
        can_do = -720
        for machine, its in self.step_of.items():
            if its == step:
                can_do += max(720 - self.works_again_in(minute, machine), 0)
        return work / max(can_do, 720 / 4)  # at least a quarter of a machine

    def check_conversions(self, minute: int, conversions: Sequence[Conversion]) -> None:
        """One for each step that misses a machine, from the step that is less busy after it."""
        rules = self.factory.conversions
        assert rules
        possible = self.possible_conversions(minute)
        assert [conversion.new_step for conversion in conversions] == list(possible)
        for conversion in conversions:
            assert conversion.mechanic in self.mechanics_with_time_to_convert(minute), conversion
            from_steps = possible[conversion.new_step]
            assert conversion.machine in from_steps[conversion.old_step], conversion
            busy = {step: self.busy_without_one(minute, step) for step in from_steps}
            assert busy[conversion.old_step] <= min(busy.values()) + 1e-9, (conversion, busy)
            self.seen["conversion from the step that is less busy"] += len(set(busy.values())) > 1
            self.seen["another family has a step that is less busy"] += any(
                conversion.new_step not in family
                and self.can_give(step)
                and self.busy_without_one(minute, step) < min(busy.values())
                for family in rules.families
                for step in family
            )
        self.seen["conversion for one step or another"] += len(conversions) > 1
        self.seen["conversion possible only later"] += minute > self.asked_since
        self.may_convert = False

    def convert(self, minute: int, conversion: Conversion) -> None:
        assert self.factory.conversions
        machine = conversion.machine
        self.conversions[machine] = (conversion, minute + self.factory.conversions.minutes)
        self.step_of[machine] = conversion.new_step
        usual = {machine.id: machine.step for machine in self.factory.machines}
        self.seen["machine converted"] += 1
        self.seen["machine converted back"] += usual[machine] == conversion.new_step

    # Help for a machine that broke, for money: a part by van, or a mechanic from home (D-051).

    def help_for_the_broken(self, minute: int) -> Iterator[ExpressPart | Call]:
        """For the machines that broke now, one after the other: the answer about the first one can
        change what there is to ask about the second one."""
        if minute >= self.last_midnight:
            return
        for machine in self.broke_now:
            part_is_missing = self.broken[machine].part_arrives > minute
            find = self.part_by_van if part_is_missing else self.mechanic_from_home
            help = find(minute, machine)
            if help:
                self.seen["help offered for a second machine in a minute"] += self.asked_now
                self.asked_now = True
                yield help

    def gets_help(self, help: ExpressPart | Call) -> None:
        broken = self.broken[help.machine]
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
        usual = {machine.id: machine.step for machine in self.factory.machines}
        by_van = minute + 60 * rules.there_after_hours
        by_mail = self.broken[machine].part_arrives
        wins = self.open_minutes(by_van, min(by_mail, self.orders_end))
        step = self.step_of[machine]
        wins_enough = wins >= 60 * rules.least_hours_won
        is_missed = self.is_missed(minute, machine, by_van)
        self.seen["van wins too little"] += is_missed and not wins_enough
        until_the_end = self.open_minutes(by_van, min(by_mail, self.last_midnight))
        self.seen["van wins hours, but only after the last orders"] += (
            is_missed and wins < 60 * rules.least_hours_won <= until_the_end
        )
        self.seen["van not needed, the others do the work"] += wins_enough and not is_missed
        if not wins_enough or not is_missed:
            return None
        self.seen["van needed because another one is out too"] += self.could_be_spared(machine)
        self.seen["van for a converted machine"] += step != usual[machine]
        self.seen["van comes while the factory is closed"] += (
            self.open_minutes(by_van, by_van + 1) == 0
        )
        return ExpressPart(machine, by_van, by_mail)

    def is_missed(self, minute: int, machine: str, help_arrives: int) -> bool:
        """The others of its step that work by then can't do the usual work of a day."""
        _, works_again = self.if_nothing_else_happens(minute)
        help_out = [
            other
            for other in self.others(machine)
            # Help that comes at night only counts from the morning on, and so does its repair.
            if self.open_minutes(help_arrives, works_again.get(other, minute)) == 0
        ]
        self.seen["another one is out for longer than its repair takes"] += any(
            self.works_again_in(minute, other) <= self.open_minutes(minute, help_arrives)
            for other in set(self.others(machine)) - set(help_out)
        )
        return self.usual_work(self.step_of[machine]) > len(help_out) * self.open_minutes(0, DAY)

    def could_be_spared(self, machine: str) -> bool:
        """If none of the others were out."""
        they_can = len(self.others(machine)) * self.open_minutes(0, DAY)
        return self.usual_work(self.step_of[machine]) <= they_can

    def others(self, machine: str) -> list[str]:
        step = self.step_of[machine]
        return [name for name, its in self.step_of.items() if its == step and name != machine]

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
        wins = self.open_minutes(arrives + repair, min(ours + repair, self.orders_end))
        if wins < 60 * rules.least_hours_won:
            self.seen["nobody called: our own one is free"] += ours == minute
            self.seen["nobody called: it wins too little"] += ours > minute
            self.seen["nobody called: it only wins hours after the last orders"] += (
                self.open_minutes(arrives, ours) >= 60 * rules.least_hours_won
            )
            return None
        if not self.is_missed(minute, machine, arrives):
            self.seen["nobody called: the others do the work"] += 1
            return None
        self.seen["call: because another one is out too"] += self.could_be_spared(machine)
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
        again. Nothing else breaks and nobody helps. Whoever is free takes the shortest repair."""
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
            for _ in later.end_shifts_of_mechanics(minute):
                pass  # whoever goes home or stays: `later` knows it now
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

    def usual_work(self, step: str) -> float:
        """Base minutes that a day brings to it, with as many bikes of each model."""
        models = self.factory.models.values()
        minutes = sum(model.minutes.get(step, 0) for model in models)
        return self.factory.orders_per_day * minutes / len(models)

    # Orders that can be refused (D-048).

    def to_answer(self, minute: int) -> list[str]:
        """The orders that arrive now. After the last closing nobody answers any more."""
        if not self.factory.orders_can_be_refused or minute >= self.last_midnight:
            return []
        return [name for name in self.arrival if self.orders[name].release == minute]

    def refuse(self, minute: int, order: str) -> None:
        self.steps_left[order] = []  # nobody works on it, and it is never finished
        self.seen["order refused"] += 1
        self.seen["order refused while nobody is there"] += not self.somebody_is_here(minute)

    # What happens without a choice.

    def without_a_choice(self, minute: int) -> Iterator[Event]:
        """Jobs and repairs that end now come before a breakdown of the same minute. Carts that
        arrive come first, and they leave again last."""
        if minute % DAY == 0:
            self.ask_about_conversions(minute)
        yield from self.move_carts(minute)
        ended = {}
        for order, job in list(self.jobs.items()):
            if job.end == minute:
                del self.jobs[order]
                self.steps_left[order].pop(0)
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
                still_blocked |= machine in self.behind_the_spot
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
        self.broke_now, self.asked_now = [], False
        for breakdown in self.breakdowns:
            if breakdown.minute == minute and breakdown.machine not in self.broken:
                self.broke_now.append(breakdown.machine)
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
                self.ask_about_conversions(minute)
                yield from self.pause(minute, breakdown.machine)
        yield from self.send_carts(minute)

    def end_shifts_of_mechanics(self, minute: int) -> Iterator[Event]:
        for machine in self.step_of:
            if machine not in self.repairs or machine in self.until_done:
                continue
            repair, start = self.repairs[machine]
            if minute != self.end_of_shift(repair.mechanic, start):
                continue
            left = repair.minutes_left - (minute - start)
            if self.stays(minute, repair.mechanic, left):
                self.until_done.add(machine)
                self.extra_work[repair.mechanic].append((minute, minute + left))
                yield RepairEvent(minute, "stays", replace(repair, minutes_left=left), None)
            else:
                del self.repairs[machine]
                self.broken[machine].minutes_left = left
                self.seen["repair stops at the end of a shift"] += 1
                yield RepairEvent(minute, "stopped", replace(repair, minutes_left=left), None)

    def pause(self, minute: int, machine: str) -> Iterator[Event]:
        for order, job in list(self.jobs.items()):
            if job.trio.machine == machine:
                del self.jobs[order]
                if minute > job.work_starts:
                    self.seen["job paused again"] += order in self.rests
                    self.rests[order] = (job.end - minute, job.trio.worker)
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
            if self.is_full(step):
                stuck.add(order)
                self.blocked[order] = (minute, ended[order])
                yield BlockedEvent(minute, "blocked", order, ended[order], step)
            elif not self.carts:
                self.waiting.add(order)
            else:
                yield from self.set_off(minute, order, ended[order], was_stuck=False)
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
        if machine in self.on_the_spot:
            assert machine not in self.behind_the_spot, f"minute {minute}: two bikes on {machine}"
            self.behind_the_spot[machine] = order
            self.seen["exit spot taken"] += 1
            self.seen["place before the spot is empty"] += was_stuck
            yield BlockedEvent(minute, "spot taken", order, machine, step)
        else:
            self.on_the_spot[machine] = (minute, order)
            if was_stuck:
                yield BlockedEvent(minute, "moved on", order, machine, step)

    def send_carts(self, minute: int) -> Iterator[Event]:
        """The nearest idle cart to each bike, the nearest bike to each cart."""
        fetched = {cart.ride.order for cart in self.carts if cart.ride}
        while True:
            pairs = [
                # Of equal ones: the longest wait, the order of arrival, the order of the carts.
                (
                    self.metres[cart.where][self.sign_of[machine]],
                    since,
                    self.arrival[order],
                    number,
                    machine,
                )
                for number, cart in enumerate(self.carts)
                if cart.ride is None
                for machine, (since, order) in self.on_the_spot.items()
                if order not in fetched
            ]
            if not pairs:
                return
            empty, since, _, number, machine = min(pairs)
            for name, place in {"wait": 1, "arrival": 2, "cart": 3}.items():
                self.seen[f"cart sent by {name}"] += any(
                    pair[:place] == min(pairs)[:place] and pair[place] != min(pairs)[place]
                    for pair in pairs
                )
            order = self.on_the_spot[machine][1]
            step = self.steps_left[order][0]
            loaded = self.metres[self.sign_of[machine]][self.area_of[step]]
            fetches, arrives = (
                minute + math.ceil(Fraction(way, self.pace)) for way in (empty, empty + loaded)
            )
            assert minute < fetches <= arrives
            ride = Ride(order, number + 1, machine, step, empty, loaded, fetches, arrives)
            self.carts[number].ride = ride
            fetched.add(order)
            self.seen["cart sent after closing"] += not self.somebody_is_here(minute)
            self.seen["cart sent after the last closing"] += minute >= self.last_midnight
            yield RideEvent(minute, "cart sent", ride)

    def move_carts(self, minute: int) -> Iterator[Event]:
        for cart in self.carts:
            ride = cart.ride
            if ride and ride.fetches == minute:
                _, order = self.on_the_spot.pop(ride.machine)
                assert order == ride.order
                self.seen["bike fetched from a broken machine"] += ride.machine in self.broken
                ends_now = any(
                    job.trio.machine == ride.machine and job.end == minute
                    for job in self.jobs.values()
                )
                self.seen["spot is emptied as the next job ends"] += ends_now
                if ride.machine in self.behind_the_spot:
                    behind = self.behind_the_spot.pop(ride.machine)
                    self.on_the_way.discard(behind)
                    yield from self.set_off(minute, behind, ride.machine, was_stuck=True)
            if ride and ride.arrives == minute:
                self.on_the_way.remove(ride.order)
                self.waiting.add(ride.order)
                cart.where, cart.ride = self.area_of[ride.next_step], None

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
        in_a_job = {n for job in self.jobs.values() for n in (job.trio.worker, job.trio.machine)}
        in_the_way = {machine for _, machine in self.blocked.values()} | set(self.behind_the_spot)
        return in_a_job | set(self.broken) | in_the_way | set(self.conversions)

    def possible_trios(self, minute: int) -> set[tuple[str, str, str | None]]:
        """Each order that can go on, with each worker and each last colour of a machine."""
        busy = self.busy()
        workers = [
            (name, worker.speed)
            for name, worker in self.factory.workers.items()
            if name not in busy and self.is_present(worker.shift, minute)
        ]
        machines = {
            (step, self.colours.get(machine))
            for machine, step in self.step_of.items()
            if machine not in busy
        }
        return {
            (order, worker, colour)
            for order, steps in self.steps_left.items()
            if steps and order not in self.jobs and order not in self.blocked
            if order not in self.on_the_way
            if self.orders[order].release <= minute
            for step, colour in machines
            if step == steps[0]
            for worker, speed in workers
            if step in speed
        }

    def check_trios(self, minute: int, trios: list[Trio]) -> None:
        """Exactly the trios that are possible, each one once and with the right minutes."""
        offered = [(trio.order, trio.worker, self.colours.get(trio.machine)) for trio in trios]
        assert len(offered) == len(set(offered)), f"minute {minute}: a trio is offered twice"
        # Released, not in work, a worker who is there, free and able, a free machine that works.
        possible = self.possible_trios(minute)
        assert set(offered) == possible, f"minute {minute}: {set(offered) ^ possible}"
        busy = self.busy()
        for trio in trios:
            assert trio.machine not in busy, f"minute {minute}: busy or broken machine: {trio}"
            assert trio.step == self.step_of[trio.machine] == self.steps_left[trio.order][0], trio
            planned, cost = self.planned_minutes(trio), self.colour_minutes(trio)
            assert trio.planned_minutes == planned, f"{planned} minutes expected: {trio}"
            assert trio.paint_change_minutes == cost, f"{cost} for the colour expected: {trio}"

    def planned_minutes(self, trio: Trio) -> int:
        if trio.order in self.rests:  # the rest, at the speed of the new worker
            left, before = self.rests[trio.order]
            old, new = (
                Fraction(str(self.factory.workers[worker].speed[trio.step]))
                for worker in (before, trio.worker)
            )
            return math.ceil(left * old / new)
        order = self.orders[trio.order]
        # One bike rounded up, then times the quantity (D-009, D-010). The speed's decimal text,
        # not its binary float: 21 / 0.7 must be 30, not 30.000...04.
        speed = Fraction(str(self.factory.workers[trio.worker].speed[trio.step]))
        minutes = self.factory.models[order.model].minutes[trio.step]
        return order.quantity * math.ceil(minutes / speed)

    def colour_minutes(self, trio: Trio) -> int:
        last, next = self.colours.get(trio.machine), self.orders[trio.order].colour
        changes = None not in (last, next) and last != next
        return self.factory.paint_change.minutes if changes else 0

    def start(self, minute: int, trio: Trio) -> Iterator[Event]:
        """Its place gets free, and somebody may take it at once."""
        colour = self.orders[trio.order].colour
        real = trio.planned_minutes
        if trio.order not in self.rests:
            percent = self.variation[trio.order][trio.step]
            real = max((real * percent + 50) // 100, 1)
        work_starts = minute + trio.paint_change_minutes
        before = self.colours.get(trio.machine)
        from_paper = trio.order not in self.waiting
        self.jobs[trio.order] = Job(trio, work_starts, work_starts + real, before, from_paper)
        if trio.step == self.factory.paint_change.step and colour is not None:
            self.colours[trio.machine] = colour
        self.waiting.discard(trio.order)
        self.put_aside.discard(trio.order)
        yield from self.give_free_places(minute, trio.step)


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
