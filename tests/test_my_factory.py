"""Whatever a visitor changes in "Create my factory", the file stays one that anybody can open. The
page's own TypeScript makes the changes here."""

import itertools
import json
import math
import random
import subprocess
from pathlib import Path
from typing import Any

import pytest

from bikefactory.factory import FactoryError, load_factory

ROOT = Path(__file__).parents[1]
SHIFTS = ("Morning", "Evening")

# One line for each factory: the file, what the page counts in it, and what it says is wrong.
CHANGE = """
import { readFileSync } from "node:fs";
import { initSync, pageNumbers } from "../rust/web/pkg/bikefactory_core.js";
import * as change from "./src/create/file.ts";
import { spotsOf } from "./src/hall/names.ts";

initSync({ module: readFileSync("../rust/web/pkg/bikefactory_core_bg.wasm") });
const today = JSON.parse(readFileSync("../data/factory.json", "utf8"));
for (const { isEmpty, changes } of JSON.parse(readFileSync(0, "utf8"))) {
  let file = isEmpty ? change.emptyHall(today) : today;
  let why = null;
  for (const [what, ...how] of changes) {
    const [from, to] = how;
    const isFree = (square) => change.signAt(file, square) === ".";
    if (what === "bikes") file = { ...file, bikes_per_day: from };
    else if (what === "setHall") ({ file, why } = change.setHall(file, from));
    else if (what === "move") {
      const thing = change.signAt(file, from);
      if (/^[a-zA-Z]\\d*$/.test(thing) && isFree(to)) file = change.move(file, from, to);
    } else if (what !== "addMachine" || isFree(to)) file = change[what](file, ...how);
  }
  const factory = pageNumbers(file); // so it can be drawn, whatever is wrong with it
  const { machines, squares } = factory;
  const names = [...file.steps.map((step, n) => `${n + 1} ${step}`), "In", "Out"];
  const wide = names.map((name) => 0.17 * name.length); // about, in squares
  const count = (shift) => file.steps.map((step) => change.whoKnow(file, shift, step));
  console.log(JSON.stringify({
    file,
    drawn: machines.map(({ sign }) => squares.flat().filter((one) => one === sign).length),
    machines: file.steps.map((step) => change.machinesFor(file, step)),
    know: Object.keys(file.shifts).map(count),
    mistakes: change.mistakesOf(file),
    hall: change.hallOf(file),
    why: why ?? null,
    names: spotsOf(factory, wide).map((spot, n) => ({ ...spot, wide: wide[n] * spot.size })),
  }));
}
"""


def changed(asked: list[dict[str, Any]]) -> list[dict[str, Any]]:
    command = ["node", "--input-type=module", "--eval", CHANGE]
    question = json.dumps(asked)
    said = subprocess.run(
        command, cwd=ROOT / "web", input=question, stdout=subprocess.PIPE, text=True, check=True
    )
    return [json.loads(line) for line in said.stdout.splitlines()]


@pytest.mark.usefixtures("browser_version")
def test_whatever_a_visitor_changes_the_file_is_one_that_python_opens_or_refuses_too(
    tmp_path: Path,
) -> None:
    luck = random.Random("my factory")
    steps = json.loads((ROOT / "data/factory.json").read_text("utf-8"))["steps"]

    def a_change() -> list[Any]:
        square = [luck.randint(1, 6), luck.randint(1, 13)]
        other = [luck.randint(1, 6), luck.randint(1, 13)]
        step, shift = luck.choice(steps), luck.choice(SHIFTS)
        return luck.choice(
            [
                ["bikes", luck.randint(1, 900)],
                ["move", square, other],
                ["addMachine", step, square],
                ["takeAway", square],
                ["setMachines", step, luck.randint(0, 6)],
                ["setWhoKnow", shift, step, luck.randint(0, 9)],
                ["setPeople", shift, luck.randint(5, 30)],
                ["setMechanics", shift, luck.randint(0, 3)],
                ["setHall", {"length": luck.randint(36, 180), "width": luck.randint(18, 90)}],
            ]
        )

    all_steps = [["setMachines", step, 3] for step in steps]
    asked = [
        {
            "isEmpty": number % 2 == 1,
            "changes": all_steps + [a_change() for _ in range(luck.randint(0, 25))],
        }
        for number in range(80)
    ]
    works = []
    for made in changed(asked):
        (tmp_path / "my-factory.json").write_text(json.dumps(made["file"]), "utf-8")
        assert made["drawn"] == [1] * len(made["file"]["machines"])  # each has its square
        try:
            factory = load_factory(tmp_path / "my-factory.json")
        except FactoryError:
            assert made["mistakes"] != []
            continue
        assert made["mistakes"] == []
        works.append(factory)
        people = factory.workers.values()
        for shift, know in zip(SHIFTS, made["know"], strict=True):
            mine = [person for person in people if person.shift == shift]
            assert know == [sum(step in person.speed for person in mine) for step in steps]
    assert 20 < len(works) < 80  # both kinds were there


@pytest.mark.usefixtures("browser_version")
def test_a_number_that_a_visitor_types_is_the_one_that_the_factory_gets() -> None:
    [made] = changed(
        [
            {
                "isEmpty": True,
                "changes": [
                    ["setMachines", "Weld", 5],
                    ["setMachines", "Weld", 2],
                    ["setMachines", "Paint", 1],
                    ["setPeople", "Morning", 12],
                    ["setWhoKnow", "Morning", "Weld", 12],
                    ["setWhoKnow", "Evening", "Weld", 1],
                ],
            }
        ]
    )

    file = made["file"]
    counted = dict(zip(file["steps"], made["machines"], strict=True))
    assert counted == {step: {"Weld": 2, "Paint": 1}.get(step, 0) for step in file["steps"]}
    weld = file["steps"].index("Weld")
    assert [know[weld] for know in made["know"]] == [12, 1]
    assert sum(person["shift"] == "Morning" for person in file["workers"].values()) == 12
    # What is wrong with it is said about the step that it is wrong for.
    missing = {f"steps.{step}" for step, number in counted.items() if number == 0}
    assert missing <= {mistake["place"] for mistake in made["mistakes"]}


@pytest.mark.usefixtures("browser_version")
def test_the_hall_grows_and_shrinks_around_what_stands_in_it() -> None:
    today, larger, smaller = changed(
        [
            {"isEmpty": False, "changes": [["setHall", size] for size in sizes]}
            for sizes in (
                [],
                [{"length": 102, "width": 48}],
                [{"length": 102, "width": 48}, {"length": 60, "width": 36}],
            )
        ]
    )

    def rows(made: dict[str, Any]) -> list[list[str]]:
        return [row.split() for row in made["file"]["map"]["squares"]]

    # Today: 13 squares of 6 m by 6, without the walls. So 4 columns and 2 rows more.
    assert today["hall"] == {"length": 78, "width": 36}
    assert larger["hall"] == {"length": 102, "width": 48}
    assert [row[:14] for row in rows(larger)[:7]] == [row[:14] for row in rows(today)[:7]]
    assert {sign for row in rows(larger)[1:-1] for sign in row[14:-1]} == {"."}
    assert (larger["mistakes"], larger["why"]) == ([], None)
    # Paint 1, 2, 3 and Decals 2 stand in column 12 of 13, so one column can go, and no more.
    assert smaller["hall"] == {"length": 72, "width": 36}
    assert [row[:13] for row in rows(smaller)] == [row[:13] for row in rows(today)]
    assert "Paint 1 and 3 more" in smaller["why"]


@pytest.mark.usefixtures("browser_version")
def test_each_name_on_the_floor_has_a_free_spot_of_its_own() -> None:
    steps = json.loads((ROOT / "data/factory.json").read_text("utf-8"))["steps"]
    luck = random.Random("names")
    numbers = [
        [3, 2, 4, 3, 3, 2, 3, 3, 4, 2],
        *([luck.randint(0, 4) for _ in steps] for _ in range(30)),
    ]
    by_buttons = [
        {
            "isEmpty": True,
            "changes": [["setMachines", *how] for how in zip(steps, each, strict=True)],
        }
        for each in numbers
    ]

    today, *others = changed([{"isEmpty": False, "changes": []}, *by_buttons])

    assert {name["size"] for name in today["names"]} == {1}
    for made in (today, *others):
        rows = [row.split() for row in made["file"]["map"]["squares"]]
        *of_steps, _, _ = made["names"]
        for name in of_steps:
            left, right = [name["x"] + side * name["wide"] / 2 for side in (-1, 1)]
            below = rows[int(name["row"])][int(left) : math.ceil(right)]
            assert set(below) == {"."}, name  # nothing stands on it
        for one, other in itertools.combinations(made["names"], 2):
            if one["row"] == other["row"]:
                assert abs(one["x"] - other["x"]) > (one["wide"] + other["wide"]) / 2
