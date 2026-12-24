"""Write web/src/day.json, the recorded day that the website shows: `make recorded-day`.

The same day is played by two methods, and everything on the page comes from their logs. The
expert rule plays it too, for its results only (D-039). web/src/day.ts describes the same file.
"""

import json
from bisect import bisect_right
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from bikefactory.factory import Factory, load_factory, minute_of_day
from bikefactory.orders import MINUTES_PER_DAY, Order, open_minutes, orders_in_a_row
from bikefactory.rules import ABOUT, RuleName, method_called
from bikefactory.runs import Runs
from bikefactory.simulator import (
    BlockedEvent,
    BreakdownEvent,
    Event,
    JobEvent,
    RepairEvent,
    RideEvent,
    Simulation,
)

FILE = Path("web/src/day.json")  # relative to the repository root
# The first of the weeks that nobody learned from or was picked on (learning.UNSEEN_WEEKS), so the
# network has not met it. Chosen before looking at the result.
WEEK = 2601
DAY = 3  # Wednesday: far enough from the empty factory of Monday morning
SIDES: tuple[RuleName, RuleName] = ("closest-deadline", "network")

Move = list[int | str]  # [minute, what, ...where], as `Move` in day.ts
Span = tuple[int, int]  # from this minute to that one


def recorded_day() -> str:
    """The content of the file."""
    factory = load_factory(Path("data/factory.json"))
    run = Runs(factory, "tuning").run(WEEK)
    orders = orders_in_a_row(run.days)
    played: dict[RuleName, _Played] = {}
    for name in (*SIDES, "expert"):
        simulation = run.start()
        simulation.play(method_called(name).rule)
        played[name] = _Played(factory, orders, simulation)
    assert factory.map is not None
    signs = {step: letter for letter, step in factory.map.signs.items()}
    day = {
        "week": WEEK,
        "opens": minute_of_day(factory.opens),
        "minutes": open_minutes(factory),
        "workers": len(factory.workers),
        "ordersPerDay": factory.orders_per_day,
        "squares": [row.split() for row in factory.map.squares],
        "machines": _machines(factory, signs),
        "areas": [
            {"sign": signs[step].lower(), "places": factory.waiting_places(step)}
            for step in factory.steps
        ],
        "sides": [played[name].side(ABOUT[name].title) for name in SIDES],
        "expert": played["expert"].results(),
    }
    return json.dumps(day, separators=(",", ":")) + "\n"


def _machines(factory: Factory, signs: dict[str, str]) -> list[dict[str, str]]:
    """In the order of the factory file; the second machine for Weld stands at W2 on the map."""
    machines = []
    for place, machine in enumerate(factory.machines):
        number = sum(other.step == machine.step for other in factory.machines[: place + 1])
        machines.append(
            {"sign": f"{signs[machine.step]}{number}", "name": f"{machine.step} {number}"}
        )
    return machines


class _Played:
    """The whole week as one method played it. What it gives is about the day: minutes count from
    that morning, and what began earlier has a minute below 0."""

    def __init__(self, factory: Factory, orders: Sequence[Order], played: Simulation) -> None:
        self.morning = (DAY - 1) * MINUTES_PER_DAY
        self.minutes = open_minutes(factory)
        self.orders = orders
        self.finished = played.finished()
        self.moves: dict[str, list[Move]] = {order.id: [] for order in orders}
        self.painted: dict[str, int] = {}
        self.carts: list[list[Move]] = [
            [] for _ in range(factory.carts.number if factory.carts else 0)
        ]
        self.broken: list[tuple[int, int, int]] = []  # machine, from, to
        self._read(factory, played.log())

    def _read(self, factory: Factory, log: Iterable[Event]) -> None:
        machines = [machine.id for machine in factory.machines]
        steps = list(factory.steps)
        next_steps = {
            order.id: _next_steps(steps, factory.models[order.model].minutes)
            for order in self.orders
        }
        broke: dict[str, int] = {}
        for event in log:
            now = event.minute - self.morning
            match event:
                case JobEvent(what="start", trio=trio):
                    self.moves[trio.order].append([now, "works", machines.index(trio.machine)])
                case JobEvent(what="pause", trio=trio):  # put aside, before the same step
                    self.moves[trio.order].append([now, "waits", steps.index(trio.step)])
                case JobEvent(what="end", trio=trio):
                    if trio.step == factory.paint_change.step:
                        self.painted[trio.order] = now
                    machine, after = machines.index(trio.machine), next_steps[trio.order][trio.step]
                    self.moves[trio.order].append(
                        [now, "gone"] if after is None else [now, "beside", machine, after]
                    )
                case BlockedEvent():
                    machine, after = machines.index(event.machine), steps.index(event.next_step)
                    what = "beside" if event.what == "moved on" else "blocked"
                    self.moves[event.order].append([now, what, machine, after])
                case RideEvent(ride=ride):
                    fetches, arrives = ride.fetches - self.morning, ride.arrives - self.morning
                    cart, machine = ride.cart - 1, machines.index(ride.machine)
                    after = steps.index(ride.next_step)
                    self.moves[ride.order] += [
                        [fetches, "rides", cart, after],
                        [arrives, "waits", after],
                    ]
                    self.carts[cart] += [[fetches, "machine", machine], [arrives, "area", after]]
                case BreakdownEvent():
                    broke[event.breakdown.machine] = now
                case RepairEvent(what="repaired", repair=repair):
                    since = broke.pop(repair.machine)
                    self.broken.append((machines.index(repair.machine), since, now))
        # Not repaired before the end of the week.
        self.broken += [
            (machines.index(machine), since, self.minutes + 1) for machine, since in broke.items()
        ]

    def side(self, name: str) -> dict[str, Any]:
        """Everything the page needs to draw this factory at any minute of the day."""
        orders = []
        for number, order in enumerate(self.orders):
            moves = self._today(self.moves[order.id])
            if not moves or moves[0][1] == "gone":
                continue  # still on paper tonight, or gone before this morning
            orders.append(
                {
                    "number": number,
                    "colour": order.colour,
                    "rush": order.rush,
                    "deadline": order.deadline - self.morning,
                    "painted": self.painted.get(order.id),
                    "moves": moves,
                }
            )
        return {
            "name": name[0].upper() + name[1:],
            "orders": orders,
            "carts": [self._today(stops) for stops in self.carts],
            "broken": [span for span in self.broken if span[2] > 0 and span[1] <= self.minutes],
            "results": self.results(),
        }

    def _today(self, moves: Sequence[Move]) -> list[Move]:
        """Where it was in the morning, and all that came after, until closing time."""
        # Of several moves in one minute, only the last one can be seen.
        last = {int(move[0]): move for move in moves}
        minutes = sorted(last)
        first = max(bisect_right(minutes, 0) - 1, 0)
        return [last[minute] for minute in minutes[first:] if minute <= self.minutes]

    def results(self) -> dict[str, Any]:
        """The minutes that the page counts to know the numbers of any moment."""
        late, finished = [], []
        for order in self.orders:
            deadline = order.deadline - self.morning
            end = self.finished[order.id]
            done = None if end is None else end - self.morning
            if done is not None and done < 0:
                continue  # not here today
            if done is not None and done <= self.minutes:
                finished.append(done)
            if deadline < self.minutes and (done is None or done > deadline):
                late.append(max(deadline + 1, 0))
        return {"late": sorted(late), "finished": sorted(finished), "blocked": self._blocked()}

    def _blocked(self) -> list[Span]:
        """When a machine stood still because its bike could not leave. Not while it was broken:
        then it would have stood still anyway."""
        spans: list[Span] = []
        for moves in self.moves.values():
            ends = [int(move[0]) for move in moves[1:]] + [self.minutes]
            for (start, what, *where), end in zip(moves, ends, strict=True):
                if what != "blocked":
                    continue
                left, end = max(int(start), 0), min(end, self.minutes)
                for machine, broke, repaired in sorted(self.broken):
                    if machine == where[0] and broke < end and repaired > left:
                        spans.append((left, broke))
                        left = repaired
                spans.append((left, end))
        return sorted((start, end) for start, end in spans if start < end)


def _next_steps(steps: Sequence[str], needed: Iterable[str]) -> dict[str, int | None]:
    """Step -> place in `steps` of the one after it; None after the last."""
    own = [step for step in steps if step in set(needed)]
    after = [steps.index(step) for step in own[1:]]
    return dict(zip(own, [*after, None], strict=True))


if __name__ == "__main__":
    text = recorded_day()
    FILE.write_text(text, encoding="utf-8")
    print(f"{FILE}: {len(text) // 1000} kB")
