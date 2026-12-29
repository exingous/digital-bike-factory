import json
import os
import subprocess
from pathlib import Path

import pytest

from bikefactory.factory import Factory, load_factory

ROOT = Path(__file__).parents[1]

# Tests that train, or that compare the website with Python for minutes (D-016). `make test` leaves
# them out, so it is about the rules of the factory. `make test-all` plays them, and CI for the tag
# of a release. Whole files, or single tests.
LONG = {
    "test_genetic.py",
    "test_learning.py",
    "test_studio.py",
    "test_final.py",
    "test_web_page.py",
    "test_website_visit.py",
    "test_a_visitor_changes_the_week_reads_the_money_of_python_and_takes_it_all_back",
    "test_a_new_ai_lets_everything_be_and_a_small_change_is_not_enough_for_a_yes",
    "test_tuning_leaves_the_settings_alone_that_change_nothing_in_this_factory",
    "test_who_learned_in_my_factory_runs_it_beside_the_expert_rule_until_it_is_changed",
    "test_tuning_finds_better_settings_the_same_from_the_same_seed_without_test_weeks",
}
# From those files, but always played, because main publishes the website: its files are today's,
# the browser plays like Python, and somebody has opened it and made a factory.
ALWAYS = {
    "test_the_files_of_the_website_are_those_of_todays_network_and_factory",
    "test_the_browser_plays_every_event_exactly_as_python_does",
    "test_a_visitor_changes_who_runs_the_factory_and_the_week_but_not_the_view",
    "test_a_visitor_makes_a_factory_and_watches_it_play_as_in_python",
}


def pytest_collection_modifyitems(items: list[pytest.Function]) -> None:
    known = {name for item in items for name in (item.path.name, item.originalname)}
    for item in items:
        if {item.path.name, item.originalname} & LONG and item.originalname not in ALWAYS:
            item.add_marker("long")
    # A test that got another name would be left out, or played, without a word.
    if len({item.path for item in items}) == len(list(Path(__file__).parent.glob("test_*.py"))):
        assert known >= LONG | ALWAYS, (LONG | ALWAYS) - known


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
