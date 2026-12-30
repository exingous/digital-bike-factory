"""While the week runs, a boss looks through the orders, and reads for each person what they do."""

import json
import re
from itertools import islice
from pathlib import Path

import pytest
from test_website_visit import MAKER, visit, website
from what_happened import play

from bikefactory.factory import load_factory
from bikefactory.learning import begin, learn
from bikefactory.orders import MINUTES_PER_DAY, Order
from bikefactory.runs import Runs
from bikefactory.simulator import JobEvent
from bikefactory.website_files import FACTORY

__all__ = ["website"]  # the fixture of the visits

ROOT = Path(__file__).parents[1]
# Wednesday of week 1, 10:00.
NOW = 2 * MINUTES_PER_DAY + 2 * 60

LOOK_THROUGH = """
  await until(() => isPlayed() && page.dataset.near === "false");
  choose(WHO, "expert");
  await until(isPlayed);
  choose(".clock select", "2");
  setTime(120);
  await until(() => one(".clock strong").textContent === "10:00");
  const named = (text) => [...document.querySelectorAll("button")].find((it) =>
    it.textContent.trim().startsWith(text));
  const texts = (name) => [...document.querySelectorAll(name)].map((it) => it.innerText);
  named("Orders").click();
  await until(() => one(".now-orders li"));
  seen.push({ states: [...document.querySelectorAll(".now-orders .choice label")].map((it) =>
    it.textContent) });
  [...document.querySelectorAll(".now-orders .choice input")][2].click();  // those in work
  await pause(0.1);
  one(".now-orders li button").click();
  await until(() => one(".side h2").textContent.startsWith("Order "));
  seen.push({ order: one(".side h2").textContent, about: one(".side .lead").textContent });
  named("People").click();
  await until(() => one(".people li"));
  seen.push({ shifts: [...document.querySelectorAll(".people details")].map((shift) => ({
    isOpen: shift.open,
    people: [...shift.querySelectorAll("li")].map((it) =>
      [it.querySelector("strong").textContent,
        ...[...it.querySelectorAll("small")].map((line) => line.textContent)]),
  })) });
"""


def test_the_orders_and_the_people_of_the_page_are_those_of_that_minute_and_tell_no_future(
    website: Path,
) -> None:
    factory = load_factory(ROOT / FACTORY)
    this = play(Runs(factory, "website").run(4), "expert")
    log = this.simulation.log()
    out = {bike for bike, end in this.simulation.finished().items() if end and end <= NOW}
    started = {
        event.trio.order
        for event in log
        if isinstance(event, JobEvent) and event.what == "start" and event.minute <= NOW
    }

    orders: dict[str, list[Order]] = {}  # of each customer: its bikes
    for bike in this.orders:
        orders.setdefault(bike.id.rpartition("-")[0] or bike.id, []).append(bike)
    counted = dict.fromkeys(["All", "Late", "In work", "Not started", "Done"], 0)
    for bikes in orders.values():
        if bikes[0].release > NOW:
            continue
        if all(bike.id in out for bike in bikes):
            state = "Done"
        elif bikes[0].deadline < NOW:
            state = "Late"
        else:
            state = "In work" if any(b.id in started for b in bikes) else "Not started"
        counted[state] += 1
        counted["All"] += 1

    states, order, people = visit(website, "?week=4&view=3d", LOOK_THROUGH)

    assert states["states"] == [f"{name} {number}" for name, number in counted.items()]
    assert order["order"].startswith("Order ")
    assert "in work" in order["about"]

    # Who is on a job at 10:00, from the log: at which machine, and with which bike.
    number = {bike.id: n for n, bike in enumerate(this.orders, 1)}
    on_job: dict[str, tuple[str, int]] = {}
    for event in log:
        if isinstance(event, JobEvent) and event.minute <= NOW:
            if event.what == "start":
                on_job[event.trio.worker] = (event.trio.machine, number[event.trio.order])
            elif event.what in ("end", "pause"):
                on_job.pop(event.trio.worker, None)
    names: dict[str, str] = {}
    for step in factory.steps:
        ids = [machine.id for machine in factory.machines if machine.step == step]
        names |= {one: f"{step} {place}" for place, one in enumerate(ids, 1)}
    lines = {name: (now, then) for shift in people["shifts"] for name, now, then in shift["people"]}
    for shift, shown in zip(("Morning", "Evening"), people["shifts"], strict=True):
        workers = [n for n, person in factory.workers.items() if person.shift == shift]
        mechanics = [n for n, person in factory.mechanics.items() if person.shift == shift]
        assert [person[0] for person in shown["people"]] == [*workers, *mechanics]
        assert shown["isOpen"] == (shift == "Morning")
    for worker, (machine, at_work_on) in on_job.items():
        assert lines[worker][0].startswith(f"Works on bike {at_work_on} at {names[machine]}, ")
    wednesday = NOW // MINUTES_PER_DAY + 1
    ill = {it.worker for it in this.run.illnesses if 0 <= wednesday - it.first_day < it.days}
    assert ill - set(on_job)  # or nobody would be away
    for worker, person in factory.workers.items():
        now, then = lines[worker]
        if person.shift == "Morning" and worker not in on_job:
            expected = f"{worker} is ill today" if worker in ill else "Free"
            assert now.startswith(expected), worker
        # What comes next is decided when somebody is free: no machine and no bike is ever named.
        assert not re.search(r"bike \d|" + "|".join(factory.steps), then)


@pytest.mark.usefixtures("browser_version")
def test_who_learned_in_my_factory_runs_it_beside_the_expert_rule_until_it_is_changed(
    website: Path,
) -> None:
    # The factory of "Create my factory" as it begins: today's, with money and machines to buy.
    today = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    offers = json.loads((ROOT / "data/factory-with-machines-to-buy.json").read_text("utf-8"))
    today |= {name: offers[name] for name in ("money_to_invest", "machines_to_buy")}
    (website.parent / "mine.json").write_text(json.dumps(today), "utf-8")
    factory = load_factory(website.parent / "mine.json")
    # One round of learning, far too short to be good.
    *_, learned = islice(learn(factory, begin(factory, seed=1), judging_weeks=[1]), 2)
    keep = f"""
      await new Promise((done) => {{
        const opening = indexedDB.open("my-training");
        opening.onupgradeneeded = () => opening.result.createObjectStore("my-training");
        opening.onsuccess = () => {{
          const all = opening.result.transaction("my-training", "readwrite");
          const store = all.objectStore("my-training");
          store.put({{ learned: {learned.model_dump_json()} }}, "neural network");
          store.put("neural network", "last");
          all.oncomplete = () => {{ opening.result.close(); done(); }};
        }};
      }});
    """
    steps = (
        MAKER
        + keep
        + """
      const who = () => seen.push({ runs: one(WHO)?.selectedOptions[0].text,
        about: one("header p").textContent, rows: rowsOf("header tbody").map((row) => row[0]) });
      const watch = async () => {
        await press("Watch a week");
        await until(() => one(".clock") && isPlayed() && one("header tbody"));
      };
      await until(isPlayed);
      await press("Create my factory");
      await press("Today");
      await watch();
      who();
      choose(WHO, "expert");
      await until(isPlayed);
      who();
      await press("Change my factory");
      await press("Today");  // nothing was changed, so it asks again with what one begins
      await write("Bikes ordered a day", 120);
      await watch();
      who();
      indexedDB.deleteDatabase("my-training");
      localStorage.clear();
    """
    )

    learner, expert, changed = visit(website, "?week=1", steps)

    assert (learner["runs"], learner["rows"]) == (
        "a neural network",
        ["Neural network", "Expert rule"],
    )
    assert (expert["runs"], expert["rows"]) == (
        "the expert rule",
        ["Expert rule", "Neural network"],
    )
    assert (changed.get("runs"), changed["rows"]) == (None, ["Expert rule"])
