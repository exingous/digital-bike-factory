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
    subprocess.run(["make", "--silent", "rust-browser"], cwd=ROOT, check=True)
