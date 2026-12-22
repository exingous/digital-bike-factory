from pathlib import Path

import pytest

from bikefactory.factory import Factory, load_factory

ROOT = Path(__file__).parents[1]


@pytest.fixture
def factory() -> Factory:
    """The real factory, the one every decision and result is about."""
    return load_factory(ROOT / "data/factory.json")
