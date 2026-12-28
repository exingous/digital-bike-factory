"""What the boss plans in the file of the factory happens on the page as in the terminal."""

import json
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from bikefactory.factory import load_factory
from bikefactory.orders import MINUTES_PER_DAY
from bikefactory.rules import load_expert
from bikefactory.runs import Runs

ROOT = Path(__file__).parents[1]
FILE = ROOT / "data/factory-with-machines-to-buy.json"
PLAN = (
    "day 9: sell cut-3",
    "day 1: buy Gear bench for row 4, column 8",
    "day 3: move weld-2 to row 7, column 8",
)

# Plays the file, and looks at the hall each hour and whenever something is new about a machine.
PAGE = """
import { readFileSync } from "node:fs";
import { initSync } from "../rust/web/pkg/bikefactory_core.js";
import { cartsAt } from "./src/carts.ts";
import { factoryOf, planOf, withPlan } from "./src/create/file.ts";
import { floorAt } from "./src/day.ts";
import { factoryAt, movesOf, placeOf } from "./src/moves.ts";
import { openWeek, playWeek } from "./src/simulator.ts";
import { walksOf } from "./src/walks.ts";
import { sentence, signsOf } from "./src/words.ts";

initSync({ module: readFileSync("../rust/web/pkg/bikefactory_core_bg.wasm") });
const file = JSON.parse(readFileSync(0, "utf8"));
const methods = JSON.parse(readFileSync("src/files/methods.json", "utf8"));
const plan = planOf(file);
if (process.argv.includes("only the plan")) {
  console.log(JSON.stringify(plan));
  process.exit();
}
const factory = withPlan(factoryOf(file), file, plan);
const { week, start } = openWeek(factory, 1);
const run = await playWeek(start, methods.find(({ name }) => name === "expert"));
const moves = movesOf(factory, week, run, run.findWay);
const news = run.events.filter(({ what }) => what.startsWith("machine "));
const halls = {};
const hours = Array.from({ length: week.days * 24 }, (_, hour) => 60 * hour + 1);
for (const minute of [...hours, ...news.map(({ minute }) => minute)].sort((a, b) => a - b)) {
  const now = factoryAt(moves, minute);
  const floor = floorAt(factory, moves, minute);
  cartsAt(now, moves.rides, minute);
  walksOf(now, floorAt(factory, moves, Math.max(minute - 1, 0)), floor);
  signsOf(now, floor);
  factory.machines.forEach(({ sign, name }, machine) => {
    const { state } = floor.machines[machine];
    const is = ["away", "moving"].includes(state) ? state : "there";
    const line = `${is} ${placeOf(now, sign)}`;
    sentence({ factory: now, moves, floor }, sign);
    halls[name] ??= [];
    if (halls[name].at(-1)?.[1] !== line) halls[name].push([minute, line]);
  });
}
for (const name in halls) if (halls[name].length === 1) delete halls[name];
// A cart drives to where the machine stands then. In the minute of a move it can be the old place.
const isQuiet = ({ sent }) => news.every(({ minute }) => minute !== sent);
const rides = moves.rides.flat().filter(isQuiet);
const wrongRides = rides.filter(({ sent, machine, empty, loaded, nextStep }) => {
  const hall = moves.halls.findLast(({ from }) => from <= sent).factory;
  const [row, column] = placeOf(hall, factory.machines[machine].sign);
  const isAtMachine = [empty.at(-1), loaded[0]].every(([r, c]) => r === row && c === column);
  const [r, c] = loaded.at(-1);
  return !isAtMachine || hall.squares[r][c] !== factory.areas[nextStep].sign;
});
const money = {};
for (const { reason, cents } of run.moneyUntil(week.days * 24 * 60))
  money[reason] = (money[reason] ?? 0) + cents;
console.log(JSON.stringify({ money, halls, wrongRides }));
"""


def play_on_page(file: str, only_the_plan: bool = False) -> Any:
    command = ["node", "--input-type=module", "--eval", PAGE]
    if only_the_plan:
        command.append("only the plan")
    said = subprocess.run(
        command, cwd=ROOT / "web", input=file, stdout=subprocess.PIPE, text=True, check=True
    )
    return json.loads(said.stdout)


@pytest.mark.usefixtures("browser_version")
def test_a_plan_in_the_file_happens_on_the_page_as_in_the_terminal_to_the_cent(
    tmp_path: Path,
) -> None:
    file = tmp_path / "my-factory.json"
    planned = load_factory(FILE).model_copy(update={"planned_changes": PLAN})
    file.write_text(planned.model_dump_json(), "utf-8")
    page = play_on_page(file.read_text("utf-8"))

    played = Runs(load_factory(file), "website").run(1).start()
    played.play(load_expert().rule)
    cents: Counter[str] = Counter()
    for entry in played.entries() or ():
        cents[entry.reason] += entry.cents
    assert page["money"] == cents
    assert cents["machine bought"] == -500_000 and cents["machine sold"] == 1_800_000

    # The rows and columns of the page count from 0, and its days end at midnight.
    def when(day: int, clock: str) -> int:
        hours, minutes = map(int, clock.split(":"))
        return (day - 1) * MINUTES_PER_DAY + (hours - 8) * 60 + minutes

    assert page["halls"] == {
        "Cut 3": [[0, "there 3,2"], [when(9, "09:03"), "away 3,2"]],
        "Weld 2": [
            [0, "there 1,8"],
            [when(3, "08:06"), "moving 6,7"],
            [when(3, "12:06"), "there 6,7"],
        ],
        "Drivetrain 4": [[0, "away 0,0"], [when(11, "08:00"), "there 3,7"]],
    }
    assert page["wrongRides"] == []


@pytest.mark.usefixtures("browser_version")
def test_the_page_hears_from_rust_what_a_plan_costs_and_why_a_part_of_it_cannot_be_done() -> None:
    plan = [
        "day 2: buy Paint booth for row 4, column 9",
        "day 4: buy Paint booth for row 4, column 8",
        "day 5: buy Tube cutter for row 7, column 8",
        "day 6: sell cut-3",
        "day 27: sell cut-2",
        "please sell something",
    ]
    file = json.loads(load_factory(FILE).model_dump_json()) | {"planned_changes": plan}
    read = play_on_page(json.dumps(file), only_the_plan=True)
    why = {change["line"]: change["why"] for change in read["changes"]}
    # One that can't be done costs nothing, and the others go on.
    assert why[plan[0]] == "machine weld-5 (W5) stands at row 4, column 9"
    assert why[plan[1]] is None
    assert why[plan[2]] == "it costs $45,000, and $15,000 is left to invest"
    assert why[plan[3]] is None
    assert why[plan[4]] == "the run ends on day 26"
    assert why[plan[5]].startswith("write it like")
    assert read["moneyLeft"] == (50_000 - 35_000 + 18_000) * 100
