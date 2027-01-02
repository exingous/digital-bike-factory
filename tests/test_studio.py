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
from socket import create_connection
from threading import Thread
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pytest

from bikefactory.cli import main
from bikefactory.factory import DataError, Factory, load_factory
from bikefactory.genetic import JUDGING_WEEKS
from bikefactory.learning import Generation, Training, begin, course, learn
from bikefactory.my_networks import MY_NETWORKS
from bikefactory.rules import (
    COURSE_FILE,
    NETWORK_FILE,
    Network,
    learned_in,
    load_expert,
    load_genetic,
    load_network,
)
from bikefactory.runs import Runs
from bikefactory.simulator import average, play_many
from bikefactory.studio import Room, room_server
from bikefactory.training_file import alone, save_training
from bikefactory.website_files import FACTORY

ROOT = Path(__file__).parents[1]
Output = pytest.CaptureFixture[str]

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

    def ask(self, what: str, **about: object) -> Any:
        """The answer, or what is wrong."""
        try:
            with urlopen(f"{self.address}{what}?{urlencode(about)}") as answer:
                return json.loads(answer.read())
        except HTTPError as error:
            return json.loads(error.read())["problem"]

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
    room = Room(small, folder, others, menu=tmp_path / "menu")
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
    assert [each.profit for each in saved(file).generations] == [
        each.profit for each in straight.generations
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
    def generations(*profits: float) -> tuple[Generation, ...]:
        first = begun.generations[0]
        return tuple(first.model_copy(update={"profit": each, "seconds": 2.0}) for each in profits)

    *_, begun = learn(small, begin(small, seed=1), generations=0)
    # The best of the first 11 earned $8,900 a week, and 20 generations later it is $9,000.
    profits = [-5e4, *[8000.0] * 9, 8900.0, *[8800.0] * 10, 9000.0, *[8950.0] * 9]
    save_training(
        begun.model_copy(update={"generations": generations(*profits)}), folder / "a.json"
    )
    save_training(begun, folder / "final/network-1.json")
    elsewhere = begin(small.model_copy(update={"bikes_per_day": 5}), seed=2).about
    save_training(begun.model_copy(update={"about": elsewhere}), folder / "b.json")
    # From before the weeks were made up in Rust: no training of that time says how they were.
    long_ago = {name: is_ for name, is_ in begun.about.items() if name != "runs_fingerprint"}
    save_training(begun.model_copy(update={"about": long_ago}), folder / "old.json")
    (folder / "broken.json").write_text("{", "utf-8")
    contents = {file: file.read_bytes() for file in folder.rglob("*.json")}

    listed = {training["name"]: training for training in page.state()["trainings"]}
    assert set(listed) == {"a", "b", "broken", "final/network-1", "old"}
    assert (listed["a"]["learned"], listed["a"]["seconds"], listed["a"]["result"]) == (30, 60, 9000)
    assert listed["a"]["lately"] == {"generations": 20, "seconds": 40, "gain": 100}
    assert listed["a"]["same_factory"] and not listed["b"]["same_factory"]
    assert listed["a"]["same_weeks"] and not listed["old"]["same_weeks"]
    assert listed["old"]["same_factory"]  # so its network can still run the website

    for name in "b", "old", "broken", "../small/factory":
        assert page.send("start", go_on=name, name="new", generations=1, cores=1)
    for name in "a", "../a", "", "final/network-2":  # there is one, or it leads somewhere else
        assert page.send("start", name=name, generations=1, cores=1)
    assert page.send("start", go_on="final/network-1", name="copy", generations=1, cores=1) == ""
    page.wait(is_over)
    assert saved(folder / "copy.json").learned == 1
    assert {file: file.read_bytes() for file in contents} == contents


def test_the_page_gets_each_network_as_it_was_judged(page: Page, small: Factory) -> None:
    page.send("start", name="mine", generations=1, cores=1)
    state = page.wait(lambda state: is_over(state) and state["others"])
    judging = Runs(small, "tuning").started(JUDGING_WEEKS)  # so are the lines of the others
    others = [load_genetic(ROOT / "data/genetic-algorithm.json").rule]
    others += [load_expert(ROOT / "data/expert-rule.json").rule]
    for told, played in zip(state["others"], play_many(judging, others), strict=True):
        assert told["value"] == average(played).profit
    for generation in 0, 1:
        told = page.ask("network", training="mine", number=generation)
        [played] = play_many(judging, [Network(told["rule"]["numbers"])])
        judged = average(played)
        assert told["value"] == pytest.approx(judged.profit)
        assert round(told["value"]) == state["trainings"][0]["values"][generation]
        assert told["on_time"] == pytest.approx(judged.on_time)
        assert told["hours"] == pytest.approx(judged.hours_in_factory)
        assert told["colour_changes"] == pytest.approx(judged.colour_changes)
    assert "0 to 1" in page.ask("network", training="mine", number=2)
    assert "not there" in page.ask("network", training="../small/factory", number=0)


def test_after_a_clone_one_can_watch_how_the_published_network_learned(
    folder: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(ROOT)
    large = load_factory(Path("data/factory.json"))
    room = Room(large, folder, [], published=COURSE_FILE, menu=tmp_path / "menu")
    [training] = room.state()["trainings"]
    assert training["same_factory"] == learned_in(large, saved(COURSE_FILE).about)
    assert training["from_nothing"] and training["refused"]
    generations = len(training["values"])  # with the one from before it learned
    assert {0, 1, 2, 5, 10, training["best"]} <= {*training["kept"]}
    assert COURSE_FILE.stat().st_size < 200_000  # git keeps every version of it for ever

    # Its best generation is the network in data/.
    best = room.network(training["name"], training["best"])["rule"]["numbers"]
    published = load_network().rule
    assert isinstance(published, Network)
    assert tuple(best) == published.numbers
    not_kept = min({*range(generations)} - {*training["kept"]})
    with pytest.raises(DataError, match="was not kept"):
        room.network(training["name"], not_kept)
    # This file is what `publish` makes of a whole training, where every generation has its numbers.
    kept = saved(COURSE_FILE)
    whole = [
        each.model_copy(update={"numbers": each.numbers or published.numbers})
        for each in kept.generations
    ]
    assert course(kept.model_copy(update={"generations": tuple(whole)})) == kept

    # Without the other networks it can't go on, and training by accident doesn't harm it.
    before = COURSE_FILE.read_bytes()
    more = ["--generations", str(generations)]
    assert main(["train", "network", "--training", str(COURSE_FILE), *more]) == 2
    assert "can't go on" in capsys.readouterr().err
    assert COURSE_FILE.read_bytes() == before


def test_a_network_goes_in_the_menu_of_the_website_here_and_out_again_and_git_sees_nothing(
    page: Page, folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(ROOT)
    published = NETWORK_FILE.read_bytes()
    # It learned in the factory of the website. The first number of each generation is its own.
    begun = begin(load_factory(FACTORY), seed=1)
    _, *others = begun.now.numbers
    [like_this, *_] = saved(COURSE_FILE).generations
    learned = [like_this.model_copy(update={"numbers": (float(n), *others)}) for n in range(11)]
    save_training(
        begun.model_copy(update={"generations": tuple(learned)}), folder / "night/mine.json"
    )
    for generation in 5, 10:  # the second one takes the place of the first
        assert page.send("menu", training="night/mine", generation=generation) == ""
    [there] = page.state()["in_menu"]
    assert there == {"training": "night/mine", "generation": 10, "suits": True}
    [file] = (tmp_path / "menu").rglob("*.json")
    method = json.loads(file.read_text("utf-8"))
    assert method["title"] == "night/mine"
    assert method["rule"]["numbers"] == [10, *others]

    page.send("start", name="small", generations=1, cores=1)
    page.wait(is_over)
    assert "another factory" in page.send("menu", training="small", generation=1)

    (folder / "night/mine.json").unlink()  # it can still be taken out
    assert page.send("menu", training="../trainings/small") == ""
    assert saved(folder / "small.json")
    assert page.send("menu", training="night/mine") == ""
    assert page.state()["in_menu"] == [] and not [*(tmp_path / "menu").rglob("*.json")]

    assert NETWORK_FILE.read_bytes() == published
    ignored = ["git", "check-ignore", "-q", str(MY_NETWORKS / "mine.json")]
    assert subprocess.run(ignored, cwd=ROOT, check=False).returncode == 0


def test_a_browser_that_asks_for_many_files_at_once_gets_them_all(
    small: Factory, folder: Path, tmp_path: Path
) -> None:
    (tmp_path / "training.html").write_text("the page", "utf-8")
    with room_server(Room(small, folder, []), tmp_path) as server:
        # They all ask before the server, on a busy computer, gets to the first one.
        asked = [create_connection(("127.0.0.1", server.server_port), 5) for _ in range(40)]
        for one in asked:
            one.sendall(f"GET / HTTP/1.0\r\nHost: 127.0.0.1:{server.server_port}\r\n\r\n".encode())
        Thread(target=server.serve_forever, daemon=True).start()
        answers = [one.recv(15) for one in asked]
        for one in asked:
            one.close()
        server.shutdown()
    assert answers == [b"HTTP/1.0 200 OK"] * 40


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
    assert answer("state", website) == answer("menu", website, b"{}") == 403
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
