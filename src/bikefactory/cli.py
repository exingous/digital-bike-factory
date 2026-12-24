"""Command line: `bikefactory show factory|floor|money|day|genetic|paint|training`, `run`,
`money`, `compare`, `tune`, `train genetic|network|paint|all`, `studio`, `publish`, `judge` and
`schema` (D-012).

Every number comes from the loaders, workload.py, the Rust code, results.py, comparison.py,
genetic.py, learning.py and final.py: this module, report.py, money_report.py and final_report.py
only lay out text.
"""

import argparse
import dataclasses
import os
import shlex
import signal
import sys
import textwrap
import time
import webbrowser
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import nullcontext
from pathlib import Path
from typing import get_args

from bikefactory_core import minutes_for_job

from bikefactory.comparison import (
    FEWEST_WEEKS,
    FINAL_WEEKS,
    KINDS,
    ComparedPool,
    Comparison,
    compare,
    difference,
    usual_weeks,
)
from bikefactory.factory import (
    DataError,
    Factory,
    FactoryMap,
    Money,
    _load,
    floor_map,
    load_factory,
)
from bikefactory.final import (
    CHOOSING_WEEKS,
    FOLDER,
    PARTS,
    SEEDS,
    BigTraining,
    choose,
    play_final,
    players,
)
from bikefactory.final_report import choice_table, progress_line, report
from bikefactory.genetic import GENERATIONS as GENETIC_GENERATIONS
from bikefactory.genetic import (
    JUDGING_WEEKS,
    UNSEEN_WEEKS,
    Evolution,
    begin_evolution,
    duel,
    evolve,
    load_evolution,
    points_lost_without,
)
from bikefactory.learning import (
    GENERATIONS,
    PAINT_GENERATIONS,
    POINTS_PER_COLOUR_CHANGE,
    SLIDER_WEEKS,
    Training,
    begin,
    begin_saving_paint,
    course,
    learn,
    load_training,
    play_slider_weeks,
    play_unseen_weeks,
)
from bikefactory.learning import UNSEEN_WEEKS as UNSEEN_BY_THE_NETWORK
from bikefactory.money import money_of
from bikefactory.money_report import earned, paid_for, price_list
from bikefactory.orders import Day, day_text, load_day
from bikefactory.records import (
    REPORT_FILE,
    RUNS_FILES,
    add_to_runs,
    check_runs_file,
    code_version,
    played_before,
)
from bikefactory.report import journey, summary
from bikefactory.rules import (
    ABOUT,
    COURSE_FILE,
    EXPERT_FILE,
    FACTS,
    GENETIC_FILE,
    NETWORK_FILE,
    Method,
    Network,
    Rule,
    RuleName,
    Weights,
    _with_fingerprints,
    can_save_paint,
    load_expert,
    load_genetic,
    load_network,
    load_network_and_note,
    method_called,
    save_expert,
    save_genetic,
    save_network,
    save_painter,
)
from bikefactory.runs import WEEK, Kind, Pool, PoolError, Run, Runs, training
from bikefactory.schema import SCHEMA_DIR, stale_schemas, write_schemas
from bikefactory.simulator import (
    HALF_OF_THE_CORES,
    Simulation,
    Summary,
    average,
    draw_breakdowns,
    draw_variation,
)
from bikefactory.studio import training_room
from bikefactory.text import amount, clock, count, table
from bikefactory.training_file import alone, let_others_go_first, save_training
from bikefactory.tuning import ROUNDS, WEEKS_A_ROUND, tune
from bikefactory.watch import Watched, page_server
from bikefactory.workload import eligible_workers, raw_load

DEFAULT_FACTORY = Path("data/factory.json")

Handler = Callable[[argparse.Namespace], str]


class CheckFailed(Exception):
    """A check found a problem: exit code 1, with the message on stderr."""


class Stopped(Exception):
    """Somebody pressed Ctrl+C where that is fine: exit code 130, as usual for it."""


class UsageError(Exception):
    """Options that don't go together: exit code 2, like the mistakes argparse finds."""


def _by_step(factory: Factory, header: str, rows: Mapping[str, Mapping[str, float]]) -> str:
    """One row per name and one column per step; one space apart, to fit in 80 columns."""
    return table(
        [header, *factory.steps],
        [[name, *(row.get(step, "-") for step in factory.steps)] for name, row in rows.items()],
        gap=1,
    )


def _room(factory: Factory) -> str:
    places = {step: factory.waiting_places(step) for step in factory.steps}
    if not any(places.values()):
        return "Any number of bikes can wait before a step."
    room = ", ".join(f"{step} {places[step] or 'no limit'}" for step in places)
    return textwrap.fill(
        f"How many bikes can wait before each step: {room}. If there is no place, a finished bike "
        "stays on its machine, which can do nothing else meanwhile. Orders that nobody has started "
        "take no place.",
        80,
    )


def _carts(factory: Factory) -> str:
    if factory.carts is None or factory.map is None:
        return "No carts: a bike is at its next step at once."
    return textwrap.fill(
        f"Carts that bring each bike to its next step: {factory.carts.number}, at "
        f"{factory.map.metres_per_minute} m a minute. `bikefactory show floor` draws the way.",
        80,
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
                minutes_for_job(model.minutes[step], speed) if step in model.minutes else "-"
                for model in factory.models.values()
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
        _room(factory),
        _carts(factory),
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


def _show_floor(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    if factory.map is None:
        raise DataError(f'{args.factory}: this factory has no map (no "map" in the file)')
    rows = [row.split() for row in factory.map.squares]
    metres = factory.map.metres_per_square
    title = f"The floor of {args.factory}: {len(rows[0])} x {len(rows)} squares of {metres} m."
    if args.start is None:
        return f"{title}\n\n{_drawing(rows)}\n\n{_legend(factory, factory.map)}"
    floor = floor_map(factory)
    try:
        ways = [
            [sign if sign in "#." else floor.metres(args.start, sign) for sign in row]
            for row in rows
        ]
    except ValueError as error:
        raise UsageError(f"--from {args.start}: {error} on the map, like C1, w or IN") from error
    return (
        f"{title}\nMetres from {args.start} to everything else, along the aisles:\n\n"
        f"{_drawing(ways)}"
    )


def _drawing(rows: Sequence[Sequence[object]]) -> str:
    """With the numbers of rows and columns, which the error messages use too."""
    numbered = [["", *range(1, len(rows[0]) + 1)]]
    numbered += [[number, *row] for number, row in enumerate(rows, start=1)]
    return "\n".join(" ".join(f"{cell!s:3}" for cell in row).rstrip() for row in numbered)


def _legend(factory: Factory, drawn: FactoryMap) -> str:
    signs = floor_map(factory).signs()  # the machines first, then the area of each step
    areas = signs[len(factory.machines) :]
    rows = []
    for step, area in zip(factory.steps, areas, strict=False):  # after them come the doors
        named = [
            f"{sign} {machine.id}"
            for sign, machine in zip(signs, factory.machines, strict=False)
            if machine.step == step
        ]
        rows.append([step, area, ", ".join(named)])
    if factory.carts:
        carts = count(factory.carts.number, "cart")
        aisle = f"aisle, for {carts} at {drawn.metres_per_minute} m a minute"
    else:
        aisle = "aisle. No carts: a bike is at its next step at once"
    return (
        f"#    wall\n.    {aisle}\n"
        "IN   door where frames come in\nOUT  door where finished bikes leave\n\n"
        "Capitals are machines, small letters the areas where bikes wait for the step:\n"
        + table(["Step", "Area", "Machines"], rows)
    )


def _show_money(args: argparse.Namespace) -> str:
    return price_list(load_factory(args.factory), args.factory)


def _render_day(factory: Factory, day: Day, factory_file: str | Path) -> str:
    start = factory.opens
    coloured = any(order.colour for order in day.orders)
    some_rush = any(order.rush for order in day.orders)
    orders = [
        [
            order.id,
            order.model,
            order.quantity,
            *([order.colour or "-"] if coloured else []),
            clock(order.release, start),
            clock(order.deadline, start),
            *(["rush" if order.rush else ""] if some_rush else []),
        ]
        for order in day.orders
    ]
    headers = ["Order", "Model", "Qty", *(["Colour"] if coloured else []), "Release", "Deadline"]
    headers += [""] if some_rush else []
    return "\n\n".join(
        [
            f"Day {day.id}, in the factory of {factory_file}:\n" + table(headers, orders),
            f"Raw load: {raw_load(factory, day.orders)}",
        ]
    )


def _show_day(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    return _render_day(factory, load_day(args.file, factory), args.factory)


def _compare(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    runs_file = RUNS_FILES[args.pool]
    check_runs_file(runs_file)
    version = code_version(
        str(args.factory)
    )  # now: somebody may change a file while the weeks are played
    # From naive to the one on trial: the last one is compared with all the others.
    methods = [method_called(name) for name in ABOUT]
    weeks = usual_weeks(args.pool, args.weeks)
    comparison = compare(factory, methods, args.pool, weeks, args.cores, say=_say)
    pairs = {kind: comparison.pairs(kind) for kind in KINDS}
    added = add_to_runs(comparison, pairs, str(args.factory), version)
    commit, uncommitted = version
    changes = ",\nwith uncommitted changes, so nobody can repeat it exactly from that commit"
    return (
        _warning(factory, methods)
        + _beginner(methods[-1])
        + _render_comparison(comparison, args.all_pairs, factory.money)
        + f"\n\nAdded {added} lines to {runs_file}, for commit {commit[:7]}"
        + (changes if uncommitted == "yes" else "")
        + "."
    )


def _render_comparison(comparison: Comparison, all_pairs: bool, money: Money | None) -> str:
    def headline(place: int) -> float:
        return comparison.average("normal", methods[place]).score

    methods, weeks, pool = comparison.methods, comparison.weeks, comparison.pool
    best_first = sorted(range(len(methods)), key=headline, reverse=True)
    averages = []
    for place in best_first:
        results = [comparison.average(kind, methods[place]) for kind in KINDS]
        cells = [cell for r in results for cell in (f"{r.score:.1f}", f"{r.on_time:.1%}")]
        averages.append([methods[place].name, *cells])
    # A pair is read from the one that comes later in the list: the one on trial comes last.
    last = len(methods) - 1
    pairs = [
        (place, other)
        for place in (range(last, 0, -1) if all_pairs else [last])
        for other in best_first
        if other < place
    ]
    rows = []
    for kind in KINDS:
        for place, other in pairs:
            gap = comparison.difference(kind, methods[place], methods[other])
            rows.append(
                [
                    kind,
                    methods[place].name,
                    methods[other].name,
                    f"{gap.average:+.2f} ± {gap.margin:.2f}",
                    f"{gap.won:.1%}",
                    _VERDICTS[gap.verdict],
                ]
            )
    first = comparison.first_week
    numbers = f"numbers {first} to {first + weeks - 1}"
    title = f"{weeks} {pool} weeks of each kind ({numbers}), the same for every method."
    if pool == "tuning":
        title = f"TUNING WEEKS, for development: not a result to show.\n{title}"
    return "\n\n".join(
        [
            title,
            "Average score out of 100, and orders on time. Normal weeks are the headline.\n"
            + table(["Method", *(h for kind in KINDS for h in (kind, "on time"))], averages),
            "Two methods, week by week:\n"
            + table(["Weeks", "Method", "Against", "Difference", "Won", "Verdict"], rows),
            "Difference: points of score per week, on average, ± its margin of error. Over\n"
            "endless weeks it would be within that margin, 95 times out of 100.\n"
            "A tie: the margin includes zero, so these weeks don't say who is better.\n"
            "Won: share of the weeks with the higher score. Equal scores: nobody wins.",
            *([_profits(comparison, best_first, pairs, money.currency)] if money else []),
        ]
    )


def _profits(
    comparison: Comparison, order: Sequence[int], pairs: Sequence[tuple[int, int]], currency: str
) -> str:
    """The same weeks once more, in money. `order` and `pairs` are places in the methods."""
    methods = comparison.methods
    averages = []
    for place in order:
        profits = [comparison.average(kind, methods[place]).profit or 0 for kind in KINDS]
        averages.append([methods[place].name, *(amount(p * 100, currency, 0) for p in profits)])
    rows = []
    for place, other in pairs:
        cells = [methods[place].name, methods[other].name]
        for kind in KINDS:
            gap = comparison.profit_difference(kind, methods[place], methods[other])
            assert gap is not None
            cells.append(f"{gap.average:+,.0f} ± {gap.margin:,.0f}")
        rows.append(cells)
    return (
        "Average profit per week. Nobody plays for it yet: they all play for points.\n"
        + table(["Method", *KINDS], averages, right=(1, 2, 3))
        + f"\n\nThe difference in {currency}, week by week, ± its margin of error:\n"
        + table(["Method", "Against", *KINDS], rows, right=(2, 3, 4))
    )


_VERDICTS = {"better": "better", "worse": "worse", "tie": "a tie"}


def _say(line: str) -> None:
    """How far it is. Not on stdout, which is for the answer."""
    print(line, file=sys.stderr)


def _check_folder_of(file: Path) -> None:
    """Better before a long search than after."""
    if not file.parent.is_dir():
        raise FileNotFoundError(f"no folder {file.parent}/ to write {file.name} in")


def _tune(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    _check_folder_of(args.save)
    began = time.perf_counter()
    let_others_go_first()
    settings = tune(factory, args.seed, cores=args.cores, say=_say)
    took = time.perf_counter() - began
    weeks = f"tuning weeks 1 to {ROUNDS * WEEKS_A_ROUND}"
    tuned = {"factory": str(args.factory), "on": weeks, "seed": args.seed}
    save_expert(settings, args.save, factory, tuned)
    return f"Tuned on {weeks} in {took:.0f} s. Wrote {args.save}."


def _train_genetic(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    expert = load_expert()
    _check_folder_of(args.save)
    file = args.training or Path(f"trainings/genetic-seed-{args.seed}.json")
    evolution = begin_evolution(factory, args.seed, args.generations)
    if file.exists():
        evolution = load_evolution(file, evolution)
        _say(f"{file} already has {evolution.learned} generations.")
    evolution = (
        _to_the_end(evolve(factory, evolution, cores=args.cores), file, _leader) or evolution
    )
    weights, note = evolution.best_weights, evolution.note
    save_genetic(weights, args.save, factory, {"factory": str(args.factory), **note})
    weeks = UNSEEN_WEEKS
    result = duel(factory, weights, expert.rule, weeks, args.cores)
    gap = result.difference
    first, last = evolution.scores[0], evolution.scores[-1]
    minutes = sum(evolution.seconds) / 60
    return _warning(factory, [expert]) + (
        f"{evolution.learned} generations in {minutes:.0f} minutes: from {first:.1f} in the first "
        f"one to {last:.1f} in the last.\nThe best, generation {evolution.best}, is in\n"
        f"{args.save}, and all of them in {file}.\n\n"
        f"On {len(weeks)} tuning weeks that no training used ({weeks[0]} to {weeks[-1]}):\n"
        f"genetic algorithm {result.score:.1f}, expert rule {result.other_score:.1f}. "
        f"Difference {gap.average:+.2f} ± {gap.margin:.2f}: {_VERDICTS[gap.verdict]}.\n\n"
        "What it learned: `bikefactory show genetic`."
    )


def _leader(evolution: Evolution) -> str:
    """The line of the last generation."""
    return (
        f"generation {evolution.learned} of {evolution.about['generations']}: "
        f"{evolution.scores[-1]:.1f} on {len(JUDGING_WEEKS)} tuning weeks, "
        f"best so far {max(evolution.scores):.1f}"
    )


def _to_the_end[T: (Training, Evolution)](
    learning: Iterable[T], file: Path, line: Callable[[T], str]
) -> T | None:
    """Saves and shows every generation. Gives the last one, or None if there was nothing to do."""
    let_others_go_first()
    training = None
    try:
        for training in learning:
            save_training(training, file)
            _say(line(training))
    except KeyboardInterrupt:
        raise Stopped(
            f"\nStopped. All the generations shown above are in {file}.\n"
            "The same command goes on from there, as if it had never been stopped."
        ) from None
    return training


def _train_network(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    opponents = [load_expert(), load_genetic()]
    _check_folder_of(args.save)
    file = args.training or Path(f"trainings/network-seed-{args.seed}.json")
    start = load_network(args.start_from).rule if args.start_from else None
    assert start is None or isinstance(start, Network)
    begun = begin(factory, args.seed, start)
    watch = f"Watch it learn: `bikefactory show training --training {shlex.quote(str(file))}`"
    training = _trained(factory, begun, file, args, f"{watch}\n{_LEARNING}")

    first, last = training.generations[0], training.generations[-1]
    best = training.best_network
    save_network(best, args.save, factory, {"factory": str(args.factory), **training.note})
    minutes = sum(training.seconds) / 60
    return (
        _warning(factory, opponents)
        + f"{training.learned} generations in {minutes:.0f} minutes: from a score of "
        f"{first.score:.1f} before it learned\nanything to {last.score:.1f} after the last one. "
        f"The best, generation {training.best}, is in\n{args.save}, and all of them in {file}.\n\n"
        + _exam(play_unseen_weeks(factory, best, opponents, args.cores))
        + "\n\nThis was one training. With another seed it can end a little better or worse.\n"
        "See it work: `bikefactory run --week 3 --rule network`. It can't save paint yet: that is\n"
        f"a second, short step, `{_teach_paint(args.save, args.factory)}`."
    )


def _trained(
    factory: Factory, begun: Training, file: Path, args: argparse.Namespace, heading: str
) -> Training:
    """Begins or goes on, until the network has all the generations that were asked for."""
    with alone(file):
        if file.exists():
            begun = load_training(file, begun)
            _say(f"{file} already has {begun.learned} generations.")
        if begun.learned < args.generations:
            _say(heading)
        learning = learn(factory, begun, args.generations, cores=args.cores)
        return _to_the_end(learning, file, _generation) or begun


def _train_paint(args: argparse.Namespace) -> str:
    factory, save = load_factory(args.factory), args.save or args.network
    _check_folder_of(save)
    there_before = _content(save)
    method, trained = load_network_and_note(args.network)
    assert isinstance(method.rule, Network)
    if not method.is_made_for(factory):
        raise DataError(
            f"{args.network} was not made for the factory of {args.factory}: give its own with "
            "--factory, or first train the network in this one"
        )
    file = args.training or Path(f"trainings/{args.network.stem}-paint-seed-{args.seed}.json")
    begun = begin_saving_paint(factory, args.seed, method.rule)
    training = _trained(factory, begun, file, args, _LEARNING_PAINT)
    best = training.best_network
    if _content(save) != there_before:  # it took minutes: maybe another training has ended there
        raise DataError(
            f"{save} has changed while this ran, so it was left alone.\nTo get what was learned, "
            f"in seconds: the same command with --training {file},\nthe network of before as "
            "--network, and a new --save FILE"
        )
    save_painter(best, save, trained, training.note)
    minutes = sum(training.seconds) / 60
    return (
        f"{training.learned} generations in {minutes:.0f} minutes. The best, "
        f"generation {training.best}, is in\n{save}, and all of them in {file}.\n"
        "Only its numbers for saving paint are new: with the slider at 0 it plays as before.\n\n"
        + _slider(factory, best, args.cores)
    )


def _train_all(args: argparse.Namespace) -> str:
    big = BigTraining(load_factory(args.factory), args.folder, args.generations)
    let_others_go_first()
    _say(_LEARNING_ALL)
    try:
        for progress in big.go_on(args.cores):
            _say(progress_line(progress))
    except KeyboardInterrupt:
        raise Stopped(
            f"\nStopped. Everything shown above is in {big.folder}/. The same command goes on\n"
            "from there, as if it had never been stopped."
        ) from None
    return (
        f"All the trainings are done, in {big.folder}/. Next, choose the middle ones, on tuning "
        f"weeks:\n`bikefactory publish`{_same_options(args)}."
    )


def _same_options(args: argparse.Namespace) -> str:
    return ", with the same options" if args.folder or args.generations else ""


_LEARNING_ALL = """
5 neural networks and 5 genetic algorithms learn, one after the other. The score is that of
the last generation on 100 tuning weeks. Ctrl+C stops, also in the middle of a generation,
and so does switching off the computer. The same command goes on later.
"""


def _publish(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    big = BigTraining(factory, args.folder, args.generations)
    who = players(big)
    before = played_before([*who.networks, *who.genetics])
    if before:
        raise CheckFailed(
            f"The test weeks have been played already: {before}.\nWho is published must not depend "
            "on them (D-037), so nothing was changed."
        )
    let_others_go_first()
    networks, genetics = (
        choose(factory, five, args.cores) for five in (who.networks, who.genetics)
    )
    network, genetic = networks.middle, genetics.middle
    main, paint = big.network(int(network.seed)), big.painter(int(network.seed))
    evolution = big.genetic(int(genetic.seed))
    about = {"factory": str(args.factory), "chosen": _CHOSEN}
    trained = _with_fingerprints({**about, **main.note}, factory)
    save_painter(paint.best_network, NETWORK_FILE, trained, paint.note)
    save_training(course(main), COURSE_FILE)
    save_genetic(evolution.best_weights, GENETIC_FILE, factory, {**about, **evolution.note})
    return (
        f"{choice_table(networks, genetics)}\n\n"
        f"Wrote {network.name} to {NETWORK_FILE}, how it learned to {COURSE_FILE},\n"
        f"and {genetic.name} to {GENETIC_FILE}.\n\n"
        "Next: `make website-files` gives the website this network and this genetic algorithm.\n"
        f"Commit it all. Then play the test weeks, once: `bikefactory judge`{_same_options(args)}."
    )


_CHOSEN = (
    f"the middle one of {len(SEEDS)} on tuning weeks {CHOOSING_WEEKS[0]} to {CHOOSING_WEEKS[-1]}"
)


def _judge(args: argparse.Namespace) -> str:
    factory, for_real = load_factory(args.factory), args.pool == "test"
    big = BigTraining(factory, args.folder, args.generations)
    who = players(big)
    runs_file = RUNS_FILES[args.pool]
    check_runs_file(runs_file)
    version = code_version(str(args.factory))
    before = played_before([*who.networks, *who.genetics]) if for_real else None
    if before and not args.again:
        where = f"{runs_file} and {REPORT_FILE}" if REPORT_FILE.exists() else runs_file
        raise CheckFailed(
            f"The test weeks have been played already: {before}.\nThe results are in {where}, "
            "and playing\nagain would give the same ones. To do it all the same, and add the lines "
            "a second time: --again"
        )
    if for_real and version[1] != "no":
        raise CheckFailed(
            "The results will name the commit they were made with, and there are changes that are "
            "not\nin it. Commit them first. No test week was played."
        )
    let_others_go_first()
    _say(
        "First once more the tuning weeks that chose who is published, then the final weeks. This\n"
        "takes several minutes."
    )
    network, genetic = (
        choose(factory, five, args.cores).middle for five in (who.networks, who.genetics)
    )
    how_it_learned = course(big.network(int(network.seed)))
    for file, is_right in (
        (NETWORK_FILE, load_network().settings == network.settings),
        (GENETIC_FILE, load_genetic().settings == genetic.settings),
        (COURSE_FILE, _load(COURSE_FILE, Training, DataError) == how_it_learned),
    ):
        if not is_right:
            raise CheckFailed(
                f"{file} is not that of the middle one of this training. First choose the middle "
                "ones,\nbefore anybody plays a test week: `bikefactory publish`"
            )
    try:
        final = play_final(factory, who, args.pool, args.cores, say=_say)
    except KeyboardInterrupt:
        raise Stopped("\nStopped before the end. No result was shown or written.") from None
    text = _warning(factory, final.comparison.methods) + report(
        final, [network, genetic], f"Played with commit {version[0]}.", args.generations
    )
    print(f"{text}\n", flush=True)  # first of all: writing can fail, for example on a full disk
    if for_real:  # before the lines, because those make the next `judge` refuse
        REPORT_FILE.write_text(text + "\n", encoding="utf-8")
    claims = {kind: final.claims(kind) for kind in KINDS}
    added = add_to_runs(final.comparison, claims, str(args.factory), version)
    if not for_real:
        return f"Added {added} lines to {runs_file}. The report is only shown here."
    return (
        f"This report is in {REPORT_FILE}. Added {added} lines to {runs_file},\n"
        f"for commit {version[0][:7]}: don't rebase it away."
    )


def _content(file: Path) -> bytes | None:
    return file.read_bytes() if file.exists() else None


_LEARNING_PAINT = f"""
After each generation the network plays the same 100 tuning weeks, with saving paint
at 1. The best generation is the one with the most points after each colour change has
cost {POINTS_PER_COLOUR_CHANGE}. Ctrl+C stops, and the same command goes on later.

            Score out of 100
Generation     now   of best   On time   Hours   Colour changes a week"""


def _show_paint(args: argparse.Namespace) -> str:
    factory, method = load_factory(args.factory), load_network(args.network)
    assert isinstance(method.rule, Network)
    if not can_save_paint(method.rule):
        return f"{_CANNOT_SAVE_PAINT}: `{_teach_paint(args.network, args.factory)}`."
    return _warning(factory, [method]) + _slider(factory, method.rule, args.cores)


_CANNOT_SAVE_PAINT = (
    "This network has not learned to save paint, so the slider changes nothing. To teach it"
)


def _teach_paint(network: Path, factory: str | Path) -> str:
    """The command for it, with the options that this network needs."""
    options = [] if network == NETWORK_FILE else ["--network", str(network)]
    options += [] if Path(factory) == DEFAULT_FACTORY else ["--factory", str(factory)]
    return shlex.join(["bikefactory", "train", "paint", *options])


def _slider(factory: Factory, network: Network, cores: int) -> str:
    """What saving paint brings and costs."""
    played = play_slider_weeks(factory, network, cores)
    before, rows = played[0], []
    for slider, weeks in played.items():
        mean, cells = average(weeks), ["", ""]
        if slider:
            saved = difference(
                [week.colour_changes for week in before], [week.colour_changes for week in weeks]
            )
            lost = difference([week.score for week in before], [week.score for week in weeks])
            cells = [f"{gap.average:.2f} ± {gap.margin:.2f}" for gap in (saved, lost)]
        shown = [f"{mean.colour_changes:.0f}", f"{mean.score:.1f}", f"{mean.on_time:.1%}"]
        rows.append([f"{slider:g}", *shown, *cells])
    headers = ["Slider", "Colour changes", "Score", "On time", "Changes saved", "Points lost"]
    return (
        "The slider for saving paint, `run --rule network --save-paint 0..1`. Averages of\n"
        f"{len(SLIDER_WEEKS)} tuning weeks that no training used "
        f"({SLIDER_WEEKS[0]} to {SLIDER_WEEKS[-1]}), the same for each row:\n"
        + table(headers, rows)
        + "\n\n± the margin of error, for the luck of the weeks. It doesn't cover the luck of the\n"
        "training: another seed can save more or less."
    )


_LEARNING = """
After each generation the network plays the same 100 tuning weeks. Hours: how long an
order is in the factory, on average, nights left out. Ctrl+C stops, and the same
command goes on later.

            Score out of 100
Generation     now  best yet   On time   Hours   Colour changes a week"""


def _generation(training: Training) -> str:
    """The line of the last one."""
    last, best = training.generations[-1], training.generations[training.best]
    return (
        f"{training.learned:>10}{last.score:>8.1f}{best.score:>10.1f}"
        f"{last.on_time:>10.1%}{last.hours_in_factory:>8.2f}{last.colour_changes:>24.0f}"
    )


def _exam(played: Mapping[str, Sequence[Summary]]) -> str:
    """How the network plays weeks it has never met, against the others. `played` as learning.py
    gives it."""
    averages = []
    for name, weeks in played.items():
        mean = average(weeks)
        hours, changes = f"{mean.hours_in_factory:.2f}", f"{mean.colour_changes:.0f}"
        averages.append([name, f"{mean.score:.1f}", f"{mean.on_time:.1%}", hours, changes])
    network, *others = played.values()
    rows = []
    for name, other in zip([*played][1:], others, strict=True):
        gap = difference([week.score for week in network], [week.score for week in other])
        cells = [f"{gap.average:+.2f} ± {gap.margin:.2f}", f"{gap.won:.1%}", _VERDICTS[gap.verdict]]
        rows.append([name, *cells])
    return (
        f"On {len(UNSEEN_BY_THE_NETWORK)} tuning weeks that no training used "
        f"({UNSEEN_BY_THE_NETWORK[0]} to {UNSEEN_BY_THE_NETWORK[-1]}):\n"
        + table(["", "Score", "On time", "Hours", "Colour changes"], averages)
        + "\n\nThe score of the network, week by week, ± the margin of error:\n"
        + table(["Against", "Difference", "Won", "Verdict"], rows)
    )


def _warning(factory: Factory, methods: Sequence[Method]) -> str:
    """Empty if all is well. Not an error: how the AI copes with a changed factory is worth
    trying, but nobody should do it without knowing."""
    strangers = [method.name for method in methods if not method.is_made_for(factory)]
    if not strangers:
        return ""
    return (
        f"WARNING: not made for this factory: {', '.join(strangers)}. The factory file is\n"
        "another one, or has changed since, so they may choose badly. To make them again:\n"
        "`bikefactory tune` for the expert rule, `bikefactory train genetic`, and\n"
        "`bikefactory train network`.\n\n"
    )


def _show_genetic(args: argparse.Namespace) -> str:
    factory, method = load_factory(args.factory), load_genetic(args.weights)
    weights = method.rule
    assert isinstance(weights, Weights)
    weeks = UNSEEN_WEEKS[:60]  # enough to see what matters most
    lost = points_lost_without(factory, weights, weeks)

    def points(what: str) -> str:
        return f"{lost[what].average:.2f} ± {lost[what].margin:.2f}"

    most_first = sorted(lost, key=lambda what: -lost[what].average)
    groups = [[group, points(group)] for group in most_first if group not in FACTS]
    facts, too_little, nothing = [], [], []
    for name in most_first:
        if name not in FACTS:
            continue
        if lost[name].won == lost[name].lost == 0:  # not one week ended differently
            nothing.append(name)
        elif lost[name].verdict == "tie":
            too_little.append(name)
        else:
            sign = "a plus" if weights.root[name] > 0 else "a minus"
            facts.append([name, FACTS[name], sign, points(name)])
    parts = [
        _warning(factory, [method])
        + "What the genetic algorithm learned. For each job or repair that could start it\n"
        "adds up the facts, each times its weight, and it starts the highest sum.\n\n"
        "Lost: points of score per week when it ignores that fact, ± the margin of error,\n"
        f"on tuning weeks {weeks[0]} to {weeks[-1]}. Facts work together, and one can replace\n"
        "another, so these numbers don't add up.",
        table(["Group of facts", "Lost"], groups),
        table(["Fact", "Group", "More of it is", "Lost"], facts),
    ]
    if too_little:
        parts.append(_listed("Too little to be sure on these weeks", too_little))
    if nothing:
        parts.append(
            _listed("Changed nothing, mostly because they are the same for all jobs", nothing)
        )
    return "\n\n".join(parts)


def _show_training(args: argparse.Namespace) -> str:
    # Ctrl+C is the way to end this and nothing has to be saved, so it stops at once, without words.
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    factory, others = load_factory(args.factory), [load_expert(), load_genetic()]
    let_others_go_first()
    _say("First the expert rule and the genetic algorithm play the weeks that judge the network...")
    with page_server(Watched(args.training, factory, others)) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        _say(f"Watch it learn: {url}  (Ctrl+C stops the page, not the training)")
        webbrowser.open(url)
        server.serve_forever()
    return ""


def _studio(args: argparse.Namespace) -> str:
    try:
        training_room(
            load_factory(args.factory), args.folder, [load_genetic(), load_expert()], _say
        )
    except KeyboardInterrupt:
        raise Stopped from None  # what there was to say has been said
    return ""


def _listed(title: str, names: Sequence[str]) -> str:
    return textwrap.fill(f"{title}: {'; '.join(names)}.", 80)


def _run(args: argparse.Namespace) -> str:
    text, run = _played(args, load_factory(args.factory), summary, journey)
    return text if args.save is None else f"{text}\n\n{_save(run, Path(args.save))}"


def _money(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    money_of(factory)  # better before playing than after
    return _played(args, factory, earned, paid_for)[0]


def _played(
    args: argparse.Namespace,
    factory: Factory,
    about_the_run: Callable[[Factory, Sequence[Day], Simulation], str],
    about_one_order: Callable[[Factory, Sequence[Day], Simulation, str], str],
) -> tuple[str, Run]:
    """Plays what `run` and `money` were asked for, and writes one of the two texts about it."""
    run, title = _made_up_run(factory, args) if args.week is not None else _own_run(factory, args)
    played = run.start()
    method = method_called(args.rule)
    rule, priority = _with_priority(method, args)
    played.play(rule)
    if args.order is not None:
        text = about_one_order(factory, run.days, played, args.order)
    else:
        text = (
            f"{title}\n"
            f"Jobs, {ABOUT[args.rule].title}: {ABOUT[args.rule].jobs}.\n"
            f"Mechanic: {ABOUT[args.rule].repairs}.\n{priority}\n"
        ) + about_the_run(factory, run.days, played)
    return _warning(factory, [method]) + _beginner(method) + text, run


def _with_priority(method: Method, args: argparse.Namespace) -> tuple[Rule, str]:
    """Who plays, and a line that says what else counts for it, if anything does."""
    if not isinstance(method.rule, Network):
        _refuse(args, ["save_paint"], "goes with --rule network")
        return method.rule, ""
    if not args.save_paint:
        return method.rule, ""
    what_it_does = (
        "On average it gives up\nsome points for fewer colour changes. How many: `bikefactory show "
        "paint`."
        if can_save_paint(method.rule)
        else "It has not learned\nto do that, so this changes nothing."
    )
    return dataclasses.replace(method.rule, save_paint=args.save_paint), (
        f"Told that saving paint counts {args.save_paint:g}, from 0 to 1. {what_it_does}\n"
    )


def _beginner(method: Method) -> str:
    if method.has_learned:
        return ""
    return (
        f"NOTE: there is no trained network yet (no file {NETWORK_FILE}). This one is new: its\n"
        f"numbers are random (seed {method.seed}) and it has learned nothing. It chooses badly.\n\n"
    )


def _save(run: Run, folder: Path) -> str:
    folder.mkdir(parents=True, exist_ok=True)
    for day in run.days:
        (folder / f"{day.id}.json").write_text(day_text(day), encoding="utf-8")
    return (
        f"Wrote the {len(run.days)} days to {folder}/: the orders only,\n"
        "not the step times and breakdowns."
    )


def _own_run(factory: Factory, args: argparse.Namespace) -> tuple[Run, str]:
    """The days of the files, in a row."""
    if not args.files:
        raise UsageError("nothing to run: give day files, or --week 3 for a made-up week")
    _refuse(args, ["pool", "kind", "days", "save"], "goes with --week, not with day files")
    seed = 1 if args.seed is None else args.seed
    days = tuple(load_day(file, factory) for file in args.files)
    run = Run(
        factory,
        days,
        draw_variation(factory, days, seed),
        draw_breakdowns(factory, seed, len(days)),
    )
    what = f"Day {days[0].id}" if len(days) == 1 else f"{len(days)} days in a row"
    return run, f"{what}, in the factory of {args.factory}, seed {seed}."


def _made_up_run(factory: Factory, args: argparse.Namespace) -> tuple[Run, str]:
    if args.files:
        raise UsageError("give day files or --week, not both")
    _refuse(args, ["seed"], "goes with day files: --week 3 already says which luck")
    pool: Pool = args.pool or "training"
    kind: Kind = args.kind or "normal"
    days = WEEK if args.days is None else args.days
    # Looking at a training run is not training, but they are only made in there.
    with training(factory) if pool == "training" else nullcontext(Runs(factory, pool)) as runs:
        run = runs.run(args.week, kind, days)
    orders = [order for day in run.days for order in day.orders]
    title = (
        f"{pool.capitalize()} week {args.week}, {kind}, in the factory of {args.factory}:\n"
        f"{len(orders)} orders in {count(days, 'day')}, "
        f"{sum(order.rush for order in orders)} of them rush orders, then a day without new ones."
    )
    return run, title


def _refuse(args: argparse.Namespace, options: Sequence[str], why: str) -> None:
    """An option that would change nothing is a mistake to point out."""
    for option in options:
        if getattr(args, option) is not None:
            raise UsageError(f"--{option.replace('_', '-')} {why}")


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


def _one_or_more(text: str) -> int:
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"expected 1 or more, got {text}")
    return int(text)


def _cores(text: str) -> int:
    has = os.cpu_count() or 1
    if _one_or_more(text) > has:
        raise argparse.ArgumentTypeError(f"this computer has {has}, got {text}")
    return int(text)


def _from_0_to_1(text: str) -> float:
    try:
        number = float(text)
    except ValueError:
        number = -1
    if not 0 <= number <= 1:
        raise argparse.ArgumentTypeError(f"expected a number from 0 to 1, got {text}")
    return number


def _weeks_to_compare(text: str) -> int:
    if _one_or_more(text) < FEWEST_WEEKS:
        raise argparse.ArgumentTypeError(
            f"{text} weeks say too little about a difference: at least {FEWEST_WEEKS}"
        )
    return int(text)


def _add_factory_option(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--factory",
        default=DEFAULT_FACTORY,
        metavar="PATH",
        help="factory file (default: data/factory.json)",
    )


def _add_network_option(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--network",
        type=Path,
        default=NETWORK_FILE,
        metavar="FILE",
        help=f"what `train network` wrote (default: {NETWORK_FILE})",
    )


def _add_final_options(command: argparse.ArgumentParser) -> None:
    """The same for `train all`, `publish` and `judge`."""
    command.add_argument(
        "--folder",
        type=Path,
        metavar="FOLDER",
        help=f"where the trainings are, each in a file of its own (default: {FOLDER}, and "
        "trainings/try-N with --generations N)",
    )
    command.add_argument(
        "--generations",
        type=_one_or_more,
        metavar="N",
        help="only N for each training, to try `train all`, `publish` and `judge` (default: "
        f"{PARTS['network']} for a network, then {PARTS['paint']} for saving paint, and "
        f"{PARTS['genetic']} for a genetic algorithm)",
    )
    _add_cores_option(command)
    _add_factory_option(command)


def _add_cores_option(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--cores",
        type=_cores,
        default=HALF_OF_THE_CORES,
        metavar="N",
        help=f"how many cores of the computer to use (default: half of them, {HALF_OF_THE_CORES})",
    )


def _add_playing_options(command: argparse.ArgumentParser) -> None:
    """The same for `run` and `money`: what is played, and by whom."""
    command.add_argument(
        "files", nargs="*", metavar="FILE", help="day file; several are days in a row"
    )
    command.add_argument(
        "--week",
        type=_one_or_more,
        metavar="N",
        help="play made-up week N instead of files; the same N is always the same week",
    )
    command.add_argument("--kind", choices=get_args(Kind), help="of the week (default: normal)")
    command.add_argument("--pool", choices=get_args(Pool), help="of the week (default: training)")
    command.add_argument(
        "--days",
        type=_one_or_more,
        metavar="D",
        help=f"only the first D days of it (default: {WEEK})",
    )
    command.add_argument(
        "--rule",
        choices=get_args(RuleName),
        default="closest-deadline",
        help="who chooses the jobs (default: closest-deadline)",
    )
    command.add_argument(
        "--save-paint",
        type=_from_0_to_1,
        metavar="0..1",
        help="for the network: how much few colour changes count. At 0, the default, only the "
        "points do; towards 1 it gives up some of them to change the colour less often",
    )
    _add_factory_option(command)
    command.add_argument(
        "--seed", type=int, help="for files: draws the step times and breakdowns (default: 1)"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bikefactory", description="Print the digital bike factory and its days."
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    show = commands.add_parser("show", help="show the factory, a day or what was learned")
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

    floor = what.add_parser("floor", help="draw the map: where everything stands, and how far")
    _add_factory_option(floor)
    floor.add_argument(
        "--from",
        dest="start",
        metavar="SIGN",
        help="show the metres from this sign of the map, like C1, to everything else",
    )
    floor.set_defaults(handler=_show_floor)

    money = what.add_parser("money", help="print what everything brings and costs")
    _add_factory_option(money)
    money.set_defaults(handler=_show_money)

    day = what.add_parser("day", help="print a day's orders and raw load")
    day.add_argument("file", metavar="FILE", help="day file, e.g. data/days/*.json")
    _add_factory_option(day)
    day.set_defaults(handler=_show_day)

    genetic = what.add_parser(
        "genetic", help="print what the genetic algorithm learned: what matters most"
    )
    genetic.add_argument(
        "--weights",
        type=Path,
        default=GENETIC_FILE,
        metavar="FILE",
        help=f"what `train genetic` wrote (default: {GENETIC_FILE})",
    )
    _add_factory_option(genetic)
    genetic.set_defaults(handler=_show_genetic)

    paint = what.add_parser(
        "paint", help="print what the network's slider for saving paint brings and costs"
    )
    _add_network_option(paint)
    _add_cores_option(paint)
    _add_factory_option(paint)
    paint.set_defaults(handler=_show_paint)

    watched = what.add_parser(
        "training", help="open a page that shows the neural network learning, live or afterwards"
    )
    watched.add_argument(
        "--training",
        type=Path,
        default=COURSE_FILE,
        metavar="FILE",
        help="what `bikefactory train network` writes while it learns, like "
        f"trainings/network-seed-1.json (default: {COURSE_FILE}, how the network learned that "
        "`run` uses)",
    )
    _add_factory_option(watched)
    watched.set_defaults(handler=_show_training)

    studio = commands.add_parser(
        "studio", help="open the training room: a page to train networks, and to train them further"
    )
    studio.add_argument(
        "--folder",
        type=Path,
        default=Path("trainings"),
        metavar="FOLDER",
        help="where the trainings are (default: trainings)",
    )
    _add_factory_option(studio)
    studio.set_defaults(handler=_studio)

    run = commands.add_parser("run", help="play a week, or your own days, and say what happened")
    _add_playing_options(run)
    run.add_argument("--save", metavar="FOLDER", help="also write the days of the week as files")
    run.add_argument(
        "--order",
        metavar="ID",
        help='print the journey of this order instead, e.g. O3, or "day 2 O3" with several days',
    )
    run.set_defaults(handler=_run)

    money = commands.add_parser(
        "money", help="play the same, and say what it earned, what it cost, and why"
    )
    _add_playing_options(money)
    money.add_argument(
        "--order",
        metavar="ID",
        help='print every amount of this order instead, e.g. O3, or "day 2 O3" with several days',
    )
    money.set_defaults(handler=_money, save=None)

    compare_ = commands.add_parser(
        "compare", help="play the same weeks with every method and say which one is better"
    )
    compare_.add_argument(
        "--weeks",
        type=_weeks_to_compare,
        default=300,
        metavar="N",
        help=f"of each kind, {FEWEST_WEEKS} or more, and at most {FINAL_WEEKS[0] - 1} test weeks "
        "(default: 300)",
    )
    compare_.add_argument(
        "--pool",
        choices=get_args(ComparedPool),
        default="test",
        help="tuning while you develop, test for a result (default: test)",
    )
    compare_.add_argument(
        "--all-pairs",
        action="store_true",
        help="also compare the other methods with each other (always written in the file)",
    )
    _add_cores_option(compare_)
    _add_factory_option(compare_)
    compare_.set_defaults(handler=_compare)

    tune_ = commands.add_parser("tune", help="search for the settings of the expert rule")
    tune_.add_argument("--seed", type=int, default=1, help="same seed, same settings (default: 1)")
    tune_.add_argument(
        "--save",
        type=Path,
        default=EXPERT_FILE,
        metavar="FILE",
        help=f"where the settings go (default: {EXPERT_FILE})",
    )
    _add_cores_option(tune_)
    _add_factory_option(tune_)
    tune_.set_defaults(handler=_tune)

    train = commands.add_parser("train", help="let a computer find out how to choose")
    whom = train.add_subparsers(dest="whom", required=True, metavar="WHOM")
    evolved = whom.add_parser(
        "genetic", help="the genetic algorithm: candidates compete, the best are mixed"
    )
    evolved.add_argument("--seed", type=int, default=1, help="same seed, same weights (default: 1)")
    evolved.add_argument(
        "--generations",
        type=_one_or_more,
        default=GENETIC_GENERATIONS,
        metavar="N",
        help="fixed at the start, because it takes smaller and smaller steps towards the last "
        f"(default: {GENETIC_GENERATIONS})",
    )
    evolved.add_argument(
        "--training",
        type=Path,
        metavar="FILE",
        help="where every generation goes (default: trainings/genetic-seed-1.json for seed 1)",
    )
    evolved.add_argument(
        "--save",
        type=Path,
        default=GENETIC_FILE,
        metavar="FILE",
        help=f"where the weights go (default: {GENETIC_FILE})",
    )
    _add_cores_option(evolved)
    _add_factory_option(evolved)
    evolved.set_defaults(handler=_train_genetic)

    learned = whom.add_parser(
        "network", help="the neural network: it starts from nothing and learns by playing weeks"
    )
    learned.add_argument("--seed", type=int, default=1, help="same seed, same network (default: 1)")
    learned.add_argument(
        "--generations",
        type=_one_or_more,
        default=GENERATIONS,
        metavar="N",
        help=f"stop when it has N; more than before goes on from there (default: {GENERATIONS})",
    )
    learned.add_argument(
        "--start-from",
        type=Path,
        metavar="FILE",
        help=f"begin with a trained network, like {NETWORK_FILE}, instead of from nothing",
    )
    learned.add_argument(
        "--training",
        type=Path,
        metavar="FILE",
        help="where every generation goes (default: trainings/network-seed-1.json for seed 1)",
    )
    learned.add_argument(
        "--save",
        type=Path,
        default=NETWORK_FILE,
        metavar="FILE",
        help=f"where the best network goes (default: {NETWORK_FILE})",
    )
    _add_cores_option(learned)
    _add_factory_option(learned)
    learned.set_defaults(handler=_train_network)

    painter = whom.add_parser(
        "paint", help="a second, short step for a trained network: it learns to save paint"
    )
    _add_network_option(painter)
    painter.add_argument("--seed", type=int, default=1, help="same seed, same result (default: 1)")
    painter.add_argument(
        "--generations",
        type=_one_or_more,
        default=PAINT_GENERATIONS,
        metavar="N",
        help=f"stop when it has N; more than before goes on (default: {PAINT_GENERATIONS})",
    )
    painter.add_argument(
        "--training",
        type=Path,
        metavar="FILE",
        help="where every generation goes (default: trainings/network-paint-seed-1.json for "
        "network.json and seed 1)",
    )
    painter.add_argument(
        "--save",
        type=Path,
        metavar="FILE",
        help="where the network goes that can also save paint (default: the file it came from)",
    )
    _add_cores_option(painter)
    _add_factory_option(painter)
    painter.set_defaults(handler=_train_paint)

    everybody = whom.add_parser(
        "all",
        help="the big training: 5 networks and 5 genetic algorithms, one after the other",
    )
    _add_final_options(everybody)
    everybody.set_defaults(handler=_train_all)

    published = commands.add_parser(
        "publish",
        help="after `train all`: put the middle network and the middle genetic algorithm in data/",
    )
    _add_final_options(published)
    published.set_defaults(handler=_publish)

    judge = commands.add_parser(
        "judge", help="after `publish`: the final comparison, on test weeks, once"
    )
    judge.add_argument(
        "--pool",
        choices=get_args(ComparedPool),
        default="test",
        help="tuning for a rehearsal, test for the result (default: test)",
    )
    judge.add_argument(
        "--again", action="store_true", help="play the test weeks although they were played before"
    )
    _add_final_options(judge)
    judge.set_defaults(handler=_judge)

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
    except Stopped as stopped:
        print(stopped, file=sys.stderr)
        return 130
    except (
        DataError,
        UsageError,
        PoolError,
        OSError,
    ) as error:  # OSError: a missing or unreadable file
        print(f"bikefactory: error: {error}", file=sys.stderr)
        return 2
    print(text)
    return 0
