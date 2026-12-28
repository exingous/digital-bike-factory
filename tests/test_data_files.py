"""The files Leo edits: what they mean, and which mistakes are caught (D-008, D-010)."""

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from bikefactory.factory import Factory, FactoryError, load_factory
from bikefactory.orders import Day, DayError, load_day
from bikefactory.workload import eligible_workers

ROOT = Path(__file__).parents[1]


def read_json(path: str) -> Any:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def save(folder: Path, data: object) -> Path:
    file = folder / "edited.json"
    file.write_text(json.dumps(data), encoding="utf-8")
    return file


def order(**changes: object) -> dict[str, object]:
    return {"id": "O1", "model": "City", "quantity": 1, "deadline": "14:00"} | changes


def load_orders(folder: Path, factory: Factory, *orders: dict[str, object]) -> Day:
    return load_day(save(folder, {"id": "d", "source": "test", "orders": orders}), factory)


def assert_each_is_explained(message: str, problems: list[tuple[str, ...]]) -> None:
    """Every problem has a line of its own that holds all its clues."""
    for clues in problems:
        assert any(all(clue in line for clue in clues) for line in message.splitlines()), (
            f"no line mentions {clues} in:\n{message}"
        )


def test_the_large_factory_has_the_size_decided_and_spare_skills_in_each_shift() -> None:
    factory = load_factory(ROOT / "data/factory.json")

    machines = Counter(machine.step for machine in factory.machines)
    assert dict(machines) == {  # the table of kb/01: 10 steps, 30 machines
        **{"Cut": 3, "Bend": 2, "Weld": 5, "Sand": 3, "Paint": 3},
        **{"Decals": 2, "Wheels": 3, "Drivetrain": 3, "Assemble": 4, "Test": 2},
    }
    assert len(factory.models) == 12
    assert all(len(model.minutes) < 10 for model in factory.models.values())  # each skips some
    # D-022 and D-023: two shifts of 20 workers, with one mechanic each.
    assert Counter(w.shift for w in factory.workers.values()) == {"Morning": 20, "Evening": 20}
    assert Counter(m.shift for m in factory.mechanics.values()) == {"Morning": 1, "Evening": 1}
    # One person at home never stops a step for a whole shift.
    for step in factory.steps:
        able = Counter(factory.workers[name].shift for name in eligible_workers(factory, step))
        assert min(able["Morning"], able["Evening"]) >= 2, step


def test_a_factory_that_could_not_build_its_bikes_is_refused_with_every_reason(
    tmp_path: Path,
) -> None:
    data = read_json("data/tiny-factory.json")
    data["workers"]["Ana"]["speed"] = {"Cutt": 1.2, "Assemble": 0.8}  # a typo: nobody can cut
    data["workers"]["Ben"]["shift"] = "Night"
    data["machines"][2]["step"] = "Weld"  # the paint machine is gone
    data["machines"][3]["id"] = "cut"  # two machines with one name
    del data["models"]["Kids"]["minutes"]["Paint"]  # allowed: Kids just skips it
    # Orders wait on paper before their first step, so a limit there would silently do nothing.
    data["waiting_places_per_machine"] = {"Cut": 2, "Welding": 2, "Assemble": 2}
    # Paint needs a booth, there is no Test, and a machine for Cut can't belong to two families.
    families = [["Cut", "Paint"], ["Cut", "Test"]]
    data["conversions"] = {
        "allowed": True,
        "families": families,
        "minutes": 60,
        "missed_after_hours": 12,
    }
    data["breakdowns"]["small"] = {  # and nobody to repair anything
        "average_per_day": 5,
        "hands_on_minutes": {"shortest": 30, "longest": 60},
    }

    with pytest.raises(FactoryError) as refused:
        load_factory(save(tmp_path, data))

    assert_each_is_explained(
        str(refused.value),
        [
            ("workers.Ana.speed.Cutt", "unknown step"),
            ("workers.Ben", "unknown shift", "Night"),
            ("waiting_places_per_machine.Cut", "change nothing"),
            ("waiting_places_per_machine.Welding", "unknown step"),
            ("no worker", "Cut", "City, Kids"),
            ("no machine", "Paint", "City"),
            ("duplicate", "cut"),
            ("break down", "no mechanic"),
            ("can be converted", "no mechanic"),
            ("conversions.families", "'Paint' can't become another one"),
            ("conversions.families", "unknown step", "Test"),
            ("conversions.families", "duplicate", "Cut"),
        ],
    )
    paint = next(line for line in str(refused.value).splitlines() if "no machine" in line)
    assert "Kids" not in paint  # it needs no paint, so it could still be built


def test_a_time_or_speed_that_makes_no_sense_is_refused(tmp_path: Path) -> None:
    data = read_json("data/tiny-factory.json")
    data["workers"]["Ana"]["speed"]["Cut"] = 0  # the step would never end
    data["models"]["City"]["minutes"]["Paint"] = 0  # the step would be free
    data["shifts"]["Night"] = {"start": "22:00", "end": "06:00"}  # past midnight: -16 hours

    with pytest.raises(FactoryError) as refused:
        load_factory(save(tmp_path, data))

    assert_each_is_explained(
        str(refused.value),
        [
            ("workers.Ana.speed.Cut",),
            ("models.City.minutes.Paint",),
            ("shifts.Night", "22:00", "06:00"),
        ],
    )


def test_money_that_is_missing_or_impossible_is_refused_with_every_reason(tmp_path: Path) -> None:
    impossible = read_json("data/factory.json")
    impossible["money"]["bikes"]["City"]["price"] = 0
    impossible["money"]["bikes"]["Kids"]["materials"] = -125  # each Kids bike would bring more
    impossible["money"]["energy_for_a_machine_hour"] = 4.805  # nobody can pay half a cent
    impossible["money"]["late_order_costs_percent"]["at_most"] = 101  # more than the price
    del impossible["money"]["wages_an_hour"]["mechanic"]
    missing = read_json("data/factory.json")
    del missing["money"]["bikes"]["Cargo"]
    missing["money"]["bikes"]["Cargoo"] = {"price": 840, "materials": 635}
    del missing["money"]["repair_parts"]["large"]
    del missing["money"]["where_from"]["each_day"]  # found or invented? nobody would know
    missing["paint_change"]["minutes"] = 0  # then no colour change is ever seen, or paid

    problems: list[tuple[Any, list[tuple[str, ...]]]] = [
        (
            impossible,
            [
                ("money.bikes.City.price", "greater than 0"),
                ("money.bikes.Kids.materials",),
                ("money.energy_for_a_machine_hour", "cents"),
                ("money.late_order_costs_percent.at_most", "100"),
                ("money.wages_an_hour.mechanic", "missing"),
            ],
        ),
        (
            missing,
            [
                ("money.bikes.Cargo:", "missing"),
                ("money.bikes.Cargoo:", "unknown model"),
                ("money.repair_parts.large", "missing"),
                ("money.where_from.each_day", "invented"),
                ("money.paint_for_a_colour_change", "must be 0"),
            ],
        ),
    ]
    for data, reasons in problems:
        with pytest.raises(FactoryError) as refused:
            load_factory(save(tmp_path, data))
        assert_each_is_explained(str(refused.value), reasons)


def test_a_worker_written_twice_is_refused_instead_of_losing_skills(tmp_path: Path) -> None:
    # Plain JSON reading keeps only the last "Chloé", without a word.
    text = (ROOT / "data/tiny-factory.json").read_text(encoding="utf-8")
    file = tmp_path / "factory.json"
    file.write_text(
        text.replace(
            '"workers": {', '"workers": { "Chloé": { "shift": "Day", "speed": { "Weld": 1.1 } },'
        ),
        encoding="utf-8",
    )

    with pytest.raises(FactoryError, match="duplicate.*Chloé"):
        load_factory(file)


def test_orders_the_factory_cannot_take_are_refused_with_every_reason(
    tmp_path: Path, factory: Factory
) -> None:
    with pytest.raises(DayError) as refused:
        load_orders(
            tmp_path,
            factory,
            order(id="A", model="Cargo"),
            order(id="B", quantity=101),
            order(id="C", deadline="04:00"),  # before the factory opens at 08:00
            order(id="D", release="11:00", deadline="10:00"),
            order(id="E", relese="11:00"),  # if ignored, it would start at 08:00
        )

    assert_each_is_explained(
        str(refused.value),
        [
            ("orders.0.model", "Cargo"),
            ("orders.1.quantity",),
            ("orders.2.deadline", "04:00"),
            ("orders.3", "deadline", "before release"),
            ("orders.4.relese",),
        ],
    )
    # After the line naming the file: only the orders' problems, nothing about the list.
    assert all("orders." in line for line in str(refused.value).splitlines()[1:])


def test_two_orders_cannot_share_an_id(tmp_path: Path, factory: Factory) -> None:
    with pytest.raises(DayError, match="duplicate.*O1"):
        load_orders(tmp_path, factory, order(id="O1"), order(id="O1", model="Kids"))


def test_a_clock_time_means_minutes_since_the_factory_opened(tmp_path: Path) -> None:
    data = read_json("data/tiny-factory.json")
    data["shifts"]["Day"]["start"] = "06:30"
    early_factory = load_factory(save(tmp_path, data))

    day = load_orders(
        tmp_path,
        early_factory,
        order(id="clock", release="07:00", deadline="14:00"),
        order(id="minutes", release=30, deadline=450),  # 06:30 -> 14:00 is 7 h 30 = 450
    )

    assert [(o.release, o.deadline) for o in day.orders] == [(30, 450), (30, 450)]


def test_an_order_may_be_due_after_closing_time(tmp_path: Path, factory: Factory) -> None:
    day = load_orders(tmp_path, factory, order(deadline="18:00"))  # closes at 16:00

    assert day.orders[0].deadline == 600  # 08:00 -> 18:00 is 10 h


def test_nothing_can_change_the_factory_or_a_day_once_loaded(factory: Factory) -> None:
    # Policies are compared on the same factory and day: one run must not affect the next.
    day = load_day(ROOT / "data/days/sample-day.json", factory)

    with pytest.raises((TypeError, ValueError)):
        factory.workers["Ana"].speed["Cut"] = 2.0  # type: ignore[index]
    with pytest.raises((TypeError, ValueError)):
        day.orders[0].deadline = 0


def test_the_published_schemas_tell_good_files_from_bad_ones() -> None:
    factory_schema = Draft202012Validator(read_json("schemas/factory.schema.json"))
    day_schema = Draft202012Validator(read_json("schemas/day.schema.json"))
    factory, day = read_json("data/tiny-factory.json"), read_json("data/days/sample-day.json")
    assert factory_schema.is_valid(read_json("data/factory.json"))
    assert factory_schema.is_valid(factory)
    assert day_schema.is_valid(day)

    factory["workers"]["Ana"]["speed"]["Cut"] = 0
    day["orders"][0]["quantity"] = 0
    assert not factory_schema.is_valid(factory)
    assert not day_schema.is_valid(day)
