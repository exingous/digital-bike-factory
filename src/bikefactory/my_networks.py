"""Networks from the training room that the website of this computer has in its menu.

Each is a file in web/src/my-networks/, and `make demo` builds the page with whatever is there
(web/src/mine.ts). Git ignores the folder, so the public website never has them. Without its file, a
network is gone.
"""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from bikefactory.factory import DataError, load_factory
from bikefactory.learning import Training
from bikefactory.rules import Network, _with_fingerprints
from bikefactory.simulator import rule_for_rust
from bikefactory.website_files import FACTORY

MY_NETWORKS = Path("web/src/my-networks")  # relative to the repository root


def in_menu(folder: Path) -> list[dict[str, Any]]:
    """Name of the training and which generation. `suits`: made for the factory of the website."""
    found = [json.loads(file.read_text("utf-8")) for file in sorted(folder.rglob("*.json"))]
    made_for = _made_for_the_website() if found else None
    return [
        {
            "training": each["title"],
            "generation": each["generation"],
            "suits": each["made_for"] == made_for,
        }
        for each in found
    ]


def put_in_menu(folder: Path, name: str, training: Training, generation: int) -> None:
    """One for each training: another generation of it takes the place of the first."""
    made_for = _made_for_the_website()
    if not made_for.items() <= training.about.items():
        raise DataError("The website shows another factory than the one it learned in")
    content = {
        "name": f"mine/{name}",  # so it can't be mixed up with "network" and the others
        "title": name,
        "generation": generation,
        "made_for": made_for,
        "rule": rule_for_rust(Network(training.generations[generation].numbers)),
    }
    file = folder / f"{name}.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(content) + "\n", "utf-8")


def take_from_menu(folder: Path, name: str) -> None:
    if name in {each["training"] for each in in_menu(folder)}:  # so no name leads out of it
        (folder / f"{name}.json").unlink()


def _made_for_the_website() -> Mapping[str, Any]:
    return dict(_with_fingerprints({}, load_factory(FACTORY)))
