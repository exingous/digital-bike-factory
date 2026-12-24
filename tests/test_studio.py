"""The training room: what one starts, stops and sees on its page. The page itself only shows what
is asked for here."""

import json
import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from threading import Thread
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from bikefactory.cli import main
from bikefactory.factory import Factory, load_factory
from bikefactory.learning import Generation, Training, begin, learn
from bikefactory.rules import load_expert, load_genetic
from bikefactory.studio import Room, room_server
from bikefactory.training_file import alone, save_training

ROOT = Path(__file__).parents[1]

# The command in a program of its own, that says who it trains with.
STUDIO = """
import signal, sys
from pathlib import Path
from bikefactory import studio
from bikefactory.cli import main
signal.signal(signal.SIGINT, signal.default_int_handler)  # tests in the background ignore Ctrl+C
studio.PAGE = Path(sys.argv[1])
sys.exit(main(["studio", *sys.argv[2:]]))
"""


@pytest.fixture(scope="module")
def small_file(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The tiny factory with weeks of 60 orders: a generation takes less than a second."""
    tiny = json.loads((ROOT / "data/tiny-factory.json").read_text("utf-8"))
    large = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    few = {"waiting_at_opening": 3, "last_arrival": "15:00"}
    changes = {"orders_per_day": 12, "new_orders": large["new_orders"] | few}
    changes |= {"paint_change": {"step": "Paint", "minutes": 10}}
    file = tmp_path_factory.mktemp("small") / "factory.json"
    file.write_text(json.dumps(tiny | changes), "utf-8")
    return file


@pytest.fixture(scope="module")
def small(small_file: Path) -> Factory:
    return load_factory(small_file)


class Page:
    """What the page asks and sends."""

    def __init__(self, address: str) -> None:
        self.address = address

    def state(self) -> dict[str, Any]:
        with urlopen(self.address + "state") as answer:
            found: dict[str, Any] = json.loads(answer.read())
        return found

    def send(self, what: str, **content: object) -> str:
        """What is wrong with it, or nothing."""
        origin = {"Origin": self.address.rstrip("/")}
        asked = Request(self.address + what, json.dumps(content).encode(), origin)
        try:
            urlopen(asked).close()
        except HTTPError as error:
            return str(json.loads(error.read())["problem"])
        return ""

    def wait(self, until: Callable[[dict[str, Any]], object]) -> dict[str, Any]:
        for _ in range(1200):
            state = self.state()
            if until(state):
                return state
            time.sleep(0.05)
        raise AssertionError(f"it did not come: {state}")


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return tmp_path / "trainings"


@pytest.fixture
def page(small: Factory, folder: Path, tmp_path: Path) -> Iterator[Page]:
    built = tmp_path / "built"
    built.mkdir()
    (built / "training.html").write_text("the page", "utf-8")
    others = [
        load_genetic(ROOT / "data/genetic-algorithm.json"),
        load_expert(ROOT / "data/expert-rule.json"),
    ]
    room = Room(small, folder, others)
    with room_server(room, built) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        yield Page(f"http://127.0.0.1:{server.server_port}/")
        server.shutdown()
        room.stop()


def is_over(state: dict[str, Any]) -> bool:
    return state["running"] is None


def learned(state: dict[str, Any], name: str) -> int:
    lengths = {training["name"]: training["learned"] for training in state["trainings"]}
    return int(lengths.get(name, -1))


def saved(file: Path) -> Training:
    return Training.model_validate_json(file.read_text("utf-8"))


def test_the_page_and_the_terminal_train_the_same_and_go_on_with_each_others_files(
    page: Page, folder: Path, small: Factory, small_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(ROOT)
    assert page.send("start", name="mine", generations=1, cores=2) == ""
    state = page.wait(is_over)
    assert state["ended"] == {"name": "mine", "how": "finished", "problem": None}

    file = folder / "mine.json"
    options = ["--factory", str(small_file), "--training", str(file), "--cores", "1"]
    save = ["--save", str(small_file.with_name("network.json"))]
    assert main(["train", "network", *options, *save, "--generations", "2"]) == 0
    assert page.send("start", go_on="mine", generations=2, cores=1) == ""  # 2 more
    assert learned(page.wait(is_over), "mine") == 4

    *_, straight = learn(small, begin(small, seed=1), generations=4)
    assert saved(file).now == straight.now
    assert [each.score for each in saved(file).generations] == [
        each.score for each in straight.generations
    ]


def test_stopping_is_possible_at_any_moment_and_keeps_every_finished_generation(
    page: Page, folder: Path
) -> None:
    page.send("start", name="mine", generations=5000, cores=1)
    before = page.wait(lambda state: learned(state, "mine") >= 2)
    assert before["running"]["until"] == 5000
    assert before["running"]["seconds_left"] > 0
    assert page.send("stop") == ""
    state = page.state()
    assert state["ended"]["how"] == "stopped"
    assert learned(state, "mine") == saved(folder / "mine.json").learned >= learned(before, "mine")


def test_with_hours_the_generation_in_which_the_time_runs_out_is_the_last(
    page: Page, folder: Path
) -> None:
    began = time.monotonic()
    assert page.send("start", name="mine", hours=3 / 3600, cores=1) == ""
    assert page.wait(is_over)["ended"]["how"] == "finished"
    assert time.monotonic() - began >= 3
    training = saved(folder / "mine.json")
    assert training.learned >= 1
    all_but_the_last = training.generations[0].seconds + sum(training.seconds[:-1])
    # Each one is rounded to 0.1 s. And there is always one, also on a very busy computer.
    assert all_but_the_last < 4 or training.learned == 1


def test_only_one_training_at_a_time_also_with_a_terminal(
    page: Page, folder: Path, small_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(ROOT)
    page.send("start", name="mine", generations=5000, cores=1)
    assert "one at a time" in page.send("start", name="other", generations=1, cores=1)
    page.wait(lambda state: learned(state, "mine") >= 0)
    options = ["--factory", str(small_file), "--training", str(folder / "mine.json")]
    assert main(["train", "network", *options, "--save", str(small_file.with_name("n.json"))]) == 2
    page.send("stop")

    with alone(folder / "mine.json"):  # as `bikefactory train network` does
        assert page.state()["elsewhere"] == ["mine"]
        assert "one at a time" in page.send("start", go_on="mine", generations=1, cores=1)
    assert page.state()["elsewhere"] == []


def test_all_trainings_are_listed_and_what_was_judged_or_is_from_another_factory_stays_as_it_is(
    page: Page, folder: Path, small: Factory
) -> None:
    def generations(*scores: float) -> tuple[Generation, ...]:
        first = begun.generations[0]
        return tuple(first.model_copy(update={"score": score, "seconds": 2.0}) for score in scores)

    *_, begun = learn(small, begin(small, seed=1), generations=0)
    # It learned 40 points. The best of the first 11 had 89, and 20 generations later it is 90.
    scores = [50.0, *[80.0] * 9, 89.0, *[88.0] * 10, 90.0, *[89.5] * 9]
    save_training(begun.model_copy(update={"generations": generations(*scores)}), folder / "a.json")
    save_training(begun, folder / "final/network-1.json")
    elsewhere = begin(small.model_copy(update={"orders_per_day": 11}), seed=2).about
    save_training(begun.model_copy(update={"about": elsewhere}), folder / "b.json")
    (folder / "broken.json").write_text("{", "utf-8")
    contents = {file: file.read_bytes() for file in folder.rglob("*.json")}

    listed = {training["name"]: training for training in page.state()["trainings"]}
    assert set(listed) == {"a", "b", "broken", "final/network-1"}
    assert (listed["a"]["learned"], listed["a"]["seconds"], listed["a"]["result"]) == (30, 60, 90)
    lately = listed["a"]["lately"]
    assert (lately["generations"], lately["seconds"], lately["gain"]) == (20, 40, 1)
    assert lately["share"] == pytest.approx(1 / 40)
    assert listed["a"]["same_factory"] and not listed["b"]["same_factory"]

    for name in "b", "broken", "../small/factory":
        assert page.send("start", go_on=name, name="new", generations=1, cores=1)
    for name in "a", "../a", "", "final/network-2":  # there is one, or it leads somewhere else
        assert page.send("start", name=name, generations=1, cores=1)
    assert page.send("start", go_on="final/network-1", name="copy", generations=1, cores=1) == ""
    page.wait(is_over)
    assert saved(folder / "copy.json").learned == 1
    assert {file: file.read_bytes() for file in contents} == contents


def test_nobody_else_can_use_it(page: Page, folder: Path) -> None:
    assert page.address.startswith("http://127.0.0.1:")  # nobody on the network can reach it

    def answer(
        path: str, headers: dict[str, str] | None = None, content: bytes | None = None
    ) -> int:
        try:
            with urlopen(Request(page.address + path, content, headers or {})) as found:
                return int(found.status)
        except HTTPError as error:
            return error.code

    order = json.dumps({"name": "theirs", "generations": 1, "cores": 1}).encode()
    website = {"Origin": "https://example.com"}  # open in another tab of the same browser
    assert answer("start", website, order) == 403
    assert answer("start", content=order) == 403
    assert answer("state", website) == 403
    # A website can also give this computer a name of its own, and then looks like its own page.
    assert answer("state", {"Host": "example.com"}) == 403
    assert answer("start", {"Host": "example.com", "Origin": "http://example.com"}, order) == 403
    assert page.state()["running"] is None and not list(folder.rglob("*"))

    assert answer("") == 200
    assert answer("../trainings/mine.json") == answer("%2e%2e/small/factory.json") == 404


@pytest.mark.parametrize("how", [signal.SIGINT, signal.SIGKILL])
def test_no_training_goes_on_unseen_when_the_command_ends(
    how: signal.Signals, small_file: Path, folder: Path, tmp_path: Path
) -> None:
    (tmp_path / "training.html").write_text("the page", "utf-8")
    command = subprocess.Popen(
        [sys.executable, "-c", STUDIO, tmp_path, "--folder", folder, "--factory", small_file],
        cwd=ROOT,
        env={**os.environ, "BROWSER": "true"},  # `true` is a program that does nothing
        stderr=subprocess.PIPE,
        text=True,
    )
    assert command.stderr is not None
    address = re.search(r"http://\S+", command.stderr.readline())
    assert address
    page = Page(address[0])
    page.send("start", name="mine", generations=5000, cores=1)
    page.wait(lambda state: learned(state, "mine") >= 1)
    command.send_signal(how)
    if how == signal.SIGINT:
        assert "mine has stopped too" in command.stderr.read()
    command.wait(timeout=30)
    with alone(folder / "mine.json"):  # so nobody trains it any more
        assert saved(folder / "mine.json").learned >= 1
