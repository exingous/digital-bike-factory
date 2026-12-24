"""The website shows a real day, and can be put online. The page's own TypeScript answers here."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY, Order, orders_in_a_row
from bikefactory.recorded_day import DAY, FILE, SIDES, WEEK, recorded_day
from bikefactory.results import Visit, run_numbers, visits
from bikefactory.rules import RuleName, method_called
from bikefactory.runs import Runs
from bikefactory.simulator import BlockedEvent, Event, JobEvent, RideEvent, Simulation

ROOT = Path(__file__).parents[1]
MORNING = (DAY - 1) * MINUTES_PER_DAY
Played = tuple[Simulation, list[list[Visit]]]  # with the journey of each order

MOMENTS = [0, 125, 300, 540, 700, 960]  # minutes after 08:00; 960 is midnight

ASK_THE_PAGE = """
import { readFileSync } from "node:fs";
import { floorAt, numbersAt } from "./src/day.ts";

const day = JSON.parse(readFileSync("src/day.json", "utf8"));
const moments = JSON.parse(readFileSync(0, "utf8"));
const numbers = [...day.sides.map((side) => side.results), day.expert];
console.log(JSON.stringify({
  numbers: numbers.map((results) => moments.map((minute) => numbersAt(results, minute))),
  floors: day.sides.map((side) => moments.map((minute) => floorAt(day, side, minute))),
}));
"""


@pytest.fixture(scope="module")
def page() -> Any:
    node = subprocess.run(
        ["node", "--input-type=module", "--eval", ASK_THE_PAGE],
        cwd=ROOT / "web",
        input=json.dumps(MOMENTS),
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    return json.loads(node.stdout)


@pytest.fixture(scope="module")
def played() -> tuple[Factory, list[Order], Any, dict[RuleName, Played]]:
    """The same week, played here."""
    factory = load_factory(ROOT / "data/factory.json")
    run = Runs(factory, "tuning").run(WEEK)
    orders = orders_in_a_row(run.days)
    by_method: dict[RuleName, Played] = {}
    for name in (*SIDES, "expert"):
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


def test_the_recorded_day_is_what_todays_network_and_factory_do() -> None:
    # Compared outside the assert: pytest would try to show the difference of 270 kB.
    is_todays = (ROOT / FILE).read_text(encoding="utf-8") == recorded_day()

    assert is_todays, f"{FILE} is old: run `make recorded-day` and commit it"


def test_the_numbers_on_the_page_are_those_of_the_simulator(page: Any, played: Any) -> None:
    factory, orders, days, by_method = played
    for shown, (simulation, journeys) in zip(page["numbers"], by_method.values(), strict=True):
        finished = simulation.finished()
        numbers = run_numbers(factory, days, simulation)
        out_of_use = [(down.machine, *down.span) for down in numbers.downtimes]
        # Minute by minute, the machines that are done, can't get rid of the bike and aren't broken.
        stood_still = [
            minute
            for journey in journeys
            for visit in journey
            for minute in range(visit.end, visit.left or MORNING + 960)
            if not any(
                broken == visit.machine and broke <= minute < repaired
                for broken, broke, repaired in out_of_use
            )
        ]
        for moment, on_page in zip(MOMENTS, shown, strict=True):
            now = MORNING + moment
            here_today = [o for o in orders if (finished[o.id] or now + 1) >= MORNING]
            late = [o for o in here_today if o.deadline < min(now, finished[o.id] or now)]
            done = [end for end in finished.values() if end and MORNING <= end <= now]
            minutes = sum(MORNING <= minute < now for minute in stood_still)
            assert on_page == {
                "late": len(late),
                "blockedHours": pytest.approx(minutes / 60),
                "finished": len(done),
            }


def test_every_bike_is_drawn_where_it_was(page: Any, played: Any) -> None:
    factory, _, _, by_method = played
    machines = [machine.id for machine in factory.machines]
    for name, floors in zip(SIDES, page["floors"], strict=True):
        _, journeys = by_method[name]
        for moment, floor in zip(MOMENTS, floors, strict=True):
            now = MORNING + moment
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


def test_the_built_website_works_in_a_subfolder(tmp_path: Path) -> None:
    # GitHub Pages serves it under /digital-bike-factory/: there "/assets/x.js" is not found.
    build = ["npm", "run", "--silent", "build", "--", "--logLevel=error", f"--outDir={tmp_path}"]
    subprocess.run(build, cwd=ROOT / "web", check=True)

    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    [script] = (tmp_path / "assets").glob("*.js")
    [style] = (tmp_path / "assets").glob("*.css")
    [day] = (tmp_path / "assets").glob("*.json")
    assert f'"./assets/{script.name}"' in index
    assert f'"./assets/{style.name}"' in index
    text = script.read_text(encoding="utf-8")
    assert day.name in text and f"/assets/{day.name}" not in text  # it stands beside the script
