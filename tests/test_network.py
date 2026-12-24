"""The neural network at work: before it has learned anything, from a file, and in many games."""

import json
import shutil
from pathlib import Path

import bikefactory_core
import pytest

from bikefactory.cli import main
from bikefactory.factory import load_factory
from bikefactory.rules import NETWORK_FILE, Network, new_network, save_network
from bikefactory.runs import Runs
from bikefactory.simulator import play_games

ROOT = Path(__file__).parents[1]
LARGE = load_factory(ROOT / "data/factory.json")
Output = pytest.CaptureFixture[str]


@pytest.fixture(autouse=True)
def a_folder_without_a_trained_network(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    shutil.copy(ROOT / "data/factory.json", "data")


RUN = ["run", "--week", "1001", "--pool", "tuning", "--rule", "network"]


def test_without_a_trained_network_a_new_one_plays_and_says_so(capsys: Output) -> None:
    assert main([*RUN, "--save-paint", "0.5"]) == 0
    shown = capsys.readouterr().out
    assert "it has learned nothing" in shown
    assert "quick orders 0, saving paint 0.5" in shown
    assert "Score: " in shown


def test_the_network_of_the_file_plays_and_only_with_the_facts_it_learned(
    monkeypatch: pytest.MonkeyPatch, capsys: Output
) -> None:
    network = new_network(7)
    save_network(network, NETWORK_FILE, LARGE, {"seed": 7})
    week = Runs(LARGE, "tuning").run(1001).start()
    score = play_games([(week, network)])[0]
    assert main(RUN) == 0
    shown = capsys.readouterr().out
    assert f"Score: {score:.1f} of 100" in shown
    assert "learned nothing" not in shown
    assert "WARNING" not in shown

    other = json.loads(Path("data/factory.json").read_text("utf-8"))
    other["paint_change"]["minutes"] = 9
    Path("other.json").write_text(json.dumps(other), "utf-8")
    assert main([*RUN, "--factory", "other.json"]) == 0
    assert "WARNING: not made for this factory: neural network" in capsys.readouterr().out

    first, *others = bikefactory_core.facts()
    monkeypatch.setattr(bikefactory_core, "facts", lambda: [("the weather", *first[1:]), *others])
    assert main(RUN) == 2
    assert "train again" in capsys.readouterr().err


def test_each_game_has_its_own_week_network_and_priorities() -> None:
    pool = Runs(LARGE, "tuning")
    weeks = [pool.run(number).start() for number in (1001, 1002)]
    numbers = new_network(1).numbers
    games = [
        (weeks[0], new_network(1)),
        (weeks[0], new_network(2)),
        (weeks[0], Network(numbers, quick_orders=1)),
        (weeks[0], Network(numbers, save_paint=1)),
        (weeks[1], new_network(1)),
    ]
    one_by_one = []
    for week, network in games:
        played = week.copy()
        played.play(network)
        one_by_one.append(played.score())
    assert len(set(one_by_one)) == 5
    assert play_games(games) == one_by_one
