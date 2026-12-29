"""A visitor breaks machines while the week runs, and reads what that costs (E06-S07)."""

import json
import re
from pathlib import Path

import pytest
from test_web_page import ask_node
from test_website_visit import visit, website

from bikefactory.cli import main

__all__ = ["website"]  # the fixture of the visits

ROOT = Path(__file__).parents[1]

NAMES = ("neural network", "expert rule")

# Wednesday, 10:00. Each with the minute from which it holds.
MORNING = 2 * 24 * 60 + 2 * 60
BROKEN = [
    ("day 3 at 10:01: weld-1 has a large breakdown", MORNING + 1),
    ("day 3 at 10:02: weld-2 has a medium breakdown", MORNING + 2),
]

PLAY_BOTH = """
import * as page from "./src/simulator.ts";
const factory = JSON.parse(readFileSync("src/files/factory.json", "utf8"));
const methods = JSON.parse(readFileSync("src/files/methods.json", "utf8"));
for (const { rule } of methods.filter(({ name }) => ["network", "expert"].includes(name))) {
  const file = JSON.parse(readFileSync("../data/factory.json", "utf8"));
  for (const changes of [undefined, { sentences: asked, file }]) {
    const { start } = page.openWeek(factory, 4, undefined, changes);
    console.log(JSON.stringify((await playWeek(start, { rule })).events));
  }
}
"""


@pytest.mark.usefixtures("browser_version")
def test_what_happened_before_a_machine_is_broken_stays_the_same_event_for_event() -> None:
    logs = [json.loads(line) for line in ask_node(PLAY_BOTH, [said for said, _ in BROKEN])]

    factory = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    ids = [machine["id"] for machine in factory["machines"]]
    welding = [ids.index("weld-1"), ids.index("weld-2")]
    for plain, broken in zip(logs[::2], logs[1::2], strict=True):
        until = BROKEN[0][1]
        past = [event for event in plain if event["minute"] < until]
        assert past == [event for event in broken if event["minute"] < until]
        assert plain != broken
        for machine, (_, minute) in zip(welding, BROKEN, strict=True):
            of_it = [event for event in broken if event.get("machine") == machine]
            later = [event["what"] for event in of_it if event["minute"] >= minute]
            # It breaks then, and whoever runs the factory sends a mechanic.
            assert later.index("breakdown") < later.index("sent")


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
  [...document.querySelectorAll("footer button")].find((it) =>
    it.textContent.startsWith("Changes (2)")).click();
  await until(() => one(".side .changed") && one(".side .outcome table"));
  setTime(120);
  await pause(0.5);
  look();
  for (let left = 2; left > 0; left--) {
    button("Take it away").click();
    await until(() => isPlayed() && document.querySelectorAll(".changed li").length === left - 1);
  }
  await pause(0.5);
  look();
"""


def test_a_visitor_breaks_two_machines_reads_the_money_of_python_and_takes_them_away(
    website: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before, broken, again = visit(website, "?week=4&view=3d", BREAK_TWO)

    # At 10:00 nothing has happened yet, and without the changes it is the first week again.
    assert broken["rows"] == before["rows"] == again["rows"]
    options = [word for said, _ in BROKEN for word in ("--change", said)]
    assert main(["whatif", "--week=4", *options, f"--factory={ROOT / 'data/factory.json'}"]) == 0
    printed = capsys.readouterr().out
    in_python = {
        row[0]: row[1:]
        for row in (re.split(r"\s{2,}", line.strip()) for line in printed.splitlines())
        if row[0] in NAMES
    }
    assert "Weld 1 has a large" in broken["words"] and "Weld 2 has a medium" in broken["words"]
    money = [row[1:] for row in broken["panel"] if row[0] == "Money earned"]
    late = [row[1:] for row in broken["panel"] if row[0] == "Late bikes"]
    for name, one_money, one_late in zip(NAMES, money, late, strict=True):
        assert in_python[name] == one_money + one_late
