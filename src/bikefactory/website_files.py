"""Write what the website needs to play a week by itself: `make website-files`.

The luck of a week is drawn here, and the names become numbers here, by the same code that gives
Python's own simulator its numbers. The page hands these numbers to the same Rust code, as they are.
web/src/simulator.ts describes the files.
"""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import get_args

from bikefactory.factory import Factory, load_factory, minute_of_day
from bikefactory.orders import MINUTES_PER_DAY, orders_in_a_row
from bikefactory.rules import ABOUT, RuleName, method_called
from bikefactory.runs import Runs
from bikefactory.simulator import colours_of, rule_for_rust, run_for_rust

FOLDER = Path("web/src/files")  # relative to the repository root
# The first of the weeks that nobody learned from or was picked on (learning.UNSEEN_WEEKS), so the
# network has not met it. Chosen before looking at the result.
WEEK = 2601
DAY = 3  # the page opens on Wednesday, far enough from the empty factory of Monday morning
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")


def website_files() -> Mapping[str, str]:
    """Name of the file -> its content."""
    factory = load_factory(Path("data/factory.json"))
    run = Runs(factory, "tuning").run(WEEK)
    numbers = run_for_rust(factory, run.days, run.variation, run.breakdowns)
    assert factory.map is not None
    signs = {step: letter for letter, step in factory.map.signs.items()}
    files = {
        "factory.json": {
            "opens": minute_of_day(factory.opens),
            "ordersPerDay": factory.orders_per_day,
            "squares": [row.split() for row in factory.map.squares],
            "machines": _machines(factory, signs),
            "areas": [{"sign": signs[step].lower(), "step": step} for step in factory.steps],
            "numbers": numbers["factory"],
        },
        "week.json": {
            "week": WEEK,
            "weekdays": WEEKDAYS[: numbers["days"]],
            "morning": (DAY - 1) * MINUTES_PER_DAY,
            "colours": colours_of(orders_in_a_row(run.days)),
            "orders": numbers["orders"],
            "percents": numbers["percents"],
            "breakdowns": numbers["breakdowns"],
            "days": numbers["days"],
        },
        "methods.json": [
            {
                "name": name,
                "title": ABOUT[name].title[0].upper() + ABOUT[name].title[1:],
                "rule": rule_for_rust(method_called(name).rule),
            }
            for name in get_args(RuleName)
        ],
    }
    return {
        name: json.dumps(content, separators=(",", ":")) + "\n" for name, content in files.items()
    }


def _machines(factory: Factory, signs: Mapping[str, str]) -> list[dict[str, str]]:
    """In the order of the factory file; the second machine for Weld stands at W2 on the map."""
    machines = []
    for place, machine in enumerate(factory.machines):
        number = sum(other.step == machine.step for other in factory.machines[: place + 1])
        machines.append(
            {"sign": f"{signs[machine.step]}{number}", "name": f"{machine.step} {number}"}
        )
    return machines


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    for name, text in website_files().items():
        (FOLDER / name).write_text(text, encoding="utf-8")
        print(f"{FOLDER / name}: {len(text) / 1000:.0f} kB")
