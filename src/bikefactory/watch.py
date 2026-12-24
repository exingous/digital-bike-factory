"""A page on this computer that shows a training of the neural network, while it runs or later.

It only reads the file that the training writes after each generation, so the training doesn't
notice. The page itself is watch.html: it asks for `/training` every few seconds.
"""

import json
from collections.abc import Mapping, Sequence
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import time
from typing import Any

from bikefactory.factory import DataError, Factory, _load
from bikefactory.genetic import JUDGING_WEEKS
from bikefactory.learning import GENERATIONS, GOAL_WEEKS, NOTHING, Training
from bikefactory.rules import Method, _with_fingerprints
from bikefactory.runs import Runs
from bikefactory.simulator import Summary, average, play_many

PAGE = Path(__file__).with_name("watch.html")


class Watched:
    """A training file, which may not exist yet, and how others play the weeks of its scores."""

    def __init__(self, file: Path, factory: Factory, others: Sequence[Method]) -> None:
        self.file = file
        self.made_for = _with_fingerprints({}, factory)
        weeks = Runs(factory, "tuning").started(JUDGING_WEEKS)
        # One core is enough, and leaves the others to the training.
        played = play_many(weeks, [other.rule for other in others], cores=1)
        self.others = [
            {"name": other.name, "suits": other.is_made_for(factory), **_measured(how)}
            for other, how in zip(others, played, strict=True)
        ]
        self._version: object = None
        self._training: dict[str, Any] = {}

    def now(self) -> dict[str, Any]:
        """What the page shows. Never the network's numbers: they are nearly all of the file."""
        try:
            found = self.file.stat()
            version = (found.st_ino, found.st_mtime_ns, found.st_size)
            if version != self._version:  # else there is nothing new to read
                self._training = self._read()
                self._version = version
        except FileNotFoundError:
            return {"file": str(self.file), "waiting": True}
        except (DataError, OSError) as error:
            return {"file": str(self.file), "problem": str(error)}
        return {
            "file": str(self.file),
            "seconds_since_the_last": max(time() - found.st_mtime, 0),
            "others": self.others,
            **self._training,
        }

    def _read(self) -> dict[str, Any]:
        training = _load(self.file, Training, DataError)
        about = training.about
        return {
            "usual_generations": GENERATIONS,
            "from_nothing": about.get("started_from") == NOTHING,
            # In another factory, or with other facts, the scores can't be compared.
            "same_factory": self.made_for.items() <= about.items(),
            "generations": [
                {
                    "score": generation.score,
                    "on_time": generation.on_time,
                    "hours": generation.hours_in_factory[0],
                    "colour_changes": generation.colour_changes[0],
                    "seconds": generation.seconds,
                }
                for generation in training.generations
            ],
        }


def _measured(weeks: Sequence[Summary]) -> Mapping[str, float]:
    """On the same weeks as a generation: hours and colour changes only on the first ones."""
    everywhere, first = average(weeks), average(weeks[:GOAL_WEEKS])
    return {
        "score": everywhere.score,
        "on_time": everywhere.on_time,
        "hours": first.hours_in_factory,
        "colour_changes": first.colour_changes,
    }


def page_server(watched: Watched) -> ThreadingHTTPServer:
    """Only this computer can open it. Port 0: the system picks a free one."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/":
                self._send("text/html; charset=utf-8", PAGE.read_bytes())
            elif self.path == "/training":
                self._send("application/json", json.dumps(watched.now()).encode())
            else:
                self.send_error(404)

        def _send(self, kind: str, content: bytes) -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, format: str, *args: object) -> None:
            """Quiet: a line every few seconds would hide the address."""

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)
