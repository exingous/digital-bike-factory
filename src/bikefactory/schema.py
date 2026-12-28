"""JSON Schemas of the two input files, generated from the pydantic models (D-008). Those have the
names and the types of a factory. Its limits come from Rust, which refuses what is beyond them.

They describe what a file may contain (pydantic's validation mode), so a time may be
written as "HH:MM" or as whole minutes. docs/data-format.md lists what they cannot check.
"""

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import bikefactory_core
from pydantic import BaseModel
from pydantic.json_schema import GenerateJsonSchema

from bikefactory.factory import Factory
from bikefactory.orders import Day

SCHEMA_DIR = Path("schemas")  # relative to the repository root
SCHEMA_MODELS: dict[str, type[BaseModel]] = {
    "factory.schema.json": Factory,
    "day.schema.json": Day,
}


def render_schema(model: type[BaseModel]) -> bytes:
    """One schema as file content: UTF-8, sorted keys, trailing newline."""
    schema = model.model_json_schema(mode="validation")
    schema["$schema"] = GenerateJsonSchema.schema_dialect
    if model is Factory:
        for place, word, limit in bikefactory_core.factory_limits():
            _entry(schema, place)[word] = int(limit) if limit.is_integer() else limit
    text = json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False)
    return f"{text}\n".encode()


def _entry(schema: dict[str, Any], place: Iterable[str]) -> dict[str, Any]:
    """What the schema says about the entry at this place. `*` is each of a list or of names."""
    here = schema
    for name in place:
        here = (
            here["properties"][name]
            if name != "*"
            else here.get("items") or here["additionalProperties"]
        )
        here = here.get("anyOf", [here])[0]  # one that can also be null
        if "$ref" in here:
            here = schema["$defs"][here["$ref"].removeprefix("#/$defs/")]
    return here


def write_schemas(directory: Path = SCHEMA_DIR) -> list[Path]:
    """Write both schema files and return their paths."""
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, model in SCHEMA_MODELS.items():
        path = directory / name
        path.write_bytes(render_schema(model))
        paths.append(path)
    return paths


def stale_schemas(directory: Path = SCHEMA_DIR) -> list[Path]:
    """The schema files that are missing or differ from the models."""
    return [
        directory / name
        for name, model in SCHEMA_MODELS.items()
        if not (directory / name).is_file()
        or (directory / name).read_bytes() != render_schema(model)
    ]
