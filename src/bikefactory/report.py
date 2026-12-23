"""The text of `bikefactory run`: a summary of the run, or the journey of one order.

Every number comes from results.py: this module only lays out text.
"""

from collections.abc import Sequence
from functools import partial

from bikefactory.factory import DataError, Factory
from bikefactory.orders import Day, Order, orders_in_a_row
from bikefactory.results import Downtime, OrderResult, RunNumbers, Visit, run_numbers, visits
from bikefactory.simulator import Event, JobEvent, Simulation
from bikefactory.text import clock, duration, table

# So that a day of 200 orders still fits on a screen.
MOST_ORDERS_LISTED = 5
MOST_STOPPED_JOBS_NAMED = 10
MOST_STEPS_LISTED = 5


def summary(factory: Factory, days: Sequence[Day], run: Simulation) -> str:
    """What `bikefactory run` prints about a run that is over."""
    log = run.log()
    numbers = run_numbers(factory, orders_in_a_row(days), len(days), log, run.finished())
    at = partial(clock, day_start=factory.opens, several_days=len(days) > 1)
    parts = [*_orders(factory, numbers, log, at), _steps(factory, numbers)]
    parts += _breakdowns(factory, numbers, log, at)
    return "\n\n".join(parts)


def journey(factory: Factory, days: Sequence[Day], run: Simulation, order_id: str) -> str:
    """What `bikefactory run --order` prints: where one order went, and what it waited for."""
    orders = orders_in_a_row(days)
    order = next((order for order in orders if order.id == order_id), None)
    if order is None:
        example = f'; with several days, write it like "{orders[0].id}"' if len(days) > 1 else ""
        raise DataError(f"no order '{order_id}' in this run{example}")

    at = partial(clock, day_start=factory.opens, several_days=len(days) > 1)
    log = run.log()
    seen = visits(order, log)
    finished = run.finished()[order.id]
    colour = f", {order.colour}" if order.colour else ""
    rush = ", rush order" if order.rush else ""
    head = (
        f"Order {order.id}: {order.model} x {order.quantity}{colour}{rush}\n"
        f"Arrived {at(order.release)}, deadline {at(order.deadline)}."
    )
    if finished is None:
        where = _stands_at(factory, order, log)
        end = f"Not finished when the run ended: {where}."
    elif finished > order.deadline:
        end = f"Finished {at(finished)}: {duration(finished - order.deadline)} late."
    else:
        end = f"Finished {at(finished)}: on time."
    if not seen:
        return f"{head}\n{end}"

    rows = [
        [
            visit.step,
            visit.machine,
            visit.worker,
            duration(visit.waited),
            at(visit.start),
            at(visit.end),
            duration(visit.end - visit.start),
            _note(visit),
        ]
        for visit in seen
    ]
    headers = ["Step", "Machine", "Worker", "Waited", "Start", "End", "Took", ""]
    return "\n\n".join([head, table(headers, rows, gap=2), end])


def _note(visit: Visit) -> str:
    notes = []
    if visit.rest:
        notes.append("the rest")
    if visit.paint_change_minutes:
        notes.append(f"{visit.paint_change_minutes} min colour change first")
    if visit.broke:
        notes.append("machine broke")
    return ", ".join(notes)


def _stands_at(factory: Factory, order: Order, log: Sequence[Event]) -> str:
    """Where an order that was not finished is left."""
    last = next(
        (
            event
            for event in reversed(log)
            if isinstance(event, JobEvent) and event.trio.order == order.id
        ),
        None,
    )
    needed = [step for step in factory.steps if step in factory.models[order.model].minutes]
    if last is None:
        return f"not started, {needed[0]} is first"
    # The run only ends when every started job has ended or was stopped by a breakdown.
    if last.what == "pause":
        return f"{last.trio.step} was stopped by a breakdown"
    return f"waiting for {needed[needed.index(last.trio.step) + 1]}"


def _orders(
    factory: Factory, numbers: RunNumbers, log: Sequence[Event], at: partial[str]
) -> list[str]:
    total = len(numbers.orders)
    unfinished = [result for result in numbers.orders if result.finished is None]
    late = [  # minutes late, order, when it was finished
        (result.finished - result.order.deadline, result.order, result.finished)
        for result in numbers.orders
        if result.finished is not None and result.finished > result.order.deadline
    ]
    on_time = total - len(late) - len(unfinished)

    head = f"Orders on time: {on_time} of {total}"
    if late:
        minutes = [by for by, _, _ in late]
        average = duration(round(sum(minutes) / len(minutes)))
        head += f"\nFinished late: {len(late)}, by {average} on average, "
        head += f"{duration(max(minutes))} at most"
    if unfinished:
        overdue = sum(result.order.deadline < numbers.end for result in unfinished)
        head += f"\nNot finished: {len(unfinished)}, {overdue} of them past their deadline"
    parts = [head]

    if late:
        late.sort(key=lambda line: -line[0])  # the latest first; ties keep the order of the file
        rows = [
            [order.id, at(order.deadline), at(finished), duration(by)]
            for by, order, finished in late[:MOST_ORDERS_LISTED]
        ]
        text = table(["Late order", "Deadline", "Finished", "Late by"], rows)
        parts.append(text + _more(late, "late"))
    if unfinished:
        parts.append(_unfinished(factory, unfinished, log, at))
    return parts


def _unfinished(
    factory: Factory, unfinished: list[OrderResult], log: Sequence[Event], at: partial[str]
) -> str:
    unfinished = sorted(unfinished, key=lambda result: result.order.deadline)
    rows = [
        [
            result.order.id,
            at(result.order.deadline),
            _stands_at(factory, result.order, log),
        ]
        for result in unfinished[:MOST_ORDERS_LISTED]
    ]
    text = table(["Not finished", "Deadline", "Where it is left"], rows)
    return text + _more(unfinished, "not finished")


def _more(listed: Sequence[object], what: str) -> str:
    hidden = len(listed) - MOST_ORDERS_LISTED
    return f"\n... and {hidden} more {what}" if hidden > 0 else ""


def _steps(factory: Factory, numbers: RunNumbers) -> str:
    machines = [machine.step for machine in factory.machines]
    busiest = sorted(numbers.busy.items(), key=lambda item: -item[1])
    rows = [
        [step, machines.count(step), f"{share:.0%}"] for step, share in busiest[:MOST_STEPS_LISTED]
    ]
    return (
        "Busiest steps. Busy = share of the hours with a shift on that the step's machines\n"
        "spent on jobs, colour changes included:\n" + table(["Step", "Machines", "Busy"], rows)
    )


def _breakdowns(
    factory: Factory, numbers: RunNumbers, log: Sequence[Event], at: partial[str]
) -> list[str]:
    if not numbers.downtimes:
        never = "" if factory.breakdowns else " (machines never break down in this factory)"
        return [f"Breakdowns: none{never}"]
    rows = [_downtime_row(down, at) for down in numbers.downtimes]
    headers = ["Machine", "Size", "Broke", "Came after", "Part", "Mechanic", "Work", "Repaired"]
    text = (
        f"Breakdowns: {len(rows)}. Came after = from the breakdown until a mechanic first came.\n"
        "Then the time the machine was out, nights included, in three: waiting for a part,\n"
        "waiting for a mechanic, and hands-on work.\n" + table(headers, rows)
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
