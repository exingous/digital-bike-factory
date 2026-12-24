"""The website plays a real week by itself, and can be put online. The page's own TypeScript answers
here, with the Rust code that a browser gets."""

import bisect
import itertools
import json
import random
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, get_args

import pytest
from random_days import small_breakdowns, small_day, small_factory, with_carts
from what_happened import what_happened

from bikefactory.factory import load_factory
from bikefactory.orders import MINUTES_PER_DAY, Order, orders_in_a_row
from bikefactory.results import Visit, run_numbers, visits
from bikefactory.rules import Network, RuleName, method_called
from bikefactory.runs import Run, Runs
from bikefactory.simulator import (
    BlockedEvent,
    BreakdownEvent,
    Event,
    JobEvent,
    RepairEvent,
    RideEvent,
    Simulation,
    colours_of,
    draw_variation,
    rule_for_rust,
    run_for_rust,
)
from bikefactory.website_files import DAY, FOLDER, WEEK, website_files

ROOT = Path(__file__).parents[1]
WEEK_OF_BREAKDOWNS = 2605  # two machines wait for a part, which never happens in the other week

# On Monday two machines break while a bike that can't leave is on them.
MORNINGS = [0, (DAY - 1) * MINUTES_PER_DAY]
MOMENTS = [
    (morning, morning + minutes)
    for morning in MORNINGS
    for minutes in (0, 125, 300, 540, 700, 960)  # after 08:00; 960 is midnight
]

START = """
import { readFileSync } from "node:fs";
import { initSync } from "../rust/web/pkg/bikefactory_core.js";
import { openWeek, playWeek, waysOf } from "./src/simulator.ts";

initSync({ module: readFileSync("../rust/web/pkg/bikefactory_core_bg.wasm") });
const asked = JSON.parse(readFileSync(0, "utf8"));
"""

# One line for each week and method.
PLAY_WEEKS = """
for (const { numbers, games } of asked) {
  const start = openWeek({ numbers: numbers.factory }, numbers);
  for (const { rule, savePaint } of games) {
    console.log(JSON.stringify(await playWeek(start, { rule }, savePaint)));
  }
}
"""

# One line for each week and method: its numbers, all that is on the screen, and every ride of its
# carts. The page is asked at each minute, but only what has changed is written down.
ASK_THE_PAGE = """
import { cartsAt } from "./src/carts.ts";
import { floorAt, numbersAt } from "./src/day.ts";
import { movesOf, resultsOf } from "./src/moves.ts";

const [factory, methods] = ["factory", "methods"].map((name) =>
  JSON.parse(readFileSync(`src/files/${name}.json`, "utf8")),
);

const look = (where, { colour, rush, late }) =>
  [where, colour ?? "bare", ...(rush ? ["rush"] : []), ...(late ? ["late"] : [])].join(" ");
const person = ({ onShift, machine }) =>
  machine === undefined ? (onShift ? "free" : "home") : `at ${machine}${onShift ? "" : ", late"}`;

function onScreen(floor, carts) {
  const seen = {};
  floor.machines.forEach(({ state, job, bike, beside }, n) => {
    const { from, to } = (state === "changes colour" && job.newColour) || {};
    seen[`machine ${n}`] = from ? `${from} to ${to}` : state;
    if (bike) seen[`order ${bike.number}`] = look(`on ${n}`, bike);
    if (beside) seen[`order ${beside.number}`] = look(`beside ${n}`, beside);
  });
  floor.areas.forEach(({ onPaper, slots, full }, n) => {
    seen[`area ${n}`] = `${onPaper} ${slots.filter((slot) => slot === "kept").length} ${full}`;
    for (const slot of slots) {
      if (slot?.number !== undefined) seen[`order ${slot.number}`] = look(`in ${n}`, slot);
    }
  });
  floor.workers.forEach((worker, n) => { seen[`worker ${n}`] = person(worker); });
  floor.mechanics.forEach((mechanic, n) => { seen[`mechanic ${n}`] = person(mechanic); });
  carts.forEach(({ carries }, n) => { seen[`cart ${n}`] = `${carries ?? "empty"}`; });
  return seen;
}

async function play(week, method, moments) {
  const minutes = week.days * 24 * 60;
  const start = openWeek(factory, week);
  const { events } = await playWeek(start, method, 0);
  const moves = movesOf(factory, week, events, waysOf(start));
  const numbers = moments.map(([morning, now]) =>
    numbersAt(resultsOf(factory, moves, morning), now),
  );
  const screen = {};
  let before = {};
  for (let minute = 0; minute < minutes; minute++) {
    const seen = onScreen(floorAt(factory, moves, minute), cartsAt(factory, moves.rides, minute));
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
  console.log(JSON.stringify({ numbers, screen, rides: moves.rides, under }));
}

for (const { week, names, moments } of asked) {
  for (const name of names) {
    await play(week, methods.find((method) => method.name === name), moments);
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
class Played:
    """The same week, played by the same method: by Python, and by the page."""

    name: str
    run: Run
    orders: list[Order]
    simulation: Simulation
    journeys: list[list[Visit]]  # of each order
    page: Any


@pytest.fixture(scope="module")
def played(browser_version: None) -> list[Played]:
    """The week of the website by all methods, and a week with many breakdowns by one."""
    weeks = Runs(load_factory(ROOT / "data/factory.json"), "tuning")
    games = [(weeks.run(WEEK), get_args(RuleName)), (weeks.run(WEEK_OF_BREAKDOWNS), ["expert"])]
    asked = []
    for run, names in games:
        numbers = run_for_rust(run.factory, run.days, run.variation, run.breakdowns)
        colours = colours_of(orders_in_a_row(run.days))
        week = {**numbers, "factory": None, "colours": colours}
        asked.append({"week": week, "names": names, "moments": MOMENTS})
    answers = iter(ask_node(ASK_THE_PAGE, asked))
    both = []
    for run, names in games:
        orders = orders_in_a_row(run.days)
        for name in names:
            simulation = run.start()
            simulation.play(method_called(name).rule)
            journeys = _journeys(orders, simulation)
            page = json.loads(next(answers))
            both.append(Played(name, run, orders, simulation, journeys, page))
    return both


def _journeys(orders: list[Order], simulation: Simulation) -> list[list[Visit]]:
    own: dict[str, list[Event]] = {order.id: [] for order in orders}  # quicker than the whole log
    for event in simulation.log():
        match event:
            case JobEvent(trio=about) | RideEvent(ride=about):
                own[about.order].append(event)
            case BlockedEvent():
                own[event.order].append(event)
    return [visits(order, own[order.id]) for order in orders]


def test_the_files_of_the_website_are_those_of_todays_network_and_factory() -> None:
    # Compared outside the assert: pytest would try to show the difference of 100 kB.
    old = [
        name
        for name, content in website_files().items()
        if (ROOT / FOLDER / name).read_text(encoding="utf-8") != content
    ]

    assert old == [], f"old files in {FOLDER}: run `make website-files` and commit them"


@pytest.mark.usefixtures("browser_version")
def test_the_browser_plays_every_event_exactly_as_python_does() -> None:
    rules = [method_called(name).rule for name in get_args(RuleName)]
    network = method_called("network").rule
    assert isinstance(network, Network)
    rules += [replace(network, save_paint=0.5), replace(network, save_paint=1)]
    weeks = Runs(load_factory(ROOT / "data/factory.json"), "tuning")
    runs = [weeks.run(WEEK), weeks.run(WEEK + 1, "hard"), *_awkward_runs()]
    asked = [
        {
            "numbers": run_for_rust(run.factory, run.days, run.variation, run.breakdowns),
            "games": [
                {"rule": rule_for_rust(rule), "savePaint": getattr(rule, "save_paint", 0)}
                for rule in rules
            ],
        }
        for run in runs
    ]
    answers = iter(ask_node(PLAY_WEEKS, asked))

    seen = set()
    for number, run in enumerate(runs):
        for rule in rules:
            here = run.start()
            here.play(rule)
            events = list(_in_numbers(run, here.log()))
            seen |= {event["what"] for event in events}
            there = json.loads(next(answers))
            where = f"run {number}, {rule if isinstance(rule, str) else type(rule).__name__}"
            assert len(there["events"]) == len(events), where
            for in_browser, in_python in zip(there["events"], events, strict=True):
                assert in_browser == in_python, where
            summary = here.summary()
            assert summary is not None
            assert (there["score"], there["colourChanges"], there["profit"]) == (
                summary.score,
                summary.colour_changes,
                summary.profit,
            )
    assert len(seen) == 12  # every kind of event was compared


def _awkward_runs() -> list[Run]:
    """Small factories: half of them without a map and carts, some without limits."""
    runs = []
    for seed in range(20):
        luck = random.Random(seed)
        factory = small_factory(luck)
        if seed % 2:
            factory = with_carts(luck, factory)
        days = [small_day(luck, factory) for _ in range(2)]
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        runs.append(Run(factory, tuple(days), variation, tuple(breakdowns)))
    return runs


def _in_numbers(run: Run, log: list[Event]) -> Iterator[dict[str, Any]]:
    """The events as the page has them: a place in a list instead of a name, and JavaScript's way
    to write the keys."""
    factory = run.factory
    lists: dict[str, list[str]] = {
        "order": [order.id for order in orders_in_a_row(run.days)],
        "machine": [machine.id for machine in factory.machines],
        "next_step": list(factory.steps),
        "worker": list(factory.workers),
        "mechanic": list(factory.mechanics),
        "size": list(factory.breakdowns),
    }
    places = {key: {name: n for n, name in enumerate(names)} for key, names in lists.items()}
    for event in log:
        numbers: dict[str, Any] = {}
        match event:
            case JobEvent(trio=about) | RepairEvent(repair=about):
                numbers["options"] = event.options or 0
            case RideEvent(ride=about) | BreakdownEvent(breakdown=about) | about:
                pass
        for key, value in vars(about).items():
            first, *others = key.split("_")
            name = first + "".join(word.capitalize() for word in others)
            numbers[name] = places[key][value] if key in places else value
        numbers.pop("step", None)  # that of the machine
        if isinstance(event, RideEvent):
            numbers["cart"] -= 1  # Python counts carts from 1
        yield numbers | {"minute": event.minute, "what": event.what}


def test_the_numbers_on_the_page_are_those_of_the_simulator(played: list[Played]) -> None:
    for this in played:
        finished = this.simulation.finished()
        days = this.run.days
        numbers = run_numbers(this.run.factory, days, this.simulation)
        out_of_use = [(down.machine, *down.span) for down in numbers.downtimes]
        # Minute by minute, the machines that are done, can't get rid of the bike and aren't broken.
        stood_still = [
            minute
            for journey in this.journeys
            for visit in journey
            for minute in range(visit.end, visit.left or len(days) * MINUTES_PER_DAY)
            if not any(
                broken == visit.machine and broke <= minute < repaired
                for broken, broke, repaired in out_of_use
            )
        ]
        for (morning, now), on_page in zip(MOMENTS, this.page["numbers"], strict=True):
            here_today = [o for o in this.orders if (finished[o.id] or now + 1) >= morning]
            late = [o for o in here_today if o.deadline < min(now, finished[o.id] or now)]
            done = [end for end in finished.values() if end and morning <= end <= now]
            minutes = sum(morning <= minute < now for minute in stood_still)
            assert on_page == {
                "late": len(late),
                "blockedHours": pytest.approx(minutes / 60),
                "finished": len(done),
            }


def test_the_screen_shows_what_happened_at_every_minute(played: list[Played]) -> None:
    """Where each bike is and how it looks, what each machine does, who is at it, who is free, what
    each cart carries, and the waiting areas."""
    kinds = set()
    for this in played:
        minutes = len(this.run.days) * MINUTES_PER_DAY
        happened = what_happened(
            this.run.factory, this.orders, this.simulation, this.journeys, minutes
        )
        screen = this.page["screen"]
        assert screen.keys() <= happened.keys()
        for thing, states in happened.items():
            on_screen = [""] * minutes
            for minute, state in screen.get(thing, []):
                on_screen[minute:] = [state] * (minutes - minute)
            if on_screen != states:
                wrong = next(m for m in range(minutes) if on_screen[m] != states[m])
                where = f"{this.name}, {thing}, minute {wrong}"
                pytest.fail(f"{where}: {on_screen[wrong]!r}, not {states[wrong]!r}")
            if thing.startswith("machine"):
                kinds |= {"new colour" if " to " in state else state for state in set(states)}
    broken = {"waits for part", "waits for mechanic", "in repair"}
    assert kinds == {"idle", "works", "new colour", "blocked", *broken}  # all were compared


def test_carts_drive_the_way_and_the_time_that_the_simulator_counted(
    played: list[Played],
) -> None:
    factory = played[0].run.factory
    assert factory.map is not None
    squares = [row.split() for row in factory.map.squares]
    at = {sign: (r, c) for r, row in enumerate(squares) for c, sign in enumerate(row)}
    letters = {step: letter for letter, step in factory.map.signs.items()}
    areas = {step: at[letters[step].lower()] for step in factory.steps}
    machines = {}
    for machine in factory.machines:  # "weld-2" stands at W2
        machines[machine.id] = at[letters[machine.step] + machine.id.split("-")[1]]

    for this in played:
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
            for ride, drawn in zip(rides, drawn_rides, strict=True):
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


def _side_by_side(one: tuple[int, int], other: tuple[int, int]) -> bool:
    return abs(one[0] - other[0]) + abs(one[1] - other[1]) == 1


@pytest.mark.usefixtures("browser_version")
def test_the_built_website_works_in_a_subfolder(tmp_path: Path) -> None:
    # GitHub Pages serves it under /digital-bike-factory/: there "/assets/x.js" is not found.
    build = ["npm", "run", "--silent", "build", "--", "--logLevel=error", f"--outDir={tmp_path}"]
    subprocess.run(build, cwd=ROOT / "web", check=True)

    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    [style] = (tmp_path / "assets").glob("index-*.css")
    [script] = (tmp_path / "assets").glob("index-*.js")
    loaded = [*(tmp_path / "assets").glob("*.json"), *(tmp_path / "assets").glob("*.wasm")]
    assert len(loaded) == 4  # three files of ours, and the simulator
    assert f'"./assets/{script.name}"' in index
    assert f'"./assets/{style.name}"' in index
    text = script.read_text(encoding="utf-8")
    for file in loaded:
        assert file.name in text and f"/assets/{file.name}" not in text  # it is beside the script
