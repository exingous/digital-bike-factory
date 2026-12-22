"""The files Leo edits: what they mean, and which mistakes are caught (D-008, D-010)."""

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from bikefactory.factory import Factory, FactoryError, load_factory
from bikefactory.orders import Day, DayError, load_day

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


def test_a_factory_that_could_not_build_its_bikes_is_refused_with_every_reason(
    tmp_path: Path,
) -> None:
    data = read_json("data/factory.json")
    data["workers"]["Ana"] = {"Cutt": 1.2, "Assemble": 0.8}  # a typo: now nobody can cut
    data["machines"][2]["step"] = "Weld"  # the paint machine is gone
    data["machines"][3]["id"] = "cut"  # two machines with one name
    del data["models"]["Kids"]["Weld"]

    with pytest.raises(FactoryError) as refused:
        load_factory(save(tmp_path, data))

    assert_each_is_explained(
        str(refused.value),
        [
            ("workers.Ana.Cutt", "unknown step"),
            ("no worker", "Cut"),
            ("no machine", "Paint"),
            ("duplicate", "cut"),
            ("models.Kids.Weld", "missing"),
        ],
    )


def test_a_speed_or_duration_of_zero_is_refused(tmp_path: Path) -> None:
    data = read_json("data/factory.json")
    data["workers"]["Ana"]["Cut"] = 0  # the step would never end
    data["models"]["City"]["Paint"] = 0  # the step would be free

    with pytest.raises(FactoryError) as refused:
        load_factory(save(tmp_path, data))

    assert_each_is_explained(str(refused.value), [("workers.Ana.Cut",), ("models.City.Paint",)])


def test_a_worker_written_twice_is_refused_instead_of_losing_skills(tmp_path: Path) -> None:
    # Plain JSON reading keeps only the last "Chloé", without a word.
    text = (ROOT / "data/factory.json").read_text(encoding="utf-8")
    file = tmp_path / "factory.json"
    file.write_text(
        text.replace('"workers": {', '"workers": { "Chloé": { "Weld": 1.1 },'), encoding="utf-8"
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
            order(id="B", quantity=3),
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
    data = read_json("data/factory.json")
    data["day"]["start"] = "06:30"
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
        factory.workers["Ana"]["Cut"] = 2.0  # type: ignore[index]
    with pytest.raises((TypeError, ValueError)):
        day.orders[0].deadline = 0


def test_the_published_schemas_tell_good_files_from_bad_ones() -> None:
    factory_schema = Draft202012Validator(read_json("schemas/factory.schema.json"))
    day_schema = Draft202012Validator(read_json("schemas/day.schema.json"))
    factory, day = read_json("data/factory.json"), read_json("data/days/sample-day.json")
    assert factory_schema.is_valid(factory)
    assert day_schema.is_valid(day)

    factory["workers"]["Ana"]["Cut"] = 0
    day["orders"][0]["quantity"] = 3
    assert not factory_schema.is_valid(factory)
    assert not day_schema.is_valid(day)
