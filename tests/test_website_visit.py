"""A visitor opens the built website in a real browser, in a subfolder as on GitHub Pages."""

import functools
import json
import os
import queue
import shutil
import subprocess
import threading
from collections.abc import Iterator
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from what_happened import numbers_at, play

from bikefactory.factory import load_factory
from bikefactory.orders import MINUTES_PER_DAY
from bikefactory.rules import RuleName
from bikefactory.runs import Runs

ROOT = Path(__file__).parents[1]
CHROMES = [
    "google-chrome",
    "chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]

NETWORK, EXPERT = "Neural network", "Expert rule"

# Written into the page. It does the steps, and sends what the visitor saw after each of them.
VISITOR = """
<script>
  const complaints = [];
  const seen = [];
  const complain = (...words) => complaints.push(words.join(" "));
  console.error = console.warn = complain;
  addEventListener("error", (event) => complain(event.message));
  addEventListener("unhandledrejection", (event) => complain(event.reason));

  const page = document.documentElement;
  const one = (name) => document.querySelector(name);
  const button = (name) => one(`button[aria-label="${name}"], button[title^="${name}"]`);
  async function until(isReady) {
    for (let tries = 0; tries < 600; tries++) {
      await new Promise((goOn) => setTimeout(goOn, 100));
      if (isReady()) return;
    }
    throw new Error(`waited a minute for ${isReady}`);
  }
  const isPlayed = () => one("main")?.ariaBusy === "false";
  function choose(menu, value) {
    one(menu).value = value;
    one(menu).dispatchEvent(new Event("change", { bubbles: true }));
  }
  function look() {
    seen.push({
      picture: one("main").className,
      now: `${one(".clock select").selectedOptions[0].text} ${one(".clock strong").textContent}`,
      rows: [...document.querySelectorAll("tbody tr")].map((row) =>
        [...row.children].map((cell) => cell.textContent)),
      // Where a machine is on the screen: it says where the camera is.
      machine: one(".about").style.transform,
    });
  }
</script>
<script type="module">
  try {
    STEPS
  } catch (error) {
    complain(error);
  }
  await fetch("/seen", { method: "POST", body: JSON.stringify({ complaints, seen }) });
</script>
</body>
"""


@pytest.fixture(scope="module")
def website(browser_version: None, tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The folder with the built page, while its parent is served."""
    folder = tmp_path_factory.mktemp("server") / "digital-bike-factory"
    build = ["npm", "run", "--silent", "build", "--", "--logLevel=error", f"--outDir={folder}"]
    subprocess.run(build, cwd=ROOT / "web", check=True)
    yield folder


def visit(folder: Path, address: str, steps: str, *flags: str) -> list[dict[str, Any]]:
    """What a visitor sees who does these steps. Any complaint of the browser is a failure."""
    chrome = next(filter(None, map(shutil.which, CHROMES)), None)
    if chrome is None and "CI" not in os.environ:
        pytest.skip("needs Google Chrome")
    assert chrome is not None
    page = (folder / "index.html").read_text(encoding="utf-8")
    page = page.replace("</body>", VISITOR.replace("STEPS", steps))
    (folder / "visit.html").write_text(page, encoding="utf-8")
    told: queue.Queue[dict[str, Any]] = queue.Queue()

    class Server(SimpleHTTPRequestHandler):
        def do_POST(self) -> None:
            told.put(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *_: object) -> None:
            pass

    handler = functools.partial(Server, directory=folder.parent)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        command = [
            *(
                chrome,
                "--headless=new",
                "--no-first-run",
                f"--user-data-dir={folder.parent}/chrome",
            ),
            # Its own 3D, without a graphics chip: the same on every computer.
            *("--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--window-size=1000,700"),
            "--force-prefers-reduced-motion",  # so the page waits until somebody presses Play
            *flags,
            f"http://127.0.0.1:{server.server_port}/{folder.name}/visit.html{address}",
        ]
        with subprocess.Popen(command, stderr=subprocess.DEVNULL) as browser:
            try:
                visitor = told.get(timeout=200)
            finally:
                browser.terminate()
                server.shutdown()
    assert visitor["complaints"] == []
    return list(visitor["seen"])


def rows(week: int, names: dict[RuleName, str], day: int) -> list[list[str]]:
    """The table of the page at 15:45 on this day, from Python's simulator."""
    run = Runs(load_factory(ROOT / "data/factory.json"), "website").run(week)
    morning = day * MINUTES_PER_DAY
    table = []
    for name, title in names.items():
        [counted] = numbers_at(play(run, name), [(morning, morning + 7 * 60 + 45)])
        cells = [counted["finished"], counted["late"], f"{counted['blockedHours']:.1f}"]
        table.append([title, *map(str, cells)])
    return table


def test_a_visitor_changes_who_runs_the_factory_and_the_week_but_not_the_view(
    website: Path,
) -> None:
    steps = """
      await until(() => page.dataset.near === "false");  // it was drawn, from the first view
      look();
      choose(".clock select", "3");
      const key = new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true });
      document.body.dispatchEvent(key);
      await until(() => page.dataset.near === "true");
      look();
      choose("h1 select", "closest-deadline");
      await until(isPlayed);
      look();
      button("Another made-up week").click();
      await until(isPlayed);
      look();
      button("Back to the first view").click();
      await until(() => page.dataset.near === "false");
      look();
    """

    first, turned, weak, new_week, back = visit(website, "?week=1&view=3d", steps)

    assert {step["picture"] for step in (first, turned, weak, new_week, back)} == {"in-3d"}
    assert first["now"] == "Wednesday 15:45"
    assert first["rows"] == rows(1, {"network": NETWORK, "expert": EXPERT}, day=2)
    # Whoever looks at a weak rule sees next to it what a strong one does (D-043).
    names: dict[RuleName, str] = {"closest-deadline": "Closest deadline first", "expert": EXPERT}
    assert weak["rows"] == rows(1, names, day=3)
    assert new_week["rows"] == rows(2, names, day=3)
    assert turned["now"] == weak["now"] == new_week["now"] == "Thursday 15:45"
    assert first["machine"] != turned["machine"] == weak["machine"] == new_week["machine"]
    assert back["machine"] == first["machine"]


def test_without_3d_the_flat_factory_comes_with_the_same_numbers(website: Path) -> None:
    [seen] = visit(website, "?week=1", "await until(isPlayed); look();", "--disable-3d-apis")

    assert seen["picture"] == "flat"
    assert seen["rows"] == rows(1, {"network": NETWORK, "expert": EXPERT}, day=2)
