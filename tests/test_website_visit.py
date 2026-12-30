"""A visitor opens the built website in a real browser, in a subfolder as on GitHub Pages, and
somebody who trains a network opens the training room."""

import functools
import json
import math
import os
import queue
import re
import shutil
import statistics
import subprocess
import threading
from collections.abc import Iterator
from http.server import SimpleHTTPRequestHandler
from itertools import islice
from pathlib import Path
from typing import Any

import bikefactory_core
import pytest
from random_days import m3_when_full
from what_happened import Played, money_at, numbers_at, play

from bikefactory.aim import aim
from bikefactory.cli import main
from bikefactory.factory import load_factory
from bikefactory.genetic import JUDGING_WEEKS, begin_evolution, duel, evolve
from bikefactory.learning import UNSEEN_WEEKS, Training, begin, learn, load_training
from bikefactory.orders import MINUTES_PER_DAY, orders_in_a_row
from bikefactory.rules import (
    COURSE_FILE,
    NETWORK_FILE,
    Network,
    RuleName,
    learned_from_few,
    learned_in,
    load_expert,
    method_called,
)
from bikefactory.runs import Runs
from bikefactory.runs import training as training_runs
from bikefactory.simulator import (
    DeliveryEvent,
    JobEvent,
    MissingEvent,
    UsedEvent,
    average,
    play_many,
)
from bikefactory.stock import kinds
from bikefactory.studio import PatientServer, Room, room_server
from bikefactory.text import amount, duration
from bikefactory.website_files import FACTORY, MEGA_FACTORY, learned_here

ROOT = Path(__file__).parents[1]
CHROMES = [
    "google-chrome",
    "chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]

NETWORK, EXPERT = "Neural network", "Expert rule"
# Where the page begins: Wednesday of the second week, at 15:45.
DAY = 7
START = DAY * MINUTES_PER_DAY + 7 * 60 + 45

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
  function slide(name, value) {
    const slider = one(name);
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(slider, value);
    slider.dispatchEvent(new Event("input", { bubbles: true }));
  }
  const [WHICH, WHO] = ["Which factory", "Who runs the factory"].map((it) =>
    `h1 select[aria-label="${it}"]`);
  const setTime = (minute) => slide(".day input", minute);
  const curve = "input[aria-label^=Generation]"; // the slider below it
  // With the mouse, on the machine below this sign of the 3D factory.
  function click(sign) {
    const { prototype } = Element; // these two refuse a mouse that is made up
    prototype.setPointerCapture = prototype.releasePointerCapture = () => {};
    const { x, y } = one(`[data-of="${sign}"]`).getBoundingClientRect();
    const at = { clientX: x, clientY: y + 12, bubbles: true, pointerType: "mouse" };
    for (const type of ["pointermove", "pointerdown", "pointerup"]) {
      one(".stage canvas").dispatchEvent(new PointerEvent(type, at));
    }
  }
  const pause = (seconds) => new Promise((goOn) => setTimeout(goOn, 1000 * seconds));
  const rowsOf = (part) =>
    [...document.querySelectorAll(`${part} tr`)].map((row) =>
      [...row.children].map((cell) => cell.textContent.replace("−", "-")));
  function look() {
    seen.push({
      title: one("h1").textContent,
      about: one("header p").textContent,
      picture: one("main").className,
      now: `${one(".clock select").selectedOptions[0].text} ${one(".clock strong").textContent}`,
      rows: rowsOf("header tbody"),
      panel: rowsOf(".side table"),
      words: one(".side")?.innerText,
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
  const body = JSON.stringify({ complaints, seen });
  await fetch("SEEN", { method: "POST", mode: "no-cors", body });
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


def visit(
    folder: Path,
    address: str,
    steps: str,
    *flags: str,
    room: str | None = None,
    is_outdated: bool = False,
    is_calm: bool = True,
) -> list[dict[str, Any]]:
    """What a visitor sees who does these steps. Any complaint of the browser is a failure.
    `room`: the address of a training room that serves the folder, to visit that instead.
    `is_outdated`: when the page asks for itself, it hears that there is a newer one."""
    chrome = next(filter(None, map(shutil.which, CHROMES)), None)
    if chrome is None and "CI" not in os.environ:
        pytest.skip("needs Google Chrome")
    assert chrome is not None
    page = (folder / ("training.html" if room else "index.html")).read_text(encoding="utf-8")
    told: queue.Queue[dict[str, Any]] = queue.Queue()

    class Server(SimpleHTTPRequestHandler):
        def do_GET(self) -> None:
            is_question = self.headers["Sec-Fetch-Mode"] != "navigate"
            if is_outdated and is_question and "/visit.html" in self.path:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"the page after an update")
            else:
                super().do_GET()

        def do_POST(self) -> None:
            told.put(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *_: object) -> None:
            pass

    handler = functools.partial(Server, directory=folder.parent)
    with PatientServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        here = f"http://127.0.0.1:{server.server_port}/"
        visitor = VISITOR.replace("STEPS", steps).replace("SEEN", here)
        page = page.replace("</body>", visitor)
        (folder / "visit.html").write_text(page, encoding="utf-8")
        command = [
            *(
                chrome,
                "--headless=new",
                "--no-first-run",
                f"--user-data-dir={folder.parent}/chrome",
            ),
            # Its own 3D, without a graphics chip: the same on every computer.
            *("--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--window-size=1000,700"),
            # So the page waits until somebody presses Play.
            *(["--force-prefers-reduced-motion"] if is_calm else []),
            *flags,
            f"{room or f'{here}{folder.name}/'}visit.html{address}",
        ]
        with subprocess.Popen(command, stderr=subprocess.DEVNULL) as browser:
            try:
                saw = told.get(timeout=200)
            finally:
                browser.terminate()
                server.shutdown()
    assert saw["complaints"] == []
    return list(saw["seen"])


def rows(
    week: int, names: dict[RuleName | int, str], day: int, file: Path = FACTORY
) -> list[list[str]]:
    """The table of the page at 15:45 on this day, from Python's simulator. A number is a generation
    of the published training."""
    run = Runs(load_factory(ROOT / file), "website").run(week)
    table = []
    for name, title in names.items():
        if isinstance(name, int):
            this = play(run, "network", Network(published_training().generations[name].numbers))
        else:
            this = play(run, name)
        table.append([title, *cells(this, day)])
    return table


def cells(this: Played, day: int) -> list[str]:
    """What stands in the line of one of them: the money, then the reputation and how full the
    warehouse is if the factory has them, and the bikes finished and late."""
    factory = this.simulation.factory
    morning = day * MINUTES_PER_DAY
    now = morning + 7 * 60 + 45
    earned = money_at(this, now).total()
    between = []
    if factory.reputation:
        weeks = this.simulation.reputation()
        assert weeks
        between.append(f"{round(weeks[day // 5].reputation, 2):g}%")
    if factory.stock:
        m3 = {kind.name: kind.m3_for_1 for kind in kinds(factory)}
        there = 0.0
        for event in this.simulation.log():
            if isinstance(event, UsedEvent) and event.minute <= now:
                there -= event.amount * m3[event.material]
                earned -= event.amount  # what is left is still worth what it cost (D-065)
            if isinstance(event, DeliveryEvent) and event.what == "bought":
                there += (
                    (event.delivery.arrives <= now)
                    * event.delivery.amount
                    * m3[event.delivery.material]
                )
        between.append(f"{there / factory.stock.warehouse_m3:.0%}")
    [counted] = numbers_at(this, [(morning, now)])
    today = [str(counted[what]) for what in ("finished", "late")]
    return [amount(earned, "$", 0), *between, *today]


def published_training() -> Training:
    file = ROOT / learned_here(COURSE_FILE)
    return Training.model_validate_json(file.read_text("utf-8"))


def test_the_first_page_plays_by_itself_and_says_what_the_network_brings(website: Path) -> None:
    steps = """
      await until(isPlayed);
      look();
      const clock = one(".clock strong").textContent;
      await until(() => one(".clock strong").textContent !== clock);
    """

    [first] = visit(website, "?week=1", steps, "--disable-3d-apis", is_calm=False)

    factory = load_factory(ROOT / FACTORY)
    rules = [method_called(name, factory).rule for name in ("network", "expert")]
    # The first 100 weeks that visitors can watch, played by both. Nobody learned from them.
    network, expert = play_many(Runs(factory, "website").started(range(1, 101)), rules)
    gaps = [aim(one) - aim(other) for one, other in zip(network, expert, strict=True)]
    more = statistics.fmean(gaps)
    margin = 1.984 * statistics.stdev(gaps) / math.sqrt(len(gaps))  # 95%, Student with 99
    if abs(more) <= margin:
        assert "about as much as the expert rule" in first["about"]
    else:
        word = "more" if more > 0 else "less"
        said = f"Each week it earns ${abs(more):,.0f} {word} than the expert rule."
        assert said in first["about"]


def test_the_final_test_on_the_page_has_the_numbers_of_the_report_of_the_judge(
    website: Path,
) -> None:
    steps = """
      await until(isPlayed);
      [...document.querySelectorAll("button")]
        .find((it) => it.textContent === "See the final test").click();
      await until(() => one(".final li"));
      for (const label of document.querySelectorAll(".final label")) {
        label.querySelector("input").click();
        await pause(0.2);
        const texts = (name) =>
          [...document.querySelectorAll(name)].map((it) => it.textContent.replace("−", "-"));
        const [ring, first] = [".ring", ".dots .ours"].map((name) => one(name).getAttribute("cx"));
        seen.push({ said: texts(".final li"), averages: texts(".dots .value"),
          dots: texts(".dots circle title"), isRingOnTheFirst: ring === first });
      }
    """

    shown = visit(website, "?week=1", steps, "--disable-3d-apis")

    # What `bikefactory judge` wrote about the same test, in its own words and tables.
    report = ROOT / f"results/final-comparison-{FACTORY.stem}.md"
    table = [
        [cell.strip().strip("*") for cell in line.strip("|\n").split("|")]
        for line in report.read_text("utf-8")
        .split("## The 10 neural networks before")[0]
        .split("\n")
        if line.startswith("|")
    ]
    pairs = [
        ("10 neural networks", "expert rule", "The networks", "the expert rule"),
        ("10 genetic algorithms", "expert rule", "The genetic algorithms", "the expert rule"),
        ("10 neural networks", "10 genetic algorithms", "The networks", "the genetic algorithms"),
    ]
    for kind, column, page in zip(("normal", "calm", "hard"), (1, 3, 5), shown, strict=True):
        said = []
        for first, second, who, whom in pairs:
            [row] = [row for row in table if row[:3] == [kind, first, second]]
            gap, margin = row[3].lstrip("+-").split(" ± ")
            if row[-1] == "tie":
                said.append(
                    f"{who} and {whom}: a tie. The gap of {gap} ± {margin} a week can be luck."
                )
            else:
                word = {"win": "more", "loss": "less"}[row[-1]]
                said.append(f"{who} earn {gap} a week {word} than {whom} (± {margin}).")
        assert page["said"] == said, kind
        expert = [row[column] for row in table if row[0] == "expert rule"]
        averages = [row[column] for row in table if row[0] == "average of the 10"]
        assert page["averages"] == [*averages, *expert], kind
        each = [
            f"Number {number}: {row[column]} a week"
            for who in ("neural network", "genetic algorithm")
            for number in range(1, 11)
            for row in table
            if row[0].removesuffix(" (published)") == f"{who} {number}"
        ]
        assert page["dots"] == [*each, f"{expert[0]} a week"], kind
        # The ring is on the network that runs the factory: number 1, as the report says.
        assert page["isRingOnTheFirst"], kind


def test_the_tour_points_at_four_buttons_and_never_comes_back_once_closed(website: Path) -> None:
    steps = """
      await until(isPlayed);
      const offer = () => [...document.querySelectorAll("button")]
        .find((one) => one.textContent.endsWith("Four things to try"));
      offer().click();
      const step = async (number, at) => {
        const card = () => one(".tour:popover-open");
        await until(() => card()?.textContent.startsWith(`${number} of 4`)
          && one("[data-pointed]")?.dataset.tour === at);
        seen.push({ keyboard: document.activeElement.textContent });
        return card();
      };
      (await step(1, "who")).querySelector("button").click();
      (await step(2, "break")).querySelector("button").click();
      await step(3, "learned");
      choose(WHO, "expert");  // then that button is gone, and the step shows the way back
      await step(3, "who");
      choose(WHO, "network");
      await step(3, "learned");
      const key = new KeyboardEvent("keydown", { key: "Escape", bubbles: true });
      document.activeElement.dispatchEvent(key);
      await until(() => one(".tour") === null);
      seen.push({ keyboard: document.activeElement.textContent });
      for (const size of ["mega", "small"]) {  // the page is built again
        choose(WHICH, size);
        await until(() => isPlayed() && one("h1 select").value === size);
      }
      await until(() => one(WHO));
      if (offer()) complain("the tour is offered again");
    """

    *during, after = visit(website, "?week=1", steps, "--disable-3d-apis")

    # The keyboard is on "Next" at each new step, and after Escape on the button of the last one.
    assert [step["keyboard"] for step in during[:3]] == ["Next"] * 3
    assert after["keyboard"] == "See how it learned"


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
      choose(WHO, "closest-deadline");
      await until(isPlayed);
      look();
      button("Other made-up weeks").click();
      await until(isPlayed);
      look();
      button("Back to the first view").click();
      await until(() => page.dataset.near === "false");
      look();
    """

    first, turned, weak, new_week, back = visit(website, "?week=1&view=3d", steps)

    assert {step["picture"] for step in (first, turned, weak, new_week, back)} == {"in-3d"}
    assert first["now"] == "Wednesday of week 2 15:45"
    assert first["rows"] == rows(1, {"network": NETWORK, "expert": EXPERT}, DAY)
    # Whoever looks at a weak rule sees next to it what a strong one does (D-043).
    names: dict[RuleName | int, str] = {
        "closest-deadline": "Closest deadline first",
        "expert": EXPERT,
    }
    assert weak["rows"] == rows(1, names, day=3)
    assert new_week["rows"] == rows(2, names, day=3)
    assert turned["now"] == weak["now"] == new_week["now"] == "Thursday of week 1 15:45"
    assert first["machine"] != turned["machine"] == weak["machine"] == new_week["machine"]
    assert back["machine"] == first["machine"]


def test_a_visitor_switches_to_the_mega_factory_which_only_comes_then_and_back(
    website: Path,
) -> None:
    steps = """
      const files = () => performance.getEntriesByType("resource").map(({ name }) => name);
      const drawn = () => page.dataset.near === "false";
      const go = async (size) => {
        delete page.dataset.near;
        choose(WHICH, size);
        await until(() => one("main").ariaBusy === "true");
        look();
        await until(() => isPlayed() && one(".about") && drawn());
        look();
      };
      await until(drawn);
      seen.push(files());
      await go("mega");
      seen.push(files());
      await go("small");
    """

    before, starts, mega, after, _, small = visit(website, "?week=1&view=3d", steps)

    own = re.compile(r"/(mega-factory|large)-[^/]*$")
    assert [name for name in before if own.search(name)] == []
    assert len({name for name in after if own.search(name)}) == 2  # its file and its machines
    assert starts["title"].endswith("is run by the expert rule")
    assert starts["about"].startswith("It is starting")
    assert mega["rows"] == rows(1, {"expert": EXPERT}, DAY, MEGA_FACTORY)
    assert "No neural network has learned here yet" in mega["about"]
    assert small["rows"] == rows(1, {"network": NETWORK, "expert": EXPERT}, DAY)


def test_a_visitor_slides_through_the_learning_and_each_generation_plays_the_same_minute(
    website: Path,
) -> None:
    training = published_training()
    kept = [number for number, each in enumerate(training.generations) if each.numbers]
    middle = kept[len(kept) // 2]
    steps = f"""
      const loaded = () => performance.getEntriesByType("resource")
        .filter(({{ name }}) => /learning|curve/i.test(name)).length;
      await until(isPlayed);
      if (loaded() > 0) complain("it loads the learning before anybody asks for it");
      button("See how it learned").click();
      await until(() => one(curve) && isPlayed());
      look();
      slide(curve, {middle});
      await until(() => rowsOf("header tbody")[0][0] === "Generation {middle}" && isPlayed());
      look();
      slide(curve, 0);
      await until(() => rowsOf("header tbody")[0][0] === "Untrained" && isPlayed());
      look();
      // The whole learning by itself, with quicker seconds. They only pass while the factory runs:
      // on a slow computer it can take longer than such a second to play a week.
      const wait = setInterval;
      window.setInterval = (tell, time) => wait(() => isPlayed() && tell(), time / 10);
      const seen = new Set();
      wait(() => isPlayed() && seen.add(one(".show span").textContent.match(/\\d+/)[0]), 10);
      one(".show button").click();
      await until(() => seen.has("{training.best}"));
      if ([...seen].slice(-{len(kept)}).join() !== "{",".join(map(str, kept))}")
        complain("these took over:", ...seen);
      look();
    """

    trained, earlier, untrained, at_the_end = visit(website, "?week=1", steps, "--disable-3d-apis")

    # The trained one is the published network, and next to it stands how it began.
    assert trained["rows"] == rows(1, {"network": "Trained", 0: "Untrained"}, DAY)
    names: dict[RuleName | int, str] = {middle: f"Generation {middle}", "network": "Trained"}
    assert earlier["rows"] == rows(1, names, DAY)
    assert trained["now"] == earlier["now"] == "Wednesday of week 2 15:45"
    assert [row[0] for row in at_the_end["rows"]] == ["Trained", "Untrained"]
    assert untrained["about"].startswith("It knows nothing yet: whatever it chooses is pure luck.")

    words = " ".join(earlier["words"].split())

    def in_dollars(profit: float | None) -> str:
        return f"${profit:,.0f}".replace("$-", "−$")

    profit = in_dollars(training.generations[middle].profit)
    assert f"Generation {middle}: {profit} a week" in words
    assert "A single week is partly luck" in words
    # The lines: everybody on the curve has played the same 34 runs. They are only there if the
    # trained one earns today what the curve says. If anything has changed, the page says so.
    factory = load_factory(ROOT / FACTORY)
    playing = [method_called(name, factory).rule for name in ("network", "genetic", "expert")]
    network = playing[0]
    judging = Runs(factory, "tuning").started(range(641, 675))
    today, genetic, expert = [
        in_dollars(average(played).profit) for played in play_many(judging, playing)
    ]
    earns_the_same = today == in_dollars(training.generations[training.best].profit)
    lines = f"genetic algorithm {genetic} expert rule {expert}"
    assert (lines in words) == ("genetic algorithm" in words) == earns_the_same
    is_todays_factory = earns_the_same and learned_in(factory, training.about)
    assert ("have changed since it learned" in words) != is_todays_factory
    assert ("can't be compared" in words) != earns_the_same
    assert ("It learned with other orders than" in trained["about"]) == learned_from_few(network)
    # Of a single short training nobody may read that it was the middle one of several.
    trained_how = json.loads((ROOT / learned_here(NETWORK_FILE)).read_text("utf-8"))["trained"]
    assert ("networks learned like this" in words) == ("chosen" in trained_how)
    minutes = round(sum(each.seconds for each in training.generations[1:]) / 60)
    assert f"It learned for {duration(minutes)}." in words


def test_a_network_from_an_older_version_says_so_and_the_one_before_goes_on(
    website: Path, tmp_path: Path
) -> None:
    folder = tmp_path / "server" / website.name
    shutil.copytree(website, folder)
    [file] = folder.glob("assets/methods-*.json")
    methods = json.loads(file.read_text("utf-8"))
    [genetic] = [method for method in methods if method["name"] == "genetic"]
    genetic |= {"title": "my old network", "rule": {"numbers": [0.5] * 1216}}  # it knew a fact less
    file.write_text(json.dumps(methods), "utf-8")
    steps = """
      await until(isPlayed);
      choose(WHO, "genetic");
      await until(() => /older version/.test(one("header p").textContent) && isPlayed());
      look();
    """

    [seen] = visit(folder, "?week=1", steps, "--disable-3d-apis")

    assert "“my old network” is from an older version" in seen["about"]
    assert seen["rows"] == rows(1, {"network": NETWORK, "expert": EXPERT}, DAY)


def test_a_click_on_the_money_shows_what_it_is_made_of(
    website: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    steps = """
      await until(isPlayed);
      choose(".clock select", "25");
      setTime(960);
      button("What came in").click();
      await until(() => one(".side"));
      const line = (name) =>
        [...document.querySelectorAll(".side button")].find((one) => one.textContent === name);
      line("Wages").click();
      await until(() => one(".part"));
      look();
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      await until(() => one(".side") === null);
      look();
    """

    opened, closed = visit(website, "?week=4&run=closest-deadline", steps, "--disable-3d-apis")

    assert opened["now"] == "Monday of week 6 24:00"
    assert closed["panel"] == []
    # All is over, so everything is what `bikefactory money` prints.
    printed = [
        _printed_money(capsys, "--week=4", "--pool=website", f"--rule={rule}")
        for rule in ("closest-deadline", "expert")
    ]
    profits = [money["Profit"] for money in printed]
    assert [row[1] for row in opened["rows"]] == profits
    panel = {row[0]: row[1:] for row in opened["panel"]}
    assert panel["Earned"] == profits
    for on_page, in_terminal in {
        "Bikes sold": "Sales",
        "Late orders": "Late orders",
        "Paint thrown away": "Paint thrown away",
        "Repair parts": "Repair parts",
        "Energy": "Energy",
    }.items():
        assert panel[on_page] == [money[in_terminal] for money in printed]
    # One line on the page for all that is about material, three in the terminal (D-065). Each of
    # the three is rounded to the dollar there.
    for shown, money in zip(panel["Materials"], printed, strict=True):
        # The terminal leaves out "Express material" if none was bought.
        of_it = ("Materials", "Express material", "Material left")
        total = sum(dollars(money.get(line, "$0")) for line in of_it)
        assert dollars(shown) == pytest.approx(total, abs=1)
    # What the wages are made of: 3 weeks with new orders, the days until the last bike is finished,
    # and the ends of jobs after a shift.
    # What the wages are made of: the weeks and the seasonal people. The two smallest parts stand in
    # one line: week 5, and the ends of jobs after a shift. In all, three lines of the terminal.
    parts = {row[0]: row[1] for row in opened["panel"] if row[2:] == [""] and row[0]}
    weeks = [f"Week {week}" for week in range(1, 5)]
    assert list(parts) == [*weeks, "Seasonal people", "2 others"]
    assert parts["Seasonal people"] == printed[0]["Seasonal people"]
    wages = dollars(panel["Wages"][0])
    of_wages = ("Wages", "Seasonal people", "Work after the shift")
    assert wages == pytest.approx(sum(dollars(printed[0][line]) for line in of_wages), abs=1)
    assert wages == pytest.approx(sum(map(dollars, parts.values())), abs=3)


def dollars(amount: str) -> int:
    return int(amount.replace("$", "").replace(",", ""))


def _printed_money(capsys: pytest.CaptureFixture[str], *asked: str) -> dict[str, str]:
    """Each line of the first table of `bikefactory money`: its name and the amount of the week."""
    assert main(["money", *asked, f"--factory={ROOT / FACTORY}"]) == 0
    table = capsys.readouterr().out.partition("what went out:\n")[2].partition("\n\n")[0]
    rows = [re.split(r"\s{2,}", line) for line in table.splitlines()]
    return {row[0]: row[1] for row in rows if len(row) > 1}


def test_an_order_is_one_line_that_opens_to_its_bikes(website: Path) -> None:
    steps = """
      await until(isPlayed);
      choose(".clock select", "0");
      setTime(60);
      one(".about").focus();
      for (const key of ["ArrowDown", "ArrowRight"]) {  // from the first saw to the new orders
        one(".about").dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
        await pause(0.2);
      }
      one(".about").click();
      await until(() => one(".orders"));
      look();
      [...document.querySelectorAll(".orders li")]
        .find((line) => !line.children[1].textContent.startsWith("1 "))
        .querySelector("button").click();
      await until(() => one(".orders") === null);
      look();
      one(".side li button").click();  // its first bike
      await until(() => one(".route"));
      look();
    """
    new_orders, one_order, one_bike = visit(
        website, "?week=1&run=expert", steps, "--disable-3d-apis"
    )

    run = Runs(load_factory(ROOT / FACTORY), "website").run(1)
    this = play(run, "expert")
    now = 60  # Monday at 09:00
    begun = {
        bike.id: next((visit.start for visit in journey), now + 1) <= now
        for bike, journey in zip(this.orders, this.journeys, strict=True)
    }
    orders = [
        (order.deadline, number, order)
        for number, order in enumerate(orders_in_a_row(run.days), start=1)
        if order.release <= now and not all(begun[bike] for bike in order.bikes)
    ]
    first = [(number, order) for _, number, order in sorted(orders, key=lambda one: one[0])[:12]]
    names = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    expected = []
    for number, order in first:
        day = order.deadline // MINUTES_PER_DAY
        what = f"{order.quantity} {order.colour} {order.model}{', rush' if order.rush else ''}"
        expected += [f"Order {number}", what, f"{names[day % 5]}, week {day // 5 + 1}"]
    shown = [line for line in new_orders["words"].splitlines() if line]
    begins = shown.index("Due first") + 1
    assert shown[begins : begins + len(expected)] == expected
    assert f"And {len(orders) - 12} orders that are due later." in shown

    number, order = next(it for it in first if it[1].quantity > 1)
    words = " ".join(one_order["words"].split())
    assert words.startswith(f"Order {number} ")
    assert f"{order.quantity} {order.colour} {order.model} bikes, due " in words
    bikes = [place for place, bike in enumerate(this.orders, start=1) if bike.id in order.bikes]
    assert re.findall(r"Bike (\d+)", words) == [str(place) for place in bikes]
    words = " ".join(one_bike["words"].split())
    assert f"It is one of the {order.quantity} bikes of order {number}." in words


def test_a_visitor_asks_why_a_saw_got_this_bike_and_reads_what_else_was_possible(
    website: Path,
) -> None:
    run = Runs(load_factory(ROOT / FACTORY), "website").run(1)
    this = play(run, "network")
    choice = next(
        event
        for event in this.simulation.log()
        if isinstance(event, JobEvent)
        and (event.what, event.trio.machine) == ("choice", "cut-1")
        and event.minute > 60
        and (event.options or 0) > 5
    )
    day, minute = divmod(choice.minute, MINUTES_PER_DAY)
    steps = f"""
      await until(isPlayed);
      choose(".clock select", "{day}");
      setTime({minute + 1});
      one(".about").focus();  // the first machine, Cut 1
      await pause(0.2);
      one(".about").click();
      await until(() => one(".why button"));
      one(".why button").click();
      await until(() => one(".because"));
      look();
      one(".why .how").click();
      await until(() => one("dialog.network[open] .seen"));
      const drawn = one("dialog.network");
      seen.push({{
        drawn: drawn.innerText,
        strongest: drawn.querySelector("details li").textContent,
        labels: [...drawn.querySelectorAll(".seen")].map((label) => label.textContent),
      }});
      drawn.querySelector("button").click(); // "Close"
      await until(() => !one("dialog.network"));
    """

    [asked, network] = visit(website, "?week=1", steps, "--disable-3d-apis")

    words = " ".join(asked["words"].split())
    bike = 1 + [bike.id for bike in this.orders].index(choice.trio.order)
    job = f"{choice.trio.worker} cuts the tubes of bike {bike} at Cut 1"
    assert f"{job}. Why? " in words
    assert re.search(r"Why\? (Because|No single thing decided it\.) .+\.", words)
    assert f"This job, and what else was possible {job} 100 " in words  # the first line of the list
    assert f"the worst of the {choice.options} that could start." in words
    assert "The expert rule would have picked " in words
    # The drawing is of that job, and the strongest of what it looked at can be read in it.
    assert f"{job}: the job that the network chose." in network["drawn"]
    assert network["strongest"] in network["labels"]


def test_a_click_on_a_red_machine_says_the_jam_that_bikefactory_run_names(
    website: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    file = f"--factory={ROOT / FACTORY}"
    assert main(["run", "--week=1", "--pool=website", "--rule=expert", file]) == 0
    printed = capsys.readouterr().out
    # The worst one, like "room at Paint  day 2 18:51  day 2 20:37  5h22  sand-3, sand-1 ..."
    worst = re.search(r"room at (\w+) +day (\d) (\S+) +day \2 \S+ +\S+ +([a-z]+)-(\d)", printed)
    assert worst is not None
    before, day, begins, step, number = worst.groups()
    factory = load_factory(ROOT / FACTORY)
    assert factory.map is not None
    [letter] = [sign for sign, name in factory.map.signs.items() if name == step.capitalize()]
    hour, minute = map(int, begins.split(":"))
    steps = f"""
      await until(() => page.dataset.near === "false");
      choose(".clock select", "{int(day) - 1}");
      // The first minute of that jam in which this machine is blocked.
      let minute = {(hour - 8) * 60 + minute};
      do {{
        setTime(minute++);
        await pause(0.05);
      }} while (!one('[data-of="{letter}{number}"].blocked'));
      await pause(0.5);
      click("{letter}{number}");
      await until(() => one(".side"));
      look();
      [...document.querySelectorAll(".side > .ask")].at(-1).click();
      await until(() => one(".bars"));
      look();
    """

    jam, whole_week = visit(website, "?week=1&view=3d&run=expert", steps)

    assert jam["words"].startswith(f"{step.capitalize()} {number}\n")
    assert f"no place for it before {before}." in jam["words"]
    assert f"Since {begins} " in jam["words"]
    # "- room at the next step: Paint 14h14, Sand 8h34, ..."
    rooms = re.search(r"room at the next step: (.+)", printed)
    assert rooms is not None
    words = " ".join(whole_week["words"].split())
    for room in rooms[1].split(", "):
        assert f"before {room}" in words


def test_without_3d_the_flat_factory_comes_with_the_same_numbers(website: Path) -> None:
    [seen] = visit(website, "?week=1", "await until(isPlayed); look();", "--disable-3d-apis")

    assert seen["picture"] == "flat"
    assert seen["rows"] == rows(1, {"network": NETWORK, "expert": EXPERT}, DAY)


def test_a_lost_3d_comes_back_at_the_same_moment_until_it_is_lost_again_and_again(
    website: Path,
) -> None:
    steps = """
      const lose = async () => {
        await until(() => page.dataset.near);  // it was drawn
        const lost = one(".stage canvas");
        lost.getContext("webgl2").getExtension("WEBGL_lose_context").loseContext();
        await until(() => !lost.isConnected);
      };
      await until(isPlayed);
      choose(".clock select", "3");
      button("What came in").click();
      await lose();
      await until(() => page.dataset.near);
      look();
      await lose();
      await lose();
      look();
      one(".why-flat button").click();
      await until(() => page.dataset.near);
      look();
    """

    back, lost, asked = visit(website, "?week=1&view=3d", steps)

    assert [seen["picture"] for seen in (back, lost, asked)] == [
        *("in-3d has-panel", "flat has-panel", "in-3d has-panel")
    ]
    assert back["now"] == lost["now"] == asked["now"] == "Thursday of week 1 15:45"


# To make a factory.
MAKER = """
      const buttons = () => [...document.querySelectorAll("button")];
      const named = (text) => buttons().find((one) => one.textContent.trim().startsWith(text));
      const press = async (text) => {
        await until(() => named(text) && !named(text).disabled);
        named(text).click();
        await pause(0.1);
      };
      const write = async (name, number) => {
        const field = one(`input[aria-label="${name}"]`);
        field.focus();
        field.value = number;
        field.blur();
        await pause(0.1);
      };
      const open = async (name, content) => {
        const files = new DataTransfer();
        files.items.add(new File([content], name));
        await until(() => one("input[type=file]"));
        one("input[type=file]").files = files.files;
        one("input[type=file]").dispatchEvent(new Event("change", { bubbles: true }));
        await until(() => one("[role=alert]") || !one("dialog[open]"));
      };
"""


def test_a_visitor_makes_a_factory_and_watches_it_play_as_in_python(
    website: Path, tmp_path: Path
) -> None:
    steps = (
        MAKER
        + """
      const mine = () => seen.push({ file: localStorage.getItem("my-factory"),
        wrong: [...document.querySelectorAll(".mistake")].map((one) => one.textContent),
        canWatch: !named("Watch a week").disabled, alert: one("[role=alert]")?.innerText });

      await until(isPlayed);
      await press("Create my factory");
      await press("An empty hall");
      await until(() => page.dataset.near);  // the 3D was drawn
      mine();
      // One machine goes to a square in the hall, and the others look for a place by themselves.
      for (const key of ["ArrowDown", "ArrowDown", "ArrowRight"]) {
        one(".about").dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
        await pause(0.1);
      }
      one(".about").click();
      await pause(0.1);
      await press("Paint");
      const steps = JSON.parse(localStorage.getItem("my-factory")).steps;
      for (const step of steps.filter((step) => step !== "Paint"))
        await write(`Machines for ${step}`, 3);
      await write("Bikes ordered a day", 120);
      await write("Evening, people who can do Paint", 2);
      mine();
      await press("New or open");
      await open("broken.json", "{ this is no factory");
      mine();
      await open("mine.json", localStorage.getItem("my-factory"));
      mine();
      await press("Watch a week");
      await until(() => one(".clock") && one(".about"));  // the hall can come after the clock
      look();
      choose(".clock select", "2");
      await pause(0.1);
      setTime(465);
      await until(() => one(".clock strong").textContent === "15:45");
      look();
    """
    )

    empty, made, refused, opened, begins, watched = visit(website, "?week=1&view=3d", steps)

    needed = ("Cut", "Bend", "Weld", "Sand", "Paint")
    assert [said.split(",")[0] for said in empty["wrong"][:5]] == [
        f"No machine does {step}" for step in needed
    ]
    assert (empty["canWatch"], made["wrong"], made["canWatch"]) == (False, [], True)
    assert "not opened" in refused["alert"]
    assert refused["file"] == made["file"] == opened["file"]  # it was kept, and nothing changed it

    (tmp_path / "my-factory.json").write_text(made["file"], "utf-8")
    factory = load_factory(tmp_path / "my-factory.json")
    steps_there = [machine.step for machine in factory.machines]
    assert (len(steps_there), steps_there.count("Paint"), factory.bikes_per_day) == (28, 1, 120)
    this = play(Runs(factory, "website").run(1), "expert")
    wednesday = 2 * MINUTES_PER_DAY
    now = wednesday + 7 * 60 + 45
    [counted] = numbers_at(this, [(wednesday, now)])
    today = [str(counted[what]) for what in ("finished", "late")]
    assert watched["rows"] == [[EXPERT, amount(money_at(this, now).total(), "$", 0), *today]]
    assert (begins["title"], begins["now"]) == ("My bike factory", "Monday of week 1 08:00")


TRAINER = """
      let saved;
      URL.createObjectURL = (file) => { saved = file; return ""; };
      HTMLAnchorElement.prototype.click = () => {};  // no window that asks where to save it
      const inTraining = (what) => one(`.train ${what}`);
      const inRound = () => Number(/\\d+/.exec(inTraining("small").textContent)?.[0] ?? 0);
      const rounds = async (more) => {
        const end = inRound() + more;
        await until(() => inRound() > end);  // so many are over since then
      };
      const isTested = () =>
        until(() => inTraining("small").textContent.startsWith("Stopped after"));
      const openTraining = async (content) => {
        const files = new DataTransfer();
        files.items.add(new File([content], "training.json"));
        inTraining("input[type=file]").files = files.files;
        inTraining("input[type=file]").dispatchEvent(new Event("change", { bubbles: true }));
        await pause(0.5);
      };
      const how = async () => {
        await press("Save this training");
        seen.push({ file: await saved.text(), short: inTraining("small").textContent,
          words: inTraining("").innerText, canGoOn: !!named("Go on") && !named("Go on").disabled });
      };
"""


@pytest.mark.long
def test_a_factory_is_trained_on_the_page_as_in_the_terminal_and_the_file_goes_on_in_both(
    website: Path, small_file: Path, tmp_path: Path
) -> None:
    small = load_factory(small_file)
    in_terminal = learn(small, begin(small, seed=1), cores=3)
    after_each = list(islice(in_terminal, 3))

    def trained_with(file: str) -> Training:
        """In the terminal, for as many rounds as the page has in this file."""
        rounds = len(json.loads(file)["generations"])
        after_each.extend(islice(in_terminal, max(rounds - len(after_each), 0)))
        return after_each[rounds - 1]

    of_another = begin(load_factory(ROOT / "data/factory.json"), seed=1)
    steps = (
        MAKER
        + TRAINER
        + f"""
      localStorage.setItem("my-factory", {json.dumps(small_file.read_text("utf-8"))});
      await until(isPlayed);
      (named("My factory") ?? named("Create my factory")).click();
      await until(() => inTraining(""));
      inTraining("").open = true;
      await until(() => named("Start"));
      await write("Cores", 2);
      await press("Start");
      await rounds(2);
      await press("Pause");
      await pause(0.5);  // whoever plays ends that game first
      await how();
      await pause(1);
      await how();
      await press("Go on");
      await rounds(1);
      await press("Stop");  // then comes the test
      await isTested();
      await how();
      await write("Bikes ordered a day", 7);
      await how();
      await press("Test it in this one");
      await isTested();
      await how();
      await press("Undo");
      await openTraining({json.dumps(of_another.model_dump_json())});
      await how();
      await openTraining({json.dumps(after_each[2].model_dump_json())});
      await isTested();
      await how();
      await press("Go on");
      await rounds(2);
      await press("Stop");
      await isTested();
      await how();
    """
    )

    paused, still, stopped, changed, tested, refused, from_file, gone_on = visit(
        website, "?view=flat", steps
    )

    def without_seconds(text: str) -> Any:
        file = json.loads(text)
        file["generations"] = [each | {"seconds": 0} for each in file["generations"]]
        return file

    [expert] = play_many(Runs(small, "tuning").started(JUDGING_WEEKS), [load_expert().rule])
    theirs = amount(100 * (average(expert).profit or 0), "$", 0).replace("-", "−")
    for seen in (paused, stopped, from_file, gone_on):
        in_python = trained_with(seen["file"])
        assert without_seconds(seen["file"]) == without_seconds(in_python.model_dump_json())
        best = max(each.profit for each in in_python.generations)
        its = amount(100 * best, "$", 0).replace("-", "−")
        assert f"earns {its} a week, with the expert rule {theirs}." in seen["words"]
    assert "on a break" in paused["short"]
    assert still["file"] == paused["file"]

    assert (stopped["canGoOn"], changed["canGoOn"], refused["canGoOn"]) == (True, False, True)
    assert "it learned in another factory" in changed["words"].lower()
    assert "it learned in another factory" in refused["words"].lower()
    assert refused["file"] == stopped["file"]  # what was there is still there

    # What the test says: on tuning runs that nobody has used before, as in the terminal.
    trained = trained_with(stopped["file"]).best_network
    more = json.loads(small_file.read_text("utf-8")) | {"bikes_per_day": 7}
    (tmp_path / "more.json").write_text(json.dumps(more), "utf-8")
    for seen, factory in ((stopped, small), (tested, load_factory(tmp_path / "more.json"))):
        gap = duel(factory, trained, load_expert().rule, UNSEEN_WEEKS[:100]).difference
        assert gap.verdict != "tie"
        numbers = [amount(100 * abs(n), "$", 0) for n in (gap.average, gap.margin)]
        said = f"earns {numbers[0]} (± {numbers[1]}) a week {'more' if gap.average > 0 else 'less'}"
        assert f"{said} than the expert rule." in seen["words"]
    assert "In your changed factory" in tested["words"]

    # And back in the terminal.
    (tmp_path / "page.json").write_text(gone_on["file"], "utf-8")
    opened = load_training(tmp_path / "page.json", begin(small, seed=1))
    further = next(learn(small, opened, cores=3)).model_dump_json()
    assert without_seconds(further) == without_seconds(trained_with(further).model_dump_json())


def as_written(profit: float, on_time: float, hours: float, changes: float) -> list[str]:
    """As the large view of a training has a week: money in whole dollars, halves rounded up."""
    whole = [math.floor(number + 0.5) for number in (100 * on_time, hours, changes)]
    money = amount(100 * profit, "$", 0).replace("−", "-")
    return [money, f"{whole[0]}%", f"{whole[1]} h", f"{whole[2]:,}"]


def a_round(one: Any) -> list[str]:
    """Of the file of a training."""
    return as_written(one.profit, one.on_time, one.hours_in_factory, one.colour_changes)


# My factory, with the training panel open and a saved training to choose.
TRAINING = (
    MAKER
    + TRAINER
    + """
      await until(isPlayed);
      (named("My factory") ?? named("Create my factory")).click();
      await until(() => inTraining(""));
      inTraining("").open = true;
      const view = () => one("dialog.watching");
      const slider = "dialog.watching input[type=range]";
"""
)


def test_the_large_view_of_a_training_has_the_numbers_of_its_file_for_the_chosen_round(
    website: Path, small_file: Path
) -> None:
    small = load_factory(small_file)
    *_, training = islice(evolve(small, begin_evolution(small, seed=1), cores=3), 3)
    file = training.model_dump_json()
    # As written before: of each round only what it earns.
    older = json.loads(file)
    older["generations"] = [
        {name: one[name] for name in ("profit", "seconds", "weights")}
        for one in older["generations"]
    ]
    steps = (
        f"""
      localStorage.setItem("my-factory", {json.dumps(small_file.read_text("utf-8"))});
      """
        + TRAINING
        + f"""
      await until(() => named("Open a saved one") && !named("Open a saved one").disabled);
      const note = () => seen.push({{ said: view().querySelector(".said").textContent,
        rows: rowsOf("dialog.watching"), words: view().innerText }});
      await openTraining({json.dumps(file)});
      await isTested();
      await press("See how it learns");
      note();
      await until(() => one(slider));  // once the curve has its size
      slide(slider, 0);
      await pause(0.2);
      note();
      view().querySelector("button").click();  // "Close"
      await pause(0.1);
      await openTraining({json.dumps(json.dumps(older))});
      await isTested();
      await press("See how it learns");
      note();
    """
    )

    last, first, without = visit(website, "?view=flat", steps)

    expert = average(
        play_many(Runs(small, "tuning").started(JUDGING_WEEKS), [load_expert().rule])[0]
    )
    assert expert.profit is not None

    theirs = as_written(
        expert.profit, expert.on_time, expert.hours_in_factory, expert.colour_changes
    )
    for seen, number in ((last, 3), (first, 1)):
        its = training.generations[number - 1]
        mine = a_round(its)
        assert [row[1] for row in seen["rows"]] == [f"Round {number}", *mine]
        assert [row[2] for row in seen["rows"]] == ["Expert rule", *theirs]
        rounds = "1 round" if number == 1 else f"{number} rounds"
        assert seen["said"].startswith(f"After {rounds} it delivers {mine[1]} on time")
        more = its.profit - expert.profit
        assert abs(more) > abs(expert.profit) / 100  # no tie here
        assert f"earns {'more' if more > 0 else 'less'} than the expert rule." in seen["said"]
    assert [row[1] for row in without["rows"]] == ["Round 3", last["rows"][1][1], "–", "–", "–"]
    assert "saved when only the money of a round was kept" in without["words"]


def test_a_boss_watches_the_chosen_round_run_his_factory_and_comes_back_to_it(
    website: Path, small_file: Path
) -> None:
    small = load_factory(small_file)
    *_, training = islice(learn(small, begin(small, seed=1), cores=3), 5)  # rounds 0 to 4
    steps = (
        f"""
      localStorage.setItem("my-factory", {json.dumps(small_file.read_text("utf-8"))});
      """
        + TRAINING
        + f"""
      await until(() => named("Open a saved one") && !named("Open a saved one").disabled);
      await openTraining({json.dumps(training.model_dump_json())});
      await isTested();
      await press("See how it learns");
      await until(() => one(slider));  // once the curve has its size
      slide(slider, 1);
      await press("Watch it run your factory, as after round 1");
      await until(() => one(".clock"));
      choose(".clock select", "2");
      await pause(0.1);
      setTime(465);
      await until(() => one(".clock strong").textContent === "15:45");
      seen.push({{ title: one("h1").textContent, rows: rowsOf("header tbody") }});
      await press("Back to the training");
      await until(() => view()?.open);
      seen.push({{ said: view().querySelector(".said").textContent }});
      view().querySelector("button").click();  // "Close"
      await pause(0.1);
      await write("Bikes ordered a day", 7);
      await press("See how it learns");
      seen.push({{ words: view().innerText, canWatch: !!named("Watch it run your factory") }});
    """
    )

    watched, back, changed = visit(website, "?view=flat", steps)

    run = Runs(small, "website").run(1)
    wednesday = 2 * MINUTES_PER_DAY
    now = wednesday + 7 * 60 + 45
    table = []
    for title, numbers in ((NETWORK, training.generations[1].numbers), (EXPERT, None)):
        this = play(run, "expert") if numbers is None else play(run, "network", Network(numbers))
        [counted] = numbers_at(this, [(wednesday, now)])
        earned = amount(money_at(this, now).total(), "$", 0)
        table.append([title, earned, str(counted["finished"]), str(counted["late"])])
    assert watched["rows"] == table
    assert watched["title"] == "My bike factory is run by a neural network after 1 round"
    assert back["said"].startswith("After 1 round it")
    assert not changed["canWatch"]
    assert "You have changed the factory since" in changed["words"]


def test_each_dot_is_what_one_candidate_earned_in_the_round_that_is_played(
    website: Path, small_file: Path
) -> None:
    small = load_factory(small_file)
    *_, training = islice(evolve(small, begin_evolution(small, seed=1), cores=3), 2)
    steps = (
        f"""
      localStorage.setItem("my-factory", {json.dumps(small_file.read_text("utf-8"))});
      """
        + TRAINING
        + f"""
      await until(() => named("Open a saved one") && !named("Open a saved one").disabled);
      await openTraining({json.dumps(training.model_dump_json())});
      await isTested();
      await press("See how it learns");
      let found;  // the first time that all of them are there, and in which round
      new MutationObserver(() => {{
        const all = [...document.querySelectorAll("dialog.watching .tried circle")];
        if (all.length === 60) found ??= {{ dots: all.map((one) => one.textContent),
          round: all[0].closest("svg").getAttribute("aria-label"), words: view().innerText }};
      }}).observe(document.body, {{ childList: true, subtree: true }});
      named("Go on").click();
      await until(() => found);
      seen.push(found);
    """
    )

    [seen] = visit(website, "?view=flat", steps)

    # The same round in Python: 60 candidates, 2 runs each. A quick computer may be past round 3.
    number = int(seen["round"].split()[-1])
    *_, training = [training, *islice(evolve(small, training, cores=3), number - 3)]
    file: Any = {"about": dict(training.about), "now": training.now.model_dump()}
    factory = small.model_dump(mode="json")
    with training_runs(small):  # the lock on the test runs
        games = bikefactory_core.Training(factory, list(JUDGING_WEEKS), file, number - 1).play(3)
    earned = [(one[0] + other[0]) / 2 for one, other in zip(games[::2], games[1::2], strict=True)]
    assert len(set(earned)) > 30  # they really differ
    theirs = [f"{as_written(profit, 0, 0, 0)[0]} a week" for profit in earned]
    assert sorted(dot.replace("−", "-") for dot in seen["dots"]) == sorted(theirs)
    assert "60 rivals" in seen["words"]


def test_the_last_training_of_each_kind_is_kept_and_compared_after_the_same_practice(
    website: Path, small_file: Path
) -> None:
    small = load_factory(small_file)
    *_, network = islice(learn(small, begin(small, seed=1), cores=3), 5)  # rounds 0 to 4
    *_, genetic = islice(evolve(small, begin_evolution(small, seed=1), cores=3), 2)
    files = [json.dumps(one.model_dump_json()) for one in (network, genetic)]
    steps = (
        f"""
      localStorage.setItem("my-factory", {json.dumps(small_file.read_text("utf-8"))});
      """
        + TRAINING
        + f"""
      if (!sessionStorage.getItem("again")) {{
        for (const file of [{", ".join(files)}]) {{
          await until(() => named("Open a saved one") && !named("Open a saved one").disabled);
          await openTraining(file);
          await isTested();
        }}
        await pause(1);  // until the browser has kept them
        sessionStorage.setItem("again", "yes");
        location.reload();
        await pause(60);
      }}
      await press("See how it learns");
      const note = () => seen.push({{ rows: rowsOf("dialog.watching"), words: view().innerText,
        curves: view().querySelectorAll("polyline.network, polyline.beside").length }});
      await until(() => one(slider));  // once the curve has its size
      note();
      slide(slider, 0);
      await pause(0.2);
      note();
    """
    )

    last, first = visit(website, "?view=flat", steps)

    # A round is 360 weeks of orders for both: 60 pairs of copies with 3 weeks, 60 rivals with 6.
    for seen, number in ((last, 2), (first, 1)):
        assert seen["curves"] == 2
        assert f"After {360 * number} weeks of practice each" in seen["words"]
        header, *rows = seen["rows"]
        assert header[1:] == ["Genetic algorithm", "Neural network", "Expert rule"]
        assert [row[1] for row in rows] == a_round(genetic.generations[number - 1])
        assert [row[2] for row in rows] == a_round(network.generations[number])


def test_a_page_from_before_an_update_loads_itself_again_but_only_once(
    website: Path, tmp_path: Path
) -> None:
    folder = tmp_path / "server" / website.name
    shutil.copytree(website, folder)
    [file] = folder.glob("assets/view-*.js")
    file.unlink()
    steps = """
      await until(() => one(".why-flat"));
      const [visit] = performance.getEntriesByType("navigation");
      if (visit.type !== "reload") complain("it did not get the new version");
      await pause(2);  // in a circle, it would never get to the end of this
      look();
    """

    [seen] = visit(folder, "?week=1&view=3d", steps, is_outdated=True)

    assert seen["picture"] == "flat"


def test_while_it_trains_the_newest_network_takes_over_and_an_earlier_one_plays_the_same_week(
    website: Path, small_file: Path, tmp_path: Path
) -> None:
    others = [load_expert(ROOT / "data/expert-rule.json")]
    room = Room(load_factory(small_file), tmp_path / "trainings", others, menu=tmp_path / "menu")
    with room_server(room, website) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        room.start({"name": "mine", "generations": 5000, "cores": 1})
        steps = """
          const generation = () => Number(one("h1").textContent.match(/^Generation (\\d+)/)?.[1]);
          await until(() => generation() >= 0);
          look();
          button("Play").click();
          const first = generation();
          await until(() => generation() > first && isPlayed());
          button("Pause").click();
          await until(() => button("Play"));
          look();
          slide(curve, 0);
          await until(() => generation() === 0 && isPlayed());
          look();
        """
        address = f"http://127.0.0.1:{server.server_port}/"
        try:
            first, newer, earlier = visit(website, "?view=flat", steps, room=address)
        finally:
            room.stop()
            server.shutdown()

    assert newer["title"] != first["title"]  # and nobody has asked for it
    # The first generation was counted next to the newer one. Now it is the one that plays: with the
    # same numbers, so it is the same week, at the same minute.
    assert newer["rows"][1][0] == earlier["rows"][0][0] == "Generation 0"
    assert earlier["now"] == newer["now"]
    assert earlier["rows"][0] == newer["rows"][1]
    assert earlier["title"].startswith("Generation 0 ")
    assert earlier["about"].startswith("It knows nothing yet: whatever it chooses is pure luck.")


def test_a_plan_made_by_clicking_plays_as_in_python(website: Path, tmp_path: Path) -> None:
    steps = (
        MAKER
        + """
      const pick = async (row, column) => {
        const at = () => one(".about").dataset.of.split(",").map(Number);
        const go = async (key) => {
          one(".about").dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
          await pause(0.05);
        };
        while (at()[0] !== row) await go(at()[0] < row ? "ArrowDown" : "ArrowUp");
        while (at()[1] !== column) await go(at()[1] < column ? "ArrowRight" : "ArrowLeft");
        one(".about").click();
        await pause(0.1);
      };
      const later = async (day, offer) => {
        await press(offer ? "Or buy one later" : "Later");
        if (offer) choose(".plan select", offer);
        await pause(0.1);
        choose("select[aria-label='On which day']", day);
        await pause(0.1);
      };
      const plan = () => seen.push({ file: localStorage.getItem("my-factory"),
        lines: [...document.querySelectorAll(".later li > span")].map((one) => one.innerText),
        why: one(".plan .mistake")?.textContent, canWatch: !named("Watch a week").disabled,
        wrong: [...document.querySelectorAll(".side .mistake")].map((one) => one.textContent),
        left: one(".later + .about")?.textContent });

      await until(isPlayed);
      await press("Create my factory");
      await press("Today’s factory");
      await until(() => one(".about"));
      await press("Use my prices");
      await write("Gear bench, price", "5,500");
      await pick(3, 7);
      await later(1, "Gear bench");
      await press("Buy");
      await pick(1, 8);
      await later(3);
      await press("Move");
      await pick(6, 7);
      await pick(3, 2);
      await later(9);
      await press("Sell");
      plan();
      await pick(3, 7);  // where the new machine will stand
      await later(12, "Decals table");
      await press("Buy");
      plan();
      await write("Money for machines", "5,000");
      plan();
      await press("Undo");
      plan();
      await press("Watch a week");
      await until(() => one(".clock") && one(".about"));
      choose(".clock select", "25");
      await pause(0.1);
      setTime(960);
      await until(() => one(".clock strong").textContent === "24:00");
      look();
    """
    )

    made, refused, poor, undone, watched = visit(website, "?week=1", steps, "--disable-3d-apis")

    assert made["lines"] == [
        *("Day 1: buy Gear bench, $5,500\nComes on day 11", "Day 3: move Weld 2"),
        "Day 9: sell Cut 3, $18,000",
    ]
    assert (made["left"], made["canWatch"]) == ("$62,500 is left for machines.", True)
    assert "stands at row 4, column 8" in refused["why"]
    assert refused["file"] == made["file"] == undone["file"]  # refused, or taken back
    assert "costs $5,500" in poor["wrong"][0]
    assert (poor["canWatch"], undone["canWatch"]) == (False, True)

    (tmp_path / "my-factory.json").write_text(made["file"], "utf-8")
    this = play(Runs(load_factory(tmp_path / "my-factory.json"), "website").run(1), "expert")
    the_end = 25 * MINUTES_PER_DAY + 960
    assert watched["now"] == "Monday of week 6 24:00"
    assert watched["rows"][0][:2] == [EXPERT, amount(money_at(this, the_end).total(), "$", 0)]


def test_a_visitor_opens_an_example_with_stock_and_reputation_and_clicks_on_both(
    website: Path, tmp_path: Path
) -> None:
    """Every other test of this file sees no word about them, because the factory has none."""
    example = json.loads((ROOT / "data/factory-with-stock.json").read_text("utf-8"))
    reputation = json.loads((ROOT / "data/factory-with-reputation.json").read_text("utf-8"))
    example |= {"reputation": reputation["reputation"]}
    content = json.dumps(example)
    steps = (
        f"const example = {json.dumps(content)};"
        + MAKER
        + """
      await until(isPlayed);
      await press("Create my factory");
      await open("factory-with-stock.json", example);
      await write("Bikes ordered a day", 420);  // more than the factory can build
      seen.push({ wrong: [...document.querySelectorAll(".mistake")].map((one) => one.textContent),
        canWatch: !named("Watch a week").disabled });
      await write("Warehouse, in m³", 420);
      await press("Watch a week");
      await until(() => one(".clock") && one(".about"));
      choose(".clock select", "22");
      await pause(0.1);
      setTime(465);
      await until(() => one(".clock strong").textContent === "15:45");
      button("What is there").click();
      await until(() => one(".stock"));
      look();
      button("What late orders").click();
      await until(() => one(".side .orders"));
      look();
      one(".side .orders .ask").click();
      await until(() => one(".side h2").textContent.startsWith("Order"));
      look();
    """
    )
    too_small, stock, late, order = visit(website, "?week=1", steps, "--disable-3d-apis")

    example["stock"]["warehouse_m3"] = 420
    example["bikes_per_day"] = 420
    (tmp_path / "opened.json").write_text(json.dumps(example), "utf-8")
    shutil.copy(ROOT / "data/factory.json", tmp_path / example["same_as"])
    factory = load_factory(tmp_path / "opened.json")
    enough = math.ceil(m3_when_full(factory))
    words = f"420 bikes a day need a warehouse of at least {enough} m³."
    assert too_small == {"wrong": [words], "canWatch": False}
    this = play(Runs(factory, "website").run(1), "expert")
    day = 22  # the first week after one with late bikes
    weeks = this.simulation.reputation()
    assert weeks and factory.stock
    assert stock["rows"] == [[EXPERT, *cells(this, day)]]
    assert "on its way" in stock["words"]
    assert f"Week {day // 5}\n\n{weeks[day // 5 - 1].late} late bikes: it fell" in late["words"]
    assert "due" in order["words"]  # and it says more about the order that was clicked


def test_a_visitor_opens_the_files_with_everything_which_only_say_what_is_different(
    website: Path,
) -> None:
    """Each builds on many other example files, and the second one on the first."""
    steps = MAKER + "await until(isPlayed); await press('Create my factory');"
    for name in ("mega-factory-with-everything.json", "factory-with-everything.json"):
        content = json.dumps((ROOT / "data" / name).read_text("utf-8"))
        steps += f"""
          await press("New or open");
          await open("{name}", {content});
          seen.push({{ alert: one("[role=alert]")?.innerText ?? null,
            wrong: [...document.querySelectorAll(".mistake")].map((one) => one.textContent),
            canWatch: !named("Watch a week").disabled }});
        """
    steps += """
      await press("Watch a week");
      await until(() => one(".clock") && one(".about"));
      choose(".clock select", "2");
      await pause(0.1);
      setTime(465);
      await until(() => one(".clock strong").textContent === "15:45");
      look();
    """

    mega, small, watched = visit(website, "?week=1", steps, "--disable-3d-apis")

    for opened in (mega, small):
        assert (opened["alert"], opened["wrong"], opened["canWatch"]) == (None, [], True)
    factory = load_factory(ROOT / "data/factory-with-everything.json")
    # A factory of one's own is run by the published expert rule, not by one tuned for it.
    published = method_called("expert").rule
    this = play(Runs(factory, "website").run(1), "expert", published)
    assert watched["rows"] == [[EXPERT, *cells(this, day=2)]]


def test_in_3d_the_warehouse_says_what_is_missing_and_a_click_on_it_tells_more(
    website: Path, tmp_path: Path
) -> None:
    content = (ROOT / "data/factory-with-stock.json").read_text("utf-8")
    steps = (
        f"const example = {json.dumps(content)};"
        + MAKER
        + """
      const title = () => one(".side h2")?.textContent;
      const missing = () => one('.broken[data-of="warehouse"]');
      await until(isPlayed);
      await press("Create my factory");
      await open("factory-with-stock.json", example);
      await press("Watch a week");
      await until(() => one(".clock") && one(".about") && page.dataset.near);
      choose(".clock select", "2");
      await pause(0.1);
      setTime(465);
      await pause(0.5);
      seen.push({ sign: missing()?.innerText });
      setTime(640);
      await until(missing);
      seen.push({ sign: missing().innerText });
      click("warehouse");
      await until(title);
      seen.push({ title: title() });
    """
    )
    before, then, panel = visit(website, "?week=1", steps)

    (tmp_path / "opened.json").write_text(content, "utf-8")
    shutil.copy(ROOT / "data/factory.json", tmp_path)
    this = play(Runs(load_factory(tmp_path / "opened.json"), "website").run(1), "expert")
    log = this.simulation.log()
    missing = [event for event in log if isinstance(event, MissingEvent)]
    assert 465 < missing[0].minute - 2 * MINUTES_PER_DAY < 640
    colour = missing[0].material.removeprefix("Paint ")
    assert (before, then) == ({}, {"sign": f"No {colour} paint"})
    assert panel == {"title": "The warehouse"}


# The mouse goes over the whole picture, and notes where each of its sentences was said.
EXPLORER = """
      const found = {};
      const mouse = (type, [x, y]) => one(".stage").dispatchEvent(
        new PointerEvent(type, { clientX: x, clientY: y, bubbles: true, pointerType: "mouse" }));
      async function explore(step) {
        const { prototype } = Element;  // a mouse that is made up is refused by these two
        prototype.setPointerCapture = prototype.releasePointerCapture = () => {};
        const { left, top, width, height } = one(".stage").getBoundingClientRect();
        for (let y = top; y < top + height; y += step) {
          for (let x = left; x < left + width; x += step) {
            // The page answers a press at once, a move only a moment later.
            mouse("pointerdown", [x, y]);
            await new Promise((goOn) => queueMicrotask(goOn));
            (found[one(".about").ariaLabel] ??= []).push([x, y]);
          }
        }
      }
"""


@pytest.mark.parametrize("view", ["3d", "flat"])
def test_a_click_on_a_person_finds_who_stands_there(website: Path, view: str) -> None:
    factory = load_factory(ROOT / FACTORY)
    this = play(Runs(factory, "website").run(1), "expert")
    at: dict[str, tuple[str, int]] = {}  # who is at which machine then, and since when
    for event in this.simulation.log():
        if isinstance(event, JobEvent) and event.minute <= START:
            if event.what == "start":
                at[event.trio.worker] = event.trio.machine, event.minute
            elif event.what in ("end", "pause"):
                at.pop(event.trio.worker, None)
    page = json.loads((ROOT / "web/src/files/factory.json").read_text("utf-8"))
    names = {
        machine.id: its["name"]
        for machine, its in zip(factory.machines, page["machines"], strict=True)
    }
    steps = (
        EXPLORER
        + """
      await until(isPlayed);
      await until(() => one(".stage canvas") && one(".about"));
      // A panel moves the picture out of its way. With one open from the start, nothing moves.
      one("button.money").click();
      await pause(1);
      await explore(8);
      seen.push({ found });
    """
    )

    [seen] = visit(website, f"?week=1&run=expert&view={view}", steps)

    found: dict[str, list[list[float]]] = seen["found"]
    middles = {}  # of each machine, where its own sentences were said
    for name in names.values():
        spots = [s for said, all in found.items() if re.match(rf"{name}\b", said) for s in all]
        middles[name] = [sum(axis) / len(spots) for axis in zip(*spots, strict=True)]
    clicks = {}  # for each who is at a machine: a point where the picture says so, next to it
    for worker, (machine, since) in at.items():
        said = f"{worker} works on {names[machine]}."
        assert said in found  # everybody can be found
        nearest = [
            spot
            for spot in found[said]
            if min(middles, key=lambda name: math.dist(spot, middles[name])) == names[machine]
        ]
        if since < START:  # who has only just begun is still on the way
            assert nearest, f"{worker} doesn't stand at {names[machine]}"
            clicks[worker] = nearest[len(nearest) // 2]
    assert len(clicks) > 5

    steps = (
        EXPLORER
        + f"""
      await until(isPlayed);
      await until(() => one(".stage canvas") && one(".about"));
      one("button.money").click();
      await pause(1);
      const {{ prototype }} = Element;
      prototype.setPointerCapture = prototype.releasePointerCapture = () => {{}};
      for (const spot of {json.dumps(list(clicks.values()))}) {{
        for (const type of ["pointermove", "pointerdown", "pointerup"]) mouse(type, spot);
        await pause(0.1);
        seen.push({{ title: one(".side h2").textContent }});
      }}
    """
    )

    clicked = visit(website, f"?week=1&run=expert&view={view}", steps)

    assert [each["title"] for each in clicked] == list(clicks)


def test_the_panel_of_a_person_says_what_the_terminal_says_and_closing_it_stops_the_work(
    website: Path, small_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mine = tmp_path / "mine.json"
    mine.write_text(small_file.read_text("utf-8"), "utf-8")
    factory = load_factory(mine)
    this = play(Runs(factory, "website").run(1), "expert")
    first = next(  # somebody cuts the first tubes
        event
        for event in this.simulation.log()
        if isinstance(event, JobEvent) and (event.what, event.trio.machine) == ("start", "cut")
    )
    day, minute = divmod(first.minute, MINUTES_PER_DAY)
    who = first.trio.worker
    steps = (
        MAKER
        + f"""
      const asked = [];  // what the workers of the browser were asked
      let ended = 0;  // and how many of them were sent home
      const {{ postMessage, terminate }} = Worker.prototype;
      Worker.prototype.postMessage = function (...all) {{
        asked.push(all[0][0]);
        postMessage.apply(this, all);
      }};
      Worker.prototype.terminate = function () {{
        ended++;
        terminate.call(this);
      }};
      localStorage.setItem("my-factory", {json.dumps(mine.read_text("utf-8"))});
      await until(isPlayed);
      (named("My factory") ?? named("Create my factory")).click();
      await press("Watch a week");
      await until(() => one(".clock") && one(".about"));
      choose(".clock select", "{day}");
      setTime({minute + 1});
      one(".about").focus();  // the first machine
      await pause(0.2);
      one(".about").click();  // for a keyboard or a finger: from there to who works on it
      await press("{who}");
      await until(() => named("What if {who} leaves?"));
      const title = one(".side h2").textContent;
      await press("What if {who} leaves?");
      await until(() => one(".person details"));
      const words = one(".side").innerText;

      const before = {{ ended, asked: asked.length }};
      named("What if {who} is ill").click();
      while (!asked.slice(before.asked).includes("playWithout")) await pause(0.001);
      button("Close").click();
      await pause(0.1);
      const closed = {{ asked: asked.length, ended: ended - before.ended }};
      await pause(2);
      seen.push({{ title, words, closed, later: asked.length,
        games: asked.slice(before.asked).filter((it) => it === "playWithout").length }});
    """
    )

    [seen] = visit(website, "?view=flat", steps)

    capsys.readouterr()
    assert main(["without", who, "--factory", str(mine), "--cores", "3"]) == 0
    terminal = " ".join(capsys.readouterr().out.split())
    page = " ".join(seen["words"].split())
    assert seen["title"] == who
    costs = re.search(rf"Each week without {who} costs \$[\d,]+ ± [\d,]+\.", terminal)
    longer = re.search(r"take [\d.]+ ± [\d.]+ working days longer, and .*? late\.", terminal)
    saves = re.search(r"That saves \$[\d,]+ ± [\d,]+ of it each week\.", terminal)
    lesson = re.search(r"somebody shows (\S+) the step (\S+) before that", terminal)
    assert costs and longer and saves and lesson
    assert costs[0] in page
    assert longer[0] in page
    assert saves[0] in page
    assert f"teach {lesson[1]} the step {lesson[2]} first" in page
    # Closed while it played: nobody is asked anything more, and every worker was sent home.
    assert seen["games"] < 64  # not even the first of the three rounds was over
    assert seen["closed"]["ended"] >= 1
    assert seen["later"] == seen["closed"]["asked"]
