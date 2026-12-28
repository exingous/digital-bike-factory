"""Write what the website needs to make up and play weeks by itself: `make website-files`.

Names become numbers here, by the same code that gives Python's own simulator its numbers. The page
hands these numbers to the same Rust code, as they are. web/src/simulator.ts describes the files.
"""

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import get_args

from bikefactory.aim import aim, aim_for_page
from bikefactory.factory import DataError, Factory, _load, load_factory, minute_of_day
from bikefactory.genetic import JUDGING_WEEKS
from bikefactory.learning import Training
from bikefactory.money import money_of
from bikefactory.rules import (
    ABOUT,
    COURSE_FILE,
    NETWORK_FILE,
    Network,
    RuleName,
    learned_from_few,
    learned_in,
    load_expert,
    load_genetic,
    load_network_and_note,
    method_called,
    what_it_cant_choose,
    when_it_waits,
)
from bikefactory.runs import WEEKS, Runs, luck_for_rust
from bikefactory.simulator import average, factory_for_rust, play_many, rule_for_rust

# Relative to the repository root.
FACTORY = Path("data/factory.json")
FOLDER = Path("web/src/files")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")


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
                "waits": when_it_waits(method_called(name).rule, factory),
                "otherOrders": learned_from_few(method_called(name).rule),
            }
            for name in get_args(RuleName)
        ],
    }
    files["learning.json"] = learning_for_page(factory)
    return {
        name: json.dumps(content, separators=(",", ":")) + "\n" for name, content in files.items()
    }


def learning_for_page(factory: Factory) -> dict[str, object]:
    """How the network of the website learned, and the networks from before its training was over.
    Only who asks for it loads this file, 33 kB."""
    training = _load(COURSE_FILE, Training, DataError)
    _, note = load_network_and_note(NETWORK_FILE)
    one_of = re.search(r"the middle one of (\d+)", str(note.get("chosen")))
    # On the weeks of the training, so that these two are lines on its curve. But the curve was
    # measured when it learned. If the factory or its orders have changed since, the lines only
    # belong there if the trained network still earns what it did then, to the dollar.
    others = [load_genetic(), load_expert()]
    trained = Network(training.generations[training.best].numbers)
    runs = Runs(factory, "tuning").started(JUDGING_WEEKS)
    played = play_many(runs, [trained, *(other.rule for other in others)])
    values = [round(aim(each)) for each in training.generations]
    today, *of_others = [round(aim(average(how))) for how in played]
    lines = [
        {"name": other.name, "value": value} for other, value in zip(others, of_others, strict=True)
    ]
    earns_the_same = today == values[training.best]
    pairs, weeks_a_pair = int(training.about["pairs"]), int(training.about["weeks_a_pair"])
    return {
        "aim": aim_for_page(factory),
        "values": values,
        "others": lines if earns_the_same else [],
        "changedSince": not (earns_the_same and learned_in(factory, training.about)),
        "weeks": len(JUDGING_WEEKS) * WEEKS,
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
    """What a page draws, `numbers` for the simulator and `luck` to make up its weeks. Only for a
    factory with a map and new orders."""
    assert factory.map is not None and factory.new_orders is not None
    signs = {step: letter for letter, step in factory.map.signs.items()}
    return {
        "opens": minute_of_day(factory.opens),
        "bikesPerDay": factory.bikes_per_day,
        "workingDays": WEEKDAYS,
        "squares": [row.split() for row in factory.map.squares],
        "machines": _machines(factory, signs),
        "models": list(factory.models),
        "colours": list(factory.new_orders.colours),
        "currency": money_of(factory).currency,
        "areas": [{"sign": signs[step].lower(), "step": step} for step in factory.steps],
        "numbers": factory_for_rust(factory),
        "luck": luck_for_rust(factory),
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
