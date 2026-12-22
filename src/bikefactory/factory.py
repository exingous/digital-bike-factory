"""Load data/factory.json into validated, immutable objects (D-008)."""

import json
import textwrap
import unicodedata
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Annotated, Any, TypeVar

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    ValidationError,
    WrapSerializer,
    model_validator,
)

V = TypeVar("V")


class FrozenMap(Mapping[str, V]):
    """A read-only dict that can still be copied and pickled."""

    def __init__(self, data: Mapping[str, V]) -> None:
        self._data = dict(data)

    def __getitem__(self, key: str) -> V:
        return self._data[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __repr__(self) -> str:
        return repr(self._data)


def _thaw(value: Mapping[str, Any], handler: SerializerFunctionWrapHandler) -> Any:
    # The handler goes on into the values, so nested FrozenMaps are turned into dicts too.
    return handler(dict(value))


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _check_name(name: str) -> str:
    if not name.strip():
        raise ValueError("name is blank")
    return _nfc(name)


# Every name that is a key or a reference. NFC, so that two spellings of "é" are one name;
# min_length also makes pydantic reject lone surrogates.
Name = Annotated[str, Field(min_length=1), AfterValidator(_check_name)]


def _reject_merged_names(value: Any) -> Any:
    # Keys that differ only in their Unicode form would silently merge into one.
    if isinstance(value, Mapping):
        errors = _duplicates("names", [_nfc(key) for key in value if isinstance(key, str)])
        if errors:
            raise ValueError("\n".join(errors))
    return value


# A non-empty mapping in the file, a FrozenMap once loaded.
Frozen = Annotated[
    Mapping[Name, V],
    Field(min_length=1),
    BeforeValidator(_reject_merged_names),
    AfterValidator(FrozenMap),
    WrapSerializer(_thaw),
]
Points = Annotated[int, Field(strict=True)]
Count = Annotated[int, Field(strict=True, gt=0)]
Minutes = Annotated[int, Field(strict=True, gt=0)]
Speed = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]
CLOCK_PATTERN = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"
ClockTime = Annotated[str, Field(pattern=CLOCK_PATTERN)]  # "HH:MM"


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class WorkDay(_Record):
    start: ClockTime
    length_minutes: Minutes


class Machine(_Record):
    id: Name
    step: Name


class ScoreExample(_Record):
    """Scoring numbers; how they are applied is still open (Q10)."""

    on_time_bonus: Points
    late_penalty_per_minute: Points


class Factory(_Record):
    day: WorkDay
    orders_per_day: Count
    steps: Annotated[tuple[Name, ...], Field(min_length=1)]  # in production order
    machines: tuple[Machine, ...]
    models: Frozen[Frozen[Minutes]]  # model -> step -> base minutes per bike
    workers: Frozen[Frozen[Speed]]  # worker -> step -> speed factor
    score_example: ScoreExample

    @model_validator(mode="after")
    def _check_references(self) -> "Factory":
        errors = [
            *_duplicates("steps", self.steps),
            *_duplicates("machines", [machine.id for machine in self.machines]),
            *_unknown_steps(self),
            *_steps_without_machine(self),
            *_steps_without_worker(self),
            *_models_missing_steps(self),
        ]
        if errors:
            raise ValueError("\n".join(errors))
        return self


def _duplicates(field: str, ids: tuple[str, ...] | list[str]) -> list[str]:
    repeated = dict.fromkeys(i for i in ids if ids.count(i) > 1)
    return [f"{field}: duplicate id '{i}'" for i in repeated]


def _unknown_steps(factory: Factory) -> list[str]:
    used = [(f"machines.{n}.step", m.step) for n, m in enumerate(factory.machines)]
    for name, durations in factory.models.items():
        used += [(f"models.{name}.{step}", step) for step in durations]
    for name, speeds in factory.workers.items():
        used += [(f"workers.{name}.{step}", step) for step in speeds]
    return [f"{path}: unknown step '{step}'" for path, step in used if step not in factory.steps]


def _steps_without_machine(factory: Factory) -> list[str]:
    covered = {machine.step for machine in factory.machines}
    return [
        f"machines: no machine for step '{step}'" for step in factory.steps if step not in covered
    ]


def _steps_without_worker(factory: Factory) -> list[str]:
    covered = {step for speeds in factory.workers.values() for step in speeds}
    return [
        f"workers: no worker can do step '{step}'" for step in factory.steps if step not in covered
    ]


def _models_missing_steps(factory: Factory) -> list[str]:
    return [
        f"models.{name}.{step}: missing duration"
        for name, durations in factory.models.items()
        for step in factory.steps
        if step not in durations
    ]


class DataError(ValueError):
    """A data file is invalid; the message has one line per problem."""


class FactoryError(DataError):
    """The factory file is invalid."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    # json.loads would silently keep only the last of two equal keys.
    errors = _duplicates("json", [key for key, _ in pairs])
    if errors:
        raise ValueError("\n".join(errors))
    return dict(pairs)


def _describe(error: ValidationError) -> str:
    lines = []
    for problem in error.errors():
        # pydantic counts the items left after dropping the invalid ones, so a list whose
        # items are all wrong is also "too short". Only report a list that is really empty.
        if problem["type"] == "too_short" and problem["input"]:
            continue
        path = ".".join(str(part) for part in problem["loc"])
        message = problem["msg"].removeprefix("Value error, ")
        if problem["type"] == "too_short":
            message = "the list is empty, it needs at least 1 entry"
        # Errors from _check_references have no location: they carry their own.
        lines.append(f"{path}: {message}" if path else message)
    return "\n".join(lines)


def _load[R: _Record](
    path: str | Path,
    record: type[R],
    error_type: type[DataError],
    context: dict[str, Any] | None = None,
) -> R:
    """Read a JSON file into a record, raising error_type if it is invalid.

    The message names the file as `path` was given; so does the OSError of a missing one.
    """

    def invalid(problems: str) -> DataError:
        return error_type(f"{path}:\n{textwrap.indent(problems, '  ')}")

    try:
        # Not Path(path): that would rewrite "./x.json" to "x.json" in an OSError.
        with open(path, encoding="utf-8") as file:
            text = file.read()
        data = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
        return record.model_validate(data, context=context)
    except ValidationError as error:
        raise invalid(_describe(error)) from error
    except ValueError as error:  # not UTF-8, not JSON, or a duplicate key
        raise invalid(str(error)) from error
    except RecursionError as error:
        raise invalid("JSON is nested too deeply") from error


def load_factory(path: str | Path) -> Factory:
    """Read and validate a factory file, raising FactoryError if it is invalid."""
    return _load(path, Factory, FactoryError)
