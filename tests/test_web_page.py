"""The website plays a real week by itself, and can be put online. The page's own TypeScript answers
here, with the Rust code that a browser gets."""

import bisect
import itertools
import json
import random
import subprocess
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, get_args

import pytest
from random_days import small_breakdowns, small_day, small_factory, with_carts
from what_happened import Played, money_at, numbers_at, play, what_happened

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY, orders_in_a_row
from bikefactory.rules import Network, RuleName, method_called
from bikefactory.runs import Run, Runs
from bikefactory.simulator import (
    BreakdownEvent,
    Event,
    JobEvent,
    RepairEvent,
    RideEvent,
    colours_of,
    draw_variation,
    rule_for_rust,
    run_for_rust,
)
from bikefactory.website_files import FOLDER, WEEKDAYS, WEEKS, website_files

ROOT = Path(__file__).parents[1]
type Square = tuple[int, int]  # row and column
WEEK = WEEKS[0]
WEEK_OF_BREAKDOWNS = 4  # on its Monday two machines have to wait for a part

MONDAY, WEDNESDAY, THURSDAY = [day * MINUTES_PER_DAY for day in (0, 2, 3)]
MOMENTS = [
    (morning, morning + minutes)
    for morning in (MONDAY, WEDNESDAY)
    for minutes in (0, 125, 300, 540, 700, 960)  # after 08:00; 960 is midnight
]
WEEK_IS_OVER = 5 * MINUTES_PER_DAY + 960  # Saturday at midnight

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

# One line for each week and method: its numbers, all that is on the screen, every ride of its
# carts, and who walks where. The page is asked at each minute, but only what has changed is written
# down.
ASK_THE_PAGE = """
import { booksOf, linesOf } from "./src/money.ts";
import { cartsAt } from "./src/carts.ts";
import { floorAt, numbersAt } from "./src/day.ts";
import { movesOf, resultsOf } from "./src/moves.ts";
import { walkerAt, walksOf } from "./src/walks.ts";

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

const WEEK_IS_OVER = 5 * 24 * 60 + 960;
async function play(week, method, moments) {
  const minutes = week.days * 24 * 60;
  const start = openWeek(factory, week);
  const { events, moneyUntil } = await playWeek(start, method, 0);
  const moves = movesOf(factory, week, events, waysOf(start));
  const numbers = moments.map(([morning, now]) =>
    numbersAt(resultsOf(factory, moves, morning), now),
  );
  const money = [...moments.map(([, now]) => now), WEEK_IS_OVER].map((now) => {
    const books = booksOf(moneyUntil(now), now, now >= WEEK_IS_OVER);
    return { ...books, lines: Object.values(linesOf(factory, week, books)).flat() };
  });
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
  console.log(JSON.stringify({ numbers, money, screen, rides: moves.rides, under, steps }));
}

for (const { week, names, moments } of asked) {
  for (const name of names) {
    await play(week, methods.find((method) => method.name === name), moments);
  }
}
"""


# One line for each hour that the factory is open: the money of the real week, and that of a week in
# which every machine breaks a minute later.
BREAK_EVERYTHING_LATER = """
const read = (name) => JSON.parse(readFileSync(`src/files/${name}.json`, "utf8"));
const [factory, methods, week] = [read("factory"), read("methods"), read(`week-${asked.week}`)];
const rule = methods.find(({ name }) => name === "closest-deadline"); // many late orders
const real = await playWeek(openWeek(factory, week), rule, 0);
for (let day = 0; day < week.days; day++) {
  for (let hour = 0; hour < 16; hour++) {
    const now = day * 24 * 60 + hour * 60 + 30;
    const breakdowns = factory.machines.map((_, machine) => (
      { minute: now + 1, machine, size: 0, hands_on_minutes: 1, wait_for_part_minutes: 99999 }
    ));
    breakdowns.unshift(...week.breakdowns.filter(({ minute }) => minute <= now));
    const other = await playWeek(openWeek(factory, { ...week, breakdowns }), rule, 0);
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


def website_week(week: int) -> Run:
    return Runs(load_factory(ROOT / "data/factory.json"), "website").run(week)


@pytest.fixture(scope="module")
def played(browser_version: None) -> list[PlayedTwice]:
    """The first week of the website by all methods, and one with long breakdowns by one."""
    games = [
        (website_week(WEEK), get_args(RuleName)),
        (website_week(WEEK_OF_BREAKDOWNS), ["expert"]),
    ]
    asked = []
    for run, names in games:
        numbers = run_for_rust(run.factory, run.days, run.variation, run.breakdowns)
        colours = colours_of(orders_in_a_row(run.days))
        week = {**numbers, "factory": None, "colours": colours, "weekdays": WEEKDAYS}
        asked.append({"week": week, "names": names, "moments": MOMENTS})
    answers = iter(ask_node(ASK_THE_PAGE, asked))
    both = []
    for run, names in games:
        minutes = len(run.days) * MINUTES_PER_DAY
        for name in names:
            this = play(run, name)
            happened = what_happened(
                run.factory, this.orders, this.simulation, this.journeys, minutes
            )
            both.append(
                PlayedTwice(**vars(this), happened=happened, page=json.loads(next(answers)))
            )
    return both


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
    hard = Runs(load_factory(ROOT / "data/factory.json"), "tuning").run(1, "hard")
    runs = [website_week(WEEK), hard, *_awkward_runs()]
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


def test_the_numbers_on_the_page_are_those_of_the_simulator(played: list[PlayedTwice]) -> None:
    for this in played:
        for expected, on_page in zip(numbers_at(this, MOMENTS), this.page["numbers"], strict=True):
            assert on_page == expected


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


@pytest.mark.usefixtures("browser_version")
def test_the_money_at_each_hour_knows_nothing_of_what_comes_later() -> None:
    """The same week once more for each hour, but in the next minute every machine breaks for good.
    Nobody can know that yet, so the money is the same."""
    answers = ask_node(BREAK_EVERYTHING_LATER, {"week": WEEK_OF_BREAKDOWNS})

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
        assert screen.keys() <= this.happened.keys()
        for thing, states in this.happened.items():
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
    played: list[PlayedTwice],
) -> None:
    factory = played[0].run.factory
    assert factory.map is not None
    squares, at, machines = _map_of(factory)
    letters = {step: letter for letter, step in factory.map.signs.items()}
    areas = {step: at[letters[step].lower()] for step in factory.steps}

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
