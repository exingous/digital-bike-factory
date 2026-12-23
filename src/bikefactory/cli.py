"""Command line: `bikefactory show factory|day`, `run` and `schema` (D-012).

Every number comes from the loaders, durations.py and results.py: this module and report.py only
lay out text.
"""

import argparse
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from bikefactory.durations import effective_duration, eligible_workers, raw_load
from bikefactory.factory import DataError, Factory, load_factory
from bikefactory.orders import Day, load_day
from bikefactory.report import journey, summary
from bikefactory.schema import SCHEMA_DIR, stale_schemas, write_schemas
from bikefactory.simulator import Simulation, draw_breakdowns, draw_variation
from bikefactory.text import clock, table

DEFAULT_FACTORY = Path("data/factory.json")

Handler = Callable[[argparse.Namespace], str]


class CheckFailed(Exception):
    """A check found a problem: exit code 1, with the message on stderr."""


def _by_step(factory: Factory, header: str, rows: Mapping[str, Mapping[str, float]]) -> str:
    """One row per name and one column per step; one space apart, to fit in 80 columns."""
    return table(
        [header, *factory.steps],
        [[name, *(row.get(step, "-") for step in factory.steps)] for name, row in rows.items()],
        gap=1,
    )


def _shifts(factory: Factory) -> str:
    rows = [
        [
            name,
            f"{shift.start} to {shift.end}",
            sum(worker.shift == name for worker in factory.workers.values()),
            ", ".join(who for who, m in factory.mechanics.items() if m.shift == name) or "-",
        ]
        for name, shift in factory.shifts.items()
    ]
    return table(["Shift", "Hours", "Workers", "Mechanics"], rows)


def _steps(factory: Factory) -> str:
    rows = []
    for step in factory.steps:
        shifts = [factory.workers[name].shift for name in eligible_workers(factory, step)]
        machines = ", ".join(machine.id for machine in factory.machines if machine.step == step)
        rows.append([step, machines, *(shifts.count(shift) for shift in factory.shifts)])
    return table(["Step", "Machines", *factory.shifts], rows)


def _range(shortest: float, longest: float, unit: str) -> str:
    ends = dict.fromkeys([f"{shortest:.4g}", f"{longest:.4g}"])  # one number if they are equal
    return f"{' to '.join(ends)} {unit}"


def _breakdowns(factory: Factory) -> str:
    rows = []
    for size, breakdown in factory.breakdowns.items():
        work, wait = breakdown.hands_on_minutes, breakdown.wait_for_part_hours
        total = (
            work.shortest / 60 + (wait.shortest if wait else 0),
            work.longest / 60 + (wait.longest if wait else 0),
        )
        rows.append(
            [
                size,
                f"{breakdown.average_per_day:g}",
                _range(work.shortest, work.longest, "min"),
                _range(wait.shortest, wait.longest, "h") if wait else "-",
                _range(*total, "h"),
            ]
        )
    return table(["Size", "Per day", "Hands-on", "Waiting", "Total"], rows)


def _worker_minutes(factory: Factory) -> str:
    rows = [
        [
            name,
            step,
            speed,
            *(
                effective_duration(factory, bike, step, name) if step in model.minutes else "-"
                for bike, model in factory.models.items()
            ),
        ]
        for name, worker in factory.workers.items()
        for step, speed in worker.speed.items()
    ]
    return table(["Worker", "Step", "Speed", *factory.models], rows)


def _render_factory(factory: Factory, with_worker_minutes: bool) -> str:
    models = {name: model.minutes for name, model in factory.models.items()}
    parts = [
        f"{factory.orders_per_day} orders per day\n"
        f"{len(factory.steps)} steps, {len(factory.machines)} machines, "
        f"{len(factory.models)} models, {len(factory.workers)} workers, "
        f"{len(factory.mechanics)} mechanics",
        _shifts(factory),
        "Steps, in order, and how many workers of each shift can do them:\n" + _steps(factory),
        "Base minutes per bike (- = the bike skips this step):\n"
        + _by_step(factory, "Model", models),
        f"Typical variation around these times: {factory.step_time_variation_percent:g}%\n"
        f"Colour change at {factory.paint_change.step}: {factory.paint_change.minutes} minutes",
    ]
    for shift in factory.shifts:
        speeds = {name: w.speed for name, w in factory.workers.items() if w.shift == shift}
        if speeds:
            parts.append(
                f"{shift} workers, speed at each step (1.2 = 20% faster, - = cannot do it):\n"
                + _by_step(factory, "Worker", speeds)
            )
    if factory.breakdowns:
        parts.append(
            "Breakdowns in the whole factory, on average. The wait for a part runs day and\n"
            "night, and the mechanic is free meanwhile. Only hands-on work stops for the\n"
            "night: that, or a busy mechanic, makes a repair longer than the total.\n"
            + _breakdowns(factory)
        )
    else:
        parts.append("Machines never break down.")
    if with_worker_minutes:
        parts.append(
            "Minutes per bike for each worker, speed included:\n" + _worker_minutes(factory)
        )
    return "\n\n".join(parts)


def _show_factory(args: argparse.Namespace) -> str:
    return _render_factory(load_factory(args.factory), args.minutes)


def _render_day(factory: Factory, day: Day, factory_file: str | Path) -> str:
    start = factory.opens
    coloured = any(order.colour for order in day.orders)
    orders = [
        [
            order.id,
            order.model,
            order.quantity,
            *([order.colour or "-"] if coloured else []),
            clock(order.release, start),
            clock(order.deadline, start),
        ]
        for order in day.orders
    ]
    headers = ["Order", "Model", "Qty", *(["Colour"] if coloured else []), "Release", "Deadline"]
    return "\n\n".join(
        [
            f"Day {day.id}, in the factory of {factory_file}:\n" + table(headers, orders),
            f"Raw load: {raw_load(factory, day.orders)}",
        ]
    )


def _show_day(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    return _render_day(factory, load_day(args.file, factory), args.factory)


def _run(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    days = [load_day(file, factory) for file in args.files]
    run = Simulation(
        factory,
        days,
        draw_variation(factory, days, args.seed),
        draw_breakdowns(factory, args.seed, len(days)),
    )
    run.play()
    if args.order is not None:
        return journey(factory, days, run, args.order)
    what = f"Day {days[0].id}" if len(days) == 1 else f"{len(days)} days in a row"
    head = (
        f"{what}, in the factory of {args.factory}, seed {args.seed}.\n"
        "Jobs: closest deadline first, then the fastest worker. "
        "Mechanic: first broken first."
    )
    return f"{head}\n\n{summary(factory, days, run)}"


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

    factory = what.add_parser(
        "factory", help="print the shifts, steps, bikes, workers and breakdowns"
    )
    _add_factory_option(factory)
    factory.add_argument(
        "--minutes",
        action="store_true",
        help="add how long each worker takes on each bike (wide for the large factory)",
    )
    factory.set_defaults(handler=_show_factory)

    day = what.add_parser("day", help="print a day's orders and raw load")
    day.add_argument("file", metavar="FILE", help="day file, e.g. data/days/*.json")
    _add_factory_option(day)
    day.set_defaults(handler=_show_day)

    run = commands.add_parser("run", help="play a day, or several, and say what happened")
    run.add_argument("files", nargs="+", metavar="FILE", help="day file; several are days in a row")
    _add_factory_option(run)
    run.add_argument(
        "--seed", type=int, default=1, help="draws the step times and breakdowns (default: 1)"
    )
    run.add_argument(
        "--order",
        metavar="ID",
        help='print the journey of this order instead, e.g. O3, or "day 2 O3" with several days',
    )
    run.set_defaults(handler=_run)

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
