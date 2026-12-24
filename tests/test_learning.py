"""How the neural network learns, and how a training is stopped, continued and kept."""

import json
import os
import re
import signal
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import batched
from pathlib import Path

import pytest
from bikefactory_core import network_numbers_for_saving_paint

from bikefactory.cli import main
from bikefactory.factory import DataError, Factory, load_factory
from bikefactory.learning import (
    Training,
    begin,
    begin_saving_paint,
    learn,
    load_training,
    save_training,
)
from bikefactory.rules import Network, can_save_paint, load_network, new_network, save_network
from bikefactory.runs import PoolError, Runs
from bikefactory.simulator import Simulation, Summary, average, play_games, play_many

ROOT = Path(__file__).parents[1]

# The command in a program of its own, that says at the end how much it lets others go first.
TRAIN = """
import os, signal, sys
from bikefactory.cli import main
signal.signal(signal.SIGINT, signal.default_int_handler)  # tests in the background ignore Ctrl+C
code = main(["train", "network", *sys.argv[1:]])
print("niceness", os.getpriority(os.PRIO_PROCESS, 0))
sys.exit(code)
"""


@pytest.fixture(scope="module")
def small_file(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The tiny factory with weeks of 60 orders: more than it can finish in time."""
    tiny = json.loads((ROOT / "data/tiny-factory.json").read_text("utf-8"))
    large = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    few = {"waiting_at_opening": 3, "last_arrival": "15:00"}
    changes = {"orders_per_day": 12, "new_orders": large["new_orders"] | few}
    changes |= {"paint_change": {"step": "Paint", "minutes": 10}}
    changes |= {"waiting_places_per_machine": {"Weld": 2, "Paint": 2, "Assemble": 2}}
    file = tmp_path_factory.mktemp("small") / "factory.json"
    file.write_text(json.dumps(tiny | changes), "utf-8")
    return file


@pytest.fixture(scope="module")
def small(small_file: Path) -> Factory:
    return load_factory(small_file)


def test_the_network_learns_from_nothing_to_play_well(small: Factory) -> None:
    *_, training = learn(small, begin(small, seed=3), generations=8, judging_weeks=range(641, 681))
    scores = [generation.score for generation in training.generations]
    assert len(scores) == 9  # and the first one is the network that has learned nothing
    assert scores[training.best] == max(scores)
    # From 59 to 85. With steps of 0 it stays at 59, with steps the other way it falls to 22, and
    # with steps that luck decides it had at most 66 in 6 tries. Of the seeds 1 to 8, all but the
    # first got to 85 within 16 generations, and that one stayed at 74.
    assert scores[0] < 60
    assert scores[-1] > 82

    # It learned for the points only, so being told to save paint changes nothing.
    numbers = training.generations[-1].numbers
    weeks = Runs(small, "tuning").started(range(641, 651))
    points, paint = play_many(weeks, [Network(numbers), Network(numbers, save_paint=1)])
    assert points == paint


def test_each_change_is_added_and_subtracted_on_the_same_weeks_and_all_others_are_new(
    small: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[Sequence[tuple[Simulation, Network]]] = []

    def watch(games: Sequence[tuple[Simulation, Network]], cores: int) -> list[Summary]:
        calls.append(games)
        return play_games(games, cores)

    monkeypatch.setattr("bikefactory.learning.play_games", watch)
    stood_at = []
    for training in learn(small, begin(small, 1), generations=2, judging_weeks=range(641, 663)):
        stood_at.append(training.now.numbers)
        with pytest.raises(PoolError):  # as long as it learns, there are no test weeks
            Runs(small, "test").run(1)

    judging, learning = calls[::2], calls[1::2]  # judged first, then in turn
    assert [len(learning), len(judging)] == [2, 3]
    assert {who.save_paint for games in calls for _, who in games} == {0}  # only the points count
    met: list[Simulation] = []
    for before, games in zip(stood_at, learning, strict=False):
        assert len(games) == 60 * 6
        for pair in batched(games, 6):
            weeks, networks = zip(*pair, strict=True)
            assert weeks[:3] == weeks[3:]
            met += weeks[:3]
            added, subtracted = networks[0], networks[3]
            assert added.numbers != before
            middle = [(a + b) / 2 for a, b in zip(added.numbers, subtracted.numbers, strict=True)]
            assert middle == pytest.approx(before)
    # A week is known by how a simple rule plays it.
    results = play_games([(week, "quickest-first") for week in met])
    assert len(set(results)) == len(results) == 2 * 60 * 3


@dataclass
class Stopped:
    """A training that was stopped with Ctrl+C, and then went on in another launch."""

    file: Path
    network_file: Path
    first: str  # what was shown before it was stopped, and what it says then
    second: str  # what was shown when it went on


def launch(*arguments: object) -> subprocess.Popen[str]:
    command = [sys.executable, "-c", TRAIN, *map(str, arguments)]
    pipe = subprocess.PIPE
    return subprocess.Popen(command, cwd=ROOT, stdout=pipe, stderr=subprocess.STDOUT, text=True)


def shown_by(*arguments: object) -> str:
    """What the command shows when nobody stops it."""
    command = launch(*arguments)
    output, _ = command.communicate()
    assert command.returncode == 0, output
    return output


@pytest.fixture(scope="module")
def stopped(small_file: Path) -> Stopped:
    file, network_file = small_file.with_name("training.json"), small_file.with_name("network.json")
    options = ["--factory", small_file, "--training", file, "--save", network_file, "--seed", "3"]

    first = launch(*options, "--generations", 500, "--cores", 2)
    assert first.stdout is not None
    shown = []
    for line in first.stdout:
        shown.append(line)
        if re.match(r"\s+1\s", line):  # generation 1 is over, so it is in the middle of the next
            break
    first.send_signal(signal.SIGINT)  # Ctrl+C
    shown += first.stdout
    assert first.wait() == 130

    second = shown_by(*options, "--generations", 4, "--cores", 1)
    return Stopped(file, network_file, "".join(shown), second)


def without_times(training: Training) -> list[object]:
    return [generation.model_copy(update={"seconds": 0}) for generation in training.generations]


def test_a_training_that_was_stopped_goes_on_as_if_it_had_not_been(
    small: Factory, stopped: Stopped
) -> None:
    assert "goes on from there" in stopped.first
    assert len(re.findall(r"(?m)^ +1 ", stopped.first + stopped.second)) == 1  # played only once
    saved = load_training(stopped.file, begin(small, seed=3))
    # Never stopped, on another number of cores, in another program.
    *_, straight = learn(small, begin(small, seed=3), generations=4, cores=3)
    assert without_times(saved) == without_times(straight)
    assert saved.now == straight.now
    assert load_network(stopped.network_file).rule == Network(saved.generations[saved.best].numbers)


def test_the_best_network_is_kept_and_what_is_shown_is_how_it_plays(
    small: Factory, small_file: Path, stopped: Stopped, tmp_path: Path
) -> None:
    def plays(numbers: Sequence[float], weeks: range) -> Summary:
        started = Runs(small, "tuning").started(weeks)
        return average(play_games([(week, Network(numbers)) for week in started]))

    saved = load_training(stopped.file, begin(small, seed=3))
    *_, good, last = saved.generations
    judged = Summary(last.score, last.on_time, last.hours_in_factory, last.colour_changes)
    assert judged == plays(last.numbers, range(641, 741))

    # Here the last generation was the best one. So make it a bad one, and end again.
    generations = (*saved.generations[:-1], last.model_copy(update={"score": 0.0}))
    file, network_file = tmp_path / "training.json", tmp_path / "network.json"
    save_training(saved.model_copy(update={"generations": generations}), file)
    options = ["--factory", small_file, "--training", file, "--save", network_file]
    shown = " ".join(shown_by(*options, "--seed", 3, "--generations", 4).split())
    assert load_network(network_file).rule == Network(good.numbers)
    # It is compared on weeks that it neither learned from nor was picked on.
    week = plays(good.numbers, range(2601, 2901))
    hours, changes = week.hours_in_factory, week.colour_changes
    assert f" network {week.score:.1f} {week.on_time:.1%} {hours:.2f} {changes:.0f} " in shown


def test_a_training_can_be_read_while_it_is_saved_again(
    small: Factory, stopped: Stopped, tmp_path: Path
) -> None:
    saved, file = load_training(stopped.file, begin(small, seed=3)), tmp_path / "training.json"
    save_training(saved, file)
    whole = file.read_text("utf-8")
    with file.open(encoding="utf-8") as reader:
        save_training(saved.model_copy(update={"generations": saved.generations[:1]}), file)
        assert reader.read() == whole
    assert len(load_training(file, saved).generations) == 1


def test_a_training_lets_other_programs_go_first(stopped: Stopped) -> None:
    # 0 is a usual program, 19 the most patient one. The tests may already be patient themselves.
    # Not `os.nice(0)`: on a Mac that fails for a program that is already as patient as possible.
    here = os.getpriority(os.PRIO_PROCESS, 0)
    assert int(stopped.second.split("niceness ")[1]) >= min(here + 10, 19)


def test_learning_can_go_on_from_a_trained_network_in_another_factory(
    small: Factory,
    small_file: Path,
    stopped: Stopped,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    content = json.loads(small_file.read_text("utf-8"))
    content["paint_change"]["minutes"] = 20
    other_file = small_file.with_name("other-factory.json")
    other_file.write_text(json.dumps(content), "utf-8")
    trained = load_network(stopped.network_file).rule
    assert isinstance(trained, Network)

    # In the same file the two trainings would get mixed up.
    files = {
        "--factory": other_file,
        "--start-from": stopped.network_file,
        "--training": stopped.file,
        "--save": stopped.network_file,
    }
    options = [str(part) for option in files.items() for part in option]
    assert main(["train", "network", *options]) == 2
    assert "--training" in capsys.readouterr().err

    # In a file of its own it works. The best network goes where the trained one was, as it does
    # without --save, and then the same command must still go on with more generations.
    file, network_file = tmp_path / "more.json", tmp_path / "network.json"
    network_file.write_text(stopped.network_file.read_text("utf-8"), "utf-8")
    further = ["--factory", other_file, "--start-from", network_file, "--save", network_file]
    shown_by(*further, "--training", file, "--generations", 2)
    assert load_network(network_file).rule != trained  # it became better
    shown_by(*further, "--training", file, "--generations", 3)
    other = load_factory(other_file)
    training = load_training(file, begin(other, seed=1))
    assert len(training.generations) == 4
    assert training.generations[0].numbers == trained.numbers
    assert load_network(network_file).rule == Network(training.generations[training.best].numbers)
    # But a start that is not from this training is refused, and so is any start for a training
    # that began from nothing.
    stranger = new_network(1)
    for path, asked in (file, begin(other, 1, stranger)), (stopped.file, begin(small, 3, trained)):
        with pytest.raises(DataError, match="started from"):
            load_training(path, asked)


def test_a_trained_network_learns_to_save_paint_with_16_numbers_of_its_own(
    small_file: Path, stopped: Stopped
) -> None:
    # All the orders of a day are there in the morning, and there is so much time that each one is
    # on time in any order. So the score is always 100, and only paint can be learned.
    content = json.loads(small_file.read_text("utf-8"))
    ages = {"shortest": 100, "longest": 100}
    deadlines = dict.fromkeys(("calm", "normal", "hard", "rush"), ages)
    content["new_orders"] |= {"waiting_at_opening": 12, "deadline_times_the_work": deadlines}
    calm_file = small_file.with_name("calm-factory.json")
    calm_file.write_text(json.dumps(content), "utf-8")
    calm = load_factory(calm_file)

    trained = load_network(stopped.network_file).rule
    assert isinstance(trained, Network)
    *_, training = learn(calm, begin_saving_paint(calm, 1, trained), 16, range(641, 681))
    first, end = network_numbers_for_saving_paint()
    learned = training.best_network.numbers
    assert (*learned[:first], *learned[end:]) == (*trained.numbers[:first], *trained.numbers[end:])

    weeks = Runs(calm, "tuning").started(range(3001, 3201))
    before, after = (
        average(play_games([(week, Network(learned, slider)) for week in weeks]))
        for slider in (0, 1)
    )
    # Of 53 changes a week it saves 2.8, and 2.5 to 2.8 with the seeds 1 to 6. If changes cost
    # nothing it saves 0, and with steps that luck decides 0.3 at most in 6 tries.
    assert before.colour_changes - after.colour_changes > 2


def test_saving_paint_can_be_taught_to_any_network_file_and_mixes_up_none(
    small_file: Path,
    stopped: Stopped,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def content(file: Path) -> dict[str, object]:
        found: dict[str, object] = json.loads(file.read_text("utf-8"))
        return found

    monkeypatch.chdir(tmp_path)
    ours, theirs = Path("ours/network.json"), Path("theirs/network.json")
    for file in ours, theirs:
        file.parent.mkdir()
    ours.write_text(stopped.network_file.read_text("utf-8"), "utf-8")
    before = content(ours)
    save_network(new_network(5), theirs, load_factory(small_file), {"seed": 5})
    not_taught = content(theirs)
    assert load_network(theirs).rule == new_network(5)  # a file without the second step is fine

    teach = ["train", "paint", "--factory", str(small_file), "--generations"]
    assert main([*teach, "1", "--network", str(ours)]) == 0
    # The same command goes on, though the file now holds a network that took the step before.
    assert main([*teach, "3", "--network", str(ours)]) == 0
    table = capsys.readouterr().out.split("The slider for")[-1]
    after = content(ours)
    assert after["trained"] == before["trained"]
    assert isinstance(after["saving_paint"], dict)
    assert after["saving_paint"].items() >= {"seed": 1, "points_per_colour_change": 0.05}.items()
    taught = load_network(ours).rule
    assert isinstance(taught, Network)
    begun = begin_saving_paint(load_factory(small_file), 1, taught)
    training = load_training(Path("trainings/network-paint-seed-1.json"), begun)
    assert len(training.generations) == 4
    assert training.best_network == taught
    # What it knows about saving paint fits only its other numbers, so a new training forgets it.
    forgot = begin(load_factory(small_file), 1, taught).now
    assert not can_save_paint(Network(forgot.numbers))
    # What was said at the end can be seen again at any time.
    assert main(["show", "paint", "--network", str(ours), "--factory", str(small_file)]) == 0
    assert capsys.readouterr().out.split("The slider for")[-1] == table

    # Another network with the same name: its step would go in the same file, so it is refused.
    kept = Path("trainings/network-paint-seed-1.json").read_text("utf-8")
    assert main([*teach, "1", "--network", str(theirs)]) == 2
    assert "--training" in capsys.readouterr().err
    assert Path("trainings/network-paint-seed-1.json").read_text("utf-8") == kept
    assert content(theirs) == not_taught
