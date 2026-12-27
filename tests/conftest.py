import json
import os
import subprocess
from pathlib import Path

import pytest

from bikefactory.factory import Factory, load_factory

ROOT = Path(__file__).parents[1]


@pytest.fixture
def factory() -> Factory:
    """The factory small enough to check by hand; the examples of kb/04 are about it."""
    return load_factory(ROOT / "data/tiny-factory.json")


@pytest.fixture(scope="session")
def browser_version() -> None:
    """The Rust code as a web page loads it, built here so that a test never judges an old one."""
    if "BROWSER_VERSION_IS_BUILT" not in os.environ:  # `make test` did it for all its parts
        subprocess.run(["make", "--silent", "rust-browser"], cwd=ROOT, check=True)


@pytest.fixture(scope="session")
def small_file(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The tiny factory with 6 bikes a day, in runs of three weeks: a generation takes less than a
    second."""
    tiny = json.loads((ROOT / "data/tiny-factory.json").read_text("utf-8"))
    large = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    changes = {"bikes_per_day": 6, "new_orders": large["new_orders"] | {"last_arrival": "15:00"}}
    changes |= {"paint_change": {"step": "Paint", "minutes": 10}}
    file = tmp_path_factory.mktemp("small") / "factory.json"
    file.write_text(json.dumps(tiny | changes), "utf-8")
    return file
