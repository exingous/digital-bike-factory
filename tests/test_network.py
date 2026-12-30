"""The neural network at work: before it has learned anything, from a file, and in many games."""

import json
import random
import shutil
from pathlib import Path

import bikefactory_core
import pytest

from bikefactory.cli import main
from bikefactory.factory import DataError, load_factory
from bikefactory.genetic import begin_evolution
from bikefactory.rules import (
    NETWORK_FILE,
    Network,
    Rule,
    Weights,
    facts_in,
    load_network,
    new_network,
    save_network,
)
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
    week = Runs(LARGE, "tuning").run(1001).start()
    score = play_games([(week, new_network(1))])[0].score
    assert main(RUN) == 0
    shown = capsys.readouterr().out
    assert "it has learned nothing" in shown
    assert f"Score: {score:.1f} of 100" in shown


def test_a_new_ai_lets_everything_be_and_a_small_change_is_not_enough_for_a_yes() -> None:
    kinds = "express_parts", "mechanic_called_in", "mechanic_stays"
    allowed = {kind: getattr(LARGE, kind).model_copy(update={"allowed": True}) for kind in kinds}
    with_seasons = load_factory(ROOT / "data/factory-with-seasons.json")
    of_a_season = {kind: getattr(with_seasons, kind) for kind in ("orders_vary", "seasonal_people")}
    lessons = load_factory(ROOT / "data/factory-with-lessons.json").lessons
    more = {"people_may_wait": True, "lessons": lessons} | of_a_season
    more["bikes_may_wait_beside"] = True
    factory = LARGE.model_copy(update=allowed | more)

    asked = {"converting", "express part", "called in", "stays", "waits", "lesson"}
    asked.add("may wait beside")

    def said_yes_to(rule: Rule) -> set[str]:
        week = Runs(factory, "tuning").run(1001).start()
        week.play(rule)
        return asked & {event.what for event in week.log()}

    names = list(facts_in(factory))  # all but those about reputation: there is none here
    # Ten of each, because some would say no by luck.
    for candidate in begin_evolution(factory, 1).now.candidates[:10]:
        assert said_yes_to(Weights(dict(zip(names, candidate, strict=True)))) == set()
    for seed in range(10):
        assert said_yes_to(new_network(seed, with_carts=True)) == set()

    # A training tries out changes of about 0.05, and makes the best ones larger with each
    # generation. Here one of the last rows, 16 numbers for each fact, gets one change. A small one
    # is not enough for a yes, or many copies would convert all the time and there would be nothing
    # to learn from.
    # (With seed 1, a change of 5 isn't enough either.)
    new = new_network(2, with_carts=True).numbers

    def says_yes_after(change: float) -> set[str]:
        learned: set[str] = set()
        for kind in "a conversion", "sooner for money", "later", "lesson", "carts":
            fact = f"{kind}: always 1"
            row = len(new) - 16 * (len(names) - names.index(fact))
            for place in range(row, row + 5):
                learned |= said_yes_to(Network([*new[:place], change, *new[place + 1 :]]))
        return learned

    assert says_yes_after(0.05) == set()
    assert says_yes_after(5) == asked


def scores_by_hand(
    numbers: list[float], are_repairs: bool, options: list[list[float]]
) -> list[float]:
    """The network of D-031, written a second time from the decision."""
    rows = [numbers[place : place + 16] for place in range(0, len(numbers), 16)]
    first_counts, first_start = rows[:-35], rows[-35]
    second_counts, second_start, last = rows[-34:-2], rows[-2], rows[-1]

    def layer(values: list[float], counts: list[list[float]], start: list[float]) -> list[float]:
        columns = zip(*counts, strict=True)  # one for each unit
        sums = [sum(v * n for v, n in zip(values, column, strict=True)) for column in columns]
        return [max(0, total + begin) for total, begin in zip(sums, start, strict=True)]

    first = []
    for facts in options:
        other_kind = [0.0] * (len(first_counts) - 1 - len(facts))
        both_kinds = other_kind + facts if are_repairs else facts + other_kind
        first.append(layer([*both_kinds, are_repairs], first_counts, first_start))
    average = [sum(given) / len(options) for given in zip(*first, strict=True)]
    second = [layer(own + average, second_counts, second_start) for own in first]
    return [sum(v * n for v, n in zip(units, last, strict=True)) for units in second]


def test_the_network_scores_each_option_beside_the_average_of_all_as_decided() -> None:
    luck = random.Random("no number is 0")
    numbers = [luck.gauss(0, 0.3) for _ in new_network(1).numbers]
    for are_repairs in (False, True):
        seen = sum(
            (group == "repair") == are_repairs for _, group, *_ in bikefactory_core.facts_of(0)
        )
        options = [[luck.uniform(-2, 4) for _ in range(seen)] for _ in range(43)]
        scores = bikefactory_core.network_scores(
            numbers, are_repairs, [f for facts in options for f in facts]
        )
        assert len(set(scores)) == 43  # not a multiple of 4: it takes them four at a time
        by_hand = scores_by_hand(numbers, are_repairs, options)
        assert scores == pytest.approx(by_hand, rel=1e-4, abs=1e-4)


def test_the_network_of_the_file_plays_and_only_with_the_facts_it_learned(capsys: Output) -> None:
    network = new_network(7)
    save_network(network, NETWORK_FILE, LARGE, {"seed": 7})
    week = Runs(LARGE, "tuning").run(1001).start()
    score = play_games([(week, network)])[0].score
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

    save_network(Network([*network.numbers[:-1], 1e7]), Path("large.json"), LARGE, {})
    with pytest.raises(DataError, match=rf"large\.json: number {len(network.numbers) - 1} "):
        load_network(Path("large.json"))

    # A file from before D-046 also says how it learned to save paint. That is not the problem.
    old = json.loads(NETWORK_FILE.read_text("utf-8")) | {"saving_paint": {"seed": 1}}
    old["trained"]["facts_fingerprint"] = "of other facts"
    NETWORK_FILE.write_text(json.dumps(old), "utf-8")
    assert main(RUN) == 2
    error = capsys.readouterr().err
    assert "train again" in error
    assert "saving_paint" not in error


def test_each_game_has_its_own_week_and_network() -> None:
    weeks = Runs(LARGE, "tuning").started((1001, 1002))
    games = [
        (weeks[0], new_network(1)),
        (weeks[0], new_network(2)),
        (weeks[1], new_network(1)),
    ]
    one_by_one = []
    for week, network in games:
        played = week.copy()
        played.play(network)
        one_by_one.append(played.summary())
    assert len(set(one_by_one)) == 3
    assert play_games(games) == one_by_one
