"""A boss types in an order while the week runs, and reads when it is ready and what it changes (E18-S07)."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from test_web_page import ask_node
from test_website_visit import visit, website

from bikefactory.cli import main

__all__ = ["website"]  # the fixture of the visits

ROOT = Path(__file__).parents[1]

# Wednesday of week 1, 10:00.
MINUTE = 2 * 24 * 60 + 2 * 60
ORDERS = [
    "day 3 at 10:00: an order for 8 City bikes in red, due day 13",
    "day 3 at 10:00: a rush order for 1 E-Cargo bike in blue, due day 4",
]

PLAY_BOTH = """
import * as page from "./src/simulator.ts";
const factory = JSON.parse(readFileSync("src/files/factory.json", "utf8"));
const file = JSON.parse(readFileSync("../data/factory.json", "utf8"));
const [expert] = JSON.parse(readFileSync("src/files/methods.json", "utf8"))
  .filter(({ name }) => name === "expert");
const runs = [];
for (const changes of [undefined, { sentences: asked, file }]) {
  const { start, week } = page.openWeek(factory, 4, undefined, changes);
  runs.push({ week, ...(await playWeek(start, expert)) });
}
const [without, changed] = runs;
const books = changed.moneyUntil(1e9);
console.log(JSON.stringify({
  without: { orders: without.week.orders, events: without.events, profit: without.profit },
  changed: { orders: changed.week.orders, events: changed.events, profit: changed.profit },
  effect: changed.run.changedSince(without.run),
  sales: books.filter(({ reason }) => reason === "sale"),
}));
"""


TYPE_AN_ORDER = """
  const named = (text) => [...document.querySelectorAll("button")].find((it) =>
    it.textContent.startsWith(text));
  const field = (name) => [...document.querySelectorAll(".new-order label")].find((it) =>
    it.textContent === name).control;
  const pick = (name, value) => {
    field(name).value = value;
    field(name).dispatchEvent(new Event("change", { bubbles: true }));
  };
  await until(() => isPlayed() && page.dataset.near === "false");
  choose(".clock select", "2");
  setTime(120);
  named("Orders").click();
  await until(() => one(".new-order fieldset:enabled"));
  pick("Colour", "red");
  pick("Due", "13");
  named("Add the order").click();
  await until(() => one(".side .answer"));
  look();
  named("Follow order").click();
  await until(() => one(".side h2").textContent.startsWith("Order "));
  look();
  named("Orders").click();
  await until(() => one(".new-order fieldset:enabled"));
  const table = new DataTransfer();
  const lines = "Model,Colour,Bikes,Due,Rush\\nKids,blue,3,5,yes\\nRoad,green,2,12,no\\n";
  table.items.add(new File([lines], "new-orders.csv"));
  const input = one(".new-order input[type=file]");
  input.files = table.files;
  input.dispatchEvent(new Event("change", { bubbles: true }));
  await until(() => document.querySelectorAll(".answer li").length === 2);
  look();
"""


def test_a_typed_order_is_answered_with_the_money_of_python_and_can_be_followed(
    website: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    typed, followed, table = visit(website, "?week=4&view=3d", TYPE_AN_ORDER)

    said = "day 3 at 10:01: an order for 8 City bikes in red, due day 13"
    factory = f"--factory={ROOT / 'data/factory.json'}"
    assert main(["whatif", "--week=4", "--change", said, factory]) == 0
    lines = capsys.readouterr().out.splitlines()
    [row] = [line for line in lines if line.strip().startswith("neural network")][:1]
    without, with_it = (_dollars(cell) for cell in re.split(r"\s{2,}", row.strip())[1:3])
    assert re.search("(Ready|Not ready)", typed["words"])
    [(amount, direction)] = re.findall(r"earns \$([\d,]+) (more|less)", typed["words"])
    on_page = _dollars(amount) * (1 if direction == "more" else -1)
    assert abs(on_page - (with_it - without)) <= 1  # each side is rounded to whole dollars
    assert "8 City bikes, red" in followed["words"] or "City" in followed["words"]
    assert table["words"].count("Follow order") == 2


def _dollars(words: str) -> int:
    return int(words.replace("$", "").replace(",", ""))


@pytest.mark.usefixtures("browser_version")
def test_the_answer_to_a_new_order_is_the_difference_of_the_week_with_and_without_it() -> None:
    said = [sentence.replace("E-Cargo", "Cargo") for sentence in ORDERS]

    [line] = ask_node(PLAY_BOTH, said)
    answer = json.loads(line)
    without, changed, effect = answer["without"], answer["changed"], answer["effect"]

    # The two orders come on top, the last ones of the week, and nothing before them is different.
    assert changed["orders"][:-2] == without["orders"]
    eight, one = changed["orders"][-2:]
    assert (eight["quantity"], eight["rush"], one["quantity"], one["rush"]) == (8, False, 1, True)
    assert eight["release"] == one["release"] == MINUTE
    past = [event for event in without["events"] if event["minute"] < MINUTE]
    assert past == [event for event in changed["events"] if event["minute"] < MINUTE]
    # A bike is done when its last job ends: read in the log, a second way.
    before, after = _done(without), _done(changed)
    added = range(len(before), len(before) + 9)
    assert effect["done"] == [after[bike] for bike in added]
    later = [bike for bike in before if _day(after.get(bike)) > _day(before[bike])]
    sooner = [bike for bike in after if bike in before and _day(after[bike]) < _day(before[bike])]
    assert (effect["later"], effect["sooner"]) == (len(later), len(sooner))
    assert effect["money"] == pytest.approx(changed["profit"] - without["profit"])
    assert effect["paid"] == sum(sale["cents"] for sale in answer["sales"] if sale["order"] in added)


def _done(run: dict[str, Any]) -> dict[int, int]:
    """Of each bike that was finished, the minute when the job of its last step ended."""
    bikes = sum(order["quantity"] for order in run["orders"])
    models = [order["model"] for order in run["orders"] for _ in range(order["quantity"])]
    factory = json.loads((ROOT / "web/src/files/factory.json").read_text("utf-8"))
    base = factory["numbers"]["base_minutes"]
    last = [max(step for step, minutes in enumerate(base[model]) if minutes) for model in models]
    ends = {}
    for event in run["events"]:
        if event["what"] == "end" and event["step"] == last[event["order"]]:
            ends[event["order"]] = event["minute"]
    assert len(ends) <= bikes
    return ends


def _day(minute: int | None) -> float:
    return float("inf") if minute is None else minute // (24 * 60)
