"""Write what the website needs to make up and play weeks by itself: `make website-files`.

Names become numbers here, by the same code that gives Python's own simulator its numbers. The page
hands these numbers to the same Rust code, as they are. web/src/simulator.ts describes the files.
"""

import json
import math
import re
from collections.abc import Mapping
from pathlib import Path
from typing import get_args

import bikefactory_core

from bikefactory.aim import aim, aim_for_page
from bikefactory.comparison import difference
from bikefactory.factory import DataError, Factory, _load, load_factory
from bikefactory.genetic import JUDGING_WEEKS
from bikefactory.learning import Training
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
    rule_for_rust,
    what_it_cant_choose,
    when_it_waits,
)
from bikefactory.runs import WEEKS, Runs
from bikefactory.simulator import average, play_many

# Relative to the repository root.
FACTORY = Path("data/factory.json")
MEGA_FACTORY = Path("data/mega-factory.json")
FOLDER = Path("web/src/files")
# The weeks that say what the network brings, on the first page. Visitors watch the first of them.
# Nobody learned from them, and no network was chosen by them.
CLAIM_WEEKS = range(1, 101)


def website_files() -> Mapping[str, str]:
    """Name of the file -> its content."""
    factory = load_factory(FACTORY)
    files: dict[str, object] = {
        "factory.json": factory_for_page(factory),
        "mega-factory.json": factory_for_page(load_factory(MEGA_FACTORY)),
        "methods.json": [
            {
                **({"gain": gain_over_expert(factory)} if name == "network" else {}),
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


def gain_over_expert(factory: Factory) -> dict[str, int]:
    """How much more than the expert rule the network earns on the same weeks, on average, with the
    95% margin of that average. Below 0: it earns less. In whole dollars, over `weeks` of orders."""
    runs = Runs(factory, "website").started(CLAIM_WEEKS)
    rules = [method_called("network").rule, method_called("expert").rule]
    network, expert = ([aim(run) for run in played] for played in play_many(runs, rules))
    gap = difference(network, expert, decimals=0)
    return {
        "weeks": WEEKS,
        "runs": len(CLAIM_WEEKS),
        "more": int(gap.average),
        "margin": math.ceil(gap.margin),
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
    """What a page draws, `numbers` for the simulator and `luck` to make up its weeks. The page
    asks rust/src/numbers.rs for the same of any other factory. Only for one with a map, new orders
    and money."""
    return bikefactory_core.page_numbers(factory.model_dump(mode="json"))


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    for name, text in website_files().items():
        (FOLDER / name).write_text(text, encoding="utf-8")
        print(f"{FOLDER / name}: {len(text) / 1000:.0f} kB")
