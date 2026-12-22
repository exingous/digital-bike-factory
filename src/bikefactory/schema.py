"""JSON Schemas of the two input files, generated from the pydantic models (D-008).

They describe what a file may contain (pydantic's validation mode), so a time may be
written as "HH:MM" or as whole minutes. docs/data-format.md lists what they cannot check.
"""

import json
from pathlib import Path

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
    text = json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False)
    return f"{text}\n".encode()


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
