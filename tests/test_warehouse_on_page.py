"""What the page says about the warehouse (D-065) and the reputation (D-066)."""

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from test_kinds_of_parts import changed
from test_money import a_day, one_worker
from test_stock import FRAMES
from test_web_page import ask_node, for_page

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY, Day, bikes_in_a_row, bikes_of, orders_in_a_row
from bikefactory.rules import method_called, rule_for_rust
from bikefactory.runs import Run, Runs
from bikefactory.simulator import DeliveryEvent, MissingEvent, UsedEvent
from bikefactory.stock import kinds
from bikefactory.website_files import factory_for_page

ROOT = Path(__file__).parents[1]
WITH_STOCK = load_factory(ROOT / "data/factory-with-stock.json")

ASK_ABOUT_STOCK = """
import { inDays, daysOf, fullOf, linesOf, roomOf, trouble } from "./src/stock.ts";

const { week, numbers, minutes, materials } = asked;
const run = await playWeek(openWeek({ numbers }, week), { rule: "closest-deadline" });
for (const minute of minutes) {
  const now = run.warehouseAt(minute);
  const { short, rest } = linesOf({ materials }, now);
  const said = ({ name, bikes, first }) => [name, Math.round(bikes), inDays(daysOf(first))];
  console.log(JSON.stringify({
    full: fullOf(now),
    room: roomOf(now),
    short: short.map((line) => [...said(line), trouble(line.first)]),
    rest: rest.map(said),
    shelves: now.shelves,
    byExpress: now.byExpress,
  }));
}
"""


def at(day: int, minute: int = 0) -> int:
    return (day - 1) * MINUTES_PER_DAY + minute


@pytest.mark.usefixtures("browser_version")
def test_the_warehouse_agrees_with_an_example_worked_out_by_hand() -> None:
    """Ana builds a bike in an hour, from one frame. A usual day needs one, the warehouse holds 3
    and is full at first. 3 bikes are ordered on day 1, one on day 2 and two on day 3.

    Day 1 uses all 3. On day 2 two are bought by express for the next day, $450 and 30% more each,
    and a third one that comes on day 6. On day 3 the two frames are used at 08:00 and 09:00, and
    the last bike waits. On day 4 two more are bought by express, and on day 5 it is built."""
    content = json.loads(one_worker(60).model_dump_json())
    content |= {"bikes_per_day": 1, "breakdowns": {}, "stock": FRAMES}
    content["money"]["repair_parts"] = {}
    factory = Factory.model_validate(content)
    bike = {"model": "City", "deadline": "24:00"}
    days = tuple(
        Day.model_validate(a_day(*[bike] * bikes), context={"factory": factory})
        for bikes in (3, 1, 2, 0, 0, 0)
    )
    exactly = {bike.id: {"Paint": 100} for bike in bikes_in_a_row(days)}
    minutes = [at(1, 30), at(2, 60), at(3, 30), at(3, 90), at(5, 90)]
    asked = {"minutes": minutes, "materials": [{"name": "Frames", "colour": None}]}
    run = Run(factory, days, exactly, ())
    first, waits, soon, waits_again, last = map(
        json.loads, ask_node(ASK_ABOUT_STOCK, for_page(run) | asked)
    )

    # How long: what was used in the last 5 working days, and one a day before the run. After half
    # an hour of 16, that is 1 frame and 4.97 more, so 1.19 a day.
    assert (first["full"], first["short"], first["rest"]) == (
        "67%",
        [],
        [["Frames", 2, "1.7 days"]],
    )
    assert (waits["full"], waits["rest"]) == ("0%", [])
    # Three frames of 0.4 m3 are on their way, so there is no place for another one.
    assert waits["room"] == pytest.approx({"there": 0, "coming": 1.2, "free": 0})
    assert waits["short"] == [["Frames", 0, "0 days", "1 bike waits for it."]]
    [shelf] = waits["shelves"]
    assert [(it["arrives"], round(it["bikes"]), it["paid"]) for it in shelf["coming"]] == [
        (at(3), 2, 1_170_00),
        (at(6), 1, 450_00),
    ]
    # 4 frames were used, and 2.97 before the run. One is there, and two bikes need one.
    early = "Used up before more is there, if things go on like this."
    assert soon["short"] == [["Frames", 1, "0.7 days", early]]
    assert waits_again["short"][0][3] == "1 bike waits for it."
    assert (last["short"], last["rest"][0][:2]) == ([], ["Frames", 1])  # no order needs it any more
    express = [(it["minute"], round(it["bikes"]), it["more"]) for it in last["byExpress"]]
    assert express == [(at(2), 2, 270_00), (at(4), 2, 270_00)]


@pytest.mark.usefixtures("browser_version")
def test_every_material_of_the_large_factory_is_there_as_pythons_log_says() -> None:
    run = Runs(WITH_STOCK, "website").run(1)
    played = run.start()
    played.play("closest-deadline")
    all_kinds = kinds(WITH_STOCK)
    minutes = [at(day, minute) for day in (1, 2, 4, 9, 16) for minute in (0, 200, 700)]
    names = [{"name": "Paint" if it.colour else it.name, "colour": it.colour} for it in all_kinds]
    answers = ask_node(ASK_ABOUT_STOCK, for_page(run) | {"minutes": minutes, "materials": names})
    pages = list(map(json.loads, answers))
    for now, page in zip(minutes, pages, strict=True):
        there, coming = Counter[str](), Counter[tuple[str, int]]()
        for event in played.log():
            if event.minute > now:
                break
            if isinstance(event, UsedEvent):
                there[event.material] -= event.amount
            if isinstance(event, DeliveryEvent) and event.what == "bought":
                one = event.delivery
                if one.arrives > now:
                    coming[one.material, one.arrives] += one.amount
                else:
                    there[one.material] += one.amount
        for kind, shelf in zip(all_kinds, page["shelves"], strict=True):
            assert shelf["m3"] == pytest.approx(there[kind.name] * kind.m3_for_1, abs=1e-5)
            by_day = Counter[int]()
            for one in shelf["coming"]:
                by_day[one["arrives"]] += one["m3"]
            expected = {
                day: amount * kind.m3_for_1
                for (name, day), amount in coming.items()
                if name == kind.name
            }
            assert by_day == pytest.approx(expected, abs=1e-5)

    # It begins with what the factory file buys for, less the first jobs. The five colours of paint
    # are one line while none of them is short.
    assert WITH_STOCK.stock
    begins = {name: about.buy_for_days for name, about in WITH_STOCK.stock.materials.items()}
    lasts = {name: float(days.split()[0]) for name, _, days in pages[0]["rest"]}
    assert lasts == pytest.approx({"Paint, 5 colours": begins.pop("Paint"), **begins}, abs=0.15)


ASK_ABOUT_MACHINES = """
import { floorAt } from "./src/day.ts";
import { movesOf } from "./src/moves.ts";
import { sentence } from "./src/words.ts";

const { week, numbers, rule, minutes, materials } = asked;
const file = JSON.parse(readFileSync("src/files/factory.json", "utf8"));
const factory = { ...file, numbers, materials };
const start = openWeek(factory, week);
const run = await playWeek(start, { rule });
const moves = movesOf(factory, week, run, waysOf(start));
for (const minute of minutes) {
  const here = { factory, moves, floor: floorAt(factory, moves, minute) };
  const warehouse = run.warehouseAt(minute);
  const said = factory.machines.map(({ sign }) => sentence({ ...here, warehouse }, sign));
  console.log(JSON.stringify(said.filter((_, machine) => !here.floor.machines[machine].job)));
}
"""


@pytest.mark.usefixtures("browser_version")
def test_a_machine_that_stands_still_says_which_material_is_missing_and_when_it_comes() -> None:
    run = Runs(WITH_STOCK, "website").run(1)
    rule = method_called("expert").rule
    names = [
        {"name": "Paint" if it.colour else it.name, "colour": it.colour} for it in kinds(WITH_STOCK)
    ]
    asked = for_page(run) | {"minutes": [at(3, 465), at(3, 640)], "materials": names}
    answers = ask_node(ASK_ABOUT_MACHINES, asked | {"rule": rule_for_rust(rule)})
    before, then = map(json.loads, answers)

    played = run.start()
    played.play(rule)
    log = [event for event in played.log() if event.minute <= at(3, 640)]
    wait = {event.order for event in log if isinstance(event, MissingEvent) and event.order}
    wait -= {
        event.order for event in log if isinstance(event, UsedEvent) and "red" in event.material
    }
    bought = [event.delivery for event in log if isinstance(event, DeliveryEvent)]
    coming = [it.arrives for it in bought if it.material == "Paint red" and it.arrives > at(3)]
    assert min(coming) == at(4)
    said = (
        f"stands still: {len(wait)} bikes wait for red paint. "
        "A delivery of red paint for 173 bikes comes tomorrow at 08:00."
    )
    assert [one for one in before if "stands still" in one] == []
    assert [one for one in then if "Paint" in one[:5]] == [f"Paint {n} {said}" for n in (1, 2)]


ASK_ABOUT_REPUTATION = """
import { judged, reputationAt } from "./src/reputation.ts";
import { movesOf } from "./src/moves.ts";

const { week, numbers, minutes } = asked;
const factory = { ...JSON.parse(readFileSync("src/files/factory.json", "utf8")), numbers };
const start = openWeek(factory, week);
const run = await playWeek(start, { rule: "closest-deadline" });
const moves = movesOf(factory, week, run, waysOf(start));
for (const now of minutes) console.log(JSON.stringify({
  now: reputationAt(factory, run.reputation, now),
  weeks: judged(factory, moves, run.reputation, now),
}));
"""


@pytest.mark.usefixtures("browser_version")
def test_the_reputation_says_which_late_orders_changed_it_and_never_what_is_still_to_come() -> None:
    """With more orders than the factory can build. D-066: a late bike takes off a quarter of 100
    points, divided by the bikes of a usual week."""
    rules = load_factory(ROOT / "data/factory-with-reputation.json").reputation
    factory = load_factory(ROOT / "data/factory.json")
    busy = factory.model_copy(update={"reputation": rules, "bikes_per_day": 420})
    run = Runs(busy, "website").run(1)
    played = run.start()
    played.play("closest-deadline")
    weeks, late = played.reputation(), played.minutes_late()
    assert weeks
    points = 25 / (5 * 420)
    seen: list[Any] = []
    for week, minute in ((1, at(3)), (3, at(13, 600)), (4, at(16)), (5, at(24, 300))):
        [page] = ask_node(ASK_ABOUT_REPUTATION, for_page(run) | {"minutes": [minute]})
        shown = json.loads(page)
        assert shown["now"] == weeks[week - 1].reputation
        assert [it["week"] for it in shown["weeks"]] == list(range(week, 0, -1))
        for it in shown["weeks"]:
            number = it["week"]
            is_over = number < week
            assert it["before"] == weeks[number - 1].reputation
            assert it.get("after") == (weeks[number].reputation if is_over else None)
            # Of the orders in Python: which ones were due in that week, by now, and are late.
            expected = Counter[int]()
            for place, order in enumerate(orders_in_a_row(run.days)):
                expected[place] = sum(
                    late.get(bike.id, 0) > 0
                    for bike in bikes_of(order)
                    if at(5 * number - 4) <= bike.deadline < min(at(5 * number + 1), minute)
                )
            expected += Counter()  # without those that have none
            assert {one["order"]: one["bikes"] for one in it["orders"]} == dict(expected)
            assert it["points"] == pytest.approx(expected.total() * points)
        seen.append(shown)
    assert seen[-1]["now"] < 95  # or all this would have compared nothing


ASK_ABOUT_SHELVES = """
import { columnsOf, onShelves, truckAt } from "./src/shelves.ts";

const [MORNING, PAINT] = [1440, { name: "Paint", colour: "red" }];
const materials = [{ name: "Tubes", colour: null }, { name: "Wheels", colour: null }, PAINT];
const shelf = (m3, coming = []) => ({ m3, coming });
const warehouse = (...shelves) => ({ holds: 20, shelves, byExpress: [] });
const columns = columnsOf({ materials }, warehouse(shelf(9), shelf(9), shelf(0.1)), 2);
const come = [{ arrives: MORNING, m3: 6 }, { arrives: 2 * MORNING, m3: 1 }];
const yesterday = warehouse(shelf(7, come), shelf(3, [{ arrives: 2 * MORNING, m3: 1 }]), shelf(0));
const today = warehouse(shelf(13, come.slice(1)), yesterday.shelves[1], shelf(0));
const letter = (it) => (it ? (it.isThere ? "TW" : "tw")[it.material] : ".");
const asWritten = (places) => places.map(letter).join("").replace(/^.{5}/, "$& ");
const warehouseAt = (minute) => (minute < MORNING ? yesterday : today);
console.log(JSON.stringify({
  columns,
  before: asWritten(onShelves(yesterday, columns)),
  after: asWritten(onShelves(today, columns)),
  trucks: [0, MORNING, MORNING + 5, MORNING + 15, MORNING + 25, MORNING + 33].map((minute) => {
    const truck = truckAt(warehouseAt, minute);
    const inShelves = onShelves(warehouseAt(minute), columns, truck?.holds);
    return truck ? [truck.away, truck.holds[0], asWritten(inShelves)] : null;
  }),
}));
"""


@pytest.mark.usefixtures("browser_version")
def test_the_shelves_of_the_picture_are_as_full_as_the_warehouse() -> None:
    """20 m3 in 2 columns of 5 places: 2 m3 in each. A capital letter: it is there. A small one: its
    place is kept until it comes. What has no room in its own column lies in the other one."""
    [answer] = map(json.loads, ask_node(ASK_ABOUT_SHELVES, {}))
    assert answer["columns"] == [[0, 1], [1, 2], [2, 2]]  # paint has a small shelf of its own
    before, after = "TTTTt WWtt.", "TTTTT WWTT."
    assert (answer["before"], answer["after"]) == (before, after)
    # 6 m3 of tubes come on the second morning. Their places are kept until the truck is empty.
    assert answer["trucks"] == [
        None,  # on the first morning everything is there already
        [1, 6, before],  # it comes
        [0, 6, before],  # it stands at its door
        [0, 3, "TTTTT WWtt."],
        [0, 0, after],
        None,  # it has left
    ]


ASK_ABOUT_KINDS = """
import { boughtToday, linesOf, takenBy } from "./src/stock.ts";

const { week, numbers, minutes, factory } = asked;
const run = await playWeek(openWeek({ numbers }, week), { rule: "closest-deadline" });
for (const minute of minutes) {
  const now = run.warehouseAt(minute);
  const { short, rest } = linesOf(factory, now);
  console.log(JSON.stringify({
    short: short.map(({ name, first }) => [name, takenBy(factory, first.number)]),
    rest: rest.map(({ name }) => name),
    bought: now.boughtToday,
    listed: boughtToday(now).map(({ material }) => material),
  }));
}
"""


@pytest.mark.usefixtures("browser_version")
def test_the_panel_names_the_kind_that_runs_out_and_what_was_bought_for_how_many_orders(
    tmp_path: Path,
) -> None:
    """13 kinds, 5 paints and the motor. Only wide wheels are filled up for 2 days instead of 10,
    and they take 10 days to come."""
    factory = load_factory(changed(tmp_path, {"Mountain wheels": {"buy_for_days": 2}}))
    run = Runs(factory, "website").run(1)
    minutes = [at(1, 30), at(3, 600), at(9)]
    asked = for_page(run) | {"minutes": minutes, "factory": factory_for_page(factory)}
    pages = list(map(json.loads, ask_node(ASK_ABOUT_KINDS, asked)))

    # One line for each part. The kind that runs out stands at the top by its own name.
    assert pages[0]["short"] == [["Mountain wheels", ["Mountain", "E-Mountain"]]]
    assert pages[0]["rest"] == [
        "Tubes, 3 kinds",
        "Paint, 5 colours",
        "Wheels, 3 kinds",
        "Groupset, 3 kinds",
        "Saddle and brakes, 3 kinds",
        "Motor and battery",
    ]

    # What was bought on a morning, and how many bikes that were ordered by then still needed it: as
    # Python's log of the same week has it.
    played = run.start()
    played.play("closest-deadline")
    all_kinds = kinds(factory)
    bikes = bikes_in_a_row(run.days)
    for now, page in zip(minutes, pages, strict=True):
        has_it: set[tuple[str, str]] = set()
        expected = []
        for event in played.log():
            if event.minute > now:
                break
            if isinstance(event, UsedEvent):
                has_it.add((event.order, event.material))
            is_today = event.minute // MINUTES_PER_DAY == now // MINUTES_PER_DAY
            is_bought = isinstance(event, DeliveryEvent) and event.what == "bought"
            # What the run begins with is there at once. That was not bought this morning.
            if is_bought and is_today and event.delivery.arrives > event.minute:
                name = event.delivery.material
                [(number, kind)] = [it for it in enumerate(all_kinds) if it[1].name == name]
                ordered = sum(
                    bike.release <= event.minute
                    and bike.model in kind.needs
                    and kind.colour in (None, bike.colour)
                    and (bike.id, name) not in has_it
                    for bike in bikes
                )
                expected.append((number, event.delivery.express, ordered))
        said = [(it["material"], it["express"], it["ordered"]) for it in page["bought"]]
        assert said == expected
        enough = {it["material"] for it in page["bought"] if it["bikes"] >= 1}
        assert set(page["listed"]) == enough
    assert any(one["ordered"] > 100 for one in pages[2]["bought"])


ASK_ABOUT_SHELVES_OF_KINDS = """
import { columnsOf, onShelves } from "./src/shelves.ts";

const wheels = (name) => ({ name, colour: null, kindOf: "Wheels" });
const materials = [
  wheels("City wheels"),
  { name: "Paint", colour: "red" },
  { name: "Motor", colour: null },
  wheels("Small wheels"),
];
const warehouse = (...m3) => ({ holds: 20, shelves: m3.map((m3) => ({ m3, coming: [] })) });
const columns = columnsOf({ materials }, warehouse(9, 0, 0.1, 0.1), 6);
const places = onShelves(warehouse(16, 0, 1, 0), columns, [], false);
console.log(JSON.stringify({
  columns,
  places: Array.from(places, (it) => (it ? "CPMS"[it.material] : ".")).join(""),
}));
"""


@pytest.mark.usefixtures("browser_version")
def test_every_kind_has_shelves_of_its_own_next_to_its_part_and_an_empty_one_stays_empty() -> None:
    """6 columns of 5 places, 20 m3: 2/3 m3 in each place. The kinds of wheels stand next to each
    other, and each material has a column, also one of which there is very little."""
    [answer] = map(json.loads, ask_node(ASK_ABOUT_SHELVES_OF_KINDS, {}))
    city, paint, motor, small = answer["columns"]
    assert city == [0, 4]
    assert small == [4, 5]
    assert (paint, motor) == ([5, 5], [5, 6])  # paint has a small shelf of its own
    # The 16 m3 of city wheels would be 24 places and they have 20. The small wheels are used up.
    assert answer["places"] == "C" * 20 + "....." + "MM..."
