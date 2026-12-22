"""Command line: `bikefactory show factory|day` and `bikefactory schema` (D-012).

Every number comes from the loaders and from durations.py: this module only lays out text.
"""

import argparse
import sys
import unicodedata
from collections.abc import Callable, Sequence
from pathlib import Path

from bikefactory.durations import effective_duration, eligible_workers, raw_load
from bikefactory.factory import DataError, Factory, load_factory
from bikefactory.orders import Day, format_time, load_day, parse_time
from bikefactory.schema import SCHEMA_DIR, stale_schemas, write_schemas

DEFAULT_FACTORY = Path("data/factory.json")
MINUTES_PER_DAY = 24 * 60

Handler = Callable[[argparse.Namespace], str]


class CheckFailed(Exception):
    """A check found a problem: exit code 1, with the message on stderr."""


def _clock(minutes: int, day_start: str) -> str:
    """HH:MM for a time counted from the day start; past midnight it reads "+1d HH:MM"."""
    after_midnight = parse_time(day_start, "00:00") + minutes
    days, rest = divmod(after_midnight, MINUTES_PER_DAY)
    text = format_time(rest, "00:00")
    return f"+{days}d {text}" if days else text


def _table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    """Left-aligned columns, each padded to its widest cell.

    Text is put in Unicode NFC first, so "Chloé" counts as 5 characters even if the file
    stores the accent as a separate combining character.
    """
    cells = [[_text(value) for value in row] for row in [headers, *rows]]
    widths = [max(len(row[column]) for row in cells) for column in range(len(headers))]
    lines = [
        "  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True))
        for row in cells
    ]
    return "\n".join(line.rstrip() for line in lines)


def _text(value: object) -> str:
    return unicodedata.normalize("NFC", str(value))


def _render_factory(factory: Factory) -> str:
    start = factory.day.start
    steps = [
        [
            step,
            ", ".join(machine.id for machine in factory.machines if machine.step == step),
            ", ".join(eligible_workers(factory, step)),
        ]
        for step in factory.steps
    ]
    base = [
        [name, *(durations[step] for step in factory.steps)]
        for name, durations in factory.models.items()
    ]
    workers = [
        [
            worker,
            step,
            speed,
            *(effective_duration(factory, model, step, worker) for model in factory.models),
        ]
        for worker, skills in factory.workers.items()
        for step, speed in skills.items()
    ]
    return "\n\n".join(
        [
            f"Day: {start} to {_clock(factory.day.length_minutes, start)} "
            f"({factory.day.length_minutes} minutes), {factory.orders_per_day} orders per day",
            "Steps, in order:\n" + _table(["Step", "Machines", "Workers"], steps),
            "Base minutes per bike:\n" + _table(["Model", *factory.steps], base),
            "Workers (effective minutes per bike):\n"
            + _table(["Worker", "Step", "Speed", *factory.models], workers),
        ]
    )


def _show_factory(args: argparse.Namespace) -> str:
    return _render_factory(load_factory(args.factory))


def _render_day(factory: Factory, day: Day) -> str:
    start = factory.day.start
    orders = [
        [
            order.id,
            order.model,
            order.quantity,
            _clock(order.release, start),
            _clock(order.deadline, start),
        ]
        for order in day.orders
    ]
    return "\n\n".join(
        [
            f"Day {day.id}:\n" + _table(["Order", "Model", "Qty", "Release", "Deadline"], orders),
            f"Raw load: {raw_load(factory, day.orders)}",
        ]
    )


def _show_day(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    return _render_day(factory, load_day(args.file, factory))


def _schema(args: argparse.Namespace) -> str:
    if not SCHEMA_DIR.is_dir():
        raise FileNotFoundError(f"no {SCHEMA_DIR}/ folder here: run from the repository root")
    if not args.check:
        return "\n".join(f"wrote {path}" for path in write_schemas())
    stale = stale_schemas()
    if stale:
        raise CheckFailed(
            "\n".join(f"stale schema: {path} (run `bikefactory schema`)" for path in stale)
        )
    return "schemas are current"


def _add_factory_option(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--factory",
        type=Path,
        default=DEFAULT_FACTORY,
        metavar="PATH",
        help="factory file (default: data/factory.json)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bikefactory", description="Print the digital bike factory and its days."
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    show = commands.add_parser("show", help="print the factory or a day")
    what = show.add_subparsers(dest="what", required=True, metavar="WHAT")

    factory = what.add_parser("factory", help="print the steps, durations and workers")
    _add_factory_option(factory)
    factory.set_defaults(handler=_show_factory)

    day = what.add_parser("day", help="print a day's orders and raw load")
    day.add_argument("file", type=Path, metavar="FILE", help="day file, e.g. data/days/*.json")
    _add_factory_option(day)
    day.set_defaults(handler=_show_day)

    schema = commands.add_parser("schema", help="write the JSON Schemas of the data files")
    schema.add_argument(
        "--check", action="store_true", help="write nothing; exit 1 if a schema file is stale"
    )
    schema.set_defaults(handler=_schema)

    return parser


def _never_fail_to_print() -> None:
    """Escape what the terminal's encoding lacks (e.g. "é" in an ASCII locale)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)  # replaced streams may lack it
        if reconfigure is not None:
            reconfigure(errors="backslashreplace")


def main(argv: Sequence[str] | None = None) -> int:
    _never_fail_to_print()
    args = build_parser().parse_args(argv)
    handler: Handler = args.handler
    try:
        text = handler(args)
    except CheckFailed as failure:
        print(failure, file=sys.stderr)
        return 1
    except (DataError, OSError) as error:  # OSError: a missing or unreadable file
        print(f"bikefactory: error: {error}", file=sys.stderr)
        return 2
    print(text)
    return 0
