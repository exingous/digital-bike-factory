import json
from pathlib import Path

import pytest

from bikefactory.durations import DurationError, effective_duration, eligible_workers
from bikefactory.factory import Factory, load_factory

PATH = Path(__file__).parent.parent / "data" / "factory.json"
FACTORY = load_factory(PATH)

# Hand-computed minutes for one bike: ceil(base / speed). None: the worker lacks the skill.
TABLE = [
    # worker, step, City, Kids
    ("Ana", "Cut", 17, 9),  # 20/1.2, 10/1.2
    ("Ana", "Weld", None, None),
    ("Ana", "Paint", None, None),
    ("Ana", "Assemble", 44, 25),  # 35/0.8, 20/0.8
    ("Ben", "Cut", None, None),
    ("Ben", "Weld", 25, 13),  # 30/1.2, 15/1.2
    ("Ben", "Paint", 25, 20),  # 25/1.0, 20/1.0
    ("Ben", "Assemble", None, None),
    ("Chloé", "Cut", None, None),
    ("Chloé", "Weld", None, None),
    ("Chloé", "Paint", 25, 20),  # 25/1.0, 20/1.0
    ("Chloé", "Assemble", 30, 17),  # 35/1.2, 20/1.2
]
CASES = [
    (model, step, worker, minutes)
    for worker, step, city, kids in TABLE
    for model, minutes in (("City", city), ("Kids", kids))
]


def test_table_covers_the_data_file() -> None:
    expected = {(m, s, w) for m in FACTORY.models for s in FACTORY.steps for w in FACTORY.workers}
    assert {case[:3] for case in CASES} == expected


@pytest.mark.parametrize(("model", "step", "worker", "minutes"), CASES)
def test_effective_duration(model: str, step: str, worker: str, minutes: int | None) -> None:
    if minutes is None:
        with pytest.raises(DurationError, match=f"'{worker}' cannot do step '{step}'"):
            effective_duration(FACTORY, model, step, worker)
    else:
        assert effective_duration(FACTORY, model, step, worker) == minutes


def test_quantity_multiplies_the_rounded_time() -> None:
    # 2 x ceil(35 / 1.2) = 60, whereas ceil(2 x 35 / 1.2) would be 59.
    assert effective_duration(FACTORY, "City", "Assemble", "Chloé", 2) == 60


def test_no_float_error() -> None:
    # In floats 21 / 0.7 is 30.000000000000004, so a naive ceil gives 31.
    data = json.loads(PATH.read_text(encoding="utf-8"))
    data["models"]["City"]["Cut"] = 21
    data["workers"]["Ana"]["Cut"] = 0.7
    factory = Factory.model_validate(data)
    assert effective_duration(factory, "City", "Cut", "Ana") == 30


@pytest.mark.parametrize(
    ("model", "step", "worker", "message"),
    [
        ("Road", "Cut", "Ana", "unknown model 'Road'"),
        ("City", "Sand", "Ana", "unknown step 'Sand'"),
        ("City", "Cut", "Dan", "unknown worker 'Dan'"),
    ],
)
def test_unknown_names(model: str, step: str, worker: str, message: str) -> None:
    with pytest.raises(DurationError, match=message):
        effective_duration(FACTORY, model, step, worker)


@pytest.mark.parametrize(
    ("step", "names"),
    [
        ("Cut", ("Ana",)),
        ("Weld", ("Ben",)),
        ("Paint", ("Ben", "Chloé")),
        ("Assemble", ("Ana", "Chloé")),
    ],
)
def test_eligible_workers(step: str, names: tuple[str, ...]) -> None:
    assert eligible_workers(FACTORY, step) == names


def test_eligible_workers_unknown_step() -> None:
    with pytest.raises(DurationError, match="unknown step 'Sand'"):
        eligible_workers(FACTORY, "Sand")
