"""Checks a finished day against the rules of the floor (D-021, D-022, D-025).

Independent of the simulator: it reads only the log, the factory, the orders and the
variation, and works everything out again, slowly. It replays the log line by line, so `Replay`
always holds what the lines before say.
"""

from collections.abc import Mapping

from bikefactory.durations import effective_duration
from bikefactory.factory import Factory
from bikefactory.orders import Day, Order, parse_time
from bikefactory.simulator import Event, Trio, Variation


def check_day(
    factory: Factory,
    day: Day,
    variation: Variation,
    log: list[Event],
    finished: Mapping[str, int | None],
) -> None:
    """Fails at the first line of the log that breaks a rule."""
    replay = Replay(factory, day, variation)
    # Every minute when something may have become possible.
    minutes = {event.minute for event in log} | {order.release for order in day.orders}
    minutes |= {parse_time(shift.start, factory.opens) for shift in factory.shifts.values()}
    position = 0
    for minute in sorted(minutes):
        while position < len(log) and log[position].minute == minute:
            event = log[position]
            if event.what == "end":
                replay.end(event)
                position += 1
            else:  # a choice, and the start of what was chosen
                assert event.what == "choice", f"started without a choice: {event}"
                start = log[position + 1]
                assert (start.what, start.minute, start.trio) == ("start", minute, event.trio)
                replay.start(event)
                position += 2
        # D-021: never wait while a job could start.
        assert not replay.possible(minute), f"minute {minute}: a job could still start"
    assert position == len(log), "the log goes back in time"
    assert not replay.jobs, "a started job was not finished"
    assert finished == replay.finished


class Replay:
    def __init__(self, factory: Factory, day: Day, variation: Variation) -> None:
        self.factory = factory
        self.variation = variation
        self.orders = {order.id: order for order in day.orders}
        self.steps_left = {
            order.id: [s for s in factory.steps if s in factory.models[order.model].minutes]
            for order in day.orders
        }
        self.jobs: dict[str, tuple[Trio, int]] = {}  # order -> what is being done, its end
        self.colours: dict[str, str] = {}  # machine -> the last colour painted
        self.finished: dict[str, int | None] = dict.fromkeys(self.orders)

    def busy(self) -> set[str]:
        return {name for trio, _ in self.jobs.values() for name in (trio.worker, trio.machine)}

    def is_present(self, worker: str, minute: int) -> bool:
        shift = self.factory.shifts[self.factory.workers[worker].shift]
        opens = self.factory.opens
        return parse_time(shift.start, opens) <= minute < parse_time(shift.end, opens)

    def possible(self, minute: int) -> set[tuple[str, str, str | None]]:
        """Each order that can go on, with each worker and each last colour of a machine."""
        busy = self.busy()
        workers = [
            (name, worker.speed)
            for name, worker in self.factory.workers.items()
            if name not in busy and self.is_present(name, minute)
        ]
        machines = {
            (machine.step, self.colours.get(machine.id))
            for machine in self.factory.machines
            if machine.id not in busy
        }
        return {
            (order, worker, colour)
            for order, steps in self.steps_left.items()
            if steps and order not in self.jobs and self.orders[order].release <= minute
            for step, colour in machines
            if step == steps[0]
            for worker, speed in workers
            if step in speed
        }

    def start(self, choice: Event) -> None:
        trio, order = choice.trio, self.orders[choice.trio.order]
        colour = self.colours.get(trio.machine)
        possible = self.possible(choice.minute)
        # Released, not in work, a worker who is there, free and able, a free machine.
        assert (order.id, trio.worker, colour) in possible, f"not allowed: {choice}"
        assert trio.machine not in self.busy(), f"the machine is busy: {choice}"
        assert choice.options == len(possible), f"{len(possible)} were possible: {choice}"
        step_of = {machine.id: machine.step for machine in self.factory.machines}
        assert trio.step == step_of[trio.machine] == self.steps_left[order.id][0], choice

        self.check_planned_minutes(trio, order, colour)
        percent = self.variation[order.id][trio.step]
        real = max((trio.planned_minutes * percent + 50) // 100, 1)
        self.jobs[order.id] = (trio, choice.minute + real + trio.paint_change_minutes)
        if trio.step == self.factory.paint_change.step and order.colour is not None:
            self.colours[trio.machine] = order.colour

    def check_planned_minutes(self, trio: Trio, order: Order, colour: str | None) -> None:
        planned = effective_duration(
            self.factory, order.model, trio.step, trio.worker, order.quantity
        )
        assert trio.planned_minutes == planned, f"{planned} minutes expected: {trio}"
        changes = None not in (colour, order.colour) and colour != order.colour
        cost = self.factory.paint_change.minutes if changes else 0
        assert trio.paint_change_minutes == cost, f"{order.colour} after {colour}: {trio}"

    def end(self, event: Event) -> None:
        job = self.jobs.pop(event.trio.order, None)
        assert job == (event.trio, event.minute), f"expected {job}, got {event}"
        self.steps_left[event.trio.order].pop(0)
        if not self.steps_left[event.trio.order]:
            self.finished[event.trio.order] = event.minute
