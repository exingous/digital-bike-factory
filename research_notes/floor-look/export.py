"""Throwaway: writes sketch.html, one real day of the factory played by two methods.

uv run python research_notes/floor-look/export.py
"""

import json
from pathlib import Path

from bikefactory.factory import load_factory
from bikefactory.orders import MINUTES_PER_DAY, orders_in_a_row
from bikefactory.rules import load_network
from bikefactory.runs import training
from bikefactory.simulator import BlockedEvent, BreakdownEvent, JobEvent, RepairEvent, RideEvent

HERE = Path(__file__).parent
WEEK, DAY, OPEN = 3, 3, 960
WAITS, WORKS, STUCK, OUTSIDE, RIDES, GONE, NOT_STARTED, PAUSED = range(8)

factory = load_factory(Path("data/factory.json"))
steps = list(factory.steps)
machines = [machine.id for machine in factory.machines]
begin = (DAY - 1) * MINUTES_PER_DAY
with training(factory) as runs:
    run = runs.run(WEEK)
orders = orders_in_a_row(run.days)


def told(rule):
    played = run.start()
    played.play(rule)
    path = {order.id: [[order.release, NOT_STARTED, 0]] for order in orders}
    rides, broken, breaks = [], {}, []
    for event in played.log():
        now = event.minute
        match event:
            case JobEvent(what="start", trio=trio):
                path[trio.order].append([now, WORKS, machines.index(trio.machine)])
            case JobEvent(what="end", trio=trio):
                path[trio.order].append([now, OUTSIDE, machines.index(trio.machine)])
            case JobEvent(what="pause", trio=trio):
                path[trio.order].append([now, PAUSED, machines.index(trio.machine)])
            case BlockedEvent():
                state = OUTSIDE if event.what == "moved on" else STUCK
                path[event.order].append([now, state, machines.index(event.machine)])
            case RideEvent(ride=ride):
                machine, step = machines.index(ride.machine), steps.index(ride.next_step)
                path[ride.order] += [
                    [ride.fetches, RIDES, machine, step, ride.arrives],
                    [ride.arrives, WAITS, step],
                ]
                rides.append([ride.cart, now, ride.fetches, ride.arrives, machine, step])
            case BreakdownEvent():
                broken[event.breakdown.machine] = now
            case RepairEvent(what="repaired"):
                machine = event.repair.machine
                breaks.append([machines.index(machine), broken.pop(machine), now])
    breaks += [[machines.index(machine), since, 10**6] for machine, since in broken.items()]
    result = []
    for order in orders:
        moves = path[order.id]
        if moves[-1][1] == OUTSIDE:  # it left its last machine
            moves[-1] = [moves[-1][0], GONE, 0]
        # The last thing before this day, and all of this day.
        first = max((n for n, move in enumerate(moves) if move[0] <= begin), default=0)
        shown = [[move[0] - begin, *move[1:]] for move in moves[first:] if move[0] < begin + OPEN]
        for move in shown:
            if move[1] == RIDES:
                move[4] -= begin
        if shown and not (shown[0][1] == GONE and len(shown) == 1 and shown[0][0] < 0):
            result.append(
                {"o": order.id.split()[-1], "m": order.model, "c": order.colour, "r": order.rush,
                 "d": order.deadline - begin, "p": shown}
            )
    in_day = [
        [cart, *(minute - begin for minute in when), machine, step]
        for cart, *when, machine, step in rides
        if begin <= when[0] < begin + OPEN
    ]
    return {
        "orders": result,
        "rides": in_day,
        "broken": [[m, a - begin, b - begin] for m, a, b in breaks if b > begin and a < begin + OPEN],
    }


signs = {step: letter for letter, step in factory.map.signs.items()}
seen = {}
names = []
for machine in factory.machines:
    seen[machine.step] = seen.get(machine.step, 0) + 1
    names.append(signs[machine.step] + str(seen[machine.step]))
data = {
    "squares": [row.split() for row in factory.map.squares],
    "steps": steps,
    "areas": [signs[step].lower() for step in steps],
    "machines": names,
    "sides": [
        {"name": "Closest deadline first", **told("closest-deadline")},
        {"name": "Neural network", **told(load_network().rule)},
    ],
}
page = (HERE / "sketch.template.html").read_text("utf-8")
(HERE / "sketch.html").write_text(
    page.replace("/*DATA*/", json.dumps(data, separators=(",", ":"))), "utf-8"
)
for side in data["sides"]:
    stuck = 0
    for order in side["orders"]:
        for now, after in zip(order["p"], [*order["p"][1:], [OPEN]]):
            if now[1] == STUCK:
                stuck += min(after[0], OPEN) - max(now[0], 0)
    print(side["name"], len(side["orders"]), "orders,", round(stuck / 60), "machine hours blocked")
