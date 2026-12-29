"""What a visitor sees of finished bikes that wait beside their machine (D-075)."""

import json
from pathlib import Path
from typing import Any

import pytest
from test_web_page import ask_node, for_page, shorter

from bikefactory.factory import load_factory
from bikefactory.orders import MINUTES_PER_DAY, orders_in_a_row
from bikefactory.rules import ExpertSettings, load_expert
from bikefactory.runs import Run, Runs
from bikefactory.simulator import BlockedEvent, Event, JobEvent, RideEvent, rule_for_rust
from bikefactory.website_files import factory_for_page

ROOT = Path(__file__).parents[1]

# Which bikes are beside which machine and which are stuck on one, every minute, written down when
# it changes. And what one reads at some minutes.
ASK_WHERE_THEY_WAIT = """
import { floorAt } from "./src/day.ts";
import { latest, movesOf } from "./src/moves.ts";
import { cartRuleAt, sentence } from "./src/words.ts";

const { week, factory, rule, reads } = asked;
const start = openWeek(factory, week);
const moves = movesOf(factory, week, await playWeek(start, { rule }), waysOf(start));
const seen = [];
for (let minute = 0, before; minute < week.days * 24 * 60; minute++) {
  const now = [];
  const floor = floorAt(factory, moves, minute);
  floor.machines.forEach(({ beside, bikes }, machine) => {
    for (const { number, noRoomBefore } of beside) {
      const place = latest(moves.orders[number].places, minute, ({ from }) => from);
      const hasPlace = place !== undefined && minute < place.until;
      if (hasPlace === (noRoomBefore !== undefined)) throw new Error(`place of ${number}`);
      now.push([number, machine, noRoomBefore === undefined ? "beside" : "no room"]);
    }
    for (const { number, stuck } of bikes) {
      if (!stuck) continue;
      // Where the page says that a bike has no place before its next step, that area is full.
      const area = floor.areas[stuck.nextStep];
      if (stuck.waitsFor === "room" && !area.full) throw new Error(`not full at ${minute}`);
      now.push([number, machine, "stuck"]);
    }
  });
  now.sort((one, other) => one[0] - other[0]);
  if (JSON.stringify(now) !== before) seen.push([minute, now]);
  before = JSON.stringify(now);
}
console.log(JSON.stringify(seen));
for (const [minute, thing] of reads) {
  const floor = floorAt(factory, moves, minute);
  const sign = typeof thing === "number" ? factory.machines[thing].sign : thing;
  const said = sentence({ factory, moves, floor }, sign);
  console.log(JSON.stringify([said, cartRuleAt(moves, minute) ?? null]));
}
"""


def where_they_wait(
    log: list[Event], minutes: int, last_steps: dict[str, str], machines: list[str]
) -> list[list[Any]]:
    """From the log alone: who is stuck on a machine or beside one, each minute that changes. By
    the number of the bike: its place in `last_steps`."""
    bikes = list(last_steps)
    changes: dict[int, list[tuple[str, str | None, str]]] = {0: []}
    for event in log:
        match event:
            case JobEvent(what="end", trio=job) if job.step != last_steps[job.order]:
                changes.setdefault(event.minute, []).append((job.order, job.machine, "beside"))
            case BlockedEvent(what=what):
                kind = {"put beside": "no room", "moved on": "beside"}.get(what, "stuck")
                changes.setdefault(event.minute, []).append((event.order, event.machine, kind))
            case RideEvent(ride=ride):
                changes.setdefault(ride.fetches, []).append((ride.order, None, "gone"))
    here: dict[str, tuple[str, str]] = {}
    said: list[list[Any]] = []
    for minute in sorted(changes):
        for bike, machine, kind in changes[minute]:
            if machine is None:
                here.pop(bike, None)
            else:
                here[bike] = machine, kind
        now = sorted([bikes.index(b), machines.index(m), kind] for b, (m, kind) in here.items())
        if minute < minutes and (not said or now != said[-1][1]):
            said.append([minute, now])
    return said


@pytest.mark.usefixtures("browser_version")
def test_one_sees_and_reads_which_finished_bikes_wait_beside_their_machine() -> None:
    factory = load_factory(ROOT / "data/factory-with-bikes-beside.json")
    run: Run = shorter(Runs(factory, "tuning").run(1))
    expert = load_expert(ROOT / "data/expert-rule.json").rule
    assert isinstance(expert, ExpertSettings)
    simulation = run.start()
    simulation.play(expert)
    log = simulation.log()
    last_steps = {
        bike: [step for step in factory.steps if step in factory.models[order.model].minutes][-1]
        for order in orders_in_a_row(run.days)
        for bike in order.bikes
    }
    bikes = list(last_steps)
    machines = [machine.id for machine in factory.machines]
    expected = where_they_wait(log, len(run.days) * MINUTES_PER_DAY, last_steps, machines)

    # A bike that waits alone beside its machine for a while, until it gets its place.
    blocked = [e for e in log if isinstance(e, BlockedEvent)]
    put, moved = next(
        (put, moved)
        for put in blocked
        if put.what == "put beside"
        for moved in [e for e in blocked if (e.what, e.order) == ("moved on", put.order)]
        if moved.minute > put.minute + 5
        and [bikes.index(put.order), machines.index(put.machine), "no room"]
        in latest(expected, put.minute)
        and sum(m == machines.index(put.machine) for _, m, _ in latest(expected, put.minute)) == 1
    )
    machine = machines.index(put.machine)
    reads = [
        (put.minute, machine),
        (put.minute, f"bike {bikes.index(put.order)}"),
        (moved.minute, machine),
    ]

    week = for_page(run)
    asked = {
        "week": week["week"],
        "factory": factory_for_page(factory) | {"numbers": week["numbers"]},
        "rule": rule_for_rust(expert),
        "reads": reads,
    }
    seen, *says = map(json.loads, ask_node(ASK_WHERE_THEY_WAIT, asked))

    assert any(kind == "no room" for _, now in expected for _, _, kind in now)
    assert seen == expected
    before = f"until there is room before {put.next_step}."
    assert f"A finished bike waits beside it {before}" in says[0][0]
    assert " waits beside " in says[1][0]
    assert says[1][0].endswith(before)
    assert before not in says[2][0]
    assert {rule for _, rule in says} == {"Finished bikes may wait beside their machine today."}

    # With a no, and in a factory without the rule, where nothing is said about it.
    no = expert.model_copy(update={"bikes_may_wait_beside": False})
    asked |= {"rule": rule_for_rust(no), "reads": reads[:1]}
    _, said = map(json.loads, ask_node(ASK_WHERE_THEY_WAIT, asked))
    assert said[1] == "Today finished bikes stay on their machine until there is room."
    without = load_factory(ROOT / "data/factory.json")
    week = for_page(shorter(Runs(without, "tuning").run(1)))
    asked |= {"week": week["week"], "rule": rule_for_rust(expert)}
    asked["factory"] = factory_for_page(without) | {"numbers": week["numbers"]}
    nothing, said = map(json.loads, ask_node(ASK_WHERE_THEY_WAIT, asked))
    assert said[1] is None
    assert not any(kind == "no room" for _, now in nothing for _, _, kind in now)


def latest(said: list[list[Any]], minute: int) -> list[list[Any]]:
    here: list[list[Any]] = [now for when, now in said if when <= minute][-1]
    return here
