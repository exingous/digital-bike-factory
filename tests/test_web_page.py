"""The website plays a real week by itself, and can be put online. The page's own TypeScript answers
here, with the Rust code that a browser gets."""

import json
import random
import subprocess
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any, get_args

import pytest
from random_days import small_breakdowns, small_day, small_factory, with_carts

from bikefactory.factory import Factory, load_factory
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
    draw_variation,
    rule_for_rust,
    run_for_rust,
)
from bikefactory.website_files import DAY, FOLDER, WEEK, website_files

ROOT = Path(__file__).parents[1]
Played = tuple[Simulation, list[list[Visit]]]  # with the journey of each order

# The page shows one day. On Monday two machines break while a bike that can't leave is on them.
MORNINGS = [0, (DAY - 1) * MINUTES_PER_DAY]
MOMENTS = [
    (morning, morning + minutes)
    for morning in MORNINGS
    for minutes in (0, 125, 300, 540, 700, 960)  # after 08:00; 960 is midnight
]

START = """
import { readFileSync } from "node:fs";
import { initSync } from "../rust/web/pkg/bikefactory_core.js";
import { openWeek, playWeek } from "./src/simulator.ts";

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

ASK_THE_PAGE = """
import { floorAt, numbersAt } from "./src/day.ts";
import { movesOf } from "./src/moves.ts";

const [factory, week, methods] = ["factory", "week", "methods"].map((name) =>
  JSON.parse(readFileSync(`src/files/${name}.json`, "utf8")),
);
const start = openWeek(factory, week);
const answers = {};
for (const method of methods) {
  const { events } = await playWeek(start, method, 0);
  answers[method.name] = asked.map(([morning, now]) => {
    const played = movesOf(factory, { ...week, morning }, events);
    return {
      numbers: numbersAt(played.results, now - morning),
      floor: floorAt(factory, played, now - morning),
    };
  });
}
console.log(JSON.stringify(answers));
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


@pytest.fixture(scope="module")
def page(browser_version: None) -> Any:
    [answers] = ask_node(ASK_THE_PAGE, MOMENTS)
    return json.loads(answers)


@pytest.fixture(scope="module")
def played() -> tuple[Factory, list[Order], Any, dict[RuleName, Played]]:
    """The same week, played here by every method."""
    factory = load_factory(ROOT / "data/factory.json")
    run = Runs(factory, "tuning").run(WEEK)
    orders = orders_in_a_row(run.days)
    by_method: dict[RuleName, Played] = {}
    for name in get_args(RuleName):
        simulation = run.start()
        simulation.play(method_called(name).rule)
        by_method[name] = simulation, _journeys(orders, simulation)
    return factory, orders, run.days, by_method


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
            assert (there["score"], there["colourChanges"]) == (
                summary.score,
                summary.colour_changes,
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


def test_the_numbers_on_the_page_are_those_of_the_simulator(page: Any, played: Any) -> None:
    factory, orders, days, by_method = played
    assert page.keys() == by_method.keys()
    for name, (simulation, journeys) in by_method.items():
        finished = simulation.finished()
        numbers = run_numbers(factory, days, simulation)
        out_of_use = [(down.machine, *down.span) for down in numbers.downtimes]
        # Minute by minute, the machines that are done, can't get rid of the bike and aren't broken.
        stood_still = [
            minute
            for journey in journeys
            for visit in journey
            for minute in range(visit.end, visit.left or len(days) * MINUTES_PER_DAY)
            if not any(
                broken == visit.machine and broke <= minute < repaired
                for broken, broke, repaired in out_of_use
            )
        ]
        for (morning, now), on_page in zip(MOMENTS, page[name], strict=True):
            here_today = [o for o in orders if (finished[o.id] or now + 1) >= morning]
            late = [o for o in here_today if o.deadline < min(now, finished[o.id] or now)]
            done = [end for end in finished.values() if end and morning <= end <= now]
            minutes = sum(morning <= minute < now for minute in stood_still)
            assert on_page["numbers"] == {
                "late": len(late),
                "blockedHours": pytest.approx(minutes / 60),
                "finished": len(done),
            }


def test_every_bike_is_drawn_where_it_was(page: Any, played: Any) -> None:
    factory, _, _, by_method = played
    machines = [machine.id for machine in factory.machines]
    for name, (_, journeys) in by_method.items():
        for (_, now), on_page in zip(MOMENTS, page[name], strict=True):
            floor = on_page["floor"]
            on_machines, waiting = {}, set()
            for number, journey in enumerate(journeys):
                for visit, following in zip(journey, [*journey[1:], None], strict=True):
                    if visit.start <= now and (visit.left is None or now < visit.left):
                        on_machines[machines.index(visit.machine)] = number
                    # Put aside when the machine broke, or brought to its next step by a cart.
                    since, before = visit.end, visit.step
                    if not visit.broke:
                        if visit.ride is None:
                            continue
                        since, before = visit.ride.arrives, visit.ride.next_step
                    if since <= now and (following is None or now < following.start):
                        waiting.add((factory.steps.index(before), number))

            assert on_machines == {
                place: machine["bike"]["number"]
                for place, machine in enumerate(floor["machines"])
                if "bike" in machine
            }
            assert waiting == {
                (step, bike["number"])
                for step, area in enumerate(floor["areas"])
                for bike in area["bikes"]
            }


@pytest.mark.usefixtures("browser_version")
def test_the_built_website_works_in_a_subfolder(tmp_path: Path) -> None:
    # GitHub Pages serves it under /digital-bike-factory/: there "/assets/x.js" is not found.
    build = ["npm", "run", "--silent", "build", "--", "--logLevel=error", f"--outDir={tmp_path}"]
    subprocess.run(build, cwd=ROOT / "web", check=True)

    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    [script] = (tmp_path / "assets").glob("*.js")
    [style] = (tmp_path / "assets").glob("*.css")
    loaded = [*(tmp_path / "assets").glob("*.json"), *(tmp_path / "assets").glob("*.wasm")]
    assert len(loaded) == 4  # three files of ours, and the simulator
    assert f'"./assets/{script.name}"' in index
    assert f'"./assets/{style.name}"' in index
    text = script.read_text(encoding="utf-8")
    for file in loaded:
        assert file.name in text and f"/assets/{file.name}" not in text  # it is beside the script
