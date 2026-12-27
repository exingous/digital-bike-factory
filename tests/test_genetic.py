"""How the genetic algorithm learns, and what it says it learned."""

import copy
import json
import os
import subprocess
import sys
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import bikefactory_core
import pytest

from bikefactory.cli import main
from bikefactory.comparison import FIRST_WEEK
from bikefactory.factory import Factory, load_factory
from bikefactory.genetic import (
    JUDGING_WEEKS,
    UNSEEN_WEEKS,
    Evolution,
    begin_evolution,
    evolve,
    lost_without,
)
from bikefactory.rules import (
    GENETIC_FILE,
    MORE_FACTS,
    SOONER_FACTS,
    Rule,
    RuleName,
    Weights,
    facts_in,
    load_expert,
    load_genetic,
    method_called,
    save_genetic,
    trained_method,
)
from bikefactory.runs import PoolError, Runs
from bikefactory.simulator import Simulation, Summary, play_many
from bikefactory.tuning import ROUNDS, RUNS_A_ROUND

ROOT = Path(__file__).parents[1]
LARGE = load_factory(ROOT / "data/factory.json")

# A training small enough for a test, in a program of its own.
TRAIN = """
import sys
from bikefactory.factory import load_factory
from bikefactory.genetic import begin_evolution, evolve
factory = load_factory(sys.argv[1])
*_, evolved = evolve(factory, begin_evolution(factory, int(sys.argv[2]), 2, 1), [641])
print(evolved.best_weights.model_dump_json())
"""


def test_many_weeks_played_at_once_end_like_one_after_the_other() -> None:
    runs = Runs(LARGE, "tuning").started((1001, 1002, 1003))
    rules = ["quickest-first", load_expert(ROOT / "data/expert-rule.json").rule]
    one_by_one = []
    for rule in rules:
        for run in runs:
            played = run.copy()
            played.play(rule)
            one_by_one.append(played.summary())
    assert len(set(one_by_one)) == 6
    at_once = play_many(runs, rules, cores=1)
    assert [week for played in at_once for week in played] == one_by_one
    # The runs are still at their first choice, and the number of cores changes nothing.
    assert play_many(runs, rules, cores=3) == at_once


@dataclass
class Watched:
    """A training, with everything that was played in it."""

    evolved: Evolution
    # One pair per call: how many candidates played, and which weeks. A week is known by the score
    # of a simple rule on it.
    played: list[tuple[int, tuple[float, ...]]]


GENERATIONS = 4


@pytest.fixture(scope="module")
def watched() -> Iterator[Watched]:
    played, generations = [], []

    def test_weeks_are_closed() -> None:
        with pytest.raises(PoolError):
            Runs(LARGE, "test").run(1)

    def judging_weeks() -> Iterator[int]:
        for number in (641, 642):
            test_weeks_are_closed()  # already while the judging weeks are made
            yield number

    def watch(runs: Sequence[Simulation], rules: Sequence[Rule], cores: int) -> list[list[Summary]]:
        *results, weeks = play_many(runs, [*rules, "quickest-first"], cores)
        played.append((len(rules), tuple(week.score for week in weeks)))
        return results

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("bikefactory.genetic.play_many", watch)
        for evolved in evolve(LARGE, begin_evolution(LARGE, 2, GENERATIONS, 3), judging_weeks()):
            test_weeks_are_closed()
            generations.append(evolved)
    yield Watched(generations[-1], played)


def test_the_profit_rises_because_the_best_candidates_go_on(watched: Watched) -> None:
    profits = watched.evolved.profits
    assert len(profits) == GENERATIONS
    assert profits[watched.evolved.best - 1] == max(profits)
    # From $55,811 a week to $58,649; seed 1 ends with $56,848. The best of 60 random candidates,
    # again and again, stays at $55,811, and mixing any candidates instead of the best ones at
    # -$34,964.
    assert profits[-1] > 57_000


def test_candidates_meet_the_same_weeks_and_each_generation_new_ones(watched: Watched) -> None:
    learning = [weeks for candidates, weeks in watched.played if candidates > 1]
    judging = {weeks for candidates, weeks in watched.played if candidates == 1}
    assert [candidates for candidates, _ in watched.played if candidates > 1] == [60] * GENERATIONS
    met = [week for weeks in learning for week in weeks]
    assert len(set(met)) == len(met) == GENERATIONS

    met_by_judges = Runs(LARGE, "tuning").started((641, 642))
    judges = [week.score for week in play_many(met_by_judges, ["quickest-first"])[0]]
    assert judging == {tuple(judges)}  # the same two for every generation
    assert not set(met) & set(judges)


def test_what_picks_the_best_and_what_compares_it_were_met_by_nobody_before() -> None:
    tuned = range(1, ROUNDS * RUNS_A_ROUND + 1)
    weeks = [*tuned, *JUDGING_WEEKS, *UNSEEN_WEEKS]
    assert len(set(weeks)) == len(weeks)
    assert min(FIRST_WEEK["tuning"], *UNSEEN_WEEKS) > max(*tuned, *JUDGING_WEEKS)


def test_the_same_seed_gives_the_same_weights_in_another_launch(tmp_path: Path) -> None:
    few_orders = tmp_path / "factory.json"  # quick to play
    data = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    few_orders.write_text(json.dumps(data | {"bikes_per_day": 30}), "utf-8")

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


def test_a_fact_is_worth_the_profit_that_ignoring_it_costs() -> None:
    weights = load_genetic(ROOT / GENETIC_FILE).rule
    assert isinstance(weights, Weights)
    worth = lost_without(LARGE, weights, range(1001, 1004))
    assert worth["colour"].average > 5_000  # without it, paint is thrown away
    same_for_all_jobs = worth["late bikes in the factory"]
    assert (same_for_all_jobs.average, same_for_all_jobs.won, same_for_all_jobs.lost) == (0, 0, 0)

    # The same where vans come, for one that orders them all and converts nothing.
    assert LARGE.express_parts
    allowed = LARGE.express_parts.model_copy(update={"allowed": True})
    with_vans = LARGE.model_copy(update={"express_parts": allowed})
    always = "sooner for money: always 1"
    nothing = dict.fromkeys((*MORE_FACTS, *SOONER_FACTS), 0.0)
    never = {"a conversion: always 1": -100.0}
    orders_all = Weights({**nothing, **weights.root, **never, always: 1.0})
    worth = lost_without(with_vans, orders_all, range(1001, 1004))
    assert worth[always] == worth["sooner for money"]
    assert worth[always].average != 0  # without it no van comes, and 3 runs are played otherwise


def copy_of_the_weights(folder: Path, **changes: float) -> Path:
    content = json.loads((ROOT / GENETIC_FILE).read_text("utf-8"))
    content["weights"] |= changes
    file = folder / "weights.json"
    file.write_text(json.dumps(content), "utf-8")
    return file


def test_weights_for_other_facts_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(ROOT)

    def refused(file: Path) -> str:
        assert main(["show", "genetic", "--weights", str(file)]) == 2
        error = capsys.readouterr().err
        assert "bikefactory train genetic" in error
        return error

    assert "the weather" in refused(copy_of_the_weights(tmp_path, **{"the weather": 1.0}))

    # The same names, but one number of one fact is another: its scale, or one of its limits.
    trained_today = tmp_path / "today.json"
    save_genetic(Weights(dict.fromkeys(facts_in(LARGE), 0.0)), trained_today, LARGE, {})
    load_genetic(trained_today)
    first, *others = bikefactory_core.facts()
    for place in (2, 3, 4):
        changed = [*first]
        changed[place] = 0.5
        monkeypatch.setattr(bikefactory_core, "facts", lambda changed=changed: [changed, *others])
        refused(trained_today)


def test_another_price_makes_another_factory_because_everybody_plays_for_profit() -> None:
    """Every number under `money`, whatever it is called. Only the price of something that this
    factory can't do says nothing: it changes no choice."""
    only_if_allowed = {
        "express_part": "express_parts",
        "hour_of_a_mechanic_who_stays": "mechanic_stays",
        "hour_of_a_mechanic_called_in": "mechanic_called_in",
    }
    content = json.loads((ROOT / "data/factory.json").read_text("utf-8"))

    def places_of_numbers(within: Mapping[str, object], *before: str) -> Iterator[list[str]]:
        for name, value in within.items():
            if isinstance(value, Mapping):
                yield from places_of_numbers(value, *before, name)
            elif not isinstance(value, str):
                yield [*before, name]

    prices = list(places_of_numbers(content["money"]))
    for allowed in (False, True):
        for name in only_if_allowed.values():
            content[name]["allowed"] = allowed
        trained = trained_method("somebody", "oldest-first", 1, Factory.model_validate(content))
        says_nothing = []
        for *within, name in prices:
            other = copy.deepcopy(content)
            here = other["money"]
            for step in within:
                here = here[step]
            here[name] += 1
            if trained.is_made_for(Factory.model_validate(other)):
                says_nothing.append(name)
        assert says_nothing == ([] if allowed else list(only_if_allowed))
        other = copy.deepcopy(content)
        other["money"]["where_from"]["bikes"] = "somewhere else"
        assert trained.is_made_for(Factory.model_validate(other))


def test_a_method_made_for_another_factory_plays_with_a_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(ROOT)

    def run(rule: str, factory: Path) -> str:
        assert main(["run", "--week", "3", "--rule", rule, "--factory", str(factory)]) == 0
        shown = capsys.readouterr().out
        assert "Score: " in shown
        return shown

    same = ROOT / "data/factory.json"
    now = json.loads(same.read_text("utf-8"))
    swap = {"C1": "T1", "T1": "C1"}
    moved = [" ".join(swap.get(x, x) for x in row.split()) for row in now["map"]["squares"]]
    others = {
        "slower to change the colour": now | {"paint_change": {"step": "Paint", "minutes": 9}},
        "without carts": {key: now[key] for key in now if key != "carts"},
        "two machines changed places": now | {"map": now["map"] | {"squares": moved}},
    }
    titles: dict[RuleName, str] = {
        "genetic": "genetic algorithm",
        "expert": "expert rule",
        "network": "neural network",
    }
    for rule, title in titles.items():
        # The network and the genetic algorithm too, once they have learned with these orders.
        assert ("WARNING" in run(rule, same)) != method_called(rule).is_made_for(LARGE)
        for name, content in others.items():
            other = tmp_path / f"{name}.json"
            other.write_text(json.dumps(content), "utf-8")
            assert f"WARNING: not made for this factory: {title}" in run(rule, other), name
            assert "WARNING" not in run("quickest-first", other)  # it learned nothing
