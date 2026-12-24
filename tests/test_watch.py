"""The page that shows a training, live or afterwards: what it is told is true."""

import json
from collections.abc import Iterator
from pathlib import Path
from threading import Thread
from typing import Any
from urllib.request import urlopen

import pytest

from bikefactory.factory import Factory, load_factory
from bikefactory.learning import Training, begin, learn, save_training
from bikefactory.rules import Method, Network, load_expert, load_genetic
from bikefactory.runs import Runs
from bikefactory.simulator import average, play_many
from bikefactory.watch import Watched, page_server

ROOT = Path(__file__).parents[1]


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
        yield f"http://127.0.0.1:{server.server_port}/", file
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
    learned |= {"hours_in_factory": (6.5, 5.0), "colour_changes": (400.0, 300.0)}
    grown = begun.model_copy(update={"generations": (first, first.model_copy(update=learned))})
    save_training(grown, file)
    before, now = ask(page)["generations"]
    assert before["score"] == first.score
    # Of the pairs, the first one: when only the points count. And no numbers of the network.
    assert now == {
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
        everywhere, first_20 = average(played), average(played[:20])
        assert told["score"] == everywhere.score
        assert told["on_time"] == everywhere.on_time
        assert told["hours"] == first_20.hours_in_factory
        assert told["colour_changes"] == first_20.colour_changes


def test_a_training_in_another_factory_is_not_compared(
    page: tuple[str, Path], begun: Training, large: Factory
) -> None:
    save_training(begun, page[1])
    assert ask(page)["same_factory"]
    other = begin(large.model_copy(update={"orders_per_day": 150}), seed=1)
    save_training(begun.model_copy(update={"about": other.about}), page[1])
    assert not ask(page)["same_factory"]
