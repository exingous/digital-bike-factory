"""A visitor breaks machines, sends people home and adds rush orders while the week runs, and reads
what that costs (E06-S07)."""

import json
import re
from pathlib import Path

import pytest
from test_web_page import ask_node
from test_website_visit import visit, website

from bikefactory.cli import main
from bikefactory.factory import load_factory
from bikefactory.website_files import FACTORY

__all__ = ["website"]  # the fixture of the visits

ROOT = Path(__file__).parents[1]

NAMES = ("neural network", "expert rule")

# Wednesday, 10:00. Each with the minute from which it holds.
MORNING = 2 * 24 * 60 + 2 * 60
BROKEN = [
    ("day 3 at 10:01: weld-1 has a large breakdown", MORNING + 1),
    ("day 3 at 10:02: weld-2 has a medium breakdown", MORNING + 2),
]
# As a visitor clicks them one after the other. Victor is the mechanic of the morning.
CLICKED = [*BROKEN, ("day 3 at 10:03: 10 more rush orders", MORNING + 3)]
CLICKED.append(("day 3 at 10:04: Victor goes home", MORNING + 4))
HOME = MORNING + 4
THURSDAY = 3 * 24 * 60

PLAY_BOTH = """
import * as page from "./src/simulator.ts";
const factory = JSON.parse(readFileSync("src/files/factory.json", "utf8"));
const methods = JSON.parse(readFileSync("src/files/methods.json", "utf8"));
const both = methods.filter(({ name }) => ["network", "expert"].includes(name));
for (const { rule, inSmall } of both) {
  const file = JSON.parse(readFileSync("src/files/factory-file.json", "utf8"));
  for (const changes of [undefined, { sentences: asked, file }]) {
    const { start } = page.openWeek(factory, 4, undefined, changes);
    console.log(JSON.stringify((await playWeek(start, { rule: inSmall?.rule ?? rule })).events));
  }
}
"""


@pytest.mark.usefixtures("browser_version")
def test_what_happened_before_a_change_stays_the_same_event_for_event() -> None:
    factory = load_factory(ROOT / FACTORY).model_dump(mode="json")
    name, worker = next(iter(factory["workers"])), 0  # the first one works in the morning
    said = [sentence for sentence, _ in CLICKED] + [f"day 3 at 10:04: {name} goes home"]

    logs = [json.loads(line) for line in ask_node(PLAY_BOTH, said)]

    ids = [machine["id"] for machine in factory["machines"]]
    welding = [ids.index("weld-1"), ids.index("weld-2")]
    for plain, changed in zip(logs[::2], logs[1::2], strict=True):
        until = CLICKED[0][1]
        past = [event for event in plain if event["minute"] < until]
        assert past == [event for event in changed if event["minute"] < until]
        for machine, (_, minute) in zip(welding, BROKEN, strict=True):
            of_it = [event for event in changed if event.get("machine") == machine]
            later = [event["what"] for event in of_it if event["minute"] >= minute]
            # It breaks then, and whoever runs the factory sends a mechanic.
            assert later.index("breakdown") < later.index("sent")
        # Rush orders are more bikes than the week had.
        assert _bikes(changed) > _bikes(plain)
        # Who goes home starts nothing more that day, and is back the next one.
        for who, place, what in (("worker", worker, "start"), ("mechanic", 0, "sent")):
            days = [
                [
                    event["minute"] // (24 * 60)
                    for event in log
                    if event.get(who) == place and event["what"] == what and event["minute"] >= HOME
                ]
                for log in (plain, changed)
            ]
            assert 2 in days[0] and 2 not in days[1] and max(days[1]) > 2, who


def _bikes(log: list[dict[str, object]]) -> int:
    return len({event["order"] for event in log if "order" in event})


BREAK_TWO = """
  const rows = () => rowsOf("header tbody");
  const size = (name) =>
    [...document.querySelectorAll(".break button")].find((it) => it.textContent.startsWith(name));
  // As with the keyboard: the arrow keys go from machine to machine, here along the first row.
  const open = async (sign) => {
    const chooser = one(".about");
    chooser.focus();
    for (let steps = 0; steps < 9 && chooser.dataset.of !== sign; steps++) {
      chooser.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
      await pause(0.1);
    }
    chooser.click();
  };
  const breakIt = async (sign, how) => {
    await open(sign);
    await until(() => one(".side .break:enabled"));
    size(how).click();
    await until(() => one(".side .outcome .lead"));
  };
  await until(() => isPlayed() && page.dataset.near === "false");
  choose(".clock select", "2");
  setTime(120);
  await pause(0.5);
  look();
  await breakIt("W1", "large");
  await breakIt("W2", "medium");
  const named = (text) => [...document.querySelectorAll("button")].find((it) =>
    it.textContent.startsWith(text));
  const listed = () => document.querySelectorAll(".changed li").length;
  named("Changes (2)").click();
  await until(() => one(".happens:enabled"));
  named("Add them").click();
  await until(() => listed() === 3 && one(".happens:enabled") && one(".side .outcome table"));
  named("For today").click();
  await until(() => listed() === 4 && one(".side .outcome table"));
  setTime(120);
  await pause(0.5);
  look();
  button("Take it away").click();
  await until(() => listed() === 3 && one(".side .outcome table"));
  named("Take all away").click();
  await until(() => listed() === 0 && isPlayed());
  await pause(0.5);
  look();
"""


def test_a_visitor_changes_the_week_reads_the_money_of_python_and_takes_it_all_back(
    website: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before, broken, again = visit(website, "?week=4&view=3d", BREAK_TWO)

    # At 10:00 nothing has happened yet, and without the changes it is the first week again.
    assert broken["rows"] == before["rows"] == again["rows"]
    options = [word for said, _ in CLICKED for word in ("--change", said)]
    assert main(["whatif", "--week=4", *options, f"--factory={ROOT / FACTORY}"]) == 0
    printed = capsys.readouterr().out
    in_python = {
        row[0]: row[1:]
        for row in (re.split(r"\s{2,}", line.strip()) for line in printed.splitlines())
        if row[0] in NAMES
    }
    for words in ("Weld 1 has a large", "Weld 2 has a medium", "10 more rush", "Victor goes home"):
        assert words in broken["words"]
    money = [row[1:] for row in broken["panel"] if row[0] == "Money earned"]
    late = [row[1:] for row in broken["panel"] if row[0] == "Late bikes"]
    for name, one_money, one_late in zip(NAMES, money, late, strict=True):
        assert in_python[name] == one_money + one_late
