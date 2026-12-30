"""The website plays a real week by itself, and can be put online. The page's own TypeScript answers
here, with the Rust code that a browser gets."""

import bisect
import itertools
import json
import math
import random
import subprocess
from collections import Counter
from collections.abc import Iterator, Sequence
from contextlib import nullcontext
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any, get_args

import pytest
from random_days import (
    needing_reputation,
    small_breakdowns,
    small_day,
    small_factory,
    with_carts,
    with_conversions,
    with_express_parts,
    with_large_machines,
    with_mechanics_called_in,
    with_mechanics_who_stay,
    with_reputation,
    with_stock,
)
from what_happened import (
    Played,
    energy_of_steps,
    late_orders_at,
    money_at,
    numbers_at,
    play,
    route_at,
    what_happened,
    why_at_each_minute,
)

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import (
    MINUTES_PER_DAY,
    Day,
    Order,
    bikes_in_a_row,
    open_minutes,
    orders_in_a_row,
    weeks_of_orders,
)
from bikefactory.results import run_numbers
from bikefactory.rules import (
    ALL_FACTS,
    ExpertSettings,
    Network,
    Rule,
    RuleName,
    Weights,
    method_called,
    new_network,
    rule_for_rust,
)
from bikefactory.runs import Kind, Pool, Run, Runs, luck_for_rust, training
from bikefactory.simulator import (
    AskedForEvent,
    Breakdown,
    BreakdownEvent,
    CallEvent,
    CartRuleEvent,
    ConversionEvent,
    DeliveryEvent,
    Event,
    ExpressEvent,
    JobEvent,
    LessonEvent,
    RepairEvent,
    RideEvent,
    WaitEvent,
    colours_of,
    draw_variation,
    factory_for_rust,
    run_for_rust,
)
from bikefactory.stock import kinds
from bikefactory.website_files import FACTORY, FOLDER, factory_for_page, website_files

ROOT = Path(__file__).parents[1]
# The small factory of the website. The browser must play it, with who was made for it, as Python.
WEBSITE = load_factory(ROOT / FACTORY)
# What the page draws for data/factory.json. The tests that work out in Python what one sees are
# about that factory: what_happened.py knows nothing of material, seasonal people or lessons, which
# have tests of their own.
DRAWN = factory_for_page(load_factory(ROOT / "data/factory.json"))
type Square = tuple[int, int]  # row and column

VICTOR, WANDA = 0, 1  # the mechanics, by their places in the factory file: early and late shift
MONDAY, WEDNESDAY, THURSDAY = [day * MINUTES_PER_DAY for day in (0, 2, 3)]
MOMENTS = [
    (morning, morning + minutes)
    for morning in (MONDAY, WEDNESDAY)
    for minutes in (0, 125, 300, 540, 700, 960)  # after 08:00; 960 is midnight
]
WEEK_IS_OVER = 5 * MINUTES_PER_DAY + 960  # Saturday at midnight

# A paint booth, on Monday at 09:15: its new part comes on Wednesday at 16:10.
FOR_A_VAN = [Breakdown(MONDAY + 75, "paint-3", "large", 120, wait_for_part_minutes=55 * 60 - 5)]
# On Monday at 16:00 the first repair still needs 1h54 (194 minutes from 14:40 on), and on Wednesday
# at midnight the last one 2h11 (291 from 21:20 on). The one in between waits for the next mechanic.
FOR_STAYS = [
    Breakdown(MONDAY + 400, "bend-2", "medium", 194),
    Breakdown(MONDAY + 450, "paint-1", "medium", 300),
    Breakdown(WEDNESDAY + 800, "test-2", "medium", 291),
]
# On Wednesday Victor is busy from 08:30 to 12:00, and at 09:33 something breaks for Wanda, who is
# at home. On Thursday she is busy from 18:00 to 22:54, and at 18:41 something breaks for him.
FOR_CALLS = [
    Breakdown(WEDNESDAY + 30, "weld-1", "medium", 210),
    Breakdown(WEDNESDAY + 93, "wheels-1", "medium", 177),
    Breakdown(THURSDAY + 600, "assemble-4", "medium", 294),
    Breakdown(THURSDAY + 641, "assemble-1", "small", 40),
]

START = """
import { readFileSync } from "node:fs";
import { initSync, MadeUpRun, Simulation } from "../rust/web/pkg/bikefactory_core.js";
import { playWeek, waysOf } from "./src/simulator.ts";

initSync({ module: readFileSync("../rust/web/pkg/bikefactory_core_bg.wasm") });
const asked = JSON.parse(readFileSync(0, "utf8"));
// The weeks of these tests are not only those that the page makes up by itself.
const openWeek = ({ numbers }, week) => {
  const { orders, percents, breakdowns, needs_reputation, plan } = week;
  const bikes = orders.flatMap(({ quantity, ...bike }) => Array(quantity).fill(bike));
  return new Simulation(numbers, bikes, percents, breakdowns, needs_reputation, plan);
};
"""

# One line for each week and method.
PLAY_WEEKS = """
for (const { numbers, week, rules } of asked) {
  const start = openWeek({ numbers }, week);
  for (const rule of rules) {
    console.log(JSON.stringify(await playWeek(start, { rule })));
  }
}
"""

# One line for each week and method: its numbers, all that is on the screen, every ride of its
# carts, and who walks where. The page is asked at each minute, but only what has changed is written
# down.
ASK_THE_PAGE = """
import { booksOf, linesOf } from "./src/money.ts";
import { cartsAt } from "./src/carts.ts";
import { floorAt, numbersAt } from "./src/day.ts";
import { jamAt, lateIn, waitsOf } from "./src/jams.ts";
import { movesOf, resultsOf } from "./src/moves.ts";
import { routeOf } from "./src/route.ts";
import { walkerAt, walksOf } from "./src/walks.ts";
import { chainFrom, ordersOnPaper, reasonOf } from "./src/why.ts";

const factory = asked[0].drawn; // the same for all of them

const look = (where, { colour, rush, late }) =>
  [where, colour ?? "bare", ...(rush ? ["rush"] : []), ...(late ? ["late"] : [])].join(" ");
const person = ({ onShift, machine }) =>
  machine === undefined ? (onShift ? "free" : "home") : `at ${machine}${onShift ? "" : ", late"}`;

function onScreen(floor, carts) {
  const seen = {};
  floor.machines.forEach(({ state, job, bikes, beside }, n) => {
    const { from, to } = (state === "changes colour" && job.newColour) || {};
    seen[`machine ${n}`] = from ? `${from} to ${to}` : state;
    for (const bike of bikes) seen[`order ${bike.number}`] = look(`on ${n}`, bike);
    for (const bike of beside) seen[`order ${bike.number}`] = look(`beside ${n}`, bike);
  });
  floor.areas.forEach(({ onPaper, slots, full }, n) => {
    seen[`area ${n}`] = `${onPaper} ${slots.filter((slot) => slot === "kept").length} ${full}`;
    for (const slot of slots) {
      if (slot?.number !== undefined) seen[`order ${slot.number}`] = look(`in ${n}`, slot);
    }
  });
  floor.workers.forEach((worker, n) => { seen[`worker ${n}`] = person(worker); });
  floor.mechanics.forEach((mechanic, n) => { seen[`mechanic ${n}`] = person(mechanic); });
  carts.forEach(({ carries }, n) => {
    seen[`cart ${n}`] = carries.toSorted((a, b) => a - b).join(" ") || "empty";
  });
  return seen;
}

/** Why each machine does what it does, and since when each jam goes on. */
function whyAt(factory, moves, floor) {
  const why = {};
  factory.areas.forEach((_, step) => {
    const jam = jamAt(moves, step, floor.minute);
    if (jam) why[`jam ${step}`] = `${jam.from}: ${jam.machines.sort((a, b) => a - b).join(" ")}`;
  });
  factory.machines.forEach((_, machine) => {
    const { why: what, ...about } = reasonOf(factory, moves, floor, machine);
    if (about.waitsFor === "room") {
      const chain = chainFrom(factory, moves, floor, about.nextStep).map(({ step }) => step);
      about.chain = chain.join(" ");
    }
    const known = Object.entries(about).filter(([, value]) => value !== undefined);
    why[`why ${machine}`] = [what, ...known.map(([name, value]) => `${name} ${value}`)].join(", ");
  });
  return why;
}

const WEEK_IS_OVER = 5 * 24 * 60 + 960;
async function play(factory, week, method, moments) {
  const minutes = week.days * 24 * 60;
  const start = openWeek(factory, week);
  const run = await playWeek(start, method);
  const { moneyUntil } = run;
  const moves = movesOf(factory, week, run, waysOf(start));
  const numbers = moments.map(([morning, now]) => ({
    ...numbersAt(resultsOf(factory, moves, morning), now),
    onPaper: ordersOnPaper(moves, now).length,
  }));
  const money = [...moments.map(([, now]) => now), WEEK_IS_OVER].map((now) => {
    const books = booksOf(moneyUntil(now), now);
    return { ...books, lines: Object.values(linesOf(factory, moves, books)).flat() };
  });
  const screen = {};
  let before = {};
  for (let minute = 0; minute < minutes; minute++) {
    const floor = floorAt(factory, moves, minute);
    const carts = cartsAt(factory, moves.rides, minute);
    const seen = { ...onScreen(floor, carts), ...whyAt(factory, moves, floor) };
    for (const thing of new Set([...Object.keys(before), ...Object.keys(seen)])) {
      if (before[thing] !== seen[thing]) (screen[thing] ??= []).push([minute, seen[thing] ?? ""]);
    }
    before = seen;
  }
  // The squares under each cart, looked at ten times a minute.
  const under = moves.rides.map(() => []);
  for (let tenth = 0; tenth < 10 * minutes; tenth++) {
    cartsAt(factory, moves.rides, tenth / 10).forEach(({ at: [x, y] }, cart) => {
      const [row, column] = [Math.floor(y), Math.floor(x)];
      const last = under[cart].at(-1);
      if (last?.[1] !== row || last?.[2] !== column) under[cart].push([tenth / 10, row, column]);
    });
  }
  // The squares under everybody who is there, looked at a hundred times in each minute with a walk.
  const steps = {};
  let last;
  for (let minute = 0; minute < minutes; minute++) {
    const floor = floorAt(factory, moves, minute);
    const walks = walksOf(factory, last ?? floor, floor);
    last = floor;
    for (const [who, walk] of [
      ...walks.workers.map((walk, n) => [`worker ${n}`, walk]),
      ...walks.mechanics.map((walk, n) => [`mechanic ${n}`, walk]),
    ]) {
      const seen = (steps[who] ??= []);
      for (let part = 0; part < (walk?.minutes ? 100 : 1); part++) {
        const [x, y] = walk ? walkerAt(walk, part / 100).at : [];
        const [row, column] = walk ? [Math.floor(y), Math.floor(x)] : [null, null];
        const before = seen.at(-1);
        if (before && before[1] === row && before[2] === column) continue;
        seen.push([minute + part / 100, row, column]);
      }
    }
  }
  const routes = moments.map(([, now]) =>
    moves.orders.map(({ number }) => routeOf(factory, moves, number, now)),
  );
  const late = moments.map(([, now]) =>
    factory.areas.map((_, step) => lateIn(floorAt(factory, moves, now), [step], run.run)),
  );
  const { rides } = moves;
  const waits = waitsOf(factory, moves);
  // How many places the bikes took that waited for a cart beside each machine.
  const beside = factory.machines.map(() => 0);
  for (const { what, machine, place } of moves.orders.flatMap((order) => order.moves)) {
    if (what === "beside") beside[machine] = Math.max(beside[machine], place + 1);
  }
  const all = { numbers, money, screen, rides, under, steps, routes, late, waits, beside };
  console.log(JSON.stringify(all));
}

for (const { week, numbers, rules, moments } of asked) {
  for (const rule of rules) await play({ ...factory, numbers }, week, { rule }, moments);
}
"""


# One line for each hour that the factory is open: the money of the real week, and that of a week in
# which every machine breaks a minute later.
BREAK_EVERYTHING_LATER = """
const read = (name) => JSON.parse(readFileSync(`src/files/${name}.json`, "utf8"));
const [methods, { week, numbers, drawn }] = [read("methods"), asked];
const factory = { ...drawn, numbers };
const rule = methods.find(({ name }) => name === "closest-deadline");
const real = await playWeek(openWeek(factory, week), rule);
for (let day = 0; day < week.days; day++) {
  for (let hour = 0; hour < 16; hour++) {
    const now = day * 24 * 60 + hour * 60 + 30;
    const breakdowns = factory.machines.map((_, machine) => (
      { minute: now + 1, machine, size: 0, hands_on_minutes: 1, wait_for_part_minutes: 99999 }
    ));
    breakdowns.unshift(...week.breakdowns.filter(({ minute }) => minute <= now));
    const other = await playWeek(openWeek(factory, { ...week, breakdowns }), rule);
    console.log(JSON.stringify({
      now,
      before: JSON.stringify(real.moneyUntil(now)),
      same: JSON.stringify(other.moneyUntil(now)),
      wouldEnd: real.profit,
      ends: other.profit,
    }));
  }
}
"""


def ask_node(script: str, asked: object) -> list[str]:
    node = subprocess.run(
        ["node", "--input-type=module", "--eval", START + script],
        cwd=ROOT / "web",
        input=json.dumps(asked),
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    return node.stdout.splitlines()


@dataclass(frozen=True)
class PlayedTwice(Played):
    """By Python and by the page."""

    happened: dict[str, list[str]]  # in Python: what_happened.py
    page: Any


def week_of_a_conversion() -> Run:
    """On Monday at 22:49 `CONVERTS` begins to turn Decals 1 into a machine for wheels. Here it
    breaks half an hour later. Another conversion succeeds."""
    run = shorter(Runs(load_factory(ROOT / "data/factory.json"), "tuning").run(5019))
    breaks = Breakdown(MONDAY + 919, "decals-1", "small", hands_on_minutes=5)
    return replace(run, breakdowns=(*run.breakdowns, breaks))


# As tuned, the expert rule hardly ever converts a machine. This one likes it more.
EXPERT = method_called("expert").rule
assert isinstance(EXPERT, ExpertSettings)
CONVERTS = EXPERT.model_copy(update={"conversion_must_ease": 1.0})


VANS, STAYS, CALLS = "express_parts", "mechanic_stays", "mechanic_called_in"

# The genetic algorithm, if it had learned to put off a job that needs another colour, and a repair
# of more than two hours.
GENETIC = method_called("genetic").rule
assert isinstance(GENETIC, Weights)
WAITS = Weights(
    dict.fromkeys(ALL_FACTS, 0.0)
    | dict(GENETIC.root)
    | {"later: length of its colour change": 1, "later: always 1": -0.2}
    | {"repair later: length of the repair": 1, "repair later: always 1": -1}
)


def website_week(
    week: int,
    *allowed: str,
    breakdowns: Sequence[Breakdown] | None = None,
    reputation: int | None = None,
) -> Run:
    """`breakdowns`: instead of those that were made up. `allowed`: what is still switched off in
    the factory file. `VANS`: parts can come by van. `STAYS`: mechanics stay after the shift to end
    a repair. `CALLS`: they come from home for it. `reputation`: late orders cost it, and it begins
    with so many points."""
    factory = load_factory(ROOT / "data/factory.json")
    if reputation is not None:
        rules = load_factory(ROOT / "data/factory-with-reputation.json").reputation
        assert rules is not None
        rules = rules.model_copy(update={"starts_at": reputation})
        factory = factory.model_copy(update={"reputation": rules})
    for name in allowed:
        switched_on = getattr(factory, name).model_copy(update={"allowed": True})
        factory = factory.model_copy(update={name: switched_on})
    run = shorter(Runs(factory, "website").run(week))
    return run if breakdowns is None else replace(run, breakdowns=tuple(breakdowns))


def with_large(run: Run) -> Run:
    """With one of each kind of large machine (D-063): one for 2 bikes, one that does 2 steps in one
    go, a tunnel, and one where 4 people work at 4 bikes."""
    data = json.loads(run.factory.model_dump_json())
    machines = {machine["id"]: machine for machine in data["machines"]}
    machines["cut-1"] |= {"also": ["Bend"], "in_one_go": True, "bikes": 4, "minutes": 6}
    machines["weld-1"] |= {"bikes": 2, "minutes": 14}
    machines["paint-1"] |= {"bikes": 6, "people": 2, "minutes": 20}
    machines["drivetrain-1"] |= {"also": ["Assemble"], "in_one_go": True}
    machines["drivetrain-1"] |= {"bikes": 4, "people": 4, "minutes": 40}
    return replace(run, factory=Factory.model_validate(data))


def with_waiting(run: Run) -> Run:
    return replace(run, factory=run.factory.model_copy(update={"people_may_wait": True}))


def shorter(run: Run) -> Run:
    """Its first week and a day without new orders: minute by minute, three weeks take too long. All
    is due in a day or two instead of weeks, so that many bikes are late."""

    def soon(order: Order) -> Order:
        day, minute = divmod(
            order.release + (order.deadline - order.release) // 10, MINUTES_PER_DAY
        )
        # Never in the night, as in every made-up run: then at midnight.
        deadline = day * MINUTES_PER_DAY + min(minute, open_minutes(run.factory))
        return order.model_copy(update={"deadline": deadline})

    days = [
        day.model_copy(update={"orders": tuple(soon(order) for order in day.orders)})
        for day in (*run.days[:5], run.days[-1])
    ]
    breakdowns = [
        breakdown for breakdown in run.breakdowns if breakdown.minute < WEEK_IS_OVER - 960
    ]
    return replace(run, days=tuple(days), breakdowns=tuple(breakdowns))


def for_page(run: Run) -> dict[str, Any]:
    """The week as the page has it, and what the page must not see of it."""
    what_comes = run.days, run.variation, run.breakdowns
    of_the_season = run.season, run.days_with_orders, run.illnesses
    numbers = run_for_rust(run.factory, *what_comes, *of_the_season)
    orders, bikes = [], iter(numbers["orders"])
    for order in orders_in_a_row(run.days):
        first, *_ = [next(bikes) for _ in order.bikes]
        orders.append({"quantity": order.quantity, **first})
    colours = colours_of(run.factory, orders_in_a_row(run.days))
    shown = {"days": len(run.days), "colours": colours, "orders": orders}
    week = {**numbers, "factory": None, **shown}
    return {"week": week, "numbers": numbers["factory"], "drawn": DRAWN}


@pytest.fixture(scope="module")
def played(browser_version: None) -> list[PlayedTwice]:
    """Two weeks of the website, the first one by all methods. In the second one late orders cost
    reputation, and it begins with 70 points, so some never come. In a third week machines are
    converted, and the first one breaks meanwhile. In a fourth one a van brings a part, and in a
    fifth one mechanics stay after the shift twice. In the sixth one all three are possible, and a
    mechanic is called in twice. In the seventh one people wait on purpose, and in the last one some
    machines are large."""
    by: dict[RuleName, Rule] = {name: method_called(name).rule for name in get_args(RuleName)}
    games: list[tuple[Run, dict[RuleName, Rule]]] = [
        (website_week(1), by),
        (website_week(12, reputation=70), {"network": by["network"]}),
        (week_of_a_conversion(), {"expert": CONVERTS}),
        (website_week(3, VANS, breakdowns=FOR_A_VAN), {"expert": by["expert"]}),
        (website_week(4, STAYS, breakdowns=FOR_STAYS), {"expert": by["expert"]}),
        (website_week(5, VANS, STAYS, CALLS, breakdowns=FOR_CALLS), {"expert": by["expert"]}),
        (with_waiting(website_week(6)), {"genetic": WAITS}),
        (with_large(website_week(7)), {"expert": by["expert"]}),
    ]
    asked = []
    for run, rules in games:
        by_whom = {"rules": [rule_for_rust(rule) for rule in rules.values()]}
        asked.append(for_page(run) | by_whom | {"moments": MOMENTS})
    answers = iter(ask_node(ASK_THE_PAGE, asked))
    both = []
    for run, rules in games:
        minutes = len(run.days) * MINUTES_PER_DAY
        for name, rule in rules.items():
            this = play(run, name, rule)
            happened = what_happened(
                run.factory, this.orders, this.simulation, this.journeys, minutes
            )
            both.append(
                PlayedTwice(**vars(this), happened=happened, page=json.loads(next(answers)))
            )
    return both


def test_the_files_of_the_website_are_those_of_todays_network_and_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # What the network brings takes 200 runs, minutes on the machines of CI. The long test of the
    # first page plays them (test_website_visit.py).
    methods = json.loads((ROOT / FOLDER / "methods.json").read_text(encoding="utf-8"))
    [gain] = [method["gain"] for method in methods if "gain" in method]
    monkeypatch.setattr("bikefactory.website_files.gain_over_expert", lambda factory: gain)

    # Compared outside the assert: pytest would try to show the difference of 100 kB.
    old = [
        name
        for name, content in website_files().items()
        if (ROOT / FOLDER / name).read_text(encoding="utf-8") != content
    ]

    assert old == [], f"old files in {FOLDER}: run `make website-files` and commit them"


@pytest.mark.usefixtures("browser_version")
def test_the_browser_plays_every_event_exactly_as_python_does() -> None:
    rules = [method_called(name, WEBSITE).rule for name in get_args(RuleName)]
    # Networks that say yes or no to everything by chance, also where a new one begins at 0.
    luck = random.Random(1)
    for new in (
        *(new_network(seed, with_more=True) for seed in (2, 5)),
        *(new_network(seed, with_more=True, with_sooner=True) for seed in (1, 2)),
        new_network(1, with_stock=True),  # it also buys the material
        new_network(1, with_large=True),  # it also says which bikes go into a large machine
        new_network(1, with_waiting=True),  # it also lets people wait on purpose
        new_network(1, with_season=True),  # it also sees what season it is
        new_network(1, with_seasonal=True),  # it also says how many seasonal people come
        *(new_network(seed, with_lessons=True) for seed in (1, 2)),  # and who learns what
    ):
        rules.append(Network([number or luck.gauss(0, 0.3) for number in new.numbers]))
    learned = load_factory(ROOT / "data/factory-with-learned-speeds.json")
    hard = shorter(Runs(learned, "tuning").run(1, "hard"))
    seasonal = shorter(Runs(load_factory(ROOT / "data/factory-with-seasons.json"), "tuning").run(3))
    # There some are ill too.
    taught = shorter(Runs(load_factory(ROOT / "data/factory-with-lessons.json"), "tuning").run(1))
    website = shorter(Runs(WEBSITE, "website").run(1))
    runs = [website, website_week(1), hard, *_awkward_runs(), seasonal, taught]
    runs[::3] = [with_waiting(run) for run in runs[::3]]
    runs[::2] = [replace(run, season=130) for run in runs[::2]]
    asked = [for_page(run) | {"rules": [rule_for_rust(rule) for rule in rules]} for run in runs]
    answers = iter(ask_node(PLAY_WEEKS, asked))

    seen = set()
    stayed_away = 0
    for number, run in enumerate(runs):
        for rule in rules:
            here = run.start()
            here.play(rule)
            stayed_away += len(bikes_in_a_row(run.days)) - len(here.finished())
            events = list(_in_numbers(run, here.log()))
            seen |= {event["what"] for event in events}
            there = json.loads(next(answers))
            where = f"run {number}, {rule if isinstance(rule, str) else type(rule).__name__}"
            assert len(there["events"]) == len(events), where
            for in_browser, in_python in zip(there["events"], events, strict=True):
                assert in_browser == in_python, where
            summary, entries = here.summary(), here.entries()
            assert summary is not None and entries is not None
            weeks = weeks_of_orders(run.days)  # the page shows the whole run
            assert (there["score"], there["colourChanges"], there["profit"]) == (
                summary.score,
                summary.colour_changes * weeks,
                sum(entry.cents for entry in entries) / 100,
            )
    assert len(seen) == 34  # every kind of event was compared
    assert stayed_away > 1_000


MAKE_UP = """
import { openWeek as makeUp } from "./src/simulator.ts";

const factory = JSON.parse(readFileSync("src/files/factory.json", "utf8"));
const method = { rule: "quickest-first" };
for (const [pool, number, kind, luck, numbers] of asked) {
  const run = new MadeUpRun(luck, pool, number, kind);
  const start = run.start(numbers);
  const { events, profit } = await playWeek(start, method);
  const { week } = makeUp({ ...factory, luck, numbers }, number);
  const orders = [...run.orders()];
  console.log(JSON.stringify({ days: run.days(), orders, events, profit, week }));
}
for (const [pool, number] of [["test", 1], ["website", 1.5], ["holidays", 1]]) {
  try {
    new MadeUpRun(factory.luck, pool, number, "normal");
    console.log("made");
  } catch (error) {
    console.log(error.message);
  }
}
"""


@pytest.mark.usefixtures("browser_version")
def test_the_browser_makes_up_the_same_runs_as_python_but_never_a_test_run() -> None:
    factory = WEBSITE
    with_rule = load_factory(ROOT / "data/factory-with-reputation.json")
    stock = load_factory(ROOT / "data/factory-with-stock.json").stock
    with_seasons = load_factory(ROOT / "data/factory-with-seasons.json")
    illness = load_factory(ROOT / "data/factory-with-ill-people.json").illness
    with_seasons = with_seasons.model_copy(update={"stock": stock, "illness": illness})
    asked: list[tuple[Pool, int, Kind, Factory]] = [
        ("website", 12, "normal", factory),
        ("tuning", 1, "hard", factory),
        ("tuning", 1, "hard", with_rule),  # many are late, so some orders never come
        ("training", 999_999_999, "calm", factory),
        # What the simple rule buys, and how many seasonal people it asks for, says whether the
        # browser knows the season too. And some people are ill.
        ("website", 5, "normal", with_seasons),
    ]
    *answers, test_run, half, unknown = ask_node(
        MAKE_UP, [(*which, luck_for_rust(it), factory_for_rust(it)) for *which, it in asked]
    )
    assert "Test runs are only for the results" in test_run
    assert "not a whole number" in half
    assert "unknown pool" in unknown

    assert factory.new_orders is not None
    models, colours = list(factory.models), factory.new_orders.colours
    for (pool, number, kind, factory), answer in zip(asked, answers, strict=True):
        there = json.loads(answer)
        with training(factory) if pool == "training" else nullcontext(Runs(factory, pool)) as runs:
            run = runs.run(number, kind)
        orders = [
            [o.quantity, models.index(o.model), o.release, o.deadline]
            + [colours.index(o.colour), int(o.rush)]
            for o in orders_in_a_row(run.days)
        ]
        assert there["days"] == len(run.days)
        assert there["orders"] == list(itertools.chain.from_iterable(orders))
        if pool == "website":  # as the page asks for it
            shown = [[*order.values()] for order in there["week"]["orders"]]
            assert shown == orders
        # The breakdowns are in the log, and every step ends when it really was done.
        here = run.start()
        here.play("quickest-first")
        summary = here.summary()
        assert summary is not None and summary.profit is not None
        assert there["profit"] == pytest.approx(summary.profit * 3)  # weeks
        assert there["events"] == list(_in_numbers(run, here.log()))
        some_stayed_away = len(here.finished()) < len(bikes_in_a_row(run.days))
        assert some_stayed_away == (factory is with_rule)


def _awkward_runs() -> list[Run]:
    """Small factories: half of them without a map and carts, some without limits, and half with
    machines that can be converted, where every machine breaks after 3 hours. In some of them a van
    can bring a part, in some mechanics stay after the shift or are called in, and in some material
    has to be bought. In 4 of them late orders cost reputation: these go on for 3 weeks. The last
    ones have large machines."""
    runs = []
    for seed in range(32):
        luck = random.Random(seed)
        factory = small_factory(luck)
        if seed >= 24:
            factory = with_large_machines(luck, factory)
        if seed % 2:
            factory = with_carts(luck, factory)
        days = [small_day(luck, factory) for _ in range(13 if 20 <= seed < 24 else 2)]
        if 20 <= seed < 24:
            factory = with_reputation(luck, factory)
            days = needing_reputation(luck, days)
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        if seed % 4 < 2:
            factory = with_conversions(luck, factory)
            breakdowns += [Breakdown(180, it.id, "small", 1) for it in factory.machines]
        if seed % 3 == 0:
            factory = with_express_parts(luck, factory)
        if seed % 5 < 3:
            factory = with_mechanics_who_stay(luck, factory)
        if seed % 7 < 4:
            factory = with_mechanics_called_in(luck, factory)
        if seed % 5 < 2:
            factory = with_stock(luck, factory)
            days += [Day(id="rest", seed=0, orders=())] * 4  # until more material comes
        runs.append(Run(factory, tuple(days), variation, tuple(breakdowns)))
    return runs


def _in_numbers(run: Run, log: list[Event]) -> Iterator[dict[str, Any]]:
    """The events as the page has them: a place in a list instead of a name, and JavaScript's way
    to write the keys."""
    factory = run.factory
    lists: dict[str, list[str]] = {
        "order": [bike.id for bike in bikes_in_a_row(run.days)],
        "machine": [machine.id for machine in factory.machines],
        **dict.fromkeys(("step", "next_step", "old_step", "new_step"), list(factory.steps)),
        **dict.fromkeys(("worker", "learner"), list(factory.workers)),
        "mechanic": list(factory.mechanics),
        "size": list(factory.breakdowns),
        "material": [kind.name for kind in kinds(factory)],
        "shift": [shift for shift in factory.shifts if factory.seasonal_in(shift)],
    }
    places = {key: {name: n for n, name in enumerate(names)} for key, names in lists.items()}
    for event in log:
        numbers: dict[str, Any] = {}
        about: Any
        match event:
            case CartRuleEvent(what=what):  # the page has the answer as a yes or no
                may = what == "may wait beside"
                yield {"minute": event.minute, "what": "cart rule", "mayWaitBeside": may}
                continue
            case (
                JobEvent(trio=about) | RepairEvent(repair=about) | ConversionEvent(conversion=about)
            ):
                numbers["options"] = event.options or 0
            case LessonEvent(trio=job, learner=learner, lesson=lesson):
                who = {"worker": job.worker, "learner": learner}
                about = SimpleNamespace(**who, machine=job.machine, step=job.step, lesson=lesson)
            case (
                RideEvent(ride=about)
                | BreakdownEvent(breakdown=about)
                | ExpressEvent(part=about)
                | CallEvent(call=about)
                | DeliveryEvent(delivery=about)
                | about
            ):
                pass
        for key, value in vars(about).items():
            if value is None:  # no bike waits for a material that is there again
                continue
            if key == "person":
                assert isinstance(event, WaitEvent)
                numbers[key] = places["worker" if event.is_worker else "mechanic"][value]
                continue
            first, *others = key.split("_")
            name = first + "".join(word.capitalize() for word in others)
            numbers[name] = places[key][value] if key in places else value
        if isinstance(event, RideEvent):
            numbers["cart"] -= 1  # Python counts carts from 1
        if isinstance(event, AskedForEvent):
            numbers["week"] -= 1  # and weeks
        yield numbers | {"minute": event.minute, "what": event.what}


def test_the_numbers_on_the_page_are_those_of_the_simulator(played: list[PlayedTwice]) -> None:
    for this in played:
        for expected, on_page in zip(numbers_at(this, MOMENTS), this.page["numbers"], strict=True):
            assert on_page == expected
    assert any(this.page["numbers"][-1]["late"] > 0 for this in played)


def test_the_money_on_the_page_is_what_python_counts_and_its_parts_add_up_to_it(
    played: list[PlayedTwice],
) -> None:
    for this in played:
        moments = [now for _, now in MOMENTS] + [WEEK_IS_OVER]
        for now, on_page in zip(moments, this.page["money"], strict=True):
            expected = money_at(this, now)
            totals = Counter[str]()
            for entry in on_page["entries"]:
                totals[entry["reason"]] += entry["cents"]
            assert totals == expected, f"{this.name}, minute {now}"
            assert on_page["earned"] == expected.total()
            # The panel: its lines are the whole, and what a line opens to is the line.
            assert sum(line["cents"] for line in on_page["lines"]) == expected.total()
            for line in on_page["lines"]:
                assert sum(part["cents"] for part in line["parts"]) == line["cents"]
        summary = this.simulation.summary()
        assert summary is not None
        assert summary.profit is not None
        assert this.page["money"][-1]["earned"] == round(summary.profit * 100)
        [energy] = [line for line in on_page["lines"] if line["name"] == "Energy"]
        most = sorted(energy_of_steps(this).items(), key=lambda step: step[1])[:5]
        assert [(part["name"], part["cents"]) for part in energy["parts"][:5]] == most


@pytest.mark.usefixtures("browser_version")
def test_the_money_at_each_hour_knows_nothing_of_what_comes_later() -> None:
    """The same week once more for each hour, but in the next minute every machine breaks for good.
    Nobody can know that yet, so the money is the same."""
    answers = ask_node(BREAK_EVERYTHING_LATER, for_page(website_week(4)))

    differences = [json.loads(answer) for answer in answers]
    assert len(differences) == 6 * 16
    assert [hour["now"] for hour in differences if hour["before"] != hour["same"]] == []
    # It did change what came later: the week without it brings more.
    assert all(hour["ends"] < hour["wouldEnd"] for hour in differences[:-16])


def test_the_screen_shows_what_happened_at_every_minute(played: list[PlayedTwice]) -> None:
    """Where each bike is and how it looks, what each machine does, who is at it, who is free, what
    each cart carries, and the waiting areas."""
    kinds = set()
    for this in played:
        minutes = len(this.run.days) * MINUTES_PER_DAY
        screen = this.page["screen"]
        assert {thing for thing in screen if not thing.startswith(("why", "jam"))} <= (
            this.happened.keys()
        )
        for thing, states in this.happened.items():
            _compare(this, thing, _each_minute(screen.get(thing, []), minutes), states)
            if thing.startswith("machine"):
                kinds |= {"new colour" if " to " in state else state for state in set(states)}
    out = {"waits for part", "waits for mechanic", "in repair", "in conversion"}
    assert kinds == {"idle", "works", "new colour", "blocked", *out}  # all were compared


def _each_minute(changes: list[tuple[int, str]], minutes: int) -> list[str]:
    states = [""] * minutes
    for minute, state in changes:
        states[minute:] = [state] * (minutes - minute)
    return states


def _compare(this: Played, thing: str, on_page: list[str], expected: list[str]) -> None:
    if on_page != expected:
        wrong = next(m for m in range(len(expected)) if on_page[m] != expected[m])
        where = f"{this.name}, {thing}, minute {wrong}"
        pytest.fail(f"{where}: {on_page[wrong]!r}, not {expected[wrong]!r}")


def test_the_reason_why_a_machine_stands_still_is_true_at_every_minute(
    played: list[PlayedTwice],
) -> None:
    """Until when it should work as planned, what is broken, who is missing, or which steps the jam
    goes through. All of it can be known at that minute."""
    kinds = Counter[str]()
    longest = 0
    for this in played:
        minutes = len(this.run.days) * MINUTES_PER_DAY
        for thing, reasons in why_at_each_minute(this, this.happened).items():
            on_page = _each_minute(this.page["screen"].get(thing, []), minutes)
            _compare(this, thing, on_page, reasons)
            kinds.update(reason.split(",")[0] for reason in reasons)
            kinds["a mechanic on purpose"] += "waits for mechanic, waits true" in reasons
            # From one full area to the next, and at the end are machines that are not blocked.
            for minute, reason in enumerate(reasons):
                if "chain" not in reason:
                    continue
                chain = [int(step) for step in reason.split("chain ")[1].split()]
                longest = max(longest, len(chain))
                assert all(this.happened[f"area {step}"][minute].endswith("true") for step in chain)
    assert kinds.keys() == {
        *("works", "changes colour", "blocked", "nobody", "on purpose", "no bike", "closed"),
        "too few",
        *("waits for part", "waits for mechanic", "in repair", "in conversion"),
        "a mechanic on purpose",
    }
    assert kinds["a mechanic on purpose"] > 0
    assert longest >= 4  # jams that go through several steps were compared too


ASK_WHO_IS_THERE = """
import { floorAt } from "./src/day.ts";
import { movesOf } from "./src/moves.ts";
import { reasonOf } from "./src/why.ts";

const { week, numbers, minutes, rule } = asked;
const factory = { ...asked.drawn, numbers };
const start = openWeek(factory, week);
const moves = movesOf(factory, week, await playWeek(start, { rule }), waysOf(start));
for (const minute of minutes) {
  const floor = floorAt(factory, moves, minute);
  const there = floor.workers.flatMap(({ onShift }, worker) => (onShift ? [worker] : []));
  const know = floor.machines.flatMap(({ step }, machine) => {
    const reason = reasonOf(factory, moves, floor, machine);
    return reason.why === "nobody" ? [[step, reason.know]] : [];
  });
  console.log(JSON.stringify({ there, know }));
}
"""


@pytest.mark.usefixtures("browser_version")
def test_nobody_is_in_the_hall_who_is_ill_or_a_seasonal_person_who_was_not_asked_for() -> None:
    """Nor does a machine without a worker count them among those who are busy elsewhere."""
    factory = load_factory(ROOT / "data/factory-with-seasons.json")
    illness = load_factory(ROOT / "data/factory-with-ill-people.json").illness
    factory = factory.model_copy(update={"illness": illness})
    run = replace(Runs(factory, "tuning").run(3), season=100)
    ill = {(it.worker, day) for it in run.illnesses for day in range(it.first_day, 50)[: it.days]}
    played = run.start()
    played.play("closest-deadline")
    workers = list(factory.workers.items())
    come = {}
    for event in played.log():
        if isinstance(event, AskedForEvent):
            come[event.week, event.shift] = factory.seasonal_in(event.shift)[: event.people]
    # Some weeks need more of them than others, or this would compare nothing.
    assert len({len(names) for names in come.values()}) > 1

    # Each day of the run at 11:00 and at 19:00.
    times = [
        (day // 5 + 1, shift, day * 24 * 60 + minute)
        for day in range(len(run.days))
        for shift, minute in (("Morning", 3 * 60), ("Evening", 11 * 60))
    ]
    question = for_page(run) | {
        "minutes": [minute for *_, minute in times],
        "rule": "closest-deadline",
    }
    without_worker = 0
    for (week, shift, minute), line in zip(
        times, ask_node(ASK_WHO_IS_THERE, question), strict=True
    ):
        page = json.loads(line)
        there = {
            name: worker
            for name, worker in workers
            if worker.shift == shift
            and (name not in factory.seasonal_in(shift) or name in come[week, shift])
            and (name, minute // MINUTES_PER_DAY + 1) not in ill
        }
        assert [workers[number][0] for number in page["there"]] == list(there), (week, shift)
        for step, know in page["know"]:
            name = list(factory.steps)[step]
            assert know == sum(name in worker.speed for worker in there.values())
            without_worker += 1
    assert without_worker > 0


ASK_WHERE_SOMEBODY_WAITS = """
import { floorAt } from "./src/day.ts";
import { movesOf } from "./src/moves.ts";
import { reasonOf } from "./src/why.ts";

const { week, numbers, rule } = asked;
const factory = { ...asked.drawn, numbers };
const start = openWeek(factory, week);
const moves = movesOf(factory, week, await playWeek(start, { rule }), waysOf(start));
for (let minute = 0; minute < week.days * 24 * 60; minute++) {
  const floor = floorAt(factory, moves, minute);
  const waits = (_, n) => reasonOf(factory, moves, floor, n).why === "on purpose";
  console.log(JSON.stringify(factory.machines.map(waits)));
}
"""


@pytest.mark.usefixtures("browser_version")
def test_a_machine_only_says_that_somebody_waits_on_purpose_if_a_job_could_start_there() -> None:
    """Also if material is short, a tunnel needs 2 people and a machine does 2 steps in one go."""
    data = json.loads(load_factory(ROOT / "data/factory-with-stock.json").model_dump_json())
    for material in data["stock"]["materials"].values():
        material["buy_for_days"] = 1
    machines = {machine["id"]: machine for machine in data["machines"]}
    machines["paint-1"] |= {"bikes": 6, "people": 2, "minutes": 20}
    machines["assemble-1"] |= {"also": ["Test"], "in_one_go": True}
    run = with_waiting(replace(website_week(6), factory=Factory.model_validate(data)))
    # Waits until another machine is free that has the colour, if that is soon.
    soon = {"later: time until another machine in its colour is free": -2.0}
    rule = Weights(dict(WAITS.root) | soon)

    # Of equal machines only the first is offered, so they are compared by their step.
    special = ("paint-1", "assemble-1")
    kinds = {it.id: it.id if it.id in special else it.step for it in run.factory.machines}
    played = run.start()
    could_start: dict[int, set[str]] = {}  # at the last question about jobs of each minute
    made = -1
    while sum(played.choices_made()) > made:  # until it has nothing to choose any more
        made = sum(played.choices_made())
        if trios := played.trios():
            could_start[played.now] = {kinds[trio.machine] for trio in trios}
        played.play(rule, stop_at=made + 1)

    says = Counter[str]()
    now: set[str] = set()
    page = ask_node(ASK_WHERE_SOMEBODY_WAITS, for_page(run) | {"rule": rule_for_rust(rule)})
    for minute, waits in enumerate(page):
        now = could_start.get(minute, now)
        said = set(itertools.compress(kinds.values(), json.loads(waits)))
        assert said <= now, f"minute {minute}: no job could start at {said - now}"
        says.update(said)
    assert says["paint-1"] > 0 and says["Paint"] > 0


ASK_ABOUT_A_VAN = """
import { booksOf, linesOf, newsOf } from "./src/money.ts";
import { floorAt } from "./src/day.ts";
import { minutesAway } from "./src/hall/van.ts";
import { movesOf } from "./src/moves.ts";
import { sentence, signsOf } from "./src/words.ts";

const { week, numbers, rule, minutes } = asked;
const factory = { ...asked.drawn, numbers };
const start = openWeek(factory, week);
const run = await playWeek(start, { rule });
const moves = movesOf(factory, week, run, waysOf(start));
for (const now of minutes) {
  const floor = floorAt(factory, moves, now);
  const books = booksOf(run.moneyUntil(now), now);
  console.log(JSON.stringify({
    sentence: sentence({ factory, moves, floor }, "P3"),
    sign: signsOf(factory, floor).find(({ of }) => of === "P3")?.text,
    line: linesOf(factory, moves, books).out.find(({ name }) => name === "Express parts"),
    news: newsOf(factory, moves, books, 1).filter(({ of }) => of === "P3").map((it) => it.cents),
    van: minutesAway(moves, now), // in the hall
  }));
}
"""


@pytest.mark.usefixtures("browser_version")
def test_a_broken_machine_says_that_a_van_was_ordered_what_it_cost_and_when_it_comes() -> None:
    run = website_week(3, VANS, breakdowns=FOR_A_VAN)
    # Monday 09:15, when it breaks, then 13:15 and 15:15, when the van is there. Then it leaves.
    asked = for_page(run) | {"minutes": [75, 315, 435, 452]}

    def said(rule: Rule) -> list[Any]:
        answers = ask_node(ASK_ABOUT_A_VAN, asked | {"rule": rule_for_rust(rule)})
        return [json.loads(answer) for answer in answers]

    ordered, waits, there, later = said(method_called("expert").rule)
    start = "Paint 3 is broken. An express part was ordered for $1,500 more. A van "
    comes = "brings it at 15:15, and only then the mechanic can start."
    assert ordered["sentence"] == f"{start}{comes} The usual part comes Wednesday at 16:10."
    assert waits["sentence"] == ordered["sentence"]
    assert (waits["sign"], waits["news"]) == ("Broken, express part in 2.0 h", [])
    assert there["sentence"].startswith(
        f"{start}brought it at 15:15. The usual part would have come Wednesday at 16:10. "
    )
    assert [at["van"] for at in (ordered, waits, there, later)] == [360, 120, 0, 2]
    # $2,500 for the usual parts too: one amount rises, not two on top of each other.
    assert ordered["news"] == [-2_500_00 - 1_500_00]
    for at in (ordered, waits, there):
        assert at["line"]["parts"] == [{"name": "Paint 3, 1 van", "cents": -1_500_00}]

    # A simple rule never pays, and no rule answers for a network that never learned it. So nobody
    # mentions a van.
    rules: tuple[Rule, ...] = ("closest-deadline", new_network(1, with_more=True))
    for rule in rules:
        nobody = said(rule)[1]
        usual = "Paint 3 is broken. The new part comes Wednesday at 16:10"
        assert nobody["sentence"].startswith(usual)
        assert (nobody["line"]["parts"], nobody["van"]) == ([], None)


ASK_ABOUT_MECHANICS = """
import { booksOf, linesOf, newsOf } from "./src/money.ts";
import { floorAt } from "./src/day.ts";
import { movesOf } from "./src/moves.ts";
import { sentence, signsOf } from "./src/words.ts";

const { week, numbers, minutes, rule, line } = asked;
const factory = { ...asked.drawn, numbers };
const start = openWeek(factory, week);
const run = await playWeek(start, { rule });
const moves = movesOf(factory, week, run, waysOf(start));
for (const [now, sign] of minutes) {
  const floor = floorAt(factory, moves, now);
  const books = booksOf(run.moneyUntil(now), now);
  const { out } = linesOf(factory, moves, books);
  const machine = factory.machines.findIndex((one) => one.sign === sign);
  console.log(JSON.stringify({
    sentence: sentence({ factory, moves, floor }, sign),
    sign: signsOf(factory, floor).find(({ of }) => of === sign)?.text,
    line: out.find(({ name }) => name === line),
    news: newsOf(factory, moves, books, 1).filter(({ of }) => of === sign).map((it) => it.cents),
    there: floor.mechanics.findIndex((it) => it.machine === machine),
  }));
}
"""


@pytest.mark.usefixtures("browser_version")
def test_a_machine_says_until_when_the_mechanic_stays_and_what_that_costs() -> None:
    run = website_week(4, STAYS, breakdowns=FOR_STAYS)
    # On Monday at 16:00 the repair of Bend 2 still needs 1h54, and on Wednesday at midnight that of
    # Test 2 needs 2h11. A mechanic who stays gets $54 an hour.
    midnight = WEDNESDAY + 960
    minutes = [(479, "B2"), (480, "B2"), (midnight - 1, "T2"), (midnight, "T2")]
    asked = for_page(run) | {"minutes": minutes, "line": "Mechanics who stay"}
    asked["rule"] = rule_for_rust(method_called("expert").rule)
    before, stays, evening, night = [json.loads(it) for it in ask_node(ASK_ABOUT_MECHANICS, asked)]

    start = "Bend 2 is broken. The mechanic"
    # Somebody says so when the shift ends, not before.
    home = "before it is done, unless the mechanic is asked to stay."
    assert before["sentence"] == f"{start} is at work, but goes home at 16:00, {home}"
    until = "repairs it until 17:54, and stays after the shift for that: 1h54 for $102.60."
    assert stays["sentence"] == f"{start} {until}"
    assert (before["news"], stays["news"]) == ([], [-102_60])
    assert stays["line"]["parts"] == [{"name": "Bend 2, 1 repair", "cents": -102_60}]
    start = "Test 2 is broken. The mechanic"
    assert evening["sentence"] == f"{start} is at work, but goes home at 24:00, {home}"
    until = "until tomorrow at 02:11, and stays after the shift for that: 2h11 for $117.90."
    assert night["sentence"] == f"{start} repairs it {until}"
    assert (evening["news"], night["news"]) == ([], [-117_90])
    assert [at["there"] for at in (before, stays, evening, night)] == [VICTOR] * 2 + [WANDA] * 2


@pytest.mark.usefixtures("browser_version")
def test_a_broken_machine_says_who_was_called_in_what_it_cost_and_when_that_mechanic_comes() -> (
    None
):
    run = website_week(5, CALLS, breakdowns=FOR_CALLS)
    # On Thursday at 18:41 Assemble 1 breaks for 40 minutes, while Wanda is busy. On Wednesday
    # Victor is, when Wheels 1 breaks at 09:33 for 177.
    minutes = [(THURSDAY + minute, "A1") for minute in (641, 700, 701, 741)]
    minutes += [(WEDNESDAY + 180, "H1")]
    asked = for_page(run) | {"minutes": minutes, "line": "Mechanics called in"}

    def said(rule: Rule) -> list[Any]:
        answers = ask_node(ASK_ABOUT_MECHANICS, asked | {"rule": rule_for_rust(rule)})
        return [json.loads(answer) for answer in answers]

    called, waits, there, done, morning = said(method_called("expert").rule)
    start = (
        "Assemble 1 is broken. "
        "The mechanic whose shift begins at 08:00 was called in from home for $216"
    )
    sentence = f"{start}, and comes at 19:41. Without that it would wait until about 22:54."
    assert called["sentence"] == waits["sentence"] == sentence
    assert (called["sign"], waits["sign"]) == (
        "Broken, mechanic in 1.0 h",
        "Broken, mechanic in 1 min",
    )
    # He is not one who stays after the shift, though his own ended at 16:00.
    assert there["sentence"] == (
        f"{start}, and came at 19:41. Without that it would have waited until about 22:54. "
        "The mechanic repairs it until 20:21."
    )
    # She worked until midnight, and comes when she has rested for 11 hours.
    assert morning["sentence"] == (
        "Wheels 1 is broken. The mechanic whose shift begins at 16:00 was called in from home for "
        "$216, and came at 11:00. Without that it would have waited until about 12:00. "
        "The mechanic repairs it until 13:57."
    )
    at_work = [at["there"] for at in (called, waits, there, done, morning)]
    assert at_work == [-1, -1, VICTOR, -1, WANDA]  # -1: nobody. He goes home after it.
    # 4 hours at $54, paid when somebody calls: one amount rises, with $100 for the parts.
    assert (called["news"], waits["news"], there["news"]) == ([-100_00 - 216_00], [], [])
    assert {"name": "Assemble 1, 1 call", "cents": -216_00} in called["line"]["parts"]

    # A network that never learned it, and no rule answers for it: nobody is called.
    nobody = said(new_network(1, with_more=True))[0]["sentence"]
    assert nobody.startswith("Assemble 1 is broken. ") and "called in" not in nobody


def test_jams_begin_when_and_cost_what_bikefactory_run_says(played: list[PlayedTwice]) -> None:
    for this in played:
        factory, minutes = this.run.factory, len(this.run.days) * MINUTES_PER_DAY
        machines = [machine.id for machine in factory.machines]
        steps = list(factory.steps)
        # What `bikefactory run` prints.
        jams = run_numbers(factory, this.run.days, this.simulation).jams
        assert len(jams) > 10
        jams_on_page = [
            _each_minute(this.page["screen"].get(f"jam {step}", []), minutes)
            for step in range(len(steps))
        ]
        lost_before, lost_by = Counter[str | None](), Counter[str]()
        for jam in jams:
            lost_before[jam.before] += jam.all_lost
            lost_by.update(jam.lost)
            if jam.before is None:
                continue
            on_page = jams_on_page[steps.index(jam.before)][jam.start : min(jam.end, minutes)]
            said = [state.split(":") for state in on_page]
            assert {begun for begun, _ in said} == {str(jam.start)}, f"{this.name}, {jam}"
            named = {machines[int(place)] for _, places in said for place in places.split()}
            assert named >= jam.lost.keys()
        waits = this.page["waits"]
        assert waits["before"] == [lost_before[step] for step in steps]
        assert waits["cart"] == lost_before[None]
        assert waits["machines"] == [lost_by[machine] for machine in machines]


ASK_FOR_SENTENCES = """
import { floorAt } from "./src/day.ts";
import { movesOf } from "./src/moves.ts";
import { sentence } from "./src/words.ts";

const { week, numbers, minutes, rule, sign } = asked;
const factory = { ...asked.drawn, numbers };
const start = openWeek(factory, week);
const moves = movesOf(factory, week, await playWeek(start, { rule }), waysOf(start));
for (const minute of minutes) {
  const floor = floorAt(factory, moves, minute);
  console.log(JSON.stringify(sentence({ factory, moves, floor }, sign)));
}
"""


def test_a_large_machine_says_how_many_bikes_are_in_it_and_that_too_few_people_are_free(
    played: list[PlayedTwice],
) -> None:
    """It never says that all who know the step are busy, when one of two is free."""
    this = played[-1]
    tunnel = [machine.id for machine in this.run.factory.machines].index("paint-1")
    bikes_in = Counter[int]()  # each minute with a job
    for journey in this.journeys:
        for visit in journey:
            if visit.machine == "paint-1":
                bikes_in.update(range(visit.start + visit.paint_change_minutes, visit.end))
    why = why_at_each_minute(this, this.happened)[f"why {tunnel}"]
    too_few = [minute for minute, reason in enumerate(why) if reason.startswith("too few")]
    full = [minute for minute, bikes in bikes_in.items() if bikes == 6]
    some = [minute for minute, bikes in bikes_in.items() if 1 < bikes < 6]
    assert too_few and full and some
    minutes = [full[0], some[0], too_few[0]]
    question = for_page(this.run) | {"minutes": minutes, "sign": "P1"}
    question["rule"] = rule_for_rust(method_called("expert").rule)
    says = [json.loads(line) for line in ask_node(ASK_FOR_SENTENCES, question)]

    assert says[0].startswith("Paint 1 works on 6 bikes")
    assert says[1].startswith(f"Paint 1 works on {bikes_in[some[0]]} bikes")
    assert says[1].endswith("There is room for 6.")
    know = why[too_few[0]].split("know ")[1].split(",")[0]
    assert "but it needs 2 people, and only 1 of" in says[2]
    assert says[2].endswith(f"only 1 of the {know} here who know Paint is free.")


ASK_FOR_MODELS = """
import { LARGE } from "./src/hall/large.ts";

// Where each bike is on each large machine, from the start of its job to the end.
for (const { step, bikes } of asked) {
  const model = LARGE[step]();
  const at = (place, share) => model.bikes(place, share, share * 40).at;
  const shares = Array.from({ length: 101 }, (_, n) => n / 100);
  const jobs = shares.map((share) => Array.from({ length: bikes }, (_, n) => at(n, share)));
  console.log(JSON.stringify({ parts: model.movers.length, jobs }));
}
"""


def test_each_large_machine_has_a_model_of_its_own_and_one_sees_all_the_bikes_in_it() -> None:
    mega = load_factory(ROOT / "data/mega-factory.json")
    large = {machine.step: machine for machine in mega.machines if machine.is_large}
    asked = [{"step": step, "bikes": machine.bikes} for step, machine in large.items()]
    for step, line in zip(large, ask_node(ASK_FOR_MODELS, asked), strict=True):
        model = json.loads(line)
        assert model["parts"] > 0, f"{step}: nothing moves"
        for bikes in model["jobs"]:
            assert all(max(abs(x), abs(z)) < 0.6 for x, _, z in bikes), f"{step}: outside"
            for one, other in itertools.combinations(bikes, 2):
                assert math.dist(one, other) > 0.1, f"{step}: two bikes at one place"


def test_a_late_order_in_a_jam_costs_each_day_what_the_customer_takes_off(
    played: list[PlayedTwice],
) -> None:
    seen = 0
    for this in played:
        log = this.simulation.log()
        for (_, now), on_page in zip(MOMENTS, this.page["late"], strict=True):
            for step, (orders, a_day) in enumerate(late_orders_at(this, log, this.happened, now)):
                assert on_page[step]["bikes"] == orders
                assert on_page[step]["aDay"] == pytest.approx(a_day)
                seen += a_day > 0
    assert seen > 10


def test_the_route_of_a_bike_is_its_journey_until_now_with_the_steps_it_skips(
    played: list[PlayedTwice],
) -> None:
    for this in played:
        ordered = this.simulation.finished()  # nobody can click on the others
        for (_, now), routes in zip(MOMENTS, this.page["routes"], strict=True):
            for order, journey, route in zip(this.orders, this.journeys, routes, strict=True):
                if order.id not in ordered:
                    continue
                expected = route_at(this.run.factory, order, journey, now)
                assert route == expected, f"{this.name}, {order.id}, minute {now}"


def test_carts_drive_the_way_and_the_time_that_the_simulator_counted(
    played: list[PlayedTwice],
) -> None:
    factory = played[0].run.factory
    assert factory.map is not None
    squares, at, machines = _map_of(factory)
    letters = {step: letter for letter, step in factory.map.signs.items()}
    areas = {step: at[letters[step].lower()] for step in factory.steps}

    for this in played:
        # Beside each machine is room for the bikes of one job, and each has a place of its own.
        for machine, places in zip(this.run.factory.machines, this.page["beside"], strict=True):
            assert places <= machine.bikes, machine.id
        for cart, (drawn_rides, under) in enumerate(
            zip(this.page["rides"], this.page["under"], strict=True)
        ):
            # Never over a machine, an area or a wall.
            assert {squares[row][column] for _, row, column in under} == {"."}
            moments = [moment for moment, _, _ in under]
            stands = at["IN"]
            rides = [
                event.ride
                for event in this.simulation.log()
                if isinstance(event, RideEvent) and event.ride.cart == cart + 1
            ]
            # Those that ride together are one ride on the page.
            together = list({ride.arrives: ride for ride in rides}.values())
            assert len(rides) == sum(len(drawn["orders"]) for drawn in drawn_rides)
            for ride, drawn in zip(together, drawn_rides, strict=True):
                fetched_at, area = machines[ride.machine], areas[ride.next_step]
                for drawn_way, start, end, metres in (
                    (drawn["empty"], stands, fetched_at, ride.empty_metres),
                    (drawn["loaded"], fetched_at, area, ride.loaded_metres),
                ):
                    way = [(row, column) for row, column in drawn_way]
                    assert (way[0], way[-1]) == (start, end)
                    assert all(_side_by_side(*pair) for pair in itertools.pairwise(way))
                    assert {squares[row][column] for row, column in way[1:-1]} == {"."}
                    assert (len(way) - 1) * factory.map.metres_per_square == metres
                arrivals = [(ride.arrives, area)]
                if ride.fetches < ride.arrives:
                    arrivals.append((ride.fetches, fetched_at))
                for minute, place in arrivals:
                    _, row, column = under[bisect.bisect(moments, minute) - 1]
                    assert _side_by_side((row, column), place), f"{this.name}, {cart}, {ride}"
                stands = area
    assert max(played[-1].page["beside"]) == 6  # all that leave the tunnel together


def _map_of(factory: Factory) -> tuple[list[list[str]], dict[str, Square], dict[str, Square]]:
    """The squares with their signs, where each sign is, and where each machine stands."""
    assert factory.map is not None
    squares = [row.split() for row in factory.map.squares]
    at = {sign: (r, c) for r, row in enumerate(squares) for c, sign in enumerate(row)}
    letters = {step: letter for letter, step in factory.map.signs.items()}
    machines = {}
    for machine in factory.machines:  # "weld-2" stands at W2
        machines[machine.id] = at[letters[machine.step] + machine.id.split("-")[1]]
    return squares, at, machines


def _side_by_side(one: Square, other: Square) -> bool:
    return abs(one[0] - other[0]) + abs(one[1] - other[1]) == 1


def test_everybody_walks_through_free_squares_and_is_at_work_within_the_minute(
    played: list[PlayedTwice],
) -> None:
    """For the simulator nobody needs time to walk, so the picture may not take more than a minute,
    and may not show anybody at a machine where they don't work."""
    squares, at, by_name = _map_of(played[0].run.factory)
    machines = list(by_name.values())
    benches = len(squares) - 1  # the last row, where those wait who are free

    def stands_at(state: str, square: Square | None) -> bool:
        match state.replace(",", "").split():
            case ["at", machine, *_]:
                return square == machines[int(machine)]
            case ["free"]:
                return square is not None and square[0] == benches
            case _:  # at home: gone, or just outside the door
                return square is None or (square[0] == at["IN"][0] and square[1] <= 0)

    for this in played:
        for person, seen in this.page["steps"].items():
            states = this.happened[person]
            moments = [moment for moment, _, _ in seen]
            ways = [None if row is None else (row, column) for _, row, column in seen]
            for minute, (before, state) in enumerate(itertools.pairwise(states), start=1):
                if before == state:
                    continue
                first = bisect.bisect(moments, minute - 0.01) - 1  # where the minute before ends
                last = bisect.bisect(moments, minute + 0.95) - 1
                where = f"{this.name}, {person}, minute {minute}: {ways[first : last + 1]}"
                assert stands_at(before, ways[first]), where
                assert stands_at(state, ways[last]), where
                for square, following in itertools.pairwise(ways[first : last + 1]):
                    if square is None or following is None:  # through the door
                        continue
                    assert max(abs(a - b) for a, b in zip(square, following, strict=True)) == 1
                    is_free = following[0] == benches or squares[following[0]][following[1]] == "."
                    assert is_free or stands_at(before, following) or stands_at(state, following)


FAR_ONES = """
import { farFrom, farInWords } from "./src/train/far.ts";
for (const profits of asked) {
  const far = profits.filter(farFrom(profits));
  console.log(JSON.stringify([far, farInWords(profits, { currency: "$" })]));
}
"""


def test_a_try_far_from_the_others_leaves_them_the_line_and_is_said_with_its_amount() -> None:
    close = [38_000 + n for n in range(59)]
    spread = [1_000 * n for n in range(60)]
    many_lost = [-600_000] * 20 + close[:40]  # one of three: they are part of the picture

    answers = ask_node(FAR_ONES, [[*close, -604_120], spread, many_lost])

    said = "1 lost far more than the others: −$604,120 a week. Its dot is apart, at the left end."
    assert [json.loads(line) for line in answers] == [
        [[-604_120], [said]],
        [[], []],
        [[], []],
    ]
