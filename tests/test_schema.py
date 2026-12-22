import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from bikefactory.schema import SCHEMA_MODELS, render_schema, stale_schemas, write_schemas

ROOT = Path(__file__).parents[1]
FACTORY_FILE = ROOT / "data" / "factory.json"
DAY_FILE = ROOT / "data" / "days" / "sample-day.json"


def read(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def validator(name: str) -> Draft202012Validator:
    schema = read(ROOT / "schemas" / name)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def test_checked_in_schemas_are_current() -> None:
    stale = stale_schemas(ROOT / "schemas")
    assert stale == [], f"stale: {stale}, run `uv run bikefactory schema`"


def test_missing_and_changed_files_are_stale(tmp_path: Path) -> None:
    assert [path.name for path in stale_schemas(tmp_path)] == list(SCHEMA_MODELS)
    factory_schema, day_schema = write_schemas(tmp_path)
    assert stale_schemas(tmp_path) == []
    day_schema.write_text("{}\n", encoding="utf-8")
    assert stale_schemas(tmp_path) == [day_schema]


@pytest.mark.parametrize("model", SCHEMA_MODELS.values())
def test_rendering_has_sorted_keys_and_a_trailing_newline(model: type) -> None:
    text = render_schema(model).decode("utf-8")
    data = json.loads(text)
    assert text == json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


@pytest.mark.parametrize(
    ("schema", "file"),
    [("factory.schema.json", FACTORY_FILE), ("day.schema.json", DAY_FILE)],
)
def test_data_files_validate(schema: str, file: Path) -> None:
    validator(schema).validate(read(file))


def test_times_may_be_clock_text_or_minutes() -> None:
    day = read(DAY_FILE)
    day["orders"][0] |= {"release": 0, "deadline": 360}
    day["orders"][1] |= {"release": "08:00", "deadline": "10:00"}
    validator("day.schema.json").validate(day)


def test_an_invalid_factory_file_does_not_validate() -> None:
    factory = read(FACTORY_FILE)
    factory["orders_per_day"] = 0
    factory["workers"]["Ana"]["Cut"] = "fast"
    factory["colour"] = "red"
    assert len(list(validator("factory.schema.json").iter_errors(factory))) == 3


def test_an_invalid_day_file_does_not_validate() -> None:
    day = read(DAY_FILE)
    del day["id"]
    day["orders"][0]["quantity"] = 3
    day["orders"][1]["deadline"] = "25:00"
    assert len(list(validator("day.schema.json").iter_errors(day))) == 3
