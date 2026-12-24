"""The large factory as it was before bikes had a way to go: without a map and without carts.

The expert rule, the genetic algorithm and the network of the repository were made for that one. So
the tests that say how well they play use it, until all three are made again (E12-S06).
"""

import json
from pathlib import Path

from bikefactory.factory import Factory

ROOT = Path(__file__).parents[1]


def large_without_carts() -> Factory:
    data = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    del data["map"], data["carts"]
    return Factory.model_validate(data)
