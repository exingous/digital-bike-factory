"""The page that shows a training, live or afterwards: what it is told is true."""

import json
import os
import re
import signal
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from threading import Thread
from typing import Any
from urllib.request import urlopen

import pytest
from bikefactory_core import network_numbers_for_saving_paint

from bikefactory.cli import build_parser, main
from bikefactory.factory import Factory, load_factory
from bikefactory.learning import Training, begin, begin_saving_paint, course, learn
from bikefactory.rules import Method, Network, load_expert, load_genetic, load_network
from bikefactory.runs import Runs
from bikefactory.simulator import average, play_many
from bikefactory.training_file import save_training
from bikefactory.watch import Watched, page_server

ROOT = Path(__file__).parents[1]
Output = pytest.CaptureFixture[str]

# The command in a program of its own, which is already as patient as possible.
SHOW = """
import os, sys
from bikefactory.cli import main
os.setpriority(os.PRIO_PROCESS, 0, 20)
sys.exit(main(["show", "training"]))
"""


@pytest.fixture(scope="module")
def large() -> Factory:
    return load_factory(ROOT / "data/factory.json")


@pytest.fixture(scope="module")
def others() -> list[Method]:
    return [
        load_expert(ROOT / "data/expert-rule.json"),
        load_genetic(ROOT / "data/genetic-algorithm.json"),
    ]


@pytest.fixture(scope="module")
def begun(large: Factory) -> Training:
    """As `bikefactory train network` leaves it before the first step."""
    *_, training = learn(large, begin(large, seed=1), generations=0)
    return training


@pytest.fixture(scope="module")
def page(
    large: Factory, others: list[Method], tmp_path_factory: pytest.TempPathFactory
) -> Iterator[tuple[str, Path]]:
    """Its address, and the training file it looks at, which doesn't exist yet."""
    file = tmp_path_factory.mktemp("watched") / "training.json"
    with page_server(Watched(file, large, others)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        host, port = server.server_address[:2]
        yield f"http://{host!s}:{port}/", file
        server.shutdown()


def ask(page: tuple[str, Path]) -> dict[str, Any]:
    with urlopen(page[0] + "training") as answer:
        found: dict[str, Any] = json.loads(answer.read())
    return found


def test_the_page_follows_the_file_of_a_training_as_it_begins_grows_and_starts_again(
    page: tuple[str, Path], begun: Training
) -> None:
    _, file = page
    file.unlink(missing_ok=True)
    assert ask(page)["waiting"]

    first = begun.generations[0]
    learned: dict[str, object] = {"score": 71.5, "on_time": 0.7, "seconds": 9.0}
    learned |= {"hours_in_factory": 6.5, "colour_changes": 400.0}
    grown = begun.model_copy(update={"generations": (first, first.model_copy(update=learned))})
    save_training(grown, file)
    before, now = ask(page)["generations"]
    assert before["score"] == first.score
    assert now == {  # and no numbers of the network: they are nearly all of the file
        "score": 71.5,
        "on_time": 0.7,
        "hours": 6.5,
        "colour_changes": 400,
        "seconds": 9,
    }

    save_training(begun, file)
    assert len(ask(page)["generations"]) == 1


def test_the_lines_of_the_others_come_from_the_same_weeks_as_the_scores(
    page: tuple[str, Path], begun: Training, large: Factory, others: list[Method]
) -> None:
    save_training(begun, page[1])
    answer = ask(page)
    weeks = Runs(large, "tuning").started(range(641, 741))
    rules = [Network(begun.generations[0].numbers), *(other.rule for other in others)]
    for told, played in zip(
        [answer["generations"][0], *answer["others"]], play_many(weeks, rules), strict=True
    ):
        week = average(played)
        assert told["score"] == week.score
        assert told["on_time"] == week.on_time
        assert told["hours"] == week.hours_in_factory
        assert told["colour_changes"] == week.colour_changes


def test_a_training_in_another_factory_is_not_compared(
    page: tuple[str, Path], begun: Training, large: Factory
) -> None:
    save_training(begun, page[1])
    assert ask(page)["same_factory"]
    other = begin(large.model_copy(update={"orders_per_day": 150}), seed=1)
    save_training(begun.model_copy(update={"about": other.about}), page[1])
    assert not ask(page)["same_factory"]


def test_a_training_from_before_the_priorities_went_is_refused_in_one_sentence(
    page: tuple[str, Path], begun: Training
) -> None:
    old = json.loads(begun.model_dump_json())
    old["about"] |= {"points_per_hour": 10, "points_per_colour_change": 0.05}
    old["generations"][0] |= {"hours_in_factory": [6.5, 5.0], "colour_changes": [400, 300]}
    old["generations"] *= 150
    page[1].write_text(json.dumps(old), "utf-8")
    problem = ask(page)["problem"]
    assert "earlier version of the program" in problem
    assert len(problem.splitlines()) == 2  # the first one names the file


def test_the_step_for_saving_paint_is_not_shown_as_if_it_learned_for_points(
    page: tuple[str, Path], begun: Training, large: Factory
) -> None:
    about = begin_saving_paint(large, 1, begun.best_network).about
    save_training(begun.model_copy(update={"about": about}), page[1])
    assert "`bikefactory show paint`" in ask(page)["problem"]


def test_after_a_clone_the_training_of_the_published_network_can_be_watched_without_training(
    large: Factory, others: list[Method], monkeypatch: pytest.MonkeyPatch, capsys: Output
) -> None:
    monkeypatch.chdir(ROOT)
    file = build_parser().parse_args(["show", "training"]).training
    answer = Watched(file, large, others).now()
    assert answer["from_nothing"] and answer["same_factory"]
    assert len(answer["generations"]) == 151  # with the one from before it learned
    assert file.stat().st_size < 200_000  # git keeps every version of it for ever

    # It is the training of the network in data/: the best one is that, without saving paint.
    kept = Training.model_validate_json(file.read_text("utf-8"))
    published = load_network(ROOT / "data/network.json").rule
    assert isinstance(published, Network)
    first, end = network_numbers_for_saving_paint()
    for numbers in (kept.best_network.numbers, published.numbers):
        assert len(numbers) == 1232
    pairs = enumerate(zip(kept.best_network.numbers, published.numbers, strict=True))
    assert all(old == new for place, (old, new) in pairs if not first <= place < end)
    # A page can also play with the network as it was at several moments.
    moments = [place for place, each in enumerate(kept.generations) if each.numbers]
    assert {0, 10, 20, 50, 100, kept.best} <= {*moments}
    # And this is what `publish` makes of a whole training, where every generation has its numbers.
    whole = [
        each.model_copy(update={"numbers": each.numbers or published.numbers})
        for each in kept.generations
    ]
    assert course(kept.model_copy(update={"generations": tuple(whole)})) == kept

    # Without the other networks it can't go on, and training by accident doesn't harm it.
    before = file.read_bytes()
    assert main(["train", "network", "--training", str(file), "--generations", "151"]) == 2
    assert "can't go on" in capsys.readouterr().err
    assert file.read_bytes() == before


def test_only_this_computer_can_open_the_page(page: tuple[str, Path]) -> None:
    assert page[0].startswith("http://127.0.0.1:")


@pytest.mark.parametrize("stopped_early", [False, True])
def test_the_command_opens_the_page_and_ends_quietly_with_ctrl_c(stopped_early: bool) -> None:
    command = subprocess.Popen(
        [sys.executable, "-c", SHOW],
        cwd=ROOT,
        env={**os.environ, "BROWSER": "true"},  # `true` is a program that does nothing
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    assert command.stdout is not None
    shown = command.stdout.readline()  # the opponents begin to play, which takes seconds
    if not stopped_early:
        shown += command.stdout.readline()
        address = re.search(r"http://\S+", shown)
        assert address, shown + command.stdout.read()
        assert "file" in ask((address[0], Path()))
    command.send_signal(signal.SIGINT)
    rest, _ = command.communicate(timeout=60)
    assert command.returncode == -signal.SIGINT, rest
    assert rest == ""
