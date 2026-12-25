"""How the neural network learns, and how a training is stopped, continued and kept."""

import json
import os
import re
import signal
import subprocess
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import batched
from pathlib import Path

import pytest

from bikefactory.cli import main
from bikefactory.factory import (
    Conversions,
    DataError,
    ExpressParts,
    Factory,
    MechanicCalledIn,
    load_factory,
)
from bikefactory.genetic import begin_evolution, evolve
from bikefactory.learning import (
    Training,
    begin,
    learn,
    load_training,
)
from bikefactory.orders import orders_in_a_row
from bikefactory.rules import (
    FACTS,
    MORE_FACTS,
    SOONER_FACTS,
    Network,
    Rule,
    load_network,
    new_network,
)
from bikefactory.runs import PoolError, Runs
from bikefactory.simulator import CallEvent, ExpressEvent, Simulation, Summary, average, play_games
from bikefactory.training_file import save_training

ROOT = Path(__file__).parents[1]

# The command in a program of its own, that says at the end how much it lets others go first.
TRAIN = """
import os, signal, sys
from bikefactory.cli import main
signal.signal(signal.SIGINT, signal.default_int_handler)  # tests in the background ignore Ctrl+C
code = main(["train", *sys.argv[1:]])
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
    *_, training = learn(small, begin(small, seed=2), generations=8, judging_weeks=range(641, 681))
    profits = [generation.profit for generation in training.generations]
    assert len(profits) == 9  # and the first one is the network that has learned nothing
    assert profits[training.best] == max(profits)
    # From -$613 to $602 a week. If it follows pure luck instead of what helped, this seed ends at
    # -$52, and the best of the seeds 1 to 8 at $409. If it does the opposite, they all end below
    # -$2,300.
    assert profits[0] < -500
    assert profits[-1] > 550


@pytest.mark.parametrize("who", ["neural network", "genetic algorithm"])
def test_both_learn_to_refuse_what_is_sold_at_a_loss_though_that_wins_points(
    who: str, small_file: Path, tmp_path: Path
) -> None:
    content = json.loads(small_file.read_text("utf-8")) | {"orders_can_be_refused": True}
    content["money"]["bikes"]["Kids"] = {"price": 100, "materials": 300}  # a City leaves $60
    file = tmp_path / "factory.json"
    file.write_text(json.dumps(content), "utf-8")
    factory = load_factory(file)
    best: Rule
    if who == "neural network":
        start = begin(factory, seed=5)
        *_, training = learn(factory, start, generations=8, judging_weeks=range(641, 661))
        best = training.best_network
    else:
        *_, evolved = evolve(factory, begin_evolution(factory, 5, 8, 2), range(641, 661))
        best = evolved.best_weights

    week = Runs(factory, "tuning").run(701)
    played = week.start()
    played.play(best)
    refused = played.refused()
    orders = orders_in_a_row(week.days)
    assert [order.model for order in orders if refused[order.id]] == ["Kids"] * 29  # all of them


@pytest.mark.parametrize("who", ["neural network", "genetic algorithm"])
@pytest.mark.parametrize("help_for_money", ["express part", "called in"])
def test_both_learn_not_to_pay_more_for_help_than_it_brings(
    help_for_money: str, who: str, small_file: Path, tmp_path: Path
) -> None:
    """Each step has one machine. One breaks a day, and its part comes in 20 to 40 hours: a van
    costs $10,000. Or four break a day, and a mechanic from home costs $40,000. The expert rule,
    which answers for an AI that never got this choice, would always pay."""
    content = json.loads(small_file.read_text("utf-8"))
    if help_for_money == "express part":
        content["mechanics"] = {"Max": {"shift": "Day"}}
        content["breakdowns"]["large"] = {
            "average_per_day": 1,
            "hands_on_minutes": {"shortest": 30, "longest": 60},
            "wait_for_part_hours": {"shortest": 20, "longest": 40},
        }
        content["express_parts"] = {"allowed": True, "there_after_hours": 6, "least_hours_won": 1}
        content["money"] |= {"repair_parts": {"large": 5}, "express_part": 10_000}
    else:
        content["shifts"]["Late"] = {"start": "16:00", "end": "24:00"}
        content["mechanics"] = {"Max": {"shift": "Day"}, "Mia": {"shift": "Late"}}
        content["breakdowns"] = {
            "small": {"average_per_day": 4, "hands_on_minutes": {"shortest": 60, "longest": 240}}
        }
        content["mechanic_called_in"] = {
            "allowed": True,
            "there_after_minutes": 60,
            "least_hours_won": 1,
            "paid_at_least_hours": 4,
            "hours_of_rest": 11,
        }
        content["money"] |= {"repair_parts": {"small": 5}, "hour_of_a_mechanic_called_in": 10_000}
    file = tmp_path / "factory.json"
    file.write_text(json.dumps(content), "utf-8")
    factory = load_factory(file)

    def answers(rule: Rule) -> Counter[tuple[str, bool]]:
        weeks = Runs(factory, "tuning").started(range(701, 711))
        for week in weeks:
            week.play(rule)
        events = [event for week in weeks for event in week.log()]
        about_help = [e for e in events if isinstance(e, ExpressEvent | CallEvent)]
        return Counter((event.what, event.by_hand) for event in about_help)

    yes, no = {
        "express part": ("express part", "usual part"),
        "called in": ("called in", "not called in"),
    }[help_for_money]
    best: Rule
    if who == "neural network":
        start = begin(factory, seed=6)
        assert answers(Network(start.now.numbers)).keys() == {(yes, False)}  # always, by luck
        *_, training = learn(factory, start, generations=8, judging_weeks=range(641, 661))
        best = training.best_network
    else:
        *_, evolved = evolve(factory, begin_evolution(factory, 5, 8, 2), range(641, 661))
        best = evolved.best_weights
    assert answers(best).keys() == {(no, False)}  # False: not left to the expert rule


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
    command = [sys.executable, "-c", TRAIN, "network", *map(str, arguments)]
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
    in_order = last.score, last.on_time, last.hours_in_factory, last.colour_changes, last.profit
    assert Summary(*in_order) == plays(last.numbers, range(641, 741))

    # Here the last generation was the best one. So make it a bad one, and end again.
    generations = (*saved.generations[:-1], last.model_copy(update={"profit": -1e6}))
    file, network_file = tmp_path / "training.json", tmp_path / "network.json"
    save_training(saved.model_copy(update={"generations": generations}), file)
    options = ["--factory", small_file, "--training", file, "--save", network_file]
    shown = " ".join(shown_by(*options, "--seed", 3, "--generations", 4).split())
    assert load_network(network_file).rule == Network(good.numbers)
    # It is compared on weeks that it neither learned from nor was picked on.
    week = plays(good.numbers, range(2601, 2901))
    hours, changes = week.hours_in_factory, week.colour_changes
    assert week.profit is not None
    profit = f"${week.profit:,.0f}".replace("$-", "-$")
    assert f" {profit} {week.score:.1f} {week.on_time:.1%} {hours:.2f} {changes:.0f} " in shown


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


def test_with_more_to_choose_a_training_learns_that_too_and_must_start_from_nothing(
    small_file: Path, stopped: Stopped, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Half of the orders are bikes that are sold at a loss, and the expert rule refuses those.
    content = json.loads(small_file.read_text("utf-8")) | {"orders_can_be_refused": True}
    content["money"]["bikes"]["Kids"] = {"price": 100, "materials": 200}
    refusing_file, network_file = tmp_path / "factory.json", tmp_path / "network.json"
    refusing_file.write_text(json.dumps(content), "utf-8")
    files = ["--factory", str(refusing_file), "--save", str(network_file)]
    training = ["--training", str(tmp_path / "training.json"), "--generations", "1"]
    assert main(["train", "network", *files, *training]) == 0
    shown = capsys.readouterr().out
    expert = next(line for line in shown.splitlines() if line.startswith("expert rule"))
    assert " refused" in expert
    trained = load_network(network_file).rule
    assert isinstance(trained, Network)
    assert len(trained.numbers) == len(new_network(1).numbers) + 16 * len(MORE_FACTS)
    refusing = load_factory(refusing_file)
    first = begin_evolution(refusing, 1).candidates[0]
    assert len(first) == len(FACTS) + len(MORE_FACTS)
    # Where machines can be converted it is the same, unless that is switched off.
    for allowed, network in (True, trained), (False, new_network(1)):
        rules = Conversions(
            allowed=allowed, families=(("Cut", "Assemble"),), minutes=60, missed_after_hours=12
        )
        changes = {"orders_can_be_refused": False, "conversions": rules}
        begun = begin(refusing.model_copy(update=changes), seed=1)
        assert len(begun.now.numbers) == len(network.numbers)

    # Where parts come by van or mechanics can be called in, it also learns to pay for that. One
    # that never learned it can't go on there, nor one that did where there is neither.
    vans = ExpressParts(allowed=True, there_after_hours=6, least_hours_won=1)
    calls = MechanicCalledIn(
        allowed=True,
        there_after_minutes=60,
        least_hours_won=1,
        paid_at_least_hours=4,
        hours_of_rest=11,
    )
    for name, help_for_money in ("express_parts", vans), ("mechanic_called_in", calls):
        with_help = refusing.model_copy(update={name: help_for_money})
        knows_it = begin(with_help, seed=1).now.numbers
        assert len(knows_it) == len(trained.numbers) + 16 * len(SOONER_FACTS)
        candidate = begin_evolution(with_help, 1).candidates[0]
        assert len(candidate) == len(FACTS) + len(MORE_FACTS) + len(SOONER_FACTS)
        with pytest.raises(DataError, match="never learned to pay for .* it has to decide that"):
            begin(with_help, seed=1, start=trained)
        with pytest.raises(DataError, match="learned to pay for .* it can do neither"):
            begin(refusing, seed=1, start=Network(knows_it))

    # The facts of one don't fit the other, so neither can go on in the other factory.
    for factory, start, says in (
        (refusing_file, stopped.network_file, "never learned to refuse orders or convert"),
        (small_file, network_file, "in this factory it can do neither"),
    ):
        both = ["--factory", str(factory), "--start-from", str(start)]
        assert main(["train", "network", *both, *training, "--save", str(network_file)]) == 2
        assert says in capsys.readouterr().err
