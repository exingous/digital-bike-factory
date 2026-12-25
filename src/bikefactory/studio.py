"""The training room: a page on this computer to train networks, and to train them further (D-044).

It does what `bikefactory train network` does, with the same functions and the same files, so each
goes on with what the other began. The training is a program of its own: closing the page doesn't
stop it. It ends together with this one, so that nothing goes on training unseen.

The page is web/training.html. It asks for `/state` every second or two, and sends `/start`, `/stop`
and `/menu`. Everything it shows is read from the files. The browser plays the factory by itself: it
gets the numbers of one network at a time, and weeks that no training uses.
"""

import errno
import json
import multiprocessing
import os
import re
import shutil
import signal
import statistics
import sys
import time
import webbrowser
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from multiprocessing.connection import Connection, wait
from multiprocessing.process import BaseProcess
from pathlib import Path
from threading import RLock, Thread
from typing import Any
from urllib.parse import parse_qsl, urlsplit
from urllib.request import urlopen

import bikefactory_core

from bikefactory.factory import DataError, Factory, _load
from bikefactory.genetic import JUDGING_WEEKS, Evolution
from bikefactory.learning import (
    AIM,
    GENERATIONS,
    NOTHING,
    Training,
    aim,
    begin,
    check_it_goes_on,
    learn,
    load_training,
)
from bikefactory.my_networks import MY_NETWORKS, in_menu, put_in_menu, take_from_menu
from bikefactory.rules import COURSE_FILE, Method, Network, _with_fingerprints
from bikefactory.runs import Runs
from bikefactory.simulator import HALF_OF_THE_CORES, average, play_many, rule_for_rust
from bikefactory.training_file import alone, in_training, let_others_go_first, save_training
from bikefactory.website_files import factory_for_page, week_for_page

PAGE = Path("web/dist")  # relative to the repository root; `npm run build` in web/ writes it
PORT = 8017  # always the same, so that the address can be kept
LATELY = 20  # generations, to say what the last ones brought

_PROCESSES = multiprocessing.get_context("spawn")


@dataclass(frozen=True)
class _Running:
    """The training that this room has started."""

    file: Path
    process: BaseProcess
    problem: Connection  # says what went wrong, if something does
    learned_before: int
    until: int | None  # this generation, or
    seconds: float | None  # until this time is over
    began: float
    cores: int


class Room:
    """All the trainings of a folder, and at most one that is going on. `published`: how the network
    of the website learned, to watch it too. `menu`: where the website finds more networks."""

    def __init__(
        self,
        factory: Factory,
        folder: Path,
        others: Sequence[Method],
        published: Path | None = None,
        menu: Path = MY_NETWORKS,
    ) -> None:
        self.factory = factory
        self.folder = folder
        self._published = published
        self._menu = menu
        self._made_for = _with_fingerprints({}, factory).items()
        self._others: list[dict[str, Any]] | None = None  # until they have played
        self._read_before: dict[Path, tuple[object, dict[str, Any]]] = {}
        self._running: _Running | None = None
        self._ended: dict[str, Any] | None = None  # how the last one did
        self._lock = RLock()  # the page can ask twice at the same moment
        weeks = Runs(factory, "tuning").started(JUDGING_WEEKS)

        def play() -> None:
            """It takes seconds, so the page doesn't wait for it. One core is enough."""
            played = play_many(weeks, [other.rule for other in others], cores=1)
            self._others = [
                {
                    "name": other.name,
                    "value": aim(average(how)),
                    "suits": other.is_made_for(factory),
                }
                for other, how in zip(others, played, strict=True)
            ]

        Thread(target=play, daemon=True).start()

    def state(self) -> dict[str, Any]:
        """All that the page shows."""
        with self._lock:
            self._notice_the_end()
            busy = {self._name(file) for file in in_training(self.folder)}
            return {
                "folder": str(self.folder.resolve()),
                "aim": AIM,
                "others": self._others,
                "cores": {"usual": HALF_OF_THE_CORES, "most": os.cpu_count() or 1},
                "usual_generations": GENERATIONS,
                "trainings": self._trainings(),
                "running": self._progress(),
                "elsewhere": sorted(
                    busy - {self._name(self._running.file)} if self._running else busy
                ),
                "ended": self._ended,
                "in_menu": in_menu(self._menu),
            }

    def floor(self) -> dict[str, object] | None:
        """What the page needs to show the factory at work. Without a map there is nothing to draw,
        and without money the page can't count."""
        if self.factory.map is None or self.factory.money is None:
            return None
        return factory_for_page(self.factory)

    def week(self, number: object) -> dict[str, object]:
        """Like those of the public website: nobody learns from them, or is judged on them."""
        return week_for_page(self.factory, _whole(number, "the week", 1_000_000_000))

    def network(self, name: object, generation: object) -> dict[str, Any]:
        """One generation: its numbers, and how it did on the weeks that all generations play."""
        training, place = self._generation(name, generation)
        played = training.generations[place]
        try:  # Rust knows how many numbers it needs
            bikefactory_core.network_scores(played.numbers, 0, False, [])
        except ValueError as problem:
            raise DataError(f"This network can't play here: {problem}") from problem
        return {
            "rule": rule_for_rust(Network(played.numbers)),
            "value": training.worth(played),
            "on_time": played.on_time,
            "refused": played.refused,
            "hours": played.hours_in_factory,
            "colour_changes": played.colour_changes,
        }

    def menu(self, asked: Mapping[str, Any]) -> None:
        """Puts this `generation` of a `training` in the menu of the website on this computer, or
        without a generation takes the training out of it."""
        name, generation = asked.get("training"), asked.get("generation")
        with self._lock:
            if generation is None:
                take_from_menu(self._menu, str(name))
            else:
                training, place = self._generation(name, generation)
                put_in_menu(self._menu, str(name), training, place)

    def _generation(self, name: object, generation: object) -> tuple[Training, int]:
        """Reads the file again, which takes some 15 ms. To remember all networks of all trainings
        would fill the memory for nothing."""
        file = next((file for file in self._files() if self._name(file) == name), None)
        if file is None:
            raise DataError("This training is not there any more")
        training = _load(file, Training, DataError)
        place = _whole(generation, "the generation", training.learned, least=0)
        if not training.generations[place].numbers:
            raise DataError("The network of this generation was not kept")
        return training, place

    def start(self, asked: Mapping[str, Any]) -> None:
        """`go_on`: the name of a saved training, or nothing for a new one. `name`: of a new one, or
        of the copy. `generations` more, or `hours`. `cores`."""
        with self._lock:
            state = self.state()
            if self._running or state["elsewhere"]:
                raise DataError("Another training is going on. Only one at a time")
            cores = _whole(asked.get("cores"), "cores", state["cores"]["most"])
            generations, seconds = None, None
            if asked.get("hours") is None:
                generations = _whole(asked.get("generations"), "generations", 1_000_000)
            else:
                seconds = 3600 * _hours(asked["hours"])

            before, seed, source = 0, _new_seed(state["trainings"]), None
            if asked.get("go_on") is not None:
                known = {training["name"]: training for training in state["trainings"]}
                found = known.get(asked["go_on"])
                if found is None:
                    raise DataError("This training is not there any more")
                if found["refused"]:
                    raise DataError(found["refused"])
                before, seed, source = found["learned"], found["seed"], self._file(found["name"])
            if source and source.parent == self.folder:
                file = source
            else:
                file = self._new_file(asked.get("name"))
                if source:  # what `train all` made stays as it was judged
                    shutil.copyfile(source, unfinished := file.with_name(file.name + ".new"))
                    unfinished.replace(file)

            until = None if generations is None else before + generations
            problem, says = _PROCESSES.Pipe(duplex=False)
            process = _PROCESSES.Process(
                target=_train,
                args=(self.factory, file, seed, until, seconds, cores, says),
                daemon=True,  # it never outlives this program
            )
            process.start()
            says.close()  # the other program has its own end of it
            began = time.monotonic()
            self._running = _Running(file, process, problem, before, until, seconds, began, cores)
            self._ended = None

    def stop(self) -> str | None:
        """At once, also in the middle of a generation: those before it are in the file. Gives the
        name of what was stopped."""
        with self._lock:
            self._notice_the_end()
            if self._running is None:
                return None
            running, self._running = self._running, None
            running.process.terminate()
            running.process.join()
            name = self._name(running.file)
            self._ended = {"name": name, "how": "stopped", "problem": None}
            return name

    def _notice_the_end(self) -> None:
        if self._running is None or self._running.process.is_alive():
            return
        running, self._running = self._running, None
        name, problem = self._name(running.file), None
        if running.process.exitcode != 0:
            problem = "It ended by a mistake in the program. The terminal says more"
            if (running.process.exitcode or 0) < 0:
                problem = "Another program on this computer has ended it"
            elif running.problem.poll():
                with suppress(EOFError):  # it had no words
                    problem = running.problem.recv()
        how = "failed" if problem else "finished"
        self._ended = {"name": name, "how": how, "problem": problem}

    def _progress(self) -> dict[str, Any] | None:
        running = self._running
        if running is None:
            return None
        passed = time.monotonic() - running.began
        found = self._read(running.file) if running.file.exists() else None
        learned = found["learned"] if found else running.learned_before
        new = learned - running.learned_before
        left = None
        if running.seconds is not None:
            left = max(running.seconds - passed, 0)
        elif running.until is not None and found and new:
            # Its last generations say best how long one takes: with these cores, at this moment.
            usual = statistics.fmean(found["took"][-min(new, 10) :])
            silent = time.time() - running.file.stat().st_mtime
            left = max(usual * (running.until - learned) - min(silent, usual), 0)
        return {
            "name": self._name(running.file),
            "learned_before": running.learned_before,
            "until": running.until,
            "seconds": running.seconds,
            "seconds_passed": passed,
            "seconds_left": left,
            "cores": running.cores,
        }

    def _trainings(self) -> list[dict[str, Any]]:
        """The newest first, and at the end the published one."""
        found = []
        for file in self._files():
            try:
                when = 0 if file == self._published else file.stat().st_mtime
                found.append((when, self._read(file)))
            except FileNotFoundError:
                continue  # deleted right now
        return [training for _, training in sorted(found, key=lambda each: -each[0])]

    def _files(self) -> list[Path]:
        published = [self._published] if self._published else []
        return [*self.folder.rglob("*.json"), *published]

    def _read(self, file: Path) -> dict[str, Any]:
        """Only again when it has changed: with all the networks, a file can be large."""
        stat = file.stat()
        version = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
        known = self._read_before.get(file)
        if known is None or known[0] != version:
            known = version, {"name": self._name(file), **self._summary(file)}
            self._read_before[file] = known
        return known[1]

    def _summary(self, file: Path) -> dict[str, Any]:
        """Never the numbers of the network: they are nearly all of the file."""
        try:
            training = _load(file, Training, DataError)
        except DataError as why:
            try:
                return _genetic(_load(file, Evolution, DataError))
            except DataError:
                # The first line names the file, the second one is the first problem.
                return {"kind": "unknown", "refused": str(why).splitlines()[1].strip()}
        refused = None
        same_factory = self._made_for <= training.about.items()
        seed = int(training.about["seed"])
        if training.price:
            refused = (
                "Here a trained network learned to save paint. The training room can't do that"
            )
        elif file == self._published:
            refused = "It is the network of the website, and only some of its generations were kept"
        elif not same_factory:
            refused = "It learned in another factory, or before the program changed"
        else:
            try:
                check_it_goes_on(file, training, begin(self.factory, seed))
            except DataError as why:
                refused = str(why)
        values = [training.worth(generation) for generation in training.generations]
        kept = [place for place, each in enumerate(training.generations) if each.numbers]
        return {
            "kind": "saving paint" if training.price else "network",
            "learned": training.learned,
            "result": aim(training.generations[training.best]),
            "values": [round(value, 3) for value in values],
            "best": training.best,
            "kept": None if len(kept) == len(values) else kept,  # None: every generation can play
            "seconds": sum(training.seconds),
            "took": training.seconds,
            "seed": seed,
            "from_nothing": training.about.get("started_from") == NOTHING,
            "same_factory": same_factory,
            "refused": refused,
            "becomes_a_copy": file.parent != self.folder,
            "lately": _lately(training, values),
        }

    def _new_file(self, name: object) -> Path:
        name = name.strip() if isinstance(name, str) else ""
        # No slash and no dot, so it always ends up in the folder.
        if not re.fullmatch(r"\w[\w -]{0,39}", name):
            raise DataError("A name has letters, digits, spaces and -, at most 40 of them")
        file = self._file(name)
        if file.exists():
            raise DataError(f"There is already a training called {name}")
        self.folder.mkdir(parents=True, exist_ok=True)
        return file

    def _file(self, name: str) -> Path:
        return self.folder / f"{name}.json"

    def _name(self, file: Path) -> str:
        if file == self._published:
            return file.with_suffix("").as_posix()
        return file.relative_to(self.folder).with_suffix("").as_posix()


def _genetic(evolution: Evolution) -> dict[str, Any]:
    return {
        "kind": "genetic algorithm",
        "learned": evolution.learned,
        "result": max(evolution.scores),
        "seconds": sum(evolution.seconds),
        "refused": "The training room only trains neural networks",
    }


def _lately(training: Training, values: Sequence[float]) -> dict[str, Any] | None:
    """What the last generations brought: how much better the best network became, because only that
    one is kept. None: too early to say."""
    if training.learned < LATELY:
        return None
    best_before, best = max(values[:-LATELY]), max(values)
    all_it_learned = best - values[0]
    return {
        "generations": LATELY,
        "seconds": sum(training.seconds[-LATELY:]),
        "gain": best - best_before,
        "share": (best - best_before) / all_it_learned if all_it_learned else 0,
    }


def _new_seed(trainings: Sequence[Mapping[str, Any]]) -> int:
    """The first one that no training here has: the same seed would learn the same again."""
    used = {training.get("seed") for training in trainings}
    return next(seed for seed in range(1, len(used) + 2) if seed not in used)


def _whole(number: object, what: str, most: int, least: int = 1) -> int:
    if not isinstance(number, int) or isinstance(number, bool) or not least <= number <= most:
        raise DataError(f"The number of {what} must be a whole number from {least} to {most}")
    return number


def _hours(number: object) -> float:
    if not isinstance(number, int | float) or isinstance(number, bool) or not 0 < number <= 999:
        raise DataError("The hours must be a number above 0, at most 999")
    return number


def _train(
    factory: Factory,
    file: Path,
    seed: int,
    until: int | None,
    seconds: float | None,
    cores: int,
    says: Connection,
) -> None:
    """The training, in a program of its own."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C is for the room, which then ends this
    Thread(target=_end_with_the_room, daemon=True).start()
    let_others_go_first()
    began = time.monotonic()
    try:
        with alone(file):
            so_far = begin(factory, seed)
            if file.exists():
                so_far = load_training(file, so_far)
            for training in learn(factory, so_far, until or sys.maxsize, cores=cores):
                save_training(training, file)
                time_is_over = seconds is not None and time.monotonic() - began >= seconds
                if time_is_over and training.learned > 0:  # playing before learning is no result
                    break
    except (DataError, OSError) as problem:
        says.send(str(problem))
        sys.exit(1)


def _end_with_the_room() -> None:
    """However the room ends, also when its terminal is closed. A finished generation is safe."""
    room = multiprocessing.parent_process()
    assert room is not None
    wait([room.sentinel])
    os._exit(1)


def room_server(room: Room, page: Path = PAGE, port: int = 0) -> ThreadingHTTPServer:
    """Only this computer reaches it, and only its own page can use it. Port 0: any free one."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if not self._is_from_here():
                return
            path, asked = urlsplit(self.path).path, dict(parse_qsl(urlsplit(self.path).query))
            number = int(asked["number"]) if asked.get("number", "").isdecimal() else None
            answers: dict[str, Callable[[], object]] = {
                "/state": room.state,
                "/factory": room.floor,
                "/week": lambda: room.week(number),
                "/network": lambda: room.network(asked.get("training"), number),
            }
            if path in answers:
                self._answer(answers[path])
                return
            # Only what is in the folder can be asked for, so no address leads out of it.
            files = {
                f"/{f.relative_to(page).as_posix()}": f for f in page.rglob("*") if f.is_file()
            }
            file = files.get("/training.html" if path == "/" else path)
            if file is None:
                self.send_error(404)
            else:
                self._send(
                    guess_type(file.name)[0] or "application/octet-stream", file.read_bytes()
                )

        def do_POST(self) -> None:
            if not self._is_from_here():
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
                asked = json.loads(self.rfile.read(min(length, 10_000)) or b"{}")
                if not isinstance(asked, dict):
                    raise ValueError
                if self.path == "/start":
                    room.start(asked)
                elif self.path == "/stop":
                    room.stop()
                elif self.path == "/menu":
                    room.menu(asked)
                else:
                    self.send_error(404)
                    return
            except (DataError, OSError) as problem:
                self._send("application/json", _json({"problem": str(problem)}), 400)
            except ValueError:
                self.send_error(400)
            else:
                self._send("application/json", _json(room.state()))

        def _answer(self, ask: Callable[[], object]) -> None:
            try:
                self._send("application/json", _json(ask()))
            except (DataError, FileNotFoundError) as problem:
                self._send("application/json", _json({"problem": str(problem)}), 400)

        def _is_from_here(self) -> bool:
            """Any website that is open in the browser can send something to this address, and can
            even give this computer a name of its own. But it can't hide its name."""
            port = server.server_port
            here = {f"127.0.0.1:{port}", f"localhost:{port}"}
            origin = self.headers.get("Origin")
            if self.headers.get("Host") in here and (
                origin in {f"http://{host}" for host in here}
                or (origin is None and self.command == "GET")
            ):
                return True
            self.send_error(403)
            return False

        def _send(self, kind: str, content: bytes, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            # No website can show this page inside its own and catch the clicks.
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, format: str, *args: object) -> None:
            """Quiet: a line every second would hide the address."""

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    return server


def _json(content: object) -> bytes:
    return json.dumps(content).encode()


def training_room(
    factory: Factory, folder: Path, others: Sequence[Method], say: Callable[[str], None]
) -> None:
    """Opens the page, and goes on until Ctrl+C."""
    if not (PAGE / "training.html").exists():
        raise DataError("the page is not built yet. `make studio` builds it and opens it")
    address = f"http://127.0.0.1:{PORT}/"
    if _is_open(address, folder):
        say(f"The training room is already open: {address}")
        webbrowser.open(address)
        return
    room = Room(factory, folder, others, published=COURSE_FILE)
    try:
        server = room_server(room, port=PORT)
    except OSError as problem:
        if problem.errno != errno.EADDRINUSE:
            raise
        server = room_server(room)  # something else has that one
    with server:
        address = f"http://127.0.0.1:{server.server_port}/"
        say(f"The training room: {address}")
        say(
            "Closing the page doesn't stop a training. Ctrl+C here does, and keeps what it learned."
        )
        webbrowser.open(address)
        try:
            server.serve_forever()
        finally:
            stopped = room.stop()
            if stopped:
                say(
                    f"\n{stopped} has stopped too. All its finished generations are kept: go on "
                    "with it any time."
                )


def _is_open(address: str, folder: Path) -> bool:
    try:
        with urlopen(address + "state", timeout=5) as answer:
            found: object = json.loads(answer.read())
    except (OSError, ValueError):
        return False
    return isinstance(found, dict) and found.get("folder") == str(folder.resolve())
