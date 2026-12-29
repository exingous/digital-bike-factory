"""How the neural network learns, and how a training is stopped, continued and kept."""

import json
import os
import re
import signal
import subprocess
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import astuple, dataclass
from pathlib import Path
from statistics import fmean

import bikefactory_core
import pytest

from bikefactory.cli import main
from bikefactory.factory import (
    DataError,
    ExpressParts,
    Factory,
    MechanicCalledIn,
    MechanicStays,
    load_factory,
)
from bikefactory.genetic import JUDGING_WEEKS, begin_evolution, evolve
from bikefactory.learning import (
    Training,
    begin,
    learn,
    load_training,
)
from bikefactory.rules import (
    FACTS,
    MORE_FACTS,
    SOONER_FACTS,
    STOCK_FACTS,
    Network,
    Rule,
    load_network,
    new_network,
)
from bikefactory.runs import PoolError, Runs
from bikefactory.simulator import (
    AskedForEvent,
    Summary,
    average,
    play_games,
)
from bikefactory.training_file import save_training

ROOT = Path(__file__).parents[1]
Output = pytest.CaptureFixture[str]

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
    """The tiny factory with 9 bikes a day, due so soon that not all can be on time."""
    tiny = json.loads((ROOT / "data/tiny-factory.json").read_text("utf-8"))
    large = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    due = dict.fromkeys(("calm", "normal", "hard", "rush"), {"shortest": 1, "longest": 4})
    soon = {"last_arrival": "15:00", "due_after_working_days": due}
    changes = {"bikes_per_day": 9, "new_orders": large["new_orders"] | soon}
    changes |= {"paint_change": {"step": "Paint", "minutes": 10}}
    changes |= {"waiting_places_per_machine": {"Weld": 2, "Paint": 2, "Assemble": 2}}
    file = tmp_path_factory.mktemp("small") / "factory.json"
    file.write_text(json.dumps(tiny | changes), "utf-8")
    return file


@pytest.fixture(scope="module")
def small(small_file: Path) -> Factory:
    return load_factory(small_file)


def test_the_network_learns_from_nothing_to_play_well(small: Factory) -> None:
    *_, training = learn(small, begin(small, seed=7), generations=8, judging_weeks=range(641, 681))
    profits = [generation.profit for generation in training.generations]
    assert len(profits) == 9  # and the first one is the network that has learned nothing
    assert profits[training.best] == max(profits)
    # From $164 to $333 a week. If it follows pure luck instead of what helped, this seed ends at
    # $244, and the best of the seeds 1 to 8 at $297. If it does the opposite, they all end below
    # $140.
    assert profits[0] < 260
    assert profits[-1] > 310


@pytest.mark.parametrize("who", ["neural network", "genetic algorithm"])
def test_both_learn_to_pay_for_help_when_it_is_cheap_and_not_when_it_is_dear(
    who: str, small_file: Path, tmp_path: Path
) -> None:
    """Each step has one machine. One breaks a day, and its part comes in 20 to 40 hours, or in 6
    with a van. Nobody begins by paying for one."""
    content = json.loads(small_file.read_text("utf-8"))
    content["mechanics"] = {"Max": {"shift": "Day"}}
    content["breakdowns"]["large"] = {
        "average_per_day": 1,
        "hands_on_minutes": {"shortest": 30, "longest": 60},
        "wait_for_part_hours": {"shortest": 20, "longest": 40},
    }
    content["express_parts"] = {"allowed": True, "there_after_hours": 6}

    def factory_where_a_van_costs(dollars: int) -> Factory:
        content["money"] |= {"repair_parts": {"large": 5}, "express_part": dollars}
        file = tmp_path / "factory.json"
        file.write_text(json.dumps(content), "utf-8")
        return load_factory(file)

    def vans(factory: Factory, rule: Rule) -> int:
        weeks = Runs(factory, "tuning").started(range(701, 711))
        for week in weeks:
            week.play(rule)
        return sum(event.what == "express part" for week in weeks for event in week.log())

    cheap, dear = factory_where_a_van_costs(1), factory_where_a_van_costs(10_000)
    judging = range(641, 661)
    if who == "neural network":
        # Of the seeds 1 to 6, numbers 5 and 6 don't begin to buy in so few generations.
        start = begin(cheap, seed=2)
        assert vans(cheap, Network(start.now.numbers)) == 0
        *_, training = learn(cheap, start, generations=8, judging_weeks=judging)
        buys = training.best_network
        assert vans(cheap, buys) > 0
        # Then the price goes up.
        *_, training = learn(dear, begin(dear, 2, buys), generations=8, judging_weeks=judging)
        assert vans(dear, training.best_network) == 0
    else:
        for factory, buys_some in (cheap, True), (dear, False):
            *_, evolved = evolve(factory, begin_evolution(factory, 4, 8, 2), judging)
            assert (vans(factory, evolved.best_weights) > 0) == buys_some


@pytest.mark.parametrize(
    ("who", "seed"),
    [("neural network", 1), ("neural network", 2), ("neural network", 3), ("genetic algorithm", 1)],
)
def test_both_learn_to_have_fewer_seasonal_people_come_in_a_quiet_season(
    who: str, seed: int, small_file: Path, tmp_path: Path
) -> None:
    """Ana and Ben can do the work of a usual season alone. In a busy one a helper is worth his
    wage. Everybody begins with all four of them."""
    content = json.loads(small_file.read_text("utf-8"))
    with_seasons = json.loads((ROOT / "data/factory-with-seasons.json").read_text("utf-8"))
    helpers = [f"Helper {number}" for number in range(1, 5)]
    can_do = {"Ana": ("Cut", "Assemble"), "Ben": ("Weld", "Paint")}
    can_do |= dict.fromkeys(helpers, tuple(content["steps"]))
    content |= {
        "orders_vary": with_seasons["orders_vary"],
        "workers": {
            name: {"shift": "Day", "speed": dict.fromkeys(steps, 1.0)}
            for name, steps in can_do.items()
        },
        "seasonal_people": {
            "people": helpers,
            "wage_an_hour": 3,
            "where_from": {"people": "invented", "wage_an_hour": "invented"},
        },
    }
    file = tmp_path / "factory.json"
    file.write_text(json.dumps(content), "utf-8")
    factory = load_factory(file)

    def come(rule: Rule) -> tuple[float, float]:
        """How many a week, in the quiet seasons and in the busy ones."""
        came: dict[bool, list[int]] = {True: [], False: []}
        pool = Runs(factory, "tuning")
        for run in map(pool.run, range(701, 741)):
            if 80 < run.season < 120:
                continue
            played = run.start()
            played.play(rule)
            asked = [event for event in played.log() if isinstance(event, AskedForEvent)]
            came[run.season <= 80] += [event.people for event in asked if event.week <= 3]
        return fmean(came[True]), fmean(came[False])

    # Most seeds first send everybody home for good, and must find the way back from there.
    if who == "neural network":
        start = begin(factory, seed)
        assert come(Network(start.now.numbers)) == (4, 4)
        *_, training = learn(factory, start, generations=30, judging_weeks=range(641, 661))
        quiet, busy = come(training.best_network)
    else:
        *_, evolved = evolve(factory, begin_evolution(factory, seed, 16, 2), range(641, 661))
        quiet, busy = come(evolved.best_weights)
    assert quiet < 0.2
    assert busy > 0.7


@pytest.mark.parametrize(
    ("who", "seed"),
    [(who, seed) for who in ("neural network", "genetic algorithm") for seed in (2, 4)],
)
def test_both_learn_to_teach_what_too_few_people_can_do(
    who: str, seed: int, small_file: Path, tmp_path: Path
) -> None:
    """Only Ben can paint and assemble, and that is more than he can do in a day. Ana cuts and
    welds, and has time left. Ben never has any, so there is no need to show him her steps."""
    content = json.loads(small_file.read_text("utf-8"))
    can_do = {"Ana": ("Cut", "Weld"), "Ben": ("Paint", "Assemble")}
    content["workers"] = {
        name: {"shift": "Day", "speed": dict.fromkeys(steps, 1.0)} for name, steps in can_do.items()
    }
    numbers = {
        "lessons_needed": 5,
        "takes_percent_longer": 50,
        "first_speed": 0.7,
        "jobs_to_usual_speed": 20,
    }
    content["bikes_per_day"] = 11
    content["lessons"] = numbers | {"where_from": dict.fromkeys(numbers, "invented")}
    file = tmp_path / "factory.json"
    file.write_text(json.dumps(content), "utf-8")
    factory = load_factory(file)

    def lessons(rule: Rule) -> tuple[float, float]:
        """How many a run Ana gets, and Ben."""
        had = Counter[str]()
        weeks = Runs(factory, "tuning").started(range(701, 711))
        for week in weeks:
            week.play(rule)
            for taught in week.who_taught_whom():
                had[taught.learner] += taught.lessons
        return had["Ana"] / len(weeks), had["Ben"] / len(weeks)

    # Nobody tells them to teach, and at first they never do.
    if who == "neural network":
        start = begin(factory, seed)
        assert lessons(Network(start.now.numbers)) == (0, 0)
        *_, training = learn(factory, start, generations=20, judging_weeks=range(641, 661))
        of_ana, of_ben = lessons(training.best_network)
    else:
        *_, evolved = evolve(factory, begin_evolution(factory, seed, 16, 2), range(641, 661))
        of_ana, of_ben = lessons(evolved.best_weights)
    assert of_ana >= 5  # enough to do one of the two steps alone
    assert of_ben < 1


def test_no_test_week_can_be_made_while_somebody_learns_and_else_nobody_learns(
    small: Factory,
) -> None:
    begun, judging = begin(small, 1), [641]
    for _ in learn(small, begun, generations=1, judging_weeks=judging):
        with pytest.raises(PoolError):
            Runs(small, "test").run(1)
    for _ in evolve(small, begin_evolution(small, 1, 1), judging):
        with pytest.raises(PoolError):
            Runs(small, "test").run(1)
    Runs(small, "test").run(1)  # now there are some again

    # Not even by the back door.
    file: bikefactory_core._TrainingFile = {
        "about": dict(begun.about),
        "now": begun.now.model_dump(),
    }
    with pytest.raises(PoolError, match="with training"):
        bikefactory_core.Training(small.model_dump(mode="json"), judging, file, 1).play(1)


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


def test_a_training_from_before_the_random_numbers_changed_does_not_go_on_as_if_nothing_were(
    small: Factory, small_file: Path, stopped: Stopped, tmp_path: Path, capsys: Output
) -> None:
    """Python drew them until DBF-1802."""
    network = json.loads(stopped.file.read_text("utf-8"))
    del network["about"]["luck"]
    genetic = json.loads(begin_evolution(small, 3).model_dump_json())
    del genetic["about"]["luck"]
    genetic |= {"luck": [3, [1, 2, 3], None]} | genetic.pop("now")
    for who, content in {"network": network, "genetic": genetic}.items():
        file = tmp_path / f"{who}.json"
        file.write_text(json.dumps(content), "utf-8")
        options = ["--factory", str(small_file), "--training", str(file), "--seed", "3"]
        assert main(["train", who, *options, "--save", str(tmp_path / "best.json")]) == 2
        assert "random numbers in a" in capsys.readouterr().err
        assert json.loads(file.read_text("utf-8")) == content


def test_the_best_network_is_kept_and_what_is_shown_is_how_it_plays(
    small: Factory, small_file: Path, stopped: Stopped, tmp_path: Path
) -> None:
    def plays(numbers: Sequence[float], weeks: range) -> Summary:
        started = Runs(small, "tuning").started(weeks)
        return average(play_games([(week, Network(numbers)) for week in started]))

    saved = load_training(stopped.file, begin(small, seed=3))
    *earlier, last = saved.generations
    good = max(earlier, key=lambda generation: generation.profit)
    in_order = last.score, last.on_time, last.hours_in_factory, last.colour_changes, last.profit
    assert in_order == pytest.approx(astuple(plays(last.numbers, JUDGING_WEEKS)), rel=1e-12)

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
    capsys: Output,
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
    small_file: Path, stopped: Stopped, tmp_path: Path, capsys: Output
) -> None:
    content = json.loads(small_file.read_text("utf-8"))
    family = {"families": [["Cut", "Assemble"]], "minutes": 60, "missed_after_hours": 12}
    content |= {"mechanics": {"Max": {"shift": "Day"}}, "conversions": {"allowed": True} | family}
    content["money"]["conversion_of_a_machine"] = 50
    converting_file, network_file = tmp_path / "factory.json", tmp_path / "network.json"
    converting_file.write_text(json.dumps(content), "utf-8")
    files = ["--factory", str(converting_file), "--save", str(network_file)]
    training = ["--training", str(tmp_path / "training.json"), "--generations", "1"]
    assert main(["train", "network", *files, *training]) == 0
    capsys.readouterr()
    trained = load_network(network_file).rule
    assert isinstance(trained, Network)
    assert len(trained.numbers) == len(new_network(1).numbers) + 16 * len(MORE_FACTS)
    converting = load_factory(converting_file)
    first = begin_evolution(converting, 1).now.candidates[0]
    assert len(first) == len(FACTS) + len(MORE_FACTS)
    # Where that is switched off, there is nothing more to learn.
    assert converting.conversions
    off = converting.conversions.model_copy(update={"allowed": False})
    begun = begin(converting.model_copy(update={"conversions": off}), seed=1)
    assert len(begun.now.numbers) == len(new_network(1).numbers)

    # Where parts come by van, or mechanics can be called in or stay, it also learns to pay for
    # that. One that never learned it can't go on there, nor one that did where nothing is for sale.
    vans = ExpressParts(allowed=True, there_after_hours=6)
    calls = MechanicCalledIn(
        allowed=True, there_after_minutes=60, paid_at_least_hours=4, hours_of_rest=11
    )
    stays = MechanicStays(allowed=True, at_most_hours=4)
    all_help = {"express_parts": vans, "mechanic_called_in": calls, "mechanic_stays": stays}
    for name, help_for_money in all_help.items():
        with_help = converting.model_copy(update={name: help_for_money})
        knows_it = begin(with_help, seed=1).now.numbers
        assert len(knows_it) == len(trained.numbers) + 16 * len(SOONER_FACTS)
        candidate = begin_evolution(with_help, 1).now.candidates[0]
        assert len(candidate) == len(FACTS) + len(MORE_FACTS) + len(SOONER_FACTS)
        with pytest.raises(DataError, match="never learned to pay for .* it has to decide that"):
            begin(with_help, seed=1, start=trained)
        with pytest.raises(DataError, match="learned to pay for .* nothing like that is for sale"):
            begin(converting, seed=1, start=Network(knows_it))

    # And where material has to be bought, it learns to buy it, whatever else there is.
    buying = load_factory(ROOT / "data/factory-with-stock.json")
    knows_it = begin(buying, seed=1).now.numbers
    all_facts = {**FACTS, **MORE_FACTS, **SOONER_FACTS, **STOCK_FACTS}
    assert len(knows_it) == len(trained.numbers) + 16 * len({**SOONER_FACTS, **STOCK_FACTS})
    assert len(begin_evolution(buying, 1).now.candidates[0]) == len(all_facts)
    assert begin(buying, seed=1, start=Network(knows_it)).now.numbers == knows_it
    with pytest.raises(DataError, match="never learned to buy material, .* it has to decide that"):
        begin(buying, seed=1, start=trained)
    with pytest.raises(DataError, match="learned to buy material, .* all of it is always there"):
        begin(converting, seed=1, start=Network(knows_it))

    # One from before three of the facts met fewer conversions: it can't go on with all of them.
    old = Network(trained.numbers[16 * 3 :])
    with pytest.raises(DataError, match="learned when only a few conversions were offered"):
        begin(converting, seed=1, start=old)

    # The facts of one don't fit the other, so neither can go on in the other factory.
    for factory, start, says in (
        (converting_file, stopped.network_file, "never learned to convert"),
        (small_file, network_file, "but in this factory none can be converted"),
    ):
        both = ["--factory", str(factory), "--start-from", str(start)]
        assert main(["train", "network", *both, *training, "--save", str(network_file)]) == 2
        assert says in capsys.readouterr().err
