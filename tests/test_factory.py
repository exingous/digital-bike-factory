import copy
import json
import pickle
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from bikefactory.factory import Factory, FactoryError, load_factory

FACTORY_FILE = Path(__file__).parents[1] / "data" / "factory.json"

Data = dict[str, Any]


@pytest.fixture
def factory() -> Factory:
    return load_factory(FACTORY_FILE)


def error_for(tmp_path: Path, break_it: Callable[[Data], object]) -> str:
    """Break a copy of the real factory file and return the loader's message."""
    data = json.loads(FACTORY_FILE.read_text(encoding="utf-8"))
    break_it(data)
    broken = tmp_path / "factory.json"
    broken.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(FactoryError) as caught:
        load_factory(broken)
    return str(caught.value)


def test_loads_the_factory(factory: Factory) -> None:
    assert factory.steps == ("Cut", "Weld", "Paint", "Assemble")
    assert len(factory.machines) == 4
    assert list(factory.workers) == ["Ana", "Ben", "Chloé"]
    assert list(factory.models) == ["City", "Kids"]


def test_loaded_objects_are_immutable(factory: Factory) -> None:
    with pytest.raises(ValidationError):
        factory.orders_per_day = 1
    with pytest.raises(ValidationError):
        factory.machines[0].step = "Weld"
    with pytest.raises(TypeError):
        factory.models["City"]["Cut"] = 1  # type: ignore[index]
    with pytest.raises(TypeError):
        del factory.workers["Ana"]  # type: ignore[attr-defined]


def test_factory_survives_copy_pickle_and_dump(factory: Factory) -> None:
    assert copy.deepcopy(factory) == factory
    assert pickle.loads(pickle.dumps(factory)) == factory
    assert Factory.model_validate(factory.model_dump()) == factory


def test_factory_dumps_to_json(factory: Factory) -> None:
    data = json.loads(FACTORY_FILE.read_text(encoding="utf-8"))
    assert factory.model_dump(mode="json") == data
    assert Factory.model_validate_json(factory.model_dump_json()) == factory


@pytest.mark.parametrize(
    ("break_it", "message"),
    [
        (
            lambda d: d["machines"][0].update(step="Cutt"),
            "machines.0.step: unknown step 'Cutt'",
        ),
        (
            lambda d: d["workers"]["Ana"].update(Cutt=1.0),
            "workers.Ana.Cutt: unknown step",
        ),
        (
            lambda d: d["models"]["City"].update(Cutt=1),
            "models.City.Cutt: unknown step",
        ),
        (lambda d: d["machines"].pop(0), "machines: no machine for step 'Cut'"),
        (
            lambda d: d["workers"].pop("Ana"),
            "workers: no worker can do step 'Cut'",
        ),
        (
            lambda d: d["models"]["Kids"].pop("Weld"),
            "models.Kids.Weld: missing duration",
        ),
        (
            lambda d: d["workers"]["Ben"].update(Weld=0),
            "workers.Ben.Weld: Input should be greater than 0",
        ),
        (
            lambda d: d["models"]["City"].update(Paint=-5),
            "models.City.Paint: Input should be greater than 0",
        ),
        (
            lambda d: d["models"]["City"].update(Paint="25"),
            "models.City.Paint: Input should be a valid integer",
        ),
        (
            lambda d: d["machines"].append(d["machines"][0]),
            "machines: duplicate id 'cut'",
        ),
        (lambda d: d["steps"].append("Cut"), "steps: duplicate id 'Cut'"),
        (lambda d: d.update(colour="red"), "colour: Extra inputs are not permitted"),
        (
            lambda d: d["machines"][0].update(speed=2),
            "machines.0.speed: Extra inputs are not permitted",
        ),
        (lambda d: d.pop("day"), "day: Field required"),
    ],
)
def test_broken_file_names_the_field(
    tmp_path: Path, break_it: Callable[[Data], object], message: str
) -> None:
    assert message in error_for(tmp_path, break_it)


def test_all_problems_are_reported_together(tmp_path: Path) -> None:
    def break_it(data: Data) -> None:
        data["workers"]["Ana"]["Cutt"] = 1.0
        data["models"]["Kids"].pop("Weld")

    message = error_for(tmp_path, break_it)
    assert "workers.Ana.Cutt" in message
    assert "models.Kids.Weld" in message


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('{"workers": {"Ana": {}, "Ana": {}}}', "duplicate id 'Ana'"),
        ("{not json", "line 1"),
    ],
)
def test_unreadable_json(tmp_path: Path, text: str, message: str) -> None:
    broken = tmp_path / "factory.json"
    broken.write_text(text, encoding="utf-8")
    with pytest.raises(FactoryError, match=message):
        load_factory(broken)


@pytest.mark.parametrize("field", ["on_time_bonus", "late_penalty_per_minute"])
@pytest.mark.parametrize("value", ["100", 100.0, True])
def test_score_points_are_strict_integers(tmp_path: Path, field: str, value: object) -> None:
    message = error_for(tmp_path, lambda data: data["score_example"].update({field: value}))
    assert f"score_example.{field}" in message


NFC_NAME = "Chlo\u00e9"
NFD_NAME = "Chloe\u0301"


def test_names_are_normalised_to_nfc(tmp_path: Path) -> None:
    data = json.loads(FACTORY_FILE.read_text(encoding="utf-8"))
    # One step, written composed in `steps` and decomposed everywhere it is referred to.
    text = json.dumps(data, ensure_ascii=False).replace('"Cut"', '"De\u0301coupe"')
    text = text.replace('"steps": ["De\u0301coupe"', '"steps": ["D\u00e9coupe"')
    text = text.replace('"id": "cut"', '"id": "scie\u0301"').replace(NFC_NAME, NFD_NAME)
    path = tmp_path / "factory.json"
    path.write_text(text, encoding="utf-8")

    factory = load_factory(path)

    assert factory.steps[0] == "D\u00e9coupe"
    assert (factory.machines[0].id, factory.machines[0].step) == ("sci\u00e9", "D\u00e9coupe")
    assert "D\u00e9coupe" in factory.models["City"]
    assert "D\u00e9coupe" in factory.workers["Ana"]
    assert NFC_NAME in factory.workers


@pytest.mark.parametrize(
    ("break_it", "path"),
    [
        (lambda d: d["workers"].update({NFD_NAME: {"Cut": 1.0}}), "workers"),
        (lambda d: d["models"].update({"\u00e9": d["models"]["City"], "e\u0301": {}}), "models"),
        (lambda d: d["workers"]["Ana"].update({"\u00e9": 1.0, "e\u0301": 1.0}), "workers.Ana"),
        (lambda d: d["steps"].extend(["\u00e9", "e\u0301"]), "steps"),
        (
            lambda d: d["machines"].extend(
                [{"id": "\u00e9", "step": "Cut"}, {"id": "e\u0301", "step": "Cut"}]
            ),
            "machines",
        ),
    ],
)
def test_rejects_names_that_are_equal_after_normalising(
    tmp_path: Path, break_it: Callable[[Data], object], path: str
) -> None:
    message = error_for(tmp_path, break_it)
    assert path in message
    assert "duplicate" in message


@pytest.mark.parametrize("name", ["", "   ", "\t\n", "\ud800"])
@pytest.mark.parametrize(
    "break_it",
    [
        lambda d, name: d["steps"].append(name),
        lambda d, name: d["machines"].append({"id": name, "step": "Cut"}),
        lambda d, name: d["machines"].append({"id": "spare", "step": name}),
        lambda d, name: d["models"].update({name: d["models"]["City"]}),
        lambda d, name: d["workers"].update({name: {"Cut": 1.0}}),
        lambda d, name: d["workers"]["Ana"].update({name: 1.0}),
    ],
)
def test_rejects_blank_and_unencodable_names(
    tmp_path: Path, break_it: Callable[[Data, str], object], name: str
) -> None:
    error_for(tmp_path, lambda data: break_it(data, name))


def test_deeply_nested_json_is_a_data_error(tmp_path: Path) -> None:
    path = tmp_path / "factory.json"
    path.write_text("[" * 100_000, encoding="utf-8")
    with pytest.raises(FactoryError, match="nested too deeply"):
        load_factory(path)


def test_rejects_non_ascii_digits_in_the_day_start(tmp_path: Path) -> None:
    message = error_for(tmp_path, lambda data: data["day"].update(start="0\u0668:00"))
    assert message.startswith("day.start")
