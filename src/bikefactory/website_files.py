"""Write what the website needs to play some weeks by itself: `make website-files`.

The luck of the weeks is drawn here, and the names become numbers here, by the same code that gives
Python's own simulator its numbers. The page hands these numbers to the same Rust code, as they are.
web/src/simulator.ts describes the files.
"""

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import get_args

import bikefactory_core

from bikefactory.aim import aim, aim_for_page
from bikefactory.factory import DataError, Factory, _load, load_factory, minute_of_day
from bikefactory.genetic import JUDGING_WEEKS
from bikefactory.learning import Training
from bikefactory.money import money_of
from bikefactory.orders import orders_in_a_row
from bikefactory.rules import (
    ABOUT,
    COURSE_FILE,
    NETWORK_FILE,
    Network,
    RuleName,
    load_expert,
    load_genetic,
    load_network_and_note,
    method_called,
    what_it_cant_choose,
)
from bikefactory.runs import Run, Runs
from bikefactory.simulator import average, colours_of, play_many, rule_for_rust, run_for_rust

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
                "cant": what_it_cant_choose(method_called(name).rule, factory),
            }
            for name in get_args(RuleName)
        ],
    }
    files["learning.json"] = learning_for_page(factory)
    files |= {f"week-{week}.json": week_for_page(factory, week) for week in WEEKS}
    return {
        name: json.dumps(content, separators=(",", ":")) + "\n" for name, content in files.items()
    }


def learning_for_page(factory: Factory) -> dict[str, object]:
    """How the network of the website learned, and the networks from before its training was over.
    Only who asks for it loads this file, 33 kB."""
    training = _load(COURSE_FILE, Training, DataError)
    _, note = load_network_and_note(NETWORK_FILE)
    one_of = re.search(r"the middle one of (\d+)", str(note.get("chosen")))
    # The same weeks as in the training, so that these two are lines on its curve.
    weeks = Runs(factory, "tuning").started(JUDGING_WEEKS)
    others = load_genetic(), load_expert()
    pairs, weeks_a_pair = int(training.about["pairs"]), int(training.about["weeks_a_pair"])
    played = play_many(weeks, [other.rule for other in others])
    return {
        "aim": aim_for_page(factory),
        "values": [round(aim(each)) for each in training.generations],
        "others": [
            {"name": other.name, "value": round(aim(average(how)))}
            for other, how in zip(others, played, strict=True)
        ],
        "weeks": len(JUDGING_WEEKS),
        "weeksPerGeneration": 2 * pairs * weeks_a_pair,
        "seconds": sum(training.seconds),
        "networks": int(one_of[1]) if one_of else 1,
        "published": training.best,
        # A later one that was kept is no step on the way to the published one.
        "generations": [
            {"generation": number, "rule": rule_for_rust(Network(each.numbers))}
            for number, each in enumerate(training.generations[: training.best + 1])
            if each.numbers
        ],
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
