"""The text of `bikefactory run`: a summary of the run, or what became of one order or one bike.

Every number comes from results.py: this module only lays out text.
"""

import math
from collections import Counter
from collections.abc import Sequence
from functools import partial
from textwrap import fill

from bikefactory.factory import Factory, Reputation
from bikefactory.money import cents
from bikefactory.orders import (
    MINUTES_PER_DAY,
    WORKING_DAYS,
    Day,
    Order,
    bikes_of,
    called,
    open_minutes,
    weeks_of_orders,
)
from bikefactory.results import (
    BikeResult,
    Downtime,
    RunNumbers,
    Visit,
    run_numbers,
    visits,
    waited_on_purpose,
)
from bikefactory.rules import (
    Rule,
    can_choose,
    learned_from_few,
    what_it_cant_choose,
    when_it_waits,
)
from bikefactory.simulator import (
    AskedForEvent,
    BlockedEvent,
    CartRuleEvent,
    DeliveryEvent,
    Event,
    IllEvent,
    JobEvent,
    MachineEvent,
    RepairEvent,
    RideEvent,
    Simulation,
    Week,
    Years,
)
from bikefactory.text import WEEKDAYS, amount, clock, count, duration, table

# So that three weeks of 1,250 bikes still fit on a screen.
MOST_ROWS_LISTED = 4
MOST_STOPPED_JOBS_NAMED = 3
MOST_JAMS_LISTED = 3
MOST_BLOCKED_MACHINES_NAMED = 3


def summary(factory: Factory, days: Sequence[Day], run: Simulation) -> str:
    """What `bikefactory run` prints about a run that is over."""
    log = run.log()
    numbers = run_numbers(factory, days, run)
    at = partial(clock, day_start=factory.opens, several_days=len(days) > 1)
    parts = [_headline(factory, numbers, days, run), *_weeks(factory, numbers, run)]
    parts += _seasonal_people(factory, run, log)
    parts += _ill_people(run, log)
    parts += _machines(factory, log, at)
    parts += _learned_speeds(run)
    parts += _lessons(factory, run)
    parts += _carts(factory, log)
    parts += _bikes(run.factory, numbers, log, at)
    parts += _reputation(factory, numbers, run, len(days))
    parts.append(_steps(factory, numbers))
    parts += _jams(factory, numbers, at)
    parts += _material(factory, numbers, at)
    parts += _travel(factory, numbers)
    parts += _waits(factory, log)
    parts += _breakdowns(factory, numbers, log, at)
    parts += _mechanics_who_stayed(factory, numbers, run, at)
    parts += _express_parts(factory, numbers, at)
    parts += _mechanics_called_in(factory, numbers, run, at)
    parts += _conversions(factory, numbers, at)
    return "\n\n".join(parts)


# Each kind of choice, in the order of `Choice` in rust/src/simulator.rs: the question, what a yes
# is called in the log, and the facts that one has to have learned from to answer it.
_CHOICES = (
    ("Which bike, worker and machine next?", "choice", None),
    ("Which broken machine to repair next?", "sent", None),
    ("Convert a machine, and which one?", "converting", "conversion"),
    ("Pay for a van that brings the part?", "express part", "sooner for money"),
    ("Call in the mechanic who is at home?", "called in", "sooner for money"),
    ("Pay the mechanic to stay and finish?", "stays", "sooner for money"),
    ("How much to buy of this material?", "bought", "buying"),
    ("Who else comes to a large machine?", None, None),
    ("Which bike goes in too, or start?", "goes in too", "goes in too"),
    ("How many seasonal people come?", None, "seasonal people"),
    ("Who learns along with this job?", "lesson", "lessons"),
    ("May finished bikes wait beside their machine today?", "may wait beside", "carts"),
)


def what_changed(played: Simulation | Years) -> str:
    """What happened in the world of a long run (rust/src/world.rs), if anything did."""
    happened = [f"  week {week}: {said}" for week, said in played.what_happened()]
    if not happened:
        return ""
    return "\n\nWhat changed in the world, of which nobody was told before:\n" + "\n".join(happened)


def who_chose(factory: Factory, run: Simulation, who: str, rule: Rule) -> str:
    """Every kind of choice that there is in this factory, how often there was one, and who took it.
    `who` only gets the credit for what it answered."""
    exists = (
        True,
        factory.breakdowns,
        factory.machines_can_be_converted,
        factory.parts_can_come_by_van,
        factory.mechanics_can_be_called_in,
        factory.mechanics_can_stay,
        factory.stock,
        any(machine.people > 1 for machine in factory.machines),
        any(machine.bikes > 1 for machine in factory.machines),
        factory.seasonal_people,
        factory.lessons,
        factory.bikes_may_wait_beside,
    )
    log = run.log()
    happened = Counter[str](event.what for event in log if not isinstance(event, DeliveryEvent))
    # By express and normally on one morning is one answer. What the run begins with is none.
    happened["bought"] = len(
        {
            (event.minute, event.delivery.material)
            for event in log
            if isinstance(event, DeliveryEvent)
            and event.what == "bought"
            and event.delivery.arrives > event.minute
        }
    )
    only_one = Counter[str](
        event.what
        for event in log
        if isinstance(event, JobEvent | RepairEvent) and event.options == 1
    )
    # Whoever can wait can say no to a job, or to a repair. Then even one is a choice.
    says_no = [
        yes
        for yes, facts in (("choice", "job later"), ("sent", "repair later"))
        if factory.people_may_wait and can_choose(rule, facts)
    ]
    nothing = [0 if yes in says_no else only_one[yes] for yes in ("choice", "sent")]
    nothing += [run.conversions_unseen(), 0, 0, 0, 0, only_one["helps"], 0, 0, 0, 0]
    rows = []
    kinds = zip(_CHOICES, exists, run.choices_made(), nothing, strict=True)
    for (question, yes, facts), there_is, asked, no_choice in kinds:
        if not there_is:
            continue
        said_yes = happened[yes] if yes and (facts or yes in says_no) else ""
        if facts is None or can_choose(rule, facts):
            rows.append([question, asked, no_choice, asked - no_choice, said_yes, who])
        elif facts == "buying":
            rows.append([question, asked, "", 0, said_yes, "the simple rule"])
        elif facts == "goes in too":
            rows.append([question, asked, "", 0, said_yes, "nobody, always full"])
        elif facts == "seasonal people":
            rows.append([question, asked, "", 0, said_yes, "nobody, all come"])
        else:
            rows.append([question, asked, "", 0, said_yes, "nobody, always no"])
    headers = ["Choice", "Asked", "Nothing to choose", "Answered", "Yes", "By"]
    why = "Nothing to choose: only one job or repair was possible"
    if learned_from_few(rule):
        why += ", or no conversion that it learned to choose from. Then no machine is converted"
    if says_no:
        one = "job or repair" if "sent" in says_no else "job"
        why = f"With only one {one} there is a choice too: to start it, or to wait on purpose"
        if "sent" not in says_no:
            why = f"Nothing to choose: only one repair was possible. {why}"
    notes = [why + ".", when_it_waits(rule, factory), what_it_cant_choose(rule, factory)]
    text = "Who took the choices:\n" + table(headers, rows)
    return "\n".join([text, *(fill(note, 88) for note in notes if note)])


def journey(factory: Factory, days: Sequence[Day], run: Simulation, name: str) -> str:
    """What `bikefactory run --order` prints: where one bike went, and what it waited for. Or, for
    an order of several bikes, when each of them was done."""
    factory = run.factory  # the bike may have been on a machine that was bought during the run
    order = called(name, days)
    at = partial(clock, day_start=factory.opens, several_days=len(days) > 1)
    if never := never_came(order, run, at):
        return never
    log = run.log()
    finished, on_time, late = run.finished(), run.on_time(), run.minutes_late()

    def ending(bike: Order) -> str:
        minute = finished[bike.id]
        if minute is None:
            return f"Not finished when the run ended: {_stands_at(factory, bike, log)}."
        if on_time[bike.id]:
            return f"Finished {at(minute)}: on time."
        by = lateness(factory, late[bike.id])
        return f"Finished {at(minute)}: {by} late, counting opening hours only."

    head = heading(order, at)
    if order.quantity > 1:
        rows = [[bike.id, ending(bike)] for bike in bikes_of(order)]
        return (
            f"{head}\n\n{table(['Bike', ''], rows)}\n\n"
            f'Each bike goes its own way: `--order "{order.bikes[0]}"` follows the first one.'
        )
    seen, end = visits(order, log, factory), ending(order)
    if not seen:
        return f"{head}\n{end}"

    rows = [
        [
            " and ".join([visit.step, *visit.also]),
            visit.machine,
            ", ".join([visit.worker, *visit.helpers]),
            duration(visit.waited),
            at(visit.start),
            at(visit.end),
            duration(visit.end - visit.start),
            _note(visit, at),
        ]
        for visit in seen
    ]
    headers = ["Step", "Machine", "Worker", "Waited", "Start", "End", "Took", ""]
    parts = [head, table(headers, rows, gap=2)]
    if any(visit.left != visit.end for visit in seen):
        parts.append(
            "Blocked: the job was done, but no place was free before the next step, or the bike\n"
            "before it still stood beside the machine, waiting for a cart. So the bike stayed on\n"
            "its machine. That time is also part of the next wait."
            if factory.carts
            else "Blocked: the job was done, but no place was free before the next step, so the "
            "bike\nstayed on its machine. That time is also part of the next wait."
        )
    if factory.carts:
        parts.append("The way to a step, and the wait for a cart, are part of the wait before it.")
    return "\n\n".join([*parts, end])


def heading(order: Order, at: partial[str]) -> str:
    colour = f"{order.colour} " if order.colour else ""
    rush = ", rush order" if order.rush else ""
    return (
        f"Order {order.id}: {count(order.quantity, f'{colour}{order.model} bike')}{rush}\n"
        f"Arrived {at(order.release)}, deadline {at(order.deadline)}."
    )


def never_came(order: Order, run: Simulation, at: partial[str]) -> str | None:
    """What there is to say about an order whose customer went somewhere else. None: it came."""
    weeks = run.reputation()
    if weeks is None or order.bikes[0] in run.finished():
        return None
    week = order.release // (WORKING_DAYS * MINUTES_PER_DAY)
    return (
        f"{heading(order, at)}\n\nIt never came. This customer only orders with a reputation of "
        f"{order.needs_reputation:.2f}% or more,\nand in week {week + 1} it was at "
        f"{weeks[week].reputation:.2f}%."
    )


def _note(visit: Visit, at: partial[str]) -> str:
    notes = [f"no {event.material} from {at(event.minute)}" for event in visit.missed[:1]]
    if visit.rest:
        notes.append("the rest")
    if visit.learner:
        notes.append(f"{visit.learner} learns along")
    if visit.bikes > 1:
        notes.append(f"{visit.bikes} bikes together")
    if visit.paint_change_minutes:
        notes.append(f"{visit.paint_change_minutes} min colour change first")
    if visit.broke:
        notes.append("machine broke")
    if visit.left is None:
        notes.append("then blocked")
    elif visit.left > visit.end:
        notes.append(f"then blocked until {at(visit.left)}")
    if visit.beside:
        until = visit.beside[1]
        room = f"until {at(until)}" if until else "with no room to the end"
        notes.append(f"then beside the machine {room}")
    if visit.ride:
        ride = visit.ride
        notes.append(f"then {ride.loaded_metres} m, there {at(ride.arrives)}")
    return ", ".join(notes)


def _stands_at(factory: Factory, bike: Order, log: Sequence[Event]) -> str:
    """Where a bike that was not finished is left."""
    last = next(
        (
            event
            for event in reversed(log)
            if (isinstance(event, JobEvent) and event.trio.order == bike.id)
            or (isinstance(event, BlockedEvent) and event.order == bike.id)
            or (isinstance(event, RideEvent) and event.ride.order == bike.id)
        ),
        None,
    )
    needed = [step for step in factory.steps if step in factory.models[bike.model].minutes]
    if last is None:
        return f"not started, {needed[0]} is first"
    if isinstance(last, BlockedEvent):
        if last.what == "blocked":
            return f"blocked on {last.machine}, no place before {last.next_step}"
        if last.what == "put beside":
            return f"beside {last.machine}, no place before {last.next_step}"
        return f"waiting for {last.next_step}"
    # The run only ends when every started job has ended or was stopped by a breakdown, and when
    # every cart has arrived.
    if isinstance(last, RideEvent):
        return f"waiting for {last.ride.next_step}"
    if last.what == "pause":
        return f"{last.trio.step} was stopped by a breakdown"
    did = factory.steps_of_a_job(last.trio.machine, last.trio.step, bike.model)
    return f"waiting for {needed[needed.index(did[-1]) + 1]}"


def _headline(factory: Factory, numbers: RunNumbers, days: Sequence[Day], run: Simulation) -> str:
    """The score, and the few numbers to compare two methods by."""
    if numbers.summary is None:
        return "No score: this run has no orders."
    on_time = sum(result.on_time for result in numbers.bikes)
    average = lateness(factory, round(numbers.average_minutes_late))
    stay = duration(round(numbers.summary.hours_in_factory * 60))
    how = (
        f"On time: {on_time:,} of {count(len(numbers.bikes), 'bike')}, "
        f"{numbers.summary.on_time:.1%}\n"
        f"Average lateness: {average} (0 if on time; if not finished, until the run ended)\n"
        f"Time in the factory: {stay} per bike on average, from its order, nights left out\n"
    )
    busy, weeks = numbers.busy, weeks_of_orders(days)
    if busy.days == len(days):
        busy_days = ""
    else:
        first = "day 1" if busy.days == 1 else f"days 1 to {busy.days}"
        busy_days = f"\n      ({first} only: no new orders came after)"
    profit = ""
    if factory.money is not None and numbers.summary.profit is not None:
        cents = round(numbers.summary.profit * 100)
        whole = 0 if abs(cents) >= 100_000 else None  # nobody needs the cents of $1,000
        earned = amount(cents, factory.money.currency, whole)
        a_week = "" if weeks == 1 else f" a week, for {weeks} weeks of orders"
        profit = f"Profit: {earned}{a_week} (`bikefactory money` says where it comes from)\n"
        if len(days) > 1:
            profit += f"Wages and rent are paid {wages_go_on_until(factory, run)}\n"
    return (
        f"{profit}Score: {numbers.summary.score:.1f} of 100\n"
        f"{how}"
        f"Colour changes: {numbers.summary.colour_changes * weeks:.0f}\n"
        f"Busy: machines {busy.machines:.0%}, workers {busy.workers:.0%} of their shift hours"
        f"{busy_days}\n\n"
        f"{how_the_score_counts(factory)}"
    )


def how_the_score_counts(factory: Factory) -> str:
    rules = factory.score
    return (
        f"On time wins 1 point, a rush bike {rules.rush_order_counts}. Late wins at most "
        f"{rules.late_order_wins:.0%} of that, down to 0 from\n"
        f"{rules.hours_late_to_win_nothing} h late. Not finished wins 0. "
        f"Late counts opening hours only, {duration(open_minutes(factory))} a day."
    )


def lateness(factory: Factory, minutes: int) -> str:
    """In working days, as it is paid (D-071): "2 days 3h05". Each day is one of opening hours."""
    days, rest = divmod(minutes, open_minutes(factory))
    if days == 0:
        return duration(rest)
    return f"{count(days, 'day')} {duration(rest)}" if rest else count(days, "day")


def wages_go_on_until(factory: Factory, run: Simulation | Years) -> str:
    """Until when wages and rent are paid (D-067), in words. rust/src/money.rs works it out."""
    if run.ends_by_the_clock:
        return f"until the end of day {run.wages_go_on()[1]}, when the run ends"
    never = sum(end is None for end in run.finished().values())
    if never:
        was = "was" if never == 1 else "were"
        return f"until the end of the run, because {count(never, 'bike')} {was} never finished"
    until, days_with_orders = run.wages_go_on()
    if until == days_with_orders * MINUTES_PER_DAY:
        return f"until the end of day {days_with_orders}"
    at = clock(until, factory.opens, several_days=True)
    return f"until the last bike was finished, {at}"


def _weeks(factory: Factory, numbers: RunNumbers, run: Simulation) -> list[str]:
    """Nothing about a run of one week."""
    if len(numbers.weeks) < 2:
        return []
    text = "Week by week"
    if run.ends_by_the_clock:
        if vary := factory.orders_vary:
            text = (
                f"Orders go up and down. The seasons go through the year, up to "
                f"{vary.season_percent}% more or less than the\n"
                f"usual bikes of a day, and each week up to {vary.week_percent}% more or less than "
                "that"
            )
    elif vary := factory.orders_vary:
        season = "busy" if run.season > 110 else "quiet" if run.season < 90 else "usual"
        text = (
            f"Orders go up and down. This is a {season} season: {run.season}% of the "
            f"{factory.bikes_per_day * WORKING_DAYS:,} bikes of an\naverage week, and each week up "
            f"to {vary.week_percent}% more or less than that"
        )
    rows = [
        [number, f"{week.ordered:,}", f"{week.built:,}", f"{week.left:,}"]
        for number, week in enumerate(numbers.weeks, start=1)
    ]
    weeks = table(["Week", "Ordered", "Built", "Left"], rows, right=range(1, 4))
    return [f"{text}:\n{weeks}\nLeft: ordered by the end of that week, and not built yet."]


def _seasonal_people(factory: Factory, run: Simulation, log: Sequence[Event]) -> list[str]:
    """How many were asked for each week (D-073), and what they cost."""
    rules, entries = factory.seasonal_people, run.entries()
    if rules is None or entries is None or factory.money is None:
        return []
    asked = [event for event in log if isinstance(event, AskedForEvent)]
    if run.ends_by_the_clock:
        # On the last Monday nobody knows that no week comes after this one.
        weeks = run.wages_go_on()[1] // WORKING_DAYS
        asked = [event for event in asked if event.week <= weeks]
    came = {(event.week, event.shift): event.people for event in asked}
    # One amount for each time that somebody was asked.
    amounts = [-entry.cents for entry in entries if entry.reason == "seasonal people"]
    paid = Counter[int]()
    for event, cost in zip(asked, amounts, strict=True):
        paid[event.week] += cost
    currency = factory.money.currency
    shifts = {shift: len(factory.seasonal_in(shift)) for shift in factory.shifts}
    shifts = {shift: people for shift, people in shifts.items() if people}
    rows = [
        [
            week,
            *(f"{came[week, shift]} of {people}" for shift, people in shifts.items()),
            amount(paid[week], currency),
        ]
        for week in sorted(paid)
    ]
    rows.append(["All", *("" for _ in shifts), amount(paid.total(), currency)])
    each = amount(round(rules.wage_an_hour * 100), currency)
    return [
        f"Seasonal people, who only come in the weeks when they are asked for, at {each} an hour:\n"
        + table(["Week", *shifts, "Cost"], rows, right=range(1, len(shifts) + 2))
    ]


def _carts(factory: Factory, log: Sequence[Event]) -> list[str]:
    """The rule for the carts of each morning, and when it changed (D-075)."""
    if not factory.bikes_may_wait_beside:
        return []
    said = [event.what == "may wait beside" for event in log if isinstance(event, CartRuleEvent)]
    weeks = [said[n : n + WORKING_DAYS] for n in range(0, len(said), WORKING_DAYS)]
    waited = sum(isinstance(event, BlockedEvent) and event.what == "put beside" for event in log)
    bikes = f"Bikes waited beside their machine {count(waited, 'time')}."
    if len(weeks) == 1:
        rule = f"finished bikes may wait beside their machine {_on_the_days(weeks[0])}."
        return [fill(f"Rules for the carts: {rule} {bikes}", 88)]
    rows = [f"  Week {n}  {_on_the_days(week)}" for n, week in enumerate(weeks, start=1)]
    head = "Rules for the carts: may finished bikes wait beside their machine?"
    return ["\n".join([head, *rows, bikes])]


def _on_the_days(week: Sequence[bool]) -> str:
    """On which of these days the answer was yes, Monday first: "on Monday and Tuesday, not from
    Wednesday on"."""
    if all(week):
        return "every day"
    if not any(week):
        return "on no day"
    change = week.index(not week[0])
    if set(week[change:]) == {not week[0]}:  # it changed once
        if week[0]:
            return f"on {_listed(WEEKDAYS[:change])}, not from {WEEKDAYS[change]} on"
        return f"from {WEEKDAYS[change]} on, not before"
    days = [name for name, yes in zip(WEEKDAYS, week, strict=False) if yes]
    return f"on {_listed(days)}, not on the other days"


def _listed(names: Sequence[str]) -> str:
    """ex. "Monday", "Monday and Tuesday", "Monday, Tuesday and Friday"."""
    return " and ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else names[0]


def _ill_people(run: Simulation, log: Sequence[Event]) -> list[str]:
    """Who was missing and when, by the first day (D-070). Nobody is once all is done. No total for
    anybody (D-064)."""
    until, _ = run.wages_go_on()
    times: list[tuple[str, list[int]]] = []  # who, and the days in a row
    for event in log:
        if not isinstance(event, IllEvent) or event.minute >= until:
            continue
        today = event.minute // MINUTES_PER_DAY + 1
        since_yesterday = [
            days for who, days in times if (who, days[-1]) == (event.worker, today - 1)
        ]
        if since_yesterday:
            since_yesterday[0].append(today)
        else:
            times.append((event.worker, [today]))
    if not times:
        return []
    said = [
        f"{who} (day {days[0]})" if len(days) == 1 else f"{who} (days {days[0]} to {days[-1]})"
        for who, days in times
    ]
    return [fill(f"Ill, and paid all the same: {', '.join(said)}.", 88)]


def _machines(factory: Factory, log: Sequence[Event], at: partial[str]) -> list[str]:
    """What the boss bought, moved and sold."""
    all_news = [event for event in log if isinstance(event, MachineEvent)]
    if not all_news or factory.money is None:
        return []
    left, lines = cents(factory.money_to_invest or 0), []
    for news in all_news:
        row, column = news.square or (0, 0)
        where = f" It stands at row {row + 1}, column {column + 1}." if news.square else ""
        price = amount(news.price or 0, factory.money.currency)
        ready = at(news.ready or 0)
        jobs = {  # a large machine begins several bikes at once
            event.minute
            for event in log
            if isinstance(event, JobEvent)
            and (event.what, event.trio.machine) == ("start", news.machine)
            and event.minute >= news.minute
        }
        then = f"{where} From then on it did {count(len(jobs), 'job')}."
        what = {
            "machine ordered": f"is bought for {price}. It is delivered on {ready}.",
            "machine delivered": f"is delivered.{then}",
            "machine taken down": f"is taken down. It works again on {ready}.",
            "machine moved": f"works again.{then}",
            "machine on sale": "is on sale. It ends its job first.",
            "machine sold": f"is sold for {price} and leaves the hall.",
        }[news.what]
        left += {"machine ordered": -1, "machine sold": 1}.get(news.what, 0) * (news.price or 0)
        lines.append(f"{at(news.minute)}  {news.machine} {what}")
    sold = {news.machine for news in all_news if news.what == "machine sold"}
    lines += [
        f"{news.machine} is not sold: it was still needed when the run ended."
        for news in all_news
        if news.what == "machine on sale" and news.machine not in sold
    ]
    lines.append(f"Left to invest: {amount(left, factory.money.currency)}")
    return ["What the boss changed:\n" + "\n".join(lines)]


def _learned_speeds(run: Simulation) -> list[str]:
    near = run.how_near()
    if near is None:
        return []
    text = (
        "Nobody was told how fast people are: it was learned from their finished jobs. At the end "
        f"the learned speed was {near[0]:.1f}% off in the middle, and at most {near[1]:.1f}% for 9 "
        "of 10."
    )
    return [fill(text, 88)]


def _lessons(factory: Factory, run: Simulation) -> list[str]:
    """Who taught whom, and who can do these steps at the end (D-069). In the order of the factory
    file: no ranking of anybody (D-064)."""
    rules, taught = factory.lessons, run.who_taught_whom()
    if rules is None:
        return []
    if not taught:
        return ["Nobody taught anybody anything."]
    now = run.speeds()
    said = []
    for learner, step in dict.fromkeys((it.learner, it.step) for it in taught):
        by = {it.teacher: it.lessons for it in taught if (it.learner, it.step) == (learner, step)}
        speed, had = now[learner].get(step), sum(by.values())
        what = (
            f"had {had} of the {rules.lessons_needed} lessons"
            if speed is None
            else f"can do it now, at {speed:.2f} of the usual speed, after {had} lessons"
        )
        teachers = ", ".join(f"{lessons} from {teacher}" for teacher, lessons in by.items())
        said.append(f"- {step}, {learner}: {what}, {teachers}.")
    steps = dict.fromkeys(step for step in factory.steps if step in {it.step for it in taught})
    rows = [
        [step, shift, ", ".join(who)]
        for step in steps
        for shift in factory.shifts
        if (who := [n for n, it in factory.workers.items() if it.shift == shift and step in now[n]])
    ]
    head = "Lessons. Each is a job that took longer, because somebody learned along:"
    return ["\n".join([head, *said]), table(["Step", "Shift", "Can do it at the end"], rows)]


def _bikes(
    factory: Factory, numbers: RunNumbers, log: Sequence[Event], at: partial[str]
) -> list[str]:
    parts = []
    late = [
        (result.minutes_late, result.bike, result.finished)
        for result in numbers.bikes
        if result.finished is not None and not result.on_time
    ]
    if late:
        late.sort(key=lambda line: -line[0])  # the latest first; ties keep the order of the file
        rows = [
            [bike.id, at(bike.deadline), at(finished), lateness(factory, by)]
            for by, bike, finished in late[:MOST_ROWS_LISTED]
        ]
        text = table(["Bike", "Deadline", "Finished", "Late by"], rows)
        parts.append(f"Finished late: {len(late)}\n{text}{_more(late, 'late')}")
    unfinished = [result for result in numbers.bikes if result.finished is None]
    if unfinished:
        overdue = sum(result.minutes_late > 0 for result in unfinished)
        head = f"Not finished: {len(unfinished)}, {overdue} of them past their deadline"
        parts.append(f"{head}\n{_unfinished(factory, unfinished, log, at)}")
    return parts


def _unfinished(
    factory: Factory, unfinished: list[BikeResult], log: Sequence[Event], at: partial[str]
) -> str:
    unfinished = sorted(unfinished, key=lambda result: result.bike.deadline)
    rows = [
        [
            result.bike.id,
            at(result.bike.deadline),
            _stands_at(factory, result.bike, log),
        ]
        for result in unfinished[:MOST_ROWS_LISTED]
    ]
    text = table(["Bike", "Deadline", "Where it is left"], rows)
    return text + _more(unfinished, "not finished")


def how_it_moves(factory: Factory, rules: Reputation) -> str:
    """In words, for a reader of the terminal. rust/src/reputation.rs works it out."""
    a_week = factory.bikes_per_day * WORKING_DAYS
    return (
        f"Each bike that is late takes off {rules.falls_if_all_are_late / a_week:.2g} points: "
        f"{rules.falls_if_all_are_late} for the {a_week:,} bikes of a usual week. After a week "
        f"without a late bike it rises by {rules.rises_if_none_is_late}"
    )


def _reputation(factory: Factory, numbers: RunNumbers, run: Simulation, days: int) -> list[str]:
    rules, weeks, a_bike = factory.reputation, numbers.reputation, run.a_bike_leaves()
    if rules is None or weeks is None or a_bike is None or factory.money is None:
        return []
    if all(week.reputation == 100 and not week.late for week in weeks):
        return ["Reputation: 100% all the time. No bike was late, so no customer stayed away."]
    currency = factory.money.currency

    def lost(some: Sequence[Week]) -> str:
        return amount(sum(week.lost for week in some), currency, 0)

    with_bikes_due = [number for number, week in enumerate(weeks, start=1) if week.due]
    of_the_run = max(math.ceil(days / WORKING_DAYS), *with_bikes_due, 1)
    rows = [
        [
            number,
            f"{week.reputation:.1f}%",
            "-" if week.ordered is None else f"{week.ordered:,}",
            f"{week.stayed_away:,.0f}",
            lost([week]),
            f"{week.due:,}",
            f"{week.late:,}",
        ]
        for number, week in enumerate(weeks[:of_the_run], start=1)
    ]
    if later := weeks[of_the_run:]:
        which = f"{of_the_run + 1} to {len(weeks)}" if len(later) > 1 else len(weeks)
        gone = sum(week.stayed_away for week in later)
        rows.append([which, f"from {later[0].reputation:.1f}%", "-", f"{gone:,.0f}", lost(later)])
        rows[-1] += ["-", "-"]
    with_orders = [week for week in weeks if week.ordered is not None]
    after = weeks[len(with_orders) :]
    moves = how_it_moves(factory, rules)
    if run.ends_by_the_clock:
        moves = (
            f"Late bikes take off points: {rules.falls_if_all_are_late} for as many as a usual "
            "week brings then, by the curve and the season. After a week without a late bike it "
            f"rises by {rules.rises_if_none_is_late}"
        )
    note = (
        "Reputation: on Monday morning. With 95%, only 95 of 100 customers order that week. "
        f"{moves}. Lost: what those bikes would have left, "
        f"{amount(a_bike, currency, 2)} on average after the material. In the weeks with orders "
        f"they are missing in the sales: {lost(with_orders)}."
    )
    if after:
        note += (
            f" After week {len(with_orders)} the run brings no new orders, but a factory goes on: "
            f"what a usual week of {factory.bikes_per_day * WORKING_DAYS:,} bikes would lose is "
            f"taken off the profit, until the reputation is back at 100%: {lost(after)}."
        )
    headers = ["Week", "Reputation", "Ordered", "Stayed away", "Lost", "Due", "Late"]
    text = "Reputation, and the bikes that were not ordered because of it:\n"
    return [f"{text}{table(headers, rows, right=range(1, 7))}\n{fill(note, 88)}"]


def _more(listed: Sequence[object], what: str) -> str:
    hidden = len(listed) - MOST_ROWS_LISTED
    return f"\n... and {hidden} more {what}" if hidden > 0 else ""


def _steps(factory: Factory, numbers: RunNumbers) -> str:
    """In production order: a jam shows as blocked machines before a busy step."""
    machines = [machine.step for machine in factory.machines]
    limited = _can_block(factory)
    rows = [
        [
            step,
            machines.count(step),
            f"{did.busy:.0%}",
            *([f"{did.blocked:.0%}"] if limited else []),
            f"{did.broken:.0%}",
            f"{did.idle:.0%}",
        ]
        for step, did in numbers.busy.steps.items()
    ]
    headers = ["Step", "Machines", "Busy", *(["Blocked"] if limited else []), "Broken", "Idle"]
    return (
        "What the machines of each step did, as shares of the hours with a shift on.\n"
        "Busy: with a job, colour changes included."
        + (" Blocked: done, but the bike can't leave." if limited else "")
        + "\n"
        + ("A converted machine counts for the step that it was at.\n" if numbers.converted else "")
        + (
            "A machine for several steps counts for the one that the factory file names first.\n"
            if any(machine.also for machine in factory.machines)
            else ""
        )
        + table(headers, rows)
    )


def _can_block(factory: Factory) -> bool:
    return bool(factory.waiting_places_per_machine) or factory.carts is not None


def _jams(factory: Factory, numbers: RunNumbers, at: partial[str]) -> list[str]:
    if not _can_block(factory):
        return []
    jams = numbers.jams
    if not jams:
        return ["Jams: none. No machine lost time because its bike could not leave."]
    waited_for = Counter[str | None]()  # None: a cart
    for jam in jams:
        waited_for[jam.before] += jam.all_lost
    for_a_cart = waited_for.pop(None, 0)
    reasons = []
    if waited_for:
        most_first = [f"{step} {duration(lost)}" for step, lost in waited_for.most_common()]
        reasons.append("- room at the next step: " + ", ".join(most_first))
    if for_a_cart:
        reasons.append(
            f"- a cart: {duration(for_a_cart)}. Beside a machine one bike can wait to be fetched, "
            "and the\n  one before was still there"
            + (
                ". Beside one for several bikes: as many as go in"
                if any(machine.bikes > 1 for machine in factory.machines)
                else ""
            )
        )
    rows = []
    for jam in jams[:MOST_JAMS_LISTED]:
        machines = sorted(jam.lost, key=lambda machine: -jam.lost[machine])
        named = ", ".join(machines[:MOST_BLOCKED_MACHINES_NAMED])
        if len(machines) > MOST_BLOCKED_MACHINES_NAMED:
            named += f" and {len(machines) - MOST_BLOCKED_MACHINES_NAMED} more"
        missing = f"room at {jam.before}" if jam.before else "a cart"
        rows.append([missing, at(jam.start), at(jam.end), duration(jam.all_lost), named])
    return [
        f"Blocked machines stood still for {duration(sum(jam.all_lost for jam in jams))} in the "
        "whole run, also the days without\nnew orders. The job was done, but the bike could not "
        "leave. It waited for\n" + "\n".join(reasons) + "\n"
        "The worst jams (lost = the hours of all blocked machines added up, with a shift on):\n"
        + table(["Waited for", "From", "Until", "Lost", "Blocked machines, longest first"], rows)
        + (f"\n... and {len(jams) - len(rows)} more jams" if len(jams) > len(rows) else "")
    ]


def _material(factory: Factory, numbers: RunNumbers, at: partial[str]) -> list[str]:
    stock, warehouse = factory.stock, numbers.warehouse
    if stock is None or warehouse is None or factory.money is None:
        return []
    if warehouse.ran_out:
        rows = []
        for one in warehouse.ran_out:
            start, end = max(one.spans, key=lambda span: span[1] - span[0])
            longest = f"{at(start)} to {at(end)}"
            rows.append(
                [one.material, len(one.spans), at(one.spans[0][0]), longest]
                + [duration(one.minutes), one.bikes]
            )
        headers = ["Material", "Times", "First", "The longest time", "Missing for", "Bikes waited"]
        text = (
            "Material that ran out, so that bikes had to wait for it before their step.\n"
            "Missing for: all times together, opening hours only.\n" + table(headers, rows)
        )
    else:
        text = "Material that ran out: none. No bike had to wait for any."
    currency = factory.money.currency
    express = "none of them by express"
    if warehouse.by_express:
        more = amount(warehouse.express_paid, currency, 0)
        express = f"{warehouse.by_express} of them by express, for {more} more"
    busy = numbers.busy.days
    days = "day 1" if busy == 1 else f"days 1 to {busy}"

    def m3(number: float) -> str:
        return f"{number:.0f} m³" if number >= 10 else f"{number:.1f} m³"

    note = (
        f"The warehouse holds {stock.warehouse_m3:g} m³. When the factory opened on {days}, "
        f"{m3(warehouse.average)} were taken on average, and {m3(warehouse.fullest)} at most. "
        f"On average {m3(warehouse.average_there)} of that were there, and the rest was kept "
        "free for what was on its way. "
        f"{count(warehouse.purchases, 'purchase')} for {amount(warehouse.paid, currency, 0)}, "
        f"{express}."
    )
    return [f"{text}\n{fill(note, 88)}"]


def _travel(factory: Factory, numbers: RunNumbers) -> list[str]:
    travel = numbers.travel
    if factory.carts is None or travel is None:
        return []
    days = numbers.busy.days
    return [
        f"Carts: {factory.carts.number}, driving {travel.busy:.0%} of the shift hours of "
        f"{'day 1' if days == 1 else f'days 1 to {days}'}.\n"
        f"They brought a bike to its next step {travel.bikes} times"
        f"{f', in {travel.rides} rides' if travel.rides != travel.bikes else ''}: "
        f"{travel.loaded_metres / 1000:.1f} km with a bike, and\n"
        f"{travel.empty_metres / 1000:.1f} km empty to fetch one. A finished bike has travelled "
        f"{travel.metres_of_a_bike:.0f} m on average.\n"
        f"Until its cart came, a bike waited {travel.waited:.1f} minutes on average, and "
        f"{duration(travel.longest_wait)} at most."
    ]


def _waits(factory: Factory, log: Sequence[Event]) -> list[str]:
    """Only totals: the page and the report never say who waited the most (D-064)."""
    if not factory.people_may_wait:
        return []

    def of(workers: bool) -> str:
        waited = waited_on_purpose(log, workers)
        if waited.times == 0:
            return "never"
        times, minutes = waited.times, waited.minutes
        average = duration(round(minutes / times))
        return f"{count(times, 'time')}, {duration(minutes)} in all, {average} on average"

    return [
        "Waited on purpose, although a job or a repair could start:\n"
        f"  Workers    {of(workers=True)}\n"
        f"  Mechanics  {of(workers=False)}"
    ]


def _breakdowns(
    factory: Factory, numbers: RunNumbers, log: Sequence[Event], at: partial[str]
) -> list[str]:
    if not numbers.downtimes:
        never = "" if factory.breakdowns else " (machines never break down in this factory)"
        return [f"Breakdowns: none{never}"]
    downtimes = numbers.downtimes
    part = sum(down.part_wait for down in downtimes)
    mechanic = sum(down.mechanic_wait for down in downtimes)
    work = sum(down.work for down in downtimes)
    broken = duration(part + mechanic + work)
    longest = sorted(downtimes, key=lambda d: -(d.part_wait + d.mechanic_wait + d.work))
    rows = [_downtime_row(down, at) for down in longest[:MOST_ROWS_LISTED]]
    headers = ["Machine", "Size", "Broke", "Came after", "Part", "Mechanic", "Work", "Repaired"]
    text = (
        f"Breakdowns: {len(downtimes)}. Machines were broken {broken} in all, nights included:\n"
        f"{duration(part)} waiting for a part, {duration(mechanic)} "
        f"waiting for a mechanic, {duration(work)} of hands-on work.\n"
        "The longest (came after = from the breakdown until a mechanic first came):\n"
        + table(headers, rows)
        + _more(downtimes, "breakdowns")
    )
    stopped = [
        f"{event.trio.order} ({event.trio.machine})"
        for event in log
        if isinstance(event, JobEvent) and event.what == "pause"
    ]
    if not stopped:
        return [text]
    shown = ", ".join(stopped[:MOST_STOPPED_JOBS_NAMED])
    if len(stopped) > MOST_STOPPED_JOBS_NAMED:
        shown += f" and {len(stopped) - MOST_STOPPED_JOBS_NAMED} more"
    return [text, f"Jobs stopped by a breakdown: {shown}"]


def _mechanics_who_stayed(
    factory: Factory, numbers: RunNumbers, run: Simulation, at: partial[str]
) -> list[str]:
    """All of them: two a day at most, with one mechanic in each shift."""
    if not factory.mechanics_can_stay:
        return []
    if not numbers.stays:
        return ["Mechanics who stayed after the shift: none"]
    paid = {
        (entry.minute, entry.machine): -entry.cents
        for entry in run.entries() or ()
        if entry.reason == "mechanic who stays"
    }
    minutes = duration(sum(event.repair.minutes_left for event in numbers.stays))
    text = f"Mechanics who stayed after the shift to end a repair: {len(numbers.stays)}, {minutes}"
    headers = ["Mechanic", "Machine", "Shift ended", "Stayed", "Repaired"]
    rows = [
        [
            event.repair.mechanic,
            event.repair.machine,
            at(event.minute),
            duration(event.repair.minutes_left),
            at(event.minute + event.repair.minutes_left),
        ]
        for event in numbers.stays
    ]
    if factory.money:
        currency = factory.money.currency
        text += f" for {amount(sum(paid.values()), currency)}"
        headers.append("Paid")
        for row, event in zip(rows, numbers.stays, strict=True):
            row.append(amount(paid[event.minute, event.repair.machine], currency))
    return [f"{text}\n{table(headers, rows)}"]


def _express_parts(factory: Factory, numbers: RunNumbers, at: partial[str]) -> list[str]:
    if not factory.parts_can_come_by_van:
        return []
    if not numbers.vans:
        return ["Express parts: none"]
    text = f"Express parts: {len(numbers.vans)}"
    if factory.money:
        text += f", each for {amount(cents(factory.money.express_part), factory.money.currency)}"
        text += " more"
    rows = [
        [event.part.machine, at(event.minute), at(event.part.arrives), at(event.part.instead_of)]
        for event in numbers.vans[:MOST_ROWS_LISTED]
    ]
    headers = ["Machine", "Ordered", "Van there", "Usual part"]
    return [f"{text}\n{table(headers, rows)}{_more(numbers.vans, 'ordered')}"]


def _mechanics_called_in(
    factory: Factory, numbers: RunNumbers, run: Simulation, at: partial[str]
) -> list[str]:
    if not factory.mechanics_can_be_called_in:
        return []
    if not numbers.calls:
        return ["Mechanics called in from home: none"]
    text = f"Mechanics called in from home: {len(numbers.calls)}"
    headers = ["Machine", "Called", "Mechanic", "There", "Repaired", "Our own one"]
    rows = [
        [
            event.call.machine,
            at(event.minute),
            event.call.mechanic,
            at(event.call.arrives),
            at(event.call.arrives + event.call.repair_minutes),
            at(event.call.instead_of),
        ]
        for event in numbers.calls[:MOST_ROWS_LISTED]
    ]
    if factory.money:
        currency = factory.money.currency
        entries = [e for e in run.entries() or () if e.reason == "mechanic called in"]
        paid = {(e.minute, e.machine): amount(-e.cents, currency) for e in entries}
        text += f", for {amount(-sum(e.cents for e in entries), currency)}"
        headers.append("Paid")
        for row, event in zip(rows, numbers.calls, strict=False):  # only the first are listed
            row.append(paid[event.minute, event.call.machine])
    note = (
        "\nOur own one: when the mechanic on shift would have come, if nobody stays after the\n"
        "shift and the shortest repair goes first."
    )
    return [f"{text}\n{table(headers, rows)}{_more(numbers.calls, 'called in')}{note}"]


def _conversions(factory: Factory, numbers: RunNumbers, at: partial[str]) -> list[str]:
    if not factory.machines_can_be_converted:
        return []
    if not numbers.converted:
        return ["Converted machines: none"]
    rows = [
        [
            this.machine,
            this.old_step,
            this.new_step,
            at(this.began),
            "never: it broke" if this.ready is None else at(this.ready),
        ]
        for this in numbers.converted[:MOST_ROWS_LISTED]
    ]
    return [
        f"Converted machines: {len(numbers.converted)}. A mechanic turned them into machines for "
        "another step:\n"
        + table(["Machine", "Was for", "Became one for", "Began", "Ready"], rows)
        + _more(numbers.converted, "converted")
    ]


def _downtime_row(down: Downtime, at: partial[str]) -> list[str]:
    work = duration(down.work)
    if down.repaired is None:
        work += f" of {duration(down.work_needed)}"
    if down.visits > 1:
        work += f" in {down.visits} visits"
    return [
        down.machine,
        down.size,
        at(down.broke),
        "not yet" if down.came is None else duration(down.came - down.broke),
        duration(down.part_wait),
        duration(down.mechanic_wait),
        work,
        "not yet" if down.repaired is None else at(down.repaired),
    ]
