"""The neural network at work: before it has learned anything, from a file, and in many games."""

import json
import random
import shutil
from pathlib import Path

import bikefactory_core
import pytest

from bikefactory.cli import main
from bikefactory.factory import DataError, load_factory
from bikefactory.rules import NETWORK_FILE, Network, load_network, new_network, save_network
from bikefactory.runs import Runs
from bikefactory.simulator import average, play_games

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
    # It can't save paint either: asked to, it plays the same, and says so.
    for option in ([], ["--save-paint", "1"]):
        assert main([*RUN, *option]) == 0
        shown = capsys.readouterr().out
        assert "it has learned nothing" in shown
        assert f"Score: {score:.1f} of 100" in shown
        assert ("this changes nothing" in shown) == bool(option)


def scores_by_hand(
    numbers: list[float], save_paint: float, are_repairs: bool, options: list[list[float]]
) -> list[float]:
    """The network of D-031, written a second time from the decision. With D-033: how much saving
    paint counts is read by a job that needs a colour change, and only by such a job."""
    change = [name for name, *_ in bikefactory_core.facts()].index("colour change needed")
    rows = [numbers[place : place + 16] for place in range(0, len(numbers), 16)]
    first_counts, first_start = rows[:-35], rows[-35]
    second_counts, second_start, last = rows[-34:-2], rows[-2], rows[-1]

    def layer(values: list[float], counts: list[list[float]], start: list[float]) -> list[float]:
        columns = zip(*counts, strict=True)  # one for each unit
        sums = [sum(v * n for v, n in zip(values, column, strict=True)) for column in columns]
        return [max(0, total + begin) for total, begin in zip(sums, start, strict=True)]

    first = []
    for facts in options:
        other_kind = [0.0] * (len(first_counts) - 2 - len(facts))
        both_kinds = other_kind + facts if are_repairs else facts + other_kind
        paint = save_paint * both_kinds[change]
        first.append(layer([*both_kinds, are_repairs, paint], first_counts, first_start))
    average = [sum(given) / len(options) for given in zip(*first, strict=True)]
    second = [layer(own + average, second_counts, second_start) for own in first]
    return [sum(v * n for v, n in zip(units, last, strict=True)) for units in second]


def test_the_network_scores_each_option_beside_the_average_of_all_as_decided() -> None:
    luck = random.Random("no number is 0")
    numbers = [luck.gauss(0, 0.3) for _ in new_network(1).numbers]
    for are_repairs in (False, True):
        seen = sum((group == "repair") == are_repairs for _, group, *_ in bikefactory_core.facts())
        options = [[luck.uniform(-2, 4) for _ in range(seen)] for _ in range(40)]
        scores = bikefactory_core.network_scores(
            numbers, 0.8, are_repairs, [f for facts in options for f in facts]
        )
        assert len(set(scores)) == 40
        by_hand = scores_by_hand(numbers, 0.8, are_repairs, options)
        assert scores == pytest.approx(by_hand, rel=1e-4, abs=1e-4)


def test_the_network_of_the_file_plays_and_only_with_the_facts_it_learned(
    monkeypatch: pytest.MonkeyPatch, capsys: Output
) -> None:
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

    first, *others = bikefactory_core.facts()
    monkeypatch.setattr(bikefactory_core, "facts", lambda: [("the weather", *first[1:]), *others])
    assert main(RUN) == 2
    assert "train again" in capsys.readouterr().err


def test_the_slider_saves_paint_and_at_0_the_network_plays_as_if_it_had_never_learned_to(
    capsys: Output,
) -> None:
    network = load_network(ROOT / NETWORK_FILE).rule
    assert isinstance(network, Network)
    first, end = bikefactory_core.network_numbers_for_saving_paint()
    before = Network((*network.numbers[:first], *[0.0] * (end - first), *network.numbers[end:]))
    weeks = Runs(LARGE, "tuning").started(range(3001, 3021))
    for week in weeks[:3]:
        one, other = week.copy(), week.copy()
        one.play(network)
        other.play(before)
        assert one.log() == other.log()

    points, half, paint = (
        average(play_games([(week, Network(network.numbers, slider)) for week in weeks]))
        for slider in (0, 0.5, 1)
    )
    # What was asked of the slider before it learned: 40 changes fewer for 2 points at most.
    assert points.colour_changes - paint.colour_changes > 40
    assert points.score - paint.score < 2
    assert points.colour_changes > half.colour_changes > paint.colour_changes

    # The option of the command is that slider.
    shutil.copy(ROOT / NETWORK_FILE, NETWORK_FILE)
    start = Runs(LARGE, "tuning").run(1001).start()
    (asked_to,) = play_games([(start, Network(network.numbers, save_paint=1))])
    assert main([*RUN, "--save-paint", "1"]) == 0
    shown = capsys.readouterr().out
    assert f"Score: {asked_to.score:.1f} of 100" in shown
    assert f"Colour changes: {asked_to.colour_changes:.0f}\n" in shown
    assert "this changes nothing" not in shown


def test_each_game_has_its_own_week_network_and_priority() -> None:
    weeks = Runs(LARGE, "tuning").started((1001, 1002))
    # A new network has 0 where it reads that saving paint counts. This one has not.
    reads_it = [number or 0.5 for number in new_network(1).numbers]
    games = [
        (weeks[0], Network(reads_it)),
        (weeks[0], new_network(2)),
        (weeks[0], Network(reads_it, save_paint=1)),
        (weeks[1], Network(reads_it)),
    ]
    one_by_one = []
    for week, network in games:
        played = week.copy()
        played.play(network)
        one_by_one.append(played.summary())
    assert len(set(one_by_one)) == 4
    assert play_games(games) == one_by_one
