"""How the genetic algorithm learns, and what it says it learned."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from bikefactory.cli import main
from bikefactory.factory import load_factory
from bikefactory.genetic import evolve, points_lost_without
from bikefactory.rules import GENETIC_FILE, Weights, load_expert, load_genetic
from bikefactory.runs import PoolError, Runs
from bikefactory.simulator import play_many

ROOT = Path(__file__).parents[1]
LARGE = load_factory(ROOT / "data/factory.json")

# A training small enough for a test, in a program of its own.
TRAIN = """
import sys
from bikefactory.factory import load_factory
from bikefactory.genetic import evolve
evolved = evolve(load_factory(sys.argv[1]), int(sys.argv[2]), 2, 1, [641], say=lambda line: None)
print(evolved.weights.model_dump_json())
"""


def test_many_weeks_played_at_once_end_like_one_after_the_other() -> None:
    runs = [Runs(LARGE, "tuning").run(number).start() for number in (1001, 1002, 1003)]
    rules = ["quickest-first", load_expert(ROOT / "data/expert-rule.json").rule]
    one_by_one = []
    for rule in rules:
        for run in runs:
            played = run.copy()
            played.play(rule)
            one_by_one.append(played.score())
    assert len(set(one_by_one)) == 6
    at_once = play_many(runs, rules)
    assert [score for scores in at_once for score in scores] == one_by_one
    assert play_many(runs, rules) == at_once  # the runs are still at their first choice


def test_the_score_rises_over_the_generations_and_no_test_week_can_be_met() -> None:
    lines = []

    def say(line: str) -> None:
        lines.append(line)
        with pytest.raises(PoolError):
            Runs(LARGE, "test").run(1)

    evolved = evolve(LARGE, 1, 6, 1, [641, 642], say)
    assert len(lines) == len(evolved.scores) == 6
    assert max(evolved.scores[3:]) > evolved.scores[0] + 5
    assert evolved.scores[evolved.generation - 1] == max(evolved.scores)


def test_the_same_seed_gives_the_same_weights_in_another_launch(tmp_path: Path) -> None:
    few_orders = tmp_path / "factory.json"  # quick to play
    data = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    few_orders.write_text(json.dumps(data | {"orders_per_day": 30}), "utf-8")

    def train(seed: int, hash_seed: str) -> str:
        return subprocess.run(
            [sys.executable, "-c", TRAIN, str(few_orders), str(seed)],
            env=os.environ | {"PYTHONHASHSEED": hash_seed},
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    first = train(1, "1")
    assert train(1, "2") == first
    assert train(2, "1") != first


def test_a_fact_is_worth_the_points_that_ignoring_it_costs() -> None:
    weights = load_genetic(ROOT / GENETIC_FILE).rule
    assert isinstance(weights, Weights)
    worth = points_lost_without(LARGE, weights, range(1001, 1005))
    assert worth["bike"].average > 5  # without the deadlines it is lost (D-029: 7 points)
    same_for_all_jobs = worth["late bikes in the factory"]
    assert (same_for_all_jobs.average, same_for_all_jobs.won, same_for_all_jobs.lost) == (0, 0, 0)


def test_weights_for_another_list_of_facts_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(ROOT)
    old = json.loads(GENETIC_FILE.read_text("utf-8"))
    old["weights"]["the weather"] = old["weights"].pop("rush order")
    file = tmp_path / "old.json"
    file.write_text(json.dumps(old), "utf-8")

    assert main(["show", "genetic", "--weights", str(file)]) == 2
    error = capsys.readouterr().err
    assert "rush order, the weather" in error
    assert "bikefactory train genetic" in error
