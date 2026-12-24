"""Write what the website needs to play some weeks by itself: `make website-files`.

The luck of the weeks is drawn here, and the names become numbers here, by the same code that gives
Python's own simulator its numbers. The page hands these numbers to the same Rust code, as they are.
web/src/simulator.ts describes the files.
"""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import get_args

import bikefactory_core

from bikefactory.factory import Factory, load_factory, minute_of_day
from bikefactory.money import money_of
from bikefactory.orders import orders_in_a_row
from bikefactory.rules import ABOUT, RuleName, method_called
from bikefactory.runs import Run, Runs
from bikefactory.simulator import colours_of, rule_for_rust, run_for_rust

# Relative to the repository root.
FACTORY = Path("data/factory.json")
FOLDER = Path("web/src/files")
# From a pool of their own, so no method learned from them, was tuned on them or was chosen by them.
# The first twelve, whatever happens in them. A visitor loads one at a time, about 21 kB.
WEEKS = range(1, 13)
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")


def website_files() -> Mapping[str, str]:
    """Name of the file -> its content."""
    factory = load_factory(FACTORY)
    files: dict[str, object] = {
        "factory.json": factory_for_page(factory),
        "methods.json": [
            {
                "name": name,
                "title": ABOUT[name].title[0].upper() + ABOUT[name].title[1:],
                "rule": rule_for_rust(method_called(name).rule),
            }
            for name in get_args(RuleName)
        ],
    }
    files |= {f"week-{week}.json": week_for_page(factory, week) for week in WEEKS}
    return {
        name: json.dumps(content, separators=(",", ":")) + "\n" for name, content in files.items()
    }


def factory_for_page(factory: Factory) -> dict[str, object]:
    """What a page draws, and `numbers` for the simulator. Only for a factory with a map."""
    assert factory.map is not None
    signs = {step: letter for letter, step in factory.map.signs.items()}
    return {
        "opens": minute_of_day(factory.opens),
        "ordersPerDay": factory.orders_per_day,
        "squares": [row.split() for row in factory.map.squares],
        "machines": _machines(factory, signs),
        "models": list(factory.models),
        "currency": money_of(factory).currency,
        "areas": [{"sign": signs[step].lower(), "step": step} for step in factory.steps],
        "numbers": _week(factory, WEEKS[0])[1]["factory"],
    }


def week_for_page(factory: Factory, week: int) -> dict[str, object]:
    """The same number always gives the same week. There is one for every number, not only for those
    that the public page has as files."""
    run, numbers = _week(factory, week)
    return {
        "week": week,
        "weekdays": WEEKDAYS[: len(run.days)],
        "colours": colours_of(orders_in_a_row(run.days)),
        "orders": numbers["orders"],
        "percents": numbers["percents"],
        "breakdowns": numbers["breakdowns"],
        "days": numbers["days"],
    }


def _week(factory: Factory, week: int) -> "tuple[Run, bikefactory_core._Run]":
    run = Runs(factory, "website").run(week)
    return run, run_for_rust(factory, run.days, run.variation, run.breakdowns)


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
    for old in FOLDER.glob("week-*.json"):  # the page takes every week that is there
        old.unlink()
    for name, text in website_files().items():
        (FOLDER / name).write_text(text, encoding="utf-8")
        print(f"{FOLDER / name}: {len(text) / 1000:.0f} kB")
