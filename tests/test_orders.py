import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import Day, DayError, Order, format_time, load_day, parse_time

DATA = Path(__file__).parents[1] / "data"
SAMPLE = DATA / "days" / "sample-day.json"


@pytest.fixture
def factory() -> Factory:
    return load_factory(DATA / "factory.json")


def make_order(factory: Factory, **changes: Any) -> Order:
    data = {"id": "A", "model": "City", "quantity": 1, "deadline": 360} | changes
    return Order.model_validate(data, context={"factory": factory})


def error_for(tmp_path: Path, factory: Factory, data: dict[str, Any]) -> str:
    path = tmp_path / "day.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(DayError) as caught:
        load_day(path, factory)
    return str(caught.value)


def sample_data() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(SAMPLE.read_text(encoding="utf-8"))
    return data


def test_loads_the_sample_day(factory: Factory) -> None:
    day = load_day(SAMPLE, factory)
    assert [order.id for order in day.orders] == [f"O{n}" for n in range(1, 9)]
    first = day.orders[0]
    assert (first.model, first.quantity, first.deadline, first.release) == ("City", 2, 360, 0)
    assert {order.model for order in day.orders} == {"City", "Kids"}
    assert {order.quantity for order in day.orders} == {1, 2}


def test_day_is_immutable_and_round_trips(factory: Factory) -> None:
    day = load_day(SAMPLE, factory)
    with pytest.raises(ValidationError):
        day.orders[0].quantity = 1
    assert Day.model_validate(day.model_dump(), context={"factory": factory}) == day


def test_clock_and_minutes_are_the_same_deadline(factory: Factory) -> None:
    assert make_order(factory, deadline="14:00") == make_order(factory, deadline=360)


@pytest.mark.parametrize(("clock", "minutes"), [("08:00", 0), ("14:00", 360), ("23:59", 959)])
def test_times_convert_both_ways(clock: str, minutes: int) -> None:
    assert parse_time(clock, "08:00") == minutes
    assert format_time(minutes, "08:00") == clock


@pytest.mark.parametrize("minutes", [-1, 960])
def test_format_time_stays_within_the_day(minutes: int) -> None:
    with pytest.raises(ValueError, match="not between"):
        format_time(minutes, "08:00")


def test_clock_uses_the_factory_day_start(factory: Factory) -> None:
    data = factory.model_dump()
    data["day"]["start"] = "09:30"
    later = Factory.model_validate(data)
    assert make_order(later, deadline="14:00").deadline == 270


@pytest.mark.parametrize("deadline", ["18:00", 600])
def test_deadline_may_be_after_the_end_of_the_day(factory: Factory, deadline: str | int) -> None:
    assert make_order(factory, deadline=deadline).deadline == 600


def test_deadline_may_equal_release(factory: Factory) -> None:
    order = make_order(factory, release="10:00", deadline=120)
    assert order.release == order.deadline == 120


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"model": "Cargo"}, "unknown model 'Cargo' (known: City, Kids)"),
        ({"quantity": 3}, "less than or equal to 2"),
        ({"quantity": 0}, "greater than or equal to 1"),
        ({"quantity": True}, "valid integer"),
        ({"deadline": "07:59"}, "'07:59' is before the day starts at 08:00"),
        ({"deadline": "24:00"}, "expected minutes or 'HH:MM', got '24:00'"),
        ({"deadline": "360"}, "expected minutes or 'HH:MM'"),
        ({"deadline": "14:00\n"}, "expected minutes or 'HH:MM'"),
        ({"deadline": -1}, "greater than or equal to 0"),
        ({"deadline": True}, "valid integer"),
        ({"deadline": 360.0}, "valid integer"),
        ({"release": False}, "valid integer"),
        ({"release": 361}, "order 'A': deadline (minute 360) is before release (minute 361)"),
        ({"priority": 1}, "Extra inputs are not permitted"),
    ],
)
def test_rejects_a_bad_order(
    tmp_path: Path, factory: Factory, changes: dict[str, Any], message: str
) -> None:
    data = sample_data()
    data["orders"][0] = {"id": "A", "model": "City", "quantity": 1, "deadline": 360} | changes
    error = error_for(tmp_path, factory, data)
    assert error.startswith("orders.0")
    assert message in error


def test_rejects_duplicate_order_ids(tmp_path: Path, factory: Factory) -> None:
    data = sample_data()
    data["orders"][1]["id"] = "O1"
    assert error_for(tmp_path, factory, data) == "orders: duplicate id 'O1'"


def test_day_needs_a_seed_or_a_source(tmp_path: Path, factory: Factory) -> None:
    data = sample_data()
    del data["source"]
    assert error_for(tmp_path, factory, data) == "day: needs a seed or a source"


def test_validating_without_a_factory_fails() -> None:
    with pytest.raises(ValidationError, match="context"):
        Order(id="A", model="City", quantity=1, deadline=360)


def test_json_schema_accepts_both_time_forms() -> None:
    deadline = Day.model_json_schema()["$defs"]["Order"]["properties"]["deadline"]
    assert {option["type"] for option in deadline["anyOf"]} == {"integer", "string"}


def test_order_names_are_normalised_to_nfc(tmp_path: Path, factory: Factory) -> None:
    data = sample_data()
    data["id"] = "de\u0301mo"
    data["orders"][0]["id"] = "n\u00b0e\u0301"
    accented = json.loads((DATA / "factory.json").read_text(encoding="utf-8"))
    accented["models"]["V\u00e9lo"] = accented["models"]["City"]
    factory_file = tmp_path / "factory.json"
    factory_file.write_text(json.dumps(accented), encoding="utf-8")
    data["orders"][0]["model"] = "Ve\u0301lo"
    path = tmp_path / "day.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    day = load_day(path, load_factory(factory_file))

    assert day.id == "d\u00e9mo"
    assert (day.orders[0].id, day.orders[0].model) == ("n\u00b0\u00e9", "V\u00e9lo")


def test_rejects_order_ids_equal_after_normalising(tmp_path: Path, factory: Factory) -> None:
    data = sample_data()
    data["orders"][0]["id"] = "\u00e9"
    data["orders"][1]["id"] = "e\u0301"
    assert error_for(tmp_path, factory, data) == "orders: duplicate id '\u00e9'"


@pytest.mark.parametrize("name", ["", "   ", "\ud800"])
@pytest.mark.parametrize("field", ["id", "orders.0.id", "orders.0.model"])
def test_rejects_blank_and_unencodable_day_names(
    tmp_path: Path, factory: Factory, field: str, name: str
) -> None:
    data = sample_data()
    target = data["orders"][0] if field.startswith("orders") else data
    target[field.split(".")[-1]] = name
    assert error_for(tmp_path, factory, data).startswith(f"{field}:")


@pytest.mark.parametrize("clock", ["1\u0664:00", "14:0\u0660", "\uff11\uff14:00"])
def test_rejects_non_ascii_digits_in_a_time(factory: Factory, clock: str) -> None:
    with pytest.raises(ValidationError, match="expected minutes or 'HH:MM'"):
        make_order(factory, deadline=clock)


@pytest.mark.parametrize("source", ["", "   ", "\ud800"])
def test_rejects_a_blank_source(tmp_path: Path, factory: Factory, source: str) -> None:
    data = sample_data()
    data["source"] = source
    assert error_for(tmp_path, factory, data).startswith("source:")
