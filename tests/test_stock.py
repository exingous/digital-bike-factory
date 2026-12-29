"""Material that is used up, bought and delivered (D-065)."""

import json
import math
import random
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from random_days import (
    m3_when_full,
    small_breakdowns,
    small_day,
    small_factory,
    with_large_machines,
    with_stock,
)
from test_money import a_day, one_worker

from bikefactory.cli import main
from bikefactory.factory import Factory, FactoryError, load_factory
from bikefactory.orders import MINUTES_PER_DAY, Day, bikes_in_a_row
from bikefactory.rules import ExpertSettings, Rule, load_expert, new_network
from bikefactory.runs import Runs
from bikefactory.simulator import (
    Delivery,
    DeliveryEvent,
    Event,
    JobEvent,
    MissingEvent,
    Simulation,
    UsedEvent,
    draw_variation,
)
from bikefactory.stock import kinds

ROOT = Path(__file__).parents[1]
WITH_STOCK = ROOT / "data/factory-with-stock.json"


# Ana builds a bike in an hour, from a frame of $450. The warehouse holds 3 of them, and a usual day
# needs 1. A new frame is there after 4 days, or after 1 day for 30% more.
FRAMES: dict[str, Any] = {
    "warehouse_m3": 1.2,
    "express_costs_percent_more": 30,
    "materials": {
        "Frames": {
            "step": "Paint",
            "normal_days": 4,
            "express_days": 1,
            "m3_for_a_bike": 0.4,
            "share_of_the_price": 1,
            "buy_for_days": 3,
        }
    },
    "where_from": {
        "warehouse_m3": "invented",
        "express_costs_percent_more": "invented",
        "materials": "invented",
    },
}


def test_an_example_with_an_express_delivery_agrees_with_the_one_worked_by_hand(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    factory = json.loads(one_worker(60).model_dump_json())
    factory |= {"bikes_per_day": 1, "breakdowns": {}, "stock": FRAMES}
    factory["money"]["repair_parts"] = {}
    (tmp_path / "factory.json").write_text(json.dumps(factory), "utf-8")
    bike = {"model": "City", "deadline": "24:00"}
    files = []
    for number, orders in enumerate(([bike] * 3, [bike], [], []), start=1):
        files.append(str(tmp_path / f"day-{number}.json"))
        Path(files[-1]).write_text(json.dumps(a_day(*orders)), "utf-8")

    def shown(command: str, *more: str) -> list[str]:
        assert main([command, *files, "--factory", str(tmp_path / "factory.json"), *more]) == 0
        return [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]

    # Day 1: the 3 frames are used. Day 2: none is there for the bike that is ordered. 2 are bought
    # by express, one for today and one for tomorrow, and 1 that takes the usual 4 days: then the
    # warehouse is full. Day 3: 2 frames come and the bike is built. Day 4: 1 is there and could be
    # needed today, so 1 is bought by express for tomorrow.
    run = shown("run")
    assert "Frames 1 day 2 08:00 day 2 08:00 to day 3 08:00 16h00 1" in run
    text = " ".join(run)
    # On the 2 mornings with orders: 3 frames there, then none there and 3 on their way.
    assert "1.2 m³ were taken on average, and 1.2 m³ at most. On average 0.6 m³ of that" in text
    assert "4 purchases for $3,555, 2 of them by express, for $405 more." in text
    # Bought: 3 + 2 + 1 + 1 = 7 frames at $450, and 30% more for 3 of them. Left: one is there and
    # two are on their way. They count at $450, also the two that were bought by express. The
    # bike of day 2 is an hour late: 5% of $600.
    money = shown("money")
    for line in (
        "Profit: $165.00",
        "Sales $2,400.00 $800.00 $600.00 4 bikes",
        "Materials -$3,150.00 -$1,050.00 -$787.50 4 purchases",
        "Express material -$405.00 -$135.00 -$101.25 on top, for 2 purchases",
        "Material left $1,350.00 $450.00 $337.50 in the warehouse, or on its way",
        "Late orders -$30.00 -$10.00 -$7.50 1 late, 0 never finished",
    ):
        assert line in money, "\n".join(money)


def test_a_bike_never_waits_for_material_that_it_does_not_need() -> None:
    """Paint for 2 red and 2 blue bikes is there, and 2 motors. A bike is painted, and gets its
    motor, in one job of an hour. More comes on day 3."""
    colours = ("red", "blue")
    large = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    factory = json.loads(one_worker(60).model_dump_json())
    paint = {
        "step": "Paint",
        "normal_days": 2,
        "express_days": 1,
        "m3_for_a_bike": 0.1,
        "share_of_the_price": 1,
        "buy_for_days": 1,
    }
    models = {"City": factory["models"]["City"], "E-City": factory["models"]["City"]}
    factory |= {
        "bikes_per_day": 4,  # one of each model and colour
        "models": models,
        "paint_change": {"step": "Paint", "minutes": 0},
        "new_orders": large["new_orders"] | {"colours": colours},
        "stock": FRAMES
        | {
            "materials": {
                "Paint": paint | {"one_for_each_colour": True},
                "Motor": paint | {"only_for": ["E-City"]},
            }
        },
    }
    factory["money"]["bikes"] = {
        "City": {"price": 600, "materials": 100},
        "E-City": {"price": 900, "materials": 200},
    }
    both_run_out = {"model": "E-City", "colour": "red", "quantity": 2, "deadline": "10:00"}
    needs_red = {"model": "City", "colour": "red", "deadline": "11:00"}
    needs_a_motor = {"model": "E-City", "colour": "blue", "deadline": "11:00"}
    needs_neither = {"model": "City", "colour": "blue", "deadline": "24:00"}
    built = Factory.model_validate(factory)
    days = [
        Day.model_validate(day, context={"factory": built})
        for day in (a_day(both_run_out, needs_red, needs_a_motor, needs_neither), a_day(), a_day())
    ]
    exactly = {bike.id: {"Paint": 100} for bike in bikes_in_a_row(days)}

    run = Simulation(built, days, exactly, [])
    run.play()

    waits = {(e.order, e.material) for e in run.log() if isinstance(e, MissingEvent) and e.order}
    assert waits == {("day 1 O2", "Paint red"), ("day 1 O3", "Motor")}
    finished = run.finished()
    assert finished["day 1 O4"] == 3 * 60  # right after the first two
    assert finished["day 1 O2"] == 2 * MINUTES_PER_DAY + 60


# The published rule, and the same one as it is tuned where there is stock: it leaves room.
@pytest.mark.parametrize("leaves_room", [False, True])
def test_what_came_in_was_used_or_is_left_on_many_random_runs(leaves_room: bool) -> None:
    """Each material is followed through the whole log. If the warehouse is large enough, every bike
    is finished: none waits for ever for something that is never bought."""
    met: Counter[str] = Counter()
    large = load_factory(WITH_STOCK)
    published = load_expert(ROOT / "data/expert-rule.json").rule
    assert isinstance(published, ExpertSettings)
    expert = published.model_copy(update={"leaves_room_for_each_material": leaves_room})
    for seed in range(300):  # the last 100 have large machines (D-063)
        luck = random.Random(f"stock {seed}")
        if seed < 4:
            run = Runs(large, "tuning").run(seed + 1, "hard" if seed % 2 else "normal")
            factory, days, variation = large, list(run.days), run.variation
            breakdowns = list(run.breakdowns)
        else:
            factory = small_factory(luck)
            if seed >= 200:
                factory = with_large_machines(luck, factory)
            days = [small_day(luck, factory) for _ in range(luck.randint(1, 4))]
            days += [Day(id="rest", seed=0, orders=())] * 250
            variation = draw_variation(factory, days, seed)
            breakdowns = small_breakdowns(luck, factory, days[:4], variation)
            factory = with_stock(luck, factory)
        if is_small := seed >= 4 and seed % 3 == 0:
            # No file can say this, but a method can want too much. Some bikes may then wait for
            # ever.
            assert factory.stock
            half = {"warehouse_m3": factory.stock.warehouse_m3 / 2}
            stock = factory.stock.model_copy(update=half)
            factory = factory.model_copy(update={"stock": stock})
        played = Simulation(factory, days, variation, breakdowns)
        if seed < 4 or seed % 2:
            played.play(expert)
        # Some buy at random, now and then far more than fits. For the others the simple rule buys.
        anything = is_small or seed % 4 == 0
        while (material := played.to_buy()) or played.repairs() or played.trios():
            if material and anything:
                a_day = next(k.used_on_a_usual_day for k in kinds(factory) if k.name == material)
                most = luck.choice([0, 0, 0, 2, 1_000]) * a_day
                played.buy(luck.randint(0, most), luck.randint(0, most))
            elif material:
                played.play("oldest-first", stop_at=sum(played.choices_made()) + 1)
            else:  # any choice at all
                options = played.repairs() or played.trios()
                choose = played.send_mechanic if played.repairs() else played.choose
                choose(luck.randrange(len(options)))
        if not anything:  # so all that the simple rule wants fits, to the last cent
            # Very rarely the published rule fills the warehouse with one material, and then lacks
            # another one for ever. A rule that leaves room never does.
            if leaves_room or seed < 200 or seed % 2 == 0:
                assert None not in played.finished().values(), seed
            wanted = [k.used_on_a_usual_day * k.about.buy_for_days for k in kinds(factory)]
            first = [e.delivery for e in played.log()[: len(wanted)] if e.what == "bought"]
            assert [one.amount for one in first] == wanted, seed
        met += follow_the_material(factory, days, played)
    assert len(met) == 6 and min(met.values()) >= 20, met


def follow_the_material(factory: Factory, days: list[Day], run: Simulation) -> Counter[str]:
    """Fails at the first line of the log that can't be true."""
    assert factory.stock and factory.money
    met: Counter[str] = Counter()
    about = {kind.name: kind for kind in kinds(factory)}
    there = dict.fromkeys(about, 0)
    on_the_way: list[Delivery] = []
    bikes = {bike.id: bike for bike in bikes_in_a_row(days)}
    used: dict[str, Counter[str]] = {bike: Counter() for bike in bikes}
    missing: set[tuple[str | None, str]] = set()  # until the next delivery
    paused = set()
    all_used = for_the_hurry = 0
    started: dict[str, JobEvent] = {}  # by order
    for event in run.log():
        if isinstance(event, DeliveryEvent):
            one = event.delivery
            assert event.minute % MINUTES_PER_DAY == 0, event
            if event.what == "delivered":
                on_the_way.remove(one)
                assert one.arrives == event.minute
                there[one.material] += one.amount
                missing = {pair for pair in missing if pair[1] != one.material}
                continue
            material = about[one.material].about
            if one.arrives > 0:  # else the run begins with it
                takes = material.express_days if one.express else material.normal_days
                assert one.arrives == event.minute + takes * MINUTES_PER_DAY
            more = factory.stock.express_costs_percent_more if one.express else 0
            assert abs(one.paid - one.amount * (100 + more) / 100) <= 0.5 and one.amount > 0
            on_the_way.append(one)
            for_the_hurry += one.paid - one.amount
            met["bought by express"] += one.express
            m3 = sum(kind.m3_for_1 * there[name] for name, kind in about.items())
            m3 += sum(about[other.material].m3_for_1 * other.amount for other in on_the_way)
            assert m3 <= factory.stock.warehouse_m3 + 1e-6, event
            met["the warehouse is full"] += m3 > 0.99 * factory.stock.warehouse_m3
        elif isinstance(event, UsedEvent):
            # In the minute when the job starts, and never twice.
            job = started[event.order]
            assert job.minute == event.minute
            model = bikes[event.order].model
            steps = factory.steps_of_a_job(job.trio.machine, job.trio.step, model)
            assert about[event.material].about.step in steps
            met["material for two steps in one go"] += about[event.material].about.step != steps[0]
            assert event.material not in used[event.order], f"twice: {event}"
            assert about[event.material].colour in (None, bikes[event.order].colour)
            used[event.order][event.material] = event.amount
            there[event.material] -= event.amount
            all_used += event.amount
            assert there[event.material] >= 0, event
            assert (event.order, event.material) not in missing, f"it was there: {event}"
        elif isinstance(event, MissingEvent) and event.what == "missing":
            assert event.order and (event.order, event.material) not in missing
            bike, kind = bikes[event.order], about[event.material]
            assert kind.colour in (None, bike.colour)
            assert there[event.material] < kind.needs[bike.model]
            missing.add((event.order, event.material))
            met["a bike waits for material"] += 1
        elif isinstance(event, JobEvent):
            if event.what == "pause":
                paused.add(event.trio.order)
            elif event.what == "start":
                started[event.trio.order] = event
                met["a stopped job goes on"] += event.trio.order in paused
                paused.discard(event.trio.order)
    finished = run.finished()
    for name, bike in bikes.items():  # its materials cost what the factory file says
        assert finished[name] is None or used[name].total() == round(
            100 * factory.money.bikes[bike.model].materials
        )
    left = run.stock()
    assert {name: one.there for name, one in left.items()} == there
    assert sorted(map(repr, on_the_way)) == sorted(
        repr(one) for stock in left.values() for one in stock.on_the_way
    )
    # So a run pays for what was used and for every hurry, and for nothing else.
    amounts = Counter[str]()
    for entry in run.entries() or []:
        amounts[entry.reason] += entry.cents
    about_material = ("materials", "express material", "material left")
    assert sum(amounts[reason] for reason in about_material) == -all_used - for_the_hurry
    met["something is left"] += amounts["material left"] > 0
    return met


def test_with_plenty_of_everything_it_plays_and_earns_as_a_factory_without_stock() -> None:
    without = load_factory(ROOT / "data/factory.json")
    with_stock = load_factory(WITH_STOCK)
    assert with_stock.stock is not None
    assert with_stock.model_copy(update={"stock": None}) == without
    changes = {"warehouse_m3": 100_000, "express_costs_percent_more": 0}
    data = json.loads(with_stock.model_dump_json())
    data["stock"] |= changes
    for material in data["stock"]["materials"].values():
        material["buy_for_days"] = 60
    plenty = Factory.model_validate(data)

    def play(factory: Factory, number: int, rule: Rule) -> tuple[list[Event], float | None]:
        [run] = Runs(factory, "tuning").started([number])
        run.play(rule)
        log: list[Event] = [
            # Of two equal bikes, one may already have its material, so both are offered.
            replace(event, options=None) if isinstance(event, JobEvent) else event
            for event in run.log()
            if not isinstance(event, DeliveryEvent | UsedEvent)
        ]
        summary = run.summary()
        assert summary is not None
        return log, summary.profit

    # Two networks that learned nothing, one of them converts machines too. All three finish every
    # bike. Of a bike that is only begun, the parts that it didn't get yet would still be there.
    expert = load_expert(ROOT / "data/expert-rule.json").rule
    rules = (expert, new_network(2), new_network(2, with_more=True))
    for number, rule in enumerate(rules, start=1):
        assert play(plenty, number, rule) == play(without, number, rule)


def test_a_run_that_is_stopped_and_copied_keeps_its_stock() -> None:
    def started() -> Simulation:
        [run] = Runs(load_factory(WITH_STOCK), "tuning").started([1])
        return run

    rule = load_expert(ROOT / "data/expert-rule.json").rule
    whole, original = started(), started()
    whole.play(rule)
    original.play(rule, stop_at=9_000)
    copy, before = original.copy(), original.stock()
    assert any(one.on_the_way for one in before.values())
    assert copy.stock() == before

    copy.play(rule)
    assert copy.stock() != before
    assert original.stock() == before  # untouched by its copy
    original.play(rule)
    assert original.log() == copy.log() == whole.log()
    assert original.stock() == copy.stock() == whole.stock()


def test_a_stock_that_could_not_work_is_refused_with_every_reason(tmp_path: Path) -> None:
    def changed(changes: dict[str, Any], **materials: dict[str, Any]) -> Path:
        data = json.loads(WITH_STOCK.read_text("utf-8"))
        data["same_as"] = str(ROOT / "data/factory.json")
        for name, change in materials.items():
            data["stock"]["materials"][name] |= change
        data["stock"] |= changes
        file = tmp_path / "factory.json"
        file.write_text(json.dumps(data), "utf-8")
        return file

    def refused(changes: dict[str, Any], **materials: dict[str, Any]) -> str:
        with pytest.raises(FactoryError) as error:
            load_factory(changed(changes, **materials))
        return str(error.value)

    reasons = refused(
        {"where_from": {"materials": "invented"}},
        Tubes={"step": "Cutt"},
        Paint={"express_days": 2},
        Wheels={"only_for": ["City", "Citty"]},
    )
    for words in (
        "stock.materials.Tubes.step: unknown step 'Cutt'",
        "stock.materials.Paint.express_days: must be less",
        "stock.materials.Wheels.only_for: unknown model 'Citty'",
        "stock.where_from: needs one entry for each",
    ):
        assert words in reasons
    # Then the last material could never be filled up, and some bikes never be built. All of it fits
    # exactly in this warehouse. One cm³ less is too little.
    full = m3_when_full(load_factory(WITH_STOCK))
    assert load_factory(changed({"warehouse_m3": full})).stock
    too_small = refused({"warehouse_m3": round(full - 0.000_001, 6)})
    words = f"250 bikes a day need a warehouse of at least {math.ceil(full)} m³"
    assert words in too_small
