"""Command line: `bikefactory show factory|floor|machines|money|day|genetic`, `run`, `money`,
`compare`, `advice`, `whatif`, `without`, `tune`, `train genetic|network|all`, `studio`, `publish`,
`judge` and `schema` (D-012).

Every number comes from the loaders, workload.py, the Rust code, results.py, comparison.py,
genetic.py, learning.py and final.py: this module, report.py, money_report.py and final_report.py
only lay out text.
"""

import argparse
import dataclasses
import json
import os
import shlex
import sys
import textwrap
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import nullcontext
from functools import partial
from itertools import groupby
from pathlib import Path
from typing import get_args

import bikefactory_core
from bikefactory_core import TRAININGS_WITH_A_MARGIN, minutes_for_job

from bikefactory import director_report, years_report
from bikefactory.absence import absence_text, without
from bikefactory.advice import advice_text, advise
from bikefactory.aim import aim, in_words
from bikefactory.comparison import (
    FEWEST_WEEKS,
    KINDS,
    SEEN_FROM,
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
    Machine,
    _load,
    floor_map,
    load_factory,
)
from bikefactory.final import (
    PARTS,
    TRAININGS,
    BigTraining,
    bringing_weeks,
    choose,
    choosing_weeks,
    places,
    play_final,
    players,
    usual_folder,
    what_choices_bring,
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
    lost_without,
)
from bikefactory.learning import (
    GENERATIONS,
    Training,
    begin,
    course,
    learn,
    load_training,
    play_unseen_weeks,
)
from bikefactory.learning import UNSEEN_WEEKS as UNSEEN_BY_THE_NETWORK
from bikefactory.money import cents, money_of
from bikefactory.money_report import earned, paid_for, price_list
from bikefactory.opening import open_hall
from bikefactory.orders import MINUTES_PER_DAY, WORKING_DAYS, Day, day_text, load_day
from bikefactory.records import (
    RUNS_FILES,
    add_to_runs,
    check_runs_file,
    code_version,
    played_before,
)
from bikefactory.report import how_it_moves, journey, summary, what_changed, who_chose
from bikefactory.rules import (
    ABOUT,
    ALL_FACTS,
    COURSE_FILE,
    EXPERT_FILE,
    GENETIC_FILE,
    LARGE_FACTS,
    LESSON_FACTS,
    MORE_FACTS,
    NETWORK_FILE,
    SEASONAL_FACTS,
    SOONER_FACTS,
    STOCK_FACTS,
    WAITING_FACTS,
    ExpertSettings,
    Method,
    Network,
    RuleName,
    Weights,
    expert_for,
    load_expert,
    load_genetic,
    load_network,
    method_called,
    save_expert,
    save_expert_buying,
    save_genetic,
    save_network,
)
from bikefactory.runs import (
    DAYS_TO_FINISH,
    MOST_WEEKS,
    WEEKS,
    Kind,
    Pool,
    PoolError,
    Run,
    Runs,
    past_jobs,
    past_orders,
    training,
)
from bikefactory.schema import SCHEMA_DIR, stale_schemas, write_schemas
from bikefactory.simulator import (
    HALF_OF_THE_CORES,
    USUAL_SEASON,
    Simulation,
    Summary,
    Years,
    average,
    draw_breakdowns,
    draw_illnesses,
    draw_variation,
    factory_for_rust,
    play_many,
)
from bikefactory.stock import kinds
from bikefactory.studio import training_room
from bikefactory.text import amount, clock, count, table
from bikefactory.training_file import alone, let_others_go_first, save_training
from bikefactory.tuning import ROUNDS, ROUNDS_FOR_BUYING, RUNS_A_ROUND, tune
from bikefactory.whatif import one_week, try_out, what_if_text
from bikefactory.workload import eligible_workers, raw_load

DEFAULT_FACTORY = Path("data/factory.json")
WITH_OFFERS = Path("data/factory-with-machines-to-buy.json")
WITH_DIRECTOR = Path("data/factory-with-director.json")
WITH_SEASONS = Path("data/factory-with-seasons.json")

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
    places = dict(zip(factory.steps, factory_for_rust(factory)["places"], strict=True))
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


def _material(factory: Factory) -> str:
    if factory.stock is None:
        return "All material is always there."
    each_colour = len(factory.new_orders.colours) if factory.new_orders else 1
    vary = factory.orders_vary is not None
    materials = factory.stock.materials
    # The kinds of one part stand together, under a line that says how many there are.
    parts: dict[str, list[str]] = {}
    for name, material in materials.items():
        parts.setdefault(material.kind_of or name, []).append(name)
    rows, takes = [], []
    for part, name in ((part, name) for part, names in parts.items() for name in names):
        material = materials[name]
        a_day = sum(kind.m3_on_a_usual_day for kind in kinds(factory) if kind.about is material)
        shown = f"{name}, {each_colour} colours" if material.one_for_each_colour else name
        if material.kind_of:
            if name == parts[part][0]:
                rows.append([f"{part}, {count(len(parts[part]), 'kind')}", *[""] * 6])
            shown = f"  {shown}"
            of_it = next(kind.needs for kind in kinds(factory) if kind.about is material)
            takes.append([name, ", ".join(of_it)])
        rows.append(
            [
                shown,
                material.step,
                count(material.normal_days, "day"),
                count(material.express_days, "day"),
                f"{material.m3_for_a_bike:g}",
                f"{a_day:.1f}",
                count(material.buy_for_days, "day"),
            ]
        )
    return (
        "Material, that a job uses up when it starts. It is bought when the factory opens and is\n"
        "there so many working days later, also when it opens. Until then its place in the\n"
        f"warehouse of {factory.stock.warehouse_m3:g} m³ is kept free. Express costs "
        f"{factory.stock.express_costs_percent_more}% more:\n"
        + table(
            ["Material", "Step", "Normal", "Express", "m³ a bike", "m³ a day", "Bought for"], rows
        )
        + "\nBought for: the simple rule buys each morning, up to so many usual days of work, for\n"
        "every method that never learned to. By express only if it would run out before."
        + ("\nIn a busy season a day needs more than that, and it buys more." if vary else "")
        + (
            "\n\nA bike takes one kind of each part. Without it, it waits, however much there\n"
            "is of another kind:\n" + table(["Kind", "Models"], takes)
            if takes
            else ""
        )
    )


def _reputation(factory: Factory) -> str:
    rules = factory.reputation
    if rules is None:
        return "Late orders cost no reputation: every order comes."
    return textwrap.fill(
        f"The reputation starts at {rules.starts_at}%. With 95%, only 95 of 100 customers order. "
        f"{how_it_moves(factory, rules)}.",
        80,
    )


def _shifts(factory: Factory) -> str:
    rows = [
        [
            name,
            f"{shift.start} to {shift.end}",
            sum(worker.shift == name for worker in factory.workers.values()),
            *([len(factory.seasonal_in(name))] if factory.seasonal_people else []),
            ", ".join(who for who, m in factory.mechanics.items() if m.shift == name) or "-",
        ]
        for name, shift in factory.shifts.items()
    ]
    seasonal = ["Of them seasonal"] if factory.seasonal_people else []
    return table(["Shift", "Hours", "Workers", *seasonal, "Mechanics"], rows)


def _steps(factory: Factory) -> str:
    rows = []
    for step in factory.steps:
        shifts = [factory.workers[name].shift for name in eligible_workers(factory, step)]
        machines = ", ".join(machine.id for machine in factory.machines if step in machine.steps)
        rows.append([step, machines, *(shifts.count(shift) for shift in factory.shifts)])
    return table(["Step", "Machines", *factory.shifts], rows)


def _does(factory: Factory, machine: Machine) -> str:
    steps = sorted(machine.steps, key=factory.steps.index)
    return (" and " if machine.in_one_go else " or ").join(steps)


def _large_machines(factory: Factory, machines: Iterable[Machine]) -> str:
    """Empty if there is none."""
    rows = []
    # Several in a row that are the same get one line.
    for _, same in groupby(machines, lambda it: it.model_copy(update={"id": ""})):
        machine, *others = same
        if not machine.is_large:
            continue
        change = "-"
        if factory.paint_change.step in machine.steps:
            change = f"{machine.colour_change_minutes or factory.paint_change.minutes} min"
        rows.append(
            [
                f"{machine.id} to {others[-1].id}" if others else machine.id,
                _does(factory, machine),
                machine.bikes,
                machine.people,
                "as below" if machine.minutes is None else f"{machine.minutes} min",
                change,
            ]
        )
    if not rows:
        return ""
    headers = ["Machine", "Does", "Bikes", "People", "A job takes", "Colour change"]
    return (
        "Large machines. The bikes of a job start and end together, all in one colour, and its\n"
        "people stay until the end. The slowest of them sets the speed:\n" + table(headers, rows)
    )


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


def _mechanic_stays(factory: Factory) -> str:
    if not factory.mechanic_stays or not factory.mechanics_can_stay:
        return ""
    return (
        f"But if {factory.mechanic_stays.at_most_hours} hours or less are missing when the shift "
        "ends, the mechanic can stay\nuntil it is done. That is asked each time.\n"
    )


def _mechanic_called_in(factory: Factory) -> str:
    call = factory.mechanic_called_in
    if not call or not factory.mechanics_can_be_called_in:
        return ""
    return (
        "When a broken machine waits for a mechanic, one who is at home can be called in. He is\n"
        f"there after {call.there_after_minutes} minutes, or as soon as he has had "
        f"{call.hours_of_rest} hours of rest.\n"
    )


def _new_bikes(factory: Factory) -> str:
    vary = factory.orders_vary
    if vary is None:
        return f"{factory.bikes_per_day} new bikes a day"
    text = (
        f"{factory.bikes_per_day} new bikes a day on average. Each run has a season of its own: up "
        f"to {vary.season_percent}% more or less. A week brings up to {vary.week_percent}% more or "
        f"less than its season, and in it a model is asked for up to {vary.model_times:g} times as "
        "often as usual, or as seldom."
    )
    if slow := vary.slow_wishes:
        of_their_own = ", ".join(
            f"{model} in week {its.week} ({its.times:g} times as often)"
            for model, its in slow.times_of_the_year.items()
        )
        text += (
            " What customers want moves slowly: each week keeps "
            f"{slow.like_last_week_percent}% of how far from usual a model was the week before. "
            f"And some have their own time of the year: {of_their_own}."
        )
    return textwrap.fill(text, 80)


def _render_factory(factory: Factory, with_worker_minutes: bool) -> str:
    models = {name: model.minutes for name, model in factory.models.items()}
    parts = [
        f"{_new_bikes(factory)}\n"
        f"{len(factory.steps)} steps, {len(factory.machines)} machines, "
        f"{len(factory.models)} models, {len(factory.workers)} workers, "
        f"{len(factory.mechanics)} mechanics",
        _shifts(factory),
        "Steps, in order, and how many workers of each shift can do them:\n" + _steps(factory),
        *filter(None, [_large_machines(factory, factory.machines)]),
        _room(factory),
        _carts(factory),
        _material(factory),
        _reputation(factory),
        "Base minutes per bike (- = the bike skips this step):\n"
        + _by_step(factory, "Model", models),
        f"Typical variation around these times: {factory.step_time_variation_percent:g}%\n"
        f"Colour change at {factory.paint_change.step}: {factory.paint_change.minutes} minutes",
    ]
    for shift in factory.shifts:
        speeds = {name: w.speed for name, w in factory.workers.items() if w.shift == shift}
        if speeds:
            learned = "true speed, which nobody knows," if factory.learned_speeds else "speed"
            parts.append(
                f"{shift} workers, {learned} at each step (1.2 = 20% faster, - = cannot do it):\n"
                + _by_step(factory, "Worker", speeds)
            )
    if factory.breakdowns:
        parts.append(
            "Breakdowns in the whole factory, on average. The wait for a part runs day and\n"
            "night, and the mechanic is free meanwhile. Only hands-on work stops for the\n"
            "night: that, or a busy mechanic, makes a repair longer than the total.\n"
            + _mechanic_stays(factory)
            + _mechanic_called_in(factory)
            + _breakdowns(factory)
        )
    else:
        parts.append("Machines never break down.")
    if factory.illness:
        each_time = factory.illness.working_days
        parts.append(
            f"Every worker is ill about {factory.illness.days_a_year:g} working days a year, "
            f"{each_time.shortest} to\n{each_time.longest} days each time. The wage is paid."
        )
    if lessons := factory.lessons:
        parts.append(
            f"People can teach each other: after {lessons.lessons_needed} jobs together, each "
            f"{lessons.takes_percent_longer}% longer, the learner\ndoes the step alone, at "
            f"{lessons.first_speed:g} of the usual speed. After {lessons.jobs_to_usual_speed} more "
            "jobs it is the usual speed."
        )
    if with_worker_minutes:
        parts.append(
            "Minutes per bike for each worker, speed included:\n" + _worker_minutes(factory)
        )
    if factory.where_from:
        parts.append(_where_from(factory.where_from))
    return "\n\n".join(parts)


def _where_from(said: Mapping[str, str]) -> str:
    lines = [
        textwrap.fill(f"{what}: {where}", 80, initial_indent="- ", subsequent_indent="  ")
        for what, where in said.items()
    ]
    return "WHERE THE NUMBERS COME FROM\n" + "\n".join(lines)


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


def _no_offers(file: str | Path) -> str:
    return (
        f'{file}: no machine is offered (no "machines_to_buy" in the file). '
        f"{WITH_OFFERS} shows what that looks like"
    )


def _show_machines(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    offers = factory.machines_to_buy
    if not offers:
        raise DataError(_no_offers(args.factory))

    def shown(price: float) -> str:
        return amount(cents(price), money_of(factory).currency)

    there = Counter(machine.model_copy(update={"id": ""}) for machine in factory.machines)
    rows = [
        [
            offer.id,
            _does(factory, offer),
            shown(offer.price),
            shown(offer.sold_for),
            count(offer.there_after_working_days, "day"),
            count(offer.moving_takes_hours, "hour"),
            there[offer.machine.model_copy(update={"id": ""})],
        ]
        for offer in offers
    ]
    headers = ["Machine", "Does", "Price", "Sold for", "Delivery", "Moving", "You have"]
    notes = (
        "Sold for: what one gets for such a machine. Delivery: in working days. Moving: "
        "how long it stands still for that. You have: machines of this kind in the factory now.",
        "The prices in the files of data/ are examples, not real offers. Type in your own: "
        '"machines_to_buy" in the file.',
        f"You can spend {shown(factory.money_to_invest or 0)} on them in a run. "
        "`bikefactory run --help` says how, at `--change`.",
    )
    return "\n\n".join(
        [
            f"Machines that can be bought and sold, in {args.factory}:\n"
            + table(headers, rows, right=(2, 3, 4, 5, 6)),
            *(textwrap.fill(note, 80) for note in notes),
            *filter(None, [_large_machines(factory, [offer.machine for offer in offers])]),
            _where_from({offer.id: offer.where_from for offer in offers}),
        ]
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
    money_of(factory)  # better before playing than after
    runs_file = RUNS_FILES[args.pool]
    check_runs_file(runs_file)
    version = code_version(
        str(args.factory)
    )  # now: somebody may change a file while the weeks are played
    # From naive to the one on trial: the last one is compared with all the others.
    methods = [method_called(name, factory) for name in ABOUT]
    weeks = usual_weeks(args.pool, args.weeks)
    comparison = compare(factory, methods, args.pool, weeks, args.cores, say=_say)
    pairs = {kind: comparison.pairs(kind) for kind in KINDS}
    added = add_to_runs(comparison, pairs, str(args.factory), version)
    commit, uncommitted = version
    changes = ",\nwith uncommitted changes, so nobody can repeat it exactly from that commit"
    return (
        _warning(factory, methods)
        + _beginner(methods[-1])
        + _render_comparison(comparison, args.all_pairs, factory)
        + (_what_buying_wins(comparison, factory, args.cores) if factory.stock else "")
        + f"\n\nAdded {added} lines to {runs_file}, for commit {commit[:7]}"
        + (changes if uncommitted == "yes" else "")
        + "."
    )


def _what_buying_wins(comparison: Comparison, factory: Factory, cores: int) -> str:
    """The expert rule plays the normal runs once more, and the simple rule buys for it."""
    [(expert, settings)] = [
        (method, method.rule)
        for method in comparison.methods
        if isinstance(method.rule, ExpertSettings)
    ]
    no_way_to_buy = {"days_to_spare": None, "express_days_to_spare": None}
    first = comparison.first_week
    runs = Runs(factory, comparison.pool).started(range(first, first + comparison.weeks))
    [without] = play_many(runs, [settings.model_copy(update=no_way_to_buy)], cores)
    with_it = [aim(run) for run in comparison.played("normal", expert)]
    gap = difference(with_it, [aim(run) for run in without], decimals=0)
    return (
        "\n\nWhat buying well can win: on the normal runs, the expert rule earns "
        f"{in_words(aim(average(without)), factory)} a week\nwhen the simple rule buys for it. "
        f"Buying itself wins it {gap.average:+,.0f} ± {gap.margin:,.0f}: "
        f"{_VERDICTS[gap.verdict]}."
    )


def _render_comparison(comparison: Comparison, all_pairs: bool, factory: Factory) -> str:
    def headline(place: int) -> float:
        return aim(comparison.average("normal", methods[place]))

    methods, weeks, pool = comparison.methods, comparison.weeks, comparison.pool
    best_first = sorted(range(len(methods)), key=headline, reverse=True)
    profits, beside = [], []
    for place in best_first:
        name, results = methods[place].name, [comparison.average(k, methods[place]) for k in KINDS]
        profits.append([name, *(in_words(aim(result), factory) for result in results)])
        cells = [(f"{r.score:.1f}", f"{r.on_time:.1%}") for r in results]
        beside.append([name, *(cell for pair in cells for cell in pair)])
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
                    f"{gap.average:+,.0f} ± {gap.margin:,.0f}",
                    f"{gap.won:.1%}",
                    _VERDICTS[gap.verdict],
                ]
            )
    first = comparison.first_week
    numbers = f"numbers {first} to {first + weeks - 1}"
    title = f"{weeks} {pool} runs of each kind ({numbers}), the same for every method."
    if pool == "tuning":
        title = f"TUNING RUNS, for development: not a result to show.\n{title}"
    return "\n\n".join(
        [
            title,
            f"Average profit per week: they all play for it. A run is {WEEKS} weeks of orders.\n"
            "Normal runs are the headline.\n" + table(["Method", *KINDS], profits, right=(1, 2, 3)),
            f"The difference in {money_of(factory).currency}, run by run:\n"
            + table(
                ["Runs", "Method", "Against", "Difference", "Won", "Verdict"], rows, right=(3,)
            ),
            "Difference: profit per week, on average, ± its margin of error. Over endless\n"
            "runs it would be within that margin, 95 times out of 100.\n"
            "A tie: the margin includes zero, so these runs don't say who is better.\n"
            "Won: share of the runs with the higher profit. Equal profits: nobody wins.",
            "Beside it, the average score out of 100, and how many of the bikes were on\n"
            "time:\n" + table(["Method", *(h for k in KINDS for h in (k, "on time"))], beside),
        ]
    )


_VERDICTS = {"better": "better", "worse": "worse", "tie": "a tie"}


def _say(line: str) -> None:
    """How far it is. Not on stdout, which is for the answer."""
    print(line, file=sys.stderr)


def _check_folder_of(file: Path) -> None:
    """Better before a long search than after."""
    if not file.parent.is_dir():
        raise FileNotFoundError(f"no folder {file.parent}/ to write {file.name} in")


def _advice(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    method = method_called(args.rule, factory)
    if not factory.machines_to_buy:
        raise DataError(_no_offers(args.factory))
    advice = advise(factory, method.rule, args.runs, args.cores, say=_say)
    # The answer comes first, also before a warning.
    doubts = (_warning(factory, [method]) + _beginner(method)).rstrip()
    return "\n\n".join(filter(None, [advice_text(factory, args.factory, advice), doubts]))


def _whatif(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    methods = [method_called(name, factory) for name in ("expert", "network")]
    rules = [method.rule for method in methods]
    if args.week:
        names = [method.name for method in methods]
        return one_week(factory, names, rules, args.change, args.week)
    answer = try_out(factory, rules, args.change, args.runs, args.cores, say=_say)
    # The answer comes first, also before a warning.
    doubts = (_warning(factory, methods) + _beginner(methods[1])).rstrip()
    names = [method.name for method in methods]
    return "\n\n".join(filter(None, [what_if_text(factory, names, answer), doubts]))


def _without(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    method = method_called(args.rule, factory)
    answer = without(factory, method.rule, args.name, args.days, args.runs, args.cores, say=_say)
    # The answer comes first, also before a warning.
    doubts = (_warning(factory, [method]) + _beginner(method)).rstrip()
    return "\n\n".join(filter(None, [absence_text(factory, args.name, answer), doubts]))


def _tune(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    _check_folder_of(args.save)
    began = time.perf_counter()
    let_others_go_first()
    rounds = ROUNDS_FOR_BUYING if args.only_buying else ROUNDS
    runs = f"tuning runs 1 to {rounds * RUNS_A_ROUND}"
    how = {"factory": str(args.factory), "on": runs, "seed": args.seed}
    if args.only_buying:
        if not factory.stock:
            raise UsageError(f"--only-buying: in {args.factory} nobody buys material.")
        before = load_expert(args.save)
        assert isinstance(before.rule, ExpertSettings)
        settings = tune(
            factory, args.seed, rounds, cores=args.cores, say=_say, only_buying=before.rule
        )
        save_expert_buying(settings, args.save, how)
    else:
        # Every round is kept there, so that a tuning of hours is not lost.
        rounds_so_far = Path(f"trainings/tune-{args.save.stem}-seed-{args.seed}.json")
        try:
            settings = tune(
                factory, args.seed, rounds, cores=args.cores, say=_say, checkpoint=rounds_so_far
            )
        except KeyboardInterrupt:
            raise Stopped(
                f"\nStopped. The rounds that ended are in {rounds_so_far}. The same command\n"
                "goes on from there, as if it had never been stopped."
            ) from None
        save_expert(settings, args.save, factory, how)
    took = time.perf_counter() - began
    return f"Tuned on {runs} in {took:.0f} s. Wrote {args.save}."


def _train_genetic(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    expert = expert_for(factory)
    _check_folder_of(args.save)
    file = args.training or Path(f"trainings/genetic-seed-{args.seed}.json")
    evolution = begin_evolution(factory, args.seed, args.generations)
    if file.exists():
        evolution = load_evolution(file, evolution)
        _say(f"{file} already has {evolution.learned} generations.")
    line = partial(_leader, factory)
    evolution = _to_the_end(evolve(factory, evolution, cores=args.cores), file, line) or evolution
    weights, note = evolution.best_weights, evolution.note
    save_genetic(weights, args.save, factory, {"factory": str(args.factory), **note})
    weeks = UNSEEN_WEEKS
    result = duel(factory, weights, expert.rule, weeks, args.cores)
    gap = result.difference
    first, last = (in_words(evolution.profits[place], factory) for place in (0, -1))
    mine, theirs = in_words(result.profit, factory), in_words(result.other_profit, factory)
    minutes = sum(evolution.seconds) / 60
    return _warning(factory, [expert]) + (
        f"{evolution.learned} generations in {minutes:.0f} minutes: from {first} a week in the "
        f"first one to {last} in the last.\nThe best, generation {evolution.best}, is in\n"
        f"{args.save}, and all of them in {file}.\n\n"
        f"On {len(weeks)} tuning runs that no training used ({weeks[0]} to {weeks[-1]}):\n"
        f"genetic algorithm {mine} a week, expert rule {theirs}. "
        f"Difference {gap.average:+,.0f} ± {gap.margin:,.0f}: {_VERDICTS[gap.verdict]}.\n\n"
        "What it learned: `bikefactory show genetic`."
    )


def _leader(factory: Factory, evolution: Evolution) -> str:
    """The line of the last generation."""
    return (
        f"generation {evolution.learned} of {evolution.about['generations']}: "
        f"{in_words(evolution.profits[-1], factory)} a week on {len(JUDGING_WEEKS)} tuning runs, "
        f"best so far {in_words(max(evolution.profits), factory)}"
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
    opponents = [expert_for(factory), load_genetic()]
    _check_folder_of(args.save)
    file = args.training or Path(f"trainings/network-seed-{args.seed}.json")
    start = load_network(args.start_from).rule if args.start_from else None
    assert start is None or isinstance(start, Network)
    begun = begin(factory, args.seed, start)
    folder = "" if file.parts[0] == "trainings" else f" --folder {shlex.quote(str(file.parent))}"
    watch = f"Watch it learn: `bikefactory studio{folder}`"
    training = _trained(factory, begun, file, args, f"{watch}\n{_LEARNING}")

    first, last = training.generations[0], training.generations[-1]
    best = training.best_network
    save_network(best, args.save, factory, {"factory": str(args.factory), **training.note})
    if args.save == NETWORK_FILE:  # the page shows this network, and how it learned
        save_training(course(training), COURSE_FILE)
    minutes = sum(training.seconds) / 60
    return (
        _warning(factory, opponents)
        + f"{training.learned} generations in {minutes:.0f} minutes: from "
        f"{in_words(first.profit, factory)} a week before it\nlearned anything to "
        f"{in_words(last.profit, factory)} after the last one. "
        f"The best, generation {training.best}, is in\n{args.save}, and all of them in {file}.\n\n"
        + _exam(factory, play_unseen_weeks(factory, best, opponents, args.cores))
        + "\n\nThis was one training. With another seed it can end a little better or worse.\n"
        "See it work: `bikefactory run --week 3 --rule network`."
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
        return _to_the_end(learning, file, partial(_generation, factory)) or begun


def _big(args: argparse.Namespace) -> BigTraining:
    folder = args.folder or usual_folder(args.factory, args.generations)
    return BigTraining(load_factory(args.factory), folder, args.generations, args.trainings)


def _train_all(args: argparse.Namespace) -> str:
    big = _big(args)
    let_others_go_first()
    _say(_LEARNING_ALL.format(n=len(big.seeds), folder=big.folder))
    try:
        for progress in big.go_on(args.cores):
            _say(progress_line(progress, big.factory))
    except KeyboardInterrupt:
        raise Stopped(
            f"\nStopped. Everything shown above is in {big.folder}/. The same command goes on\n"
            "from there, as if it had never been stopped."
        ) from None
    except OSError as problem:  # a full disk, most of all
        raise DataError(
            f"{problem}\nEverything shown above is in {big.folder}/. When that is put right, the "
            "same command goes\non from there."
        ) from None
    return (
        f"All the trainings are done, in {big.folder}/. Next, choose the middle ones, on tuning "
        f"runs:\n`{_next_command('publish', args)}`."
    )


def _next_command(command: str, args: argparse.Namespace) -> str:
    """To copy: the same factory and folder."""
    words = ["uv", "run", "bikefactory", command]
    if str(args.factory) != str(DEFAULT_FACTORY):
        words += ["--factory", str(args.factory)]
    if args.folder:
        words += ["--folder", str(args.folder)]
    if args.generations:
        words += ["--generations", str(args.generations)]
    return shlex.join(words)


_LEARNING_ALL = """
{n} neural networks and {n} genetic algorithms learn, one after the other, into {folder}/.
The profit is that of the last generation on 34 tuning runs. Ctrl+C stops, also in the middle
of a generation, and so does switching off the computer. The same command goes on later.
"""


def _publish(args: argparse.Namespace) -> str:
    big = _big(args)
    factory, to = big.factory, places(args.factory, big)
    who = players(big)
    before = played_before([*who.networks, *who.genetics])
    if before:
        raise CheckFailed(
            f"The test weeks have been played already: {before}.\nWho is published must not depend "
            "on them (D-037), so nothing was changed."
        )
    let_others_go_first()
    weeks = choosing_weeks(big.tried_with)
    networks, genetics = (
        choose(factory, each, weeks, args.cores) for each in (who.networks, who.genetics)
    )
    network, genetic = networks.middle, genetics.middle
    learned = big.network(int(network.seed))
    evolution = big.genetic(int(genetic.seed))
    chosen = f"the middle one of {len(big.seeds)} on tuning weeks {weeks[0]} to {weeks[-1]}"
    about = {"factory": str(args.factory), "chosen": chosen}
    to.network.parent.mkdir(parents=True, exist_ok=True)
    save_network(learned.best_network, to.network, factory, {**about, **learned.note})
    save_training(course(learned), to.course)
    save_genetic(evolution.best_weights, to.genetic, factory, {**about, **evolution.note})
    then = (
        "This was a try: nothing in data/ was touched. Next, on tuning runs:"
        if big.tried_with
        else f"Commit them: `git add {to.network} {to.course} {to.genetic}`, then `git commit`.\n"
        "Then play the test weeks, once:"
    )
    if to.network == NETWORK_FILE:  # the factory of the website
        then = f"`make website-files` gives the website these two, commit that too. {then}"
    return (
        f"{choice_table(factory, networks, genetics)}\n\n"
        f"Wrote {network.name} to {to.network}, how it learned to {to.course},\n"
        f"and {genetic.name} to {to.genetic}.\n\n"
        f"{then}\n`{_next_command('judge', args)}`."
    )


def _judge(args: argparse.Namespace) -> str:
    big = _big(args)
    pool: ComparedPool = args.pool or ("tuning" if big.tried_with else "test")
    factory, to, for_real = big.factory, places(args.factory, big), pool == "test"
    if for_real and big.tried_with:
        raise CheckFailed(
            f"{big.folder}/ is a try: it is judged on tuning runs. The test weeks are for the real "
            "one."
        )
    report_file = to.report if for_real or big.tried_with else big.folder / "rehearsal.md"
    who = players(big)
    runs_file = RUNS_FILES[pool]
    check_runs_file(runs_file)
    version = code_version(str(args.factory))
    before = played_before([*who.networks, *who.genetics]) if for_real else None
    if before and not args.again:
        where = f"{runs_file} and {to.report}" if to.report.exists() else runs_file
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
        "can take hours, and can't be stopped halfway: it would start again from the beginning."
    )
    weeks = choosing_weeks(big.tried_with)
    network, genetic = (
        choose(factory, each, weeks, args.cores).middle for each in (who.networks, who.genetics)
    )
    how_it_learned = course(big.network(int(network.seed)))
    published: tuple[tuple[Path, Callable[[], bool]], ...] = (
        (to.network, lambda: load_network(to.network).settings == network.settings),
        (to.genetic, lambda: load_genetic(to.genetic).settings == genetic.settings),
        (to.course, lambda: _load(to.course, Training, DataError) == how_it_learned),
    )
    for file, is_right in published:
        if not (file.exists() and is_right()):
            raise CheckFailed(
                f"{file} is not that of the middle one of this training. First choose the middle "
                f"ones,\nbefore anybody plays a test week: `{_next_command('publish', args)}`"
            )
    try:
        final = play_final(factory, who, pool, args.cores, say=_say, tried_with=big.tried_with)
        _say("What each choice brings, on tuning weeks.")
        published_and_expert = [network, genetic, final.expert]
        bringing = bringing_weeks(big.tried_with)
        brings = what_choices_bring(factory, published_and_expert, bringing, args.cores)
    except KeyboardInterrupt:
        raise Stopped("\nStopped before the end. No result was shown or written.") from None
    played = f"Played with commit {version[0]}."
    text = _warning(factory, final.comparison.methods) + report(
        factory, final, [network, genetic], played, big.tried_with, brings
    )
    print(f"{text}\n", flush=True)  # first of all: writing can fail, for example on a full disk
    report_file.parent.mkdir(parents=True, exist_ok=True)
    # Before the lines, because those make the next `judge` refuse.
    report_file.write_text(text + "\n", encoding="utf-8")
    claims = {kind: final.claims(kind) for kind in KINDS}
    added = add_to_runs(final.comparison, claims, str(args.factory), version)
    if not for_real:
        return f"This report is in {report_file}. Added {added} lines to {runs_file}."
    return (
        f"This report is in {report_file}. Added {added} lines to {runs_file}.\n"
        f"Commit both: `git add {report_file} {runs_file}`, then `git commit`. They name commit "
        f"{version[0][:7]}:\ndon't rebase it away."
    )


_LEARNING = """
After each generation the network plays the same 34 tuning runs. Hours: how long a
bike is in the factory, on average, nights left out. Ctrl+C stops, and the same
command goes on later.

               Profit a week
Generation       now   best yet  Points  On time   Hours   Colour changes a week"""


def _generation(factory: Factory, training: Training) -> str:
    """The line of the last one."""
    last, best = training.generations[-1], training.generations[training.best]
    return (
        f"{training.learned:>10}{in_words(last.profit, factory):>10}"
        f"{in_words(best.profit, factory):>11}{last.score:>8.1f}{last.on_time:>9.1%}"
        f"{last.hours_in_factory:>8.2f}{last.colour_changes:>24.0f}"
    )


def _exam(factory: Factory, played: Mapping[str, Sequence[Summary]]) -> str:
    """How the network plays weeks it has never met, against the others. `played` as learning.py
    gives it."""
    averages = []
    for name, weeks in played.items():
        mean = average(weeks)
        hours, changes = f"{mean.hours_in_factory:.2f}", f"{mean.colour_changes:.0f}"
        profit, score = in_words(aim(mean), factory), f"{mean.score:.1f}"
        averages.append([name, profit, score, f"{mean.on_time:.1%}", hours, changes])
    network, *others = played.values()
    rows = []
    for name, other in zip([*played][1:], others, strict=True):
        gap = difference([aim(week) for week in network], [aim(week) for week in other], decimals=0)
        cells = [
            f"{gap.average:+,.0f} ± {gap.margin:,.0f}",
            f"{gap.won:.1%}",
            _VERDICTS[gap.verdict],
        ]
        rows.append([name, *cells])
    return (
        f"On {len(UNSEEN_BY_THE_NETWORK)} tuning runs that no training used "
        f"({UNSEEN_BY_THE_NETWORK[0]} to {UNSEEN_BY_THE_NETWORK[-1]}):\n"
        + table(["", "Profit a week", "Points", "On time", "Hours", "Colour changes"], averages)
        + "\n\nThe profit of the network, run by run, ± the margin of error:\n"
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
    lost = lost_without(factory, weights, weeks)
    known = weights.root.keys()
    more = "\nIt converts a machine if the sum of the facts about that is above 0." + (
        " It pays for an express part,\nand for a mechanic who stays or is called in, by the "
        "same rule."
        if SOONER_FACTS.keys() <= known
        else ""
    )
    if STOCK_FACTS.keys() <= known:
        more += (
            "\nEach morning it buys material until there is enough for the days until a delivery, "
            "times\n2 to the power of the sum of the facts about buying."
        )
    if LARGE_FACTS.keys() <= known:
        more += (
            "\nOne more bike goes into a large machine if the sum of the facts about that is 0 or "
            "more."
        )
    if WAITING_FACTS.keys() <= known:
        more += (
            "\nIt puts a job or a repair off if the sum of the facts about starting it later is "
            "above 0."
        )

    if SEASONAL_FACTS.keys() <= known:
        more += (
            "\nIf the sum of the facts about seasonal people is 0 or more, all of them come. At "
            "-0.5\nhalf of them do, and at -1 nobody."
        )
    if LESSON_FACTS.keys() <= known:
        more += (
            "\nSomebody learns along with a job if the sum of the facts about lessons is above 0."
        )

    def in_dollars(what: str) -> str:
        return f"{lost[what].average:,.0f} ± {lost[what].margin:,.0f}"

    most_first = sorted(lost, key=lambda what: -lost[what].average)
    groups = [[group, in_dollars(group)] for group in most_first if group not in ALL_FACTS]
    facts, too_little, nothing = [], [], []
    for name in most_first:
        if name not in ALL_FACTS:
            continue
        if lost[name].won == lost[name].lost == 0:  # not one run ended differently
            nothing.append(name)
        elif lost[name].verdict == "tie":
            too_little.append(name)
        else:
            sign = "a plus" if weights.root[name] > 0 else "a minus"
            facts.append([name, ALL_FACTS[name], sign, in_dollars(name)])
    parts = [
        _warning(factory, [method])
        + "What the genetic algorithm learned. For each job or repair that could start it\n"
        "adds up the facts, each times its weight, and it starts the highest sum."
        + (more if known & MORE_FACTS.keys() else "")
        + "\n\n"
        "Lost: profit per week when it ignores that fact, ± the margin of error,\n"
        f"on tuning runs {weeks[0]} to {weeks[-1]}. Facts work together, and one can replace\n"
        "another, so these numbers don't add up.",
        table(["Group of facts", "Lost"], groups),
        table(["Fact", "Group", "More of it is", "Lost"], facts),
    ]
    if too_little:
        parts.append(_listed("Too little to be sure on these runs", too_little))
    if nothing:
        parts.append(
            _listed("Changed nothing, mostly because they are the same for all jobs", nothing)
        )
    return "\n\n".join(parts)


def _studio(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    try:
        training_room(factory, args.folder, [load_genetic(), expert_for(factory)], _say)
    except KeyboardInterrupt:
        raise Stopped from None  # what there was to say has been said
    return ""


def _listed(title: str, names: Sequence[str]) -> str:
    return textwrap.fill(f"{title}: {'; '.join(names)}.", 80)


def _open(args: argparse.Namespace) -> str:
    """Opens a factory in an empty hall, and plays its first 3 weeks or writes its file."""
    factory, file, text = open_hall(args.factory, args.size, args.money, args.orders)
    if args.save is not None:
        args.save.write_text(json.dumps(file, indent=2) + "\n", encoding="utf-8")
        command = shlex.join(["bikefactory", "money", "--week", "1", "--rule", "expert"])
        return (
            f"{text}\n\nWrote {args.save}. Play it: {command} --factory "
            f"{shlex.quote(str(args.save))}\nOr see it on the page: Create my factory, then open "
            "this file."
        )
    with training(factory) as runs:
        run = runs.run(1)
    played = run.start()
    played.play(method_called("expert", factory).rule)
    week, finished = played.summary(), played.finished()
    assert week is not None
    return (
        f"{text}\n\nIts first {WEEKS} weeks of orders, run by the {ABOUT['expert'].title} with "
        f"settings that were found for another factory:\n{in_words(aim(week), factory)} of profit "
        f"a week, {sum(played.on_time().values()):,} of {len(finished):,} bikes on time.\n"
        "Keep it with --save FILE."
    )


def _size(text: str) -> tuple[int, int]:
    try:
        wide, long = (int(side) for side in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError("write it like 78x36, in metres") from None
    if wide < 0 or long < 0:
        raise argparse.ArgumentTypeError("write it like 78x36, in metres")
    return wide, long


def _run(args: argparse.Namespace) -> str:
    args.factory = args.factory or (WITH_DIRECTOR if args.director else DEFAULT_FACTORY)
    args.rule = args.rule or ("expert" if args.director else "closest-deadline")
    if args.director:
        return _with_a_director(args)
    _refuse(args, ["size", "money"], "goes with --director, like --director rule")
    if args.try_first:
        raise UsageError("--try goes with --director, like --director rule --try")
    factory = load_factory(args.factory)
    if _is_summed_up(args):
        return _summed_up(args, factory, years_report.summary)
    text, run, played, method = _played(args, factory, summary, journey)
    if args.order is None:
        text += "\n\n" + who_chose(factory, played, ABOUT[args.rule].title, method.rule)
    return text if args.save is None else f"{text}\n\n{_save(run, Path(args.save))}"


def _with_a_director(args: argparse.Namespace) -> str:
    """A long run in which the director buys machines and hires people (rust/src/director.rs), and
    the same run without it."""
    if args.weeks is None:
        raise UsageError("--director goes with --weeks, like --weeks 52")
    _refuse(args, ["days", "order", "save"], "does not go with --director")
    if args.change:
        raise UsageError("--change does not go with --director: it buys and hires")
    if args.files:
        raise UsageError("give day files or --weeks, not both")
    if args.show_week is not None and args.show_week > args.weeks:
        raise UsageError(f"--show-week: the run has weeks 1 to {args.weeks}")
    if args.orders is not None and args.orders.isdigit():
        args.orders = f"day 1: {args.orders}"
    who: str = args.director
    if args.try_first and who != "try":
        who += "+try"
    opening = ""
    if args.size is not None:
        if who == "try":
            raise UsageError("--size does not go with --director try: it only decides on Mondays")
        if args.money is None or args.orders is None:
            raise UsageError("--size goes with --money and --orders")
        factory, opening = director_report.open_with_director(
            who, args.factory, args.size, args.money, args.orders
        )
        args.factory = f"a hall that the director filled ({args.factory})"
    else:
        _refuse(args, ["money"], "goes with --size")
        factory = load_factory(args.factory)
    money_of(factory)
    pool: Pool = args.pool or "training"
    kind: Kind = args.kind or "normal"
    number = 1 if args.week is None else args.week
    jobs = None if args.past_jobs is None else past_jobs(factory, Path(args.past_jobs))
    with training(factory) if pool == "training" else nullcontext(Runs(factory, pool)) as runs:
        start = partial(runs.long_start, number, args.weeks, args.orders, kind, (), jobs)
        run, ordered = start((who, args.orders))
        alone, _ = start(None)
    method = method_called(args.rule, factory)
    years = Years(run, method.rule)
    title = _title(args, factory, pool, kind, number, ordered, args.weeks * WORKING_DAYS)
    text = _warning(factory, [method]) + _beginner(method) + _who_plays(title, args.rule)
    text += f"Who decides about machines and people: {director_report.WHO[who]}.\n\n"
    if args.show_week is not None:
        decided = [
            one
            for one in years.decisions()
            if one.minute // MINUTES_PER_DAY // WORKING_DAYS == args.show_week - 1
        ]
        week = years_report.one_week(factory, years, args.show_week)
        said = director_report.week_by_week(factory, decided, who)
        if who.endswith("try"):
            ideas = years.week(args.show_week).ideas(args.show_week)
            said = f"{director_report.the_ideas(factory, ideas)}\n\n{said}"
        return f"{text}{said}\n\n{week}"
    parts = [
        opening,
        director_report.week_by_week(factory, years.decisions(), who),
        director_report.against_nobody(factory, years, Years(alone, method.rule), who),
        years_report.summary(factory, years),
    ]
    return text + "\n\n".join(filter(None, parts))


def _money(args: argparse.Namespace) -> str:
    factory = load_factory(args.factory)
    money_of(factory)  # better before playing than after
    if _is_summed_up(args):
        return _summed_up(args, factory, years_report.earned)
    return _played(args, factory, earned, paid_for)[0]


def _is_summed_up(args: argparse.Namespace) -> bool:
    """Too long to list, or only one week of it is asked for."""
    if args.weeks is None:
        _refuse(args, ["show_week"], "goes with --weeks, like --weeks 52")
        return False
    return args.show_week is not None or args.weeks > years_report.LISTED_WEEKS


def _summed_up(
    args: argparse.Namespace, factory: Factory, about: Callable[[Factory, Years], str]
) -> str:
    """Plays a long run without keeping its events (rust/src/years.rs), and says it by quarter, or
    says one week of it."""
    listed = years_report.LISTED_WEEKS
    _refuse(args, ["days"], "does not go with --weeks, which says how long the run is")
    _refuse(
        args,
        ["order", "save"],
        f"goes with runs of up to {listed} weeks; look at a longer one week by week, with "
        "--show-week",
    )
    if args.files:
        raise UsageError("give day files or --week, not both")
    if args.show_week is not None and args.show_week > args.weeks:
        raise UsageError(f"--show-week: the run has weeks 1 to {args.weeks}")
    pool: Pool = args.pool or "training"
    kind: Kind = args.kind or "normal"
    number = 1 if args.week is None else args.week
    jobs = None if args.past_jobs is None else past_jobs(factory, Path(args.past_jobs))
    with training(factory) if pool == "training" else nullcontext(Runs(factory, pool)) as runs:
        run, ordered = runs.long_start(number, args.weeks, args.orders, kind, args.change, jobs)
    title = _title(args, factory, pool, kind, number, ordered, args.weeks * WORKING_DAYS)
    if jobs is not None:
        title += _from_past_jobs(jobs, args.past_jobs)
    method = method_called(args.rule, factory)
    years = Years(run, method.rule)
    if args.show_week is None:
        text = about(factory, years) + what_changed(years)
    else:
        text = years_report.one_week(factory, years, args.show_week)
    return _warning(factory, [method]) + _beginner(method) + _who_plays(title, args.rule) + text


def _played(
    args: argparse.Namespace,
    factory: Factory,
    about_the_run: Callable[[Factory, Sequence[Day], Simulation], str],
    about_one_order: Callable[[Factory, Sequence[Day], Simulation, str], str],
) -> tuple[str, Run, Simulation, Method]:
    """Plays what `run` and `money` were asked for, and writes one of the two texts about it."""
    made_up = args.week is not None or args.weeks is not None
    run, title = _made_up_run(factory, args) if made_up else _own_run(factory, args)
    run = dataclasses.replace(run, changes=tuple(args.change))
    if args.past_jobs is not None:
        jobs = past_jobs(factory, Path(args.past_jobs))
        run = dataclasses.replace(run, past_jobs=jobs)
        title += _from_past_jobs(jobs, args.past_jobs)
    played = run.start()
    method = method_called(args.rule, factory)
    played.play(method.rule)
    if args.order is not None:
        text = about_one_order(played.factory, run.days, played, args.order)
    else:
        text = _who_plays(title, args.rule) + about_the_run(played.factory, run.days, played)
        text += what_changed(played)
    return _warning(factory, [method]) + _beginner(method) + text, run, played, method


def _from_past_jobs(jobs: "bikefactory_core.PastJobs", file: str) -> str:
    text = f"\nHow fast people are at the start: from {jobs.in_words()}, in {file}."
    return text + (f"\n{jobs.left_out()}." if jobs.left_out() else "")


def _who_plays(title: str, rule: RuleName) -> str:
    return (
        f"{title}\n"
        f"Jobs, {ABOUT[rule].title}: {ABOUT[rule].jobs}.\n"
        f"Mechanic: {ABOUT[rule].repairs}.\n\n"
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
        "not the step times and breakdowns"
        + (", nor who is ill" if run.factory.illness else "")
        + ("." if run.season == USUAL_SEASON else ", nor what season it is.")
    )


def _own_run(factory: Factory, args: argparse.Namespace) -> tuple[Run, str]:
    """The days of the files, in a row."""
    if not args.files:
        raise UsageError("nothing to run: give day files, or --week 3 for a made-up week")
    _refuse(args, ["pool", "kind", "days", "save"], "goes with --week, not with day files")
    _refuse(args, ["orders"], "goes with --weeks, like --weeks 52")
    seed = 1 if args.seed is None else args.seed
    if any(file.lower().endswith(".csv") for file in args.files):
        return _past_run(factory, args, seed)
    days = tuple(load_day(file, factory) for file in args.files)
    run = Run(
        factory,
        days,
        draw_variation(factory, days, seed),
        draw_breakdowns(factory, seed, len(days)),
        whose_luck=f"own days {seed}",
        illnesses=draw_illnesses(factory, seed, len(days)),
    )
    what = f"Day {days[0].id}" if len(days) == 1 else f"{len(days)} days in a row"
    return run, f"{what}, in the factory of {args.factory}, seed {seed}."


def _past_run(factory: Factory, args: argparse.Namespace, seed: int) -> tuple[Run, str]:
    """The weeks of a table with orders."""
    if len(args.files) > 1:
        raise UsageError("give one file with orders (.csv), and nothing else beside it")
    file = Path(args.files[0])
    run, past = past_orders(factory, file, seed)
    left_out = f"\n{past.left_out()}." if past.left_out() else ""
    return run, (
        f"{past.in_words()},\nfrom {file} in the factory of {args.factory}, seed {seed}.{left_out}"
    )


def _made_up_run(factory: Factory, args: argparse.Namespace) -> tuple[Run, str]:
    if args.files:
        raise UsageError("give day files or --week, not both")
    _refuse(args, ["seed"], "goes with day files: --week 3 already says which luck")
    if args.weeks is None:
        _refuse(args, ["orders"], "goes with --weeks, like --weeks 52")
    else:
        _refuse(args, ["days"], "does not go with --weeks, which says how long the run is")
    pool: Pool = args.pool or "training"
    kind: Kind = args.kind or "normal"
    days = WEEKS * WORKING_DAYS if args.days is None else args.days
    number = 1 if args.week is None else args.week
    # Looking at a training run is not training, but they are only made in there.
    with training(factory) if pool == "training" else nullcontext(Runs(factory, pool)) as runs:
        if args.weeks is None:
            run = runs.run(number, kind, days)
        else:
            run = runs.long_run(number, args.weeks, args.orders, kind)
    ordered = [(order.quantity, order.rush) for day in run.days for order in day.orders]
    how_long = len(run.days) if args.weeks else days
    return run, _title(args, factory, pool, kind, number, ordered, how_long)


def _title(
    args: argparse.Namespace,
    factory: Factory,
    pool: Pool,
    kind: Kind,
    number: int,
    ordered: Sequence[tuple[int, bool]],
    days: int,
) -> str:
    """What a made-up run is. `ordered`: of each order, how many bikes, and is it a rush order."""
    title = (
        f"{pool.capitalize()} run {number}, {kind}, in the factory of {args.factory}:\n"
        f"{len(ordered):,} orders of {sum(bikes for bikes, _ in ordered):,} bikes in "
        f"{count(days, 'day')}, {sum(rush for _, rush in ordered)} of them rush orders"
    )
    if args.weeks is None:
        return title + f", then {DAYS_TO_FINISH} days without new ones."
    usual = args.orders or f"day 1: {factory.bikes_per_day}"
    return title + (
        f".\nThe run ends on day {days}, whatever is left then. Bikes of a usual day: {usual}."
    )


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


def _weeks_to_compare(text: str) -> int:
    if _one_or_more(text) < FEWEST_WEEKS:
        raise argparse.ArgumentTypeError(
            f"{text} runs say too little about a difference: at least {FEWEST_WEEKS}"
        )
    return int(text)


def _add_factory_option(command: argparse.ArgumentParser, default: Path = DEFAULT_FACTORY) -> None:
    command.add_argument(
        "--factory",
        default=default,
        metavar="PATH",
        help=f"factory file (default: {default})",
    )


def _trainings(text: str) -> int:
    few, most = TRAININGS_WITH_A_MARGIN
    if not few <= _one_or_more(text) <= most:
        raise argparse.ArgumentTypeError(f"from {few} to {most}, got {text}")
    return int(text)


def _add_final_options(command: argparse.ArgumentParser) -> None:
    """The same for `train all`, `publish` and `judge`."""
    command.add_argument(
        "--folder",
        type=Path,
        metavar="FOLDER",
        help="where the trainings are, each in a file of its own (default: trainings/final, or "
        "trainings/try-N with --generations N, with the name of the factory file after it)",
    )
    command.add_argument(
        "--trainings",
        type=_trainings,
        metavar="N",
        help=f"networks and genetic algorithms, N of each (default: {TRAININGS}). The folder "
        "keeps it: only the first `train all` needs it",
    )
    command.add_argument(
        "--generations",
        type=_one_or_more,
        metavar="N",
        help="only N for each training, to try `train all`, `publish` and `judge` (default: "
        f"{PARTS['network']} for a network and {PARTS['genetic']} for a genetic algorithm)",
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
        "files",
        nargs="*",
        metavar="FILE",
        help="day file; several are days in a row. Or a table with your orders (.csv)",
    )
    command.add_argument(
        "--week",
        type=_one_or_more,
        metavar="N",
        help=f"play the made-up run N, {WEEKS} weeks of orders, instead of files; the same N is "
        "always the same run",
    )
    command.add_argument(
        "--weeks",
        type=_one_or_more,
        metavar="N",
        help=f"N weeks of orders, up to {MOST_WEEKS}: the run is over on its last day, whatever is "
        "left then. Plays run 1, or the one of --week. A run of more than "
        f"{years_report.LISTED_WEEKS} weeks is summed up by quarter",
    )
    command.add_argument(
        "--show-week",
        type=_one_or_more,
        metavar="N",
        help="with --weeks: play week N of the run again, and say what happened in it",
    )
    command.add_argument(
        "--orders",
        metavar="CURVE",
        help="with --weeks: the bikes of a usual day, like 'day 1: 100, day 260: 150': straight "
        "lines between these points (default: as the factory file says)",
    )
    command.add_argument("--kind", choices=get_args(Kind), help="of the run (default: normal)")
    command.add_argument("--pool", choices=get_args(Pool), help="of the run (default: training)")
    command.add_argument(
        "--days",
        type=_one_or_more,
        metavar="D",
        help=f"D days of new orders (default: {WEEKS * WORKING_DAYS}, and 20 is a month)",
    )
    command.add_argument(
        "--change",
        action="append",
        default=[],
        metavar="SENTENCE",
        help="buy, move or sell a machine during the run: 'day 6: buy Gear bench for row 4, "
        "column 8', 'day 6: move weld-2 to row 4, column 8' or 'day 6: sell weld-2'. Or hire "
        "people: 'day 6: hire 3 for Weld in the morning'. Several times for several changes. "
        "`show machines` has the offers, `show floor` the places",
    )
    command.add_argument(
        "--past-jobs",
        metavar="TABLE.csv",
        help="jobs that people really finished, for a factory where speeds are learned: everybody "
        'starts from them, and not as average (see docs/data-format.md, "Past jobs")',
    )
    command.add_argument(
        "--rule",
        choices=get_args(RuleName),
        default="closest-deadline",
        help="who chooses the jobs (default: closest-deadline)",
    )
    _add_factory_option(command)
    command.add_argument(
        "--seed",
        type=int,
        help="for files: draws the step times, breakdowns and who is ill (default: 1)",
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

    machines = what.add_parser(
        "machines", help="print the machines that can be bought and sold, with their prices"
    )
    _add_factory_option(machines, WITH_OFFERS)
    machines.set_defaults(handler=_show_machines)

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

    open_ = commands.add_parser(
        "open", help="open a factory in an empty hall, from its size, the money and the orders"
    )
    open_.add_argument(
        "--size", type=_size, required=True, metavar="WxL", help="of the hall, in metres: 78x36"
    )
    open_.add_argument(
        "--money", type=float, required=True, help="for the machines and the first weeks of wages"
    )
    open_.add_argument(
        "--orders", type=_one_or_more, required=True, metavar="N", help="bikes a day"
    )
    open_.add_argument(
        "--save",
        type=Path,
        metavar="FILE",
        help="write the factory file, to play it or to open it on the page",
    )
    _add_factory_option(open_, WITH_OFFERS)
    open_.set_defaults(handler=_open)

    run = commands.add_parser(
        "run", help="play some weeks, or your own days, and say what happened"
    )
    _add_playing_options(run)
    run.add_argument("--save", metavar="FOLDER", help="also write the days of the run as files")
    run.add_argument(
        "--order",
        metavar="ID",
        help='print the journey of this order or bike instead, e.g. O3 or O3-1, or "day 2 O3-1" '
        "with several days",
    )
    run.add_argument(
        "--director",
        choices=sorted(name for name in director_report.WHO if "+" not in name),
        help="with --weeks: who buys machines and hires people, asked every Monday (default: "
        f"nobody). The factory is then {WITH_DIRECTOR}, and the expert rule gives out the work",
    )
    run.add_argument(
        "--try",
        dest="try_first",
        action="store_true",
        help="with --director: it plays its best ideas for a year in made-up futures before it "
        "acts, and only takes one that clearly earns more",
    )
    run.add_argument(
        "--size",
        type=_size,
        metavar="WxL",
        help="with --director: start from an empty hall of so many metres, like 78x36, with "
        "--money and --orders",
    )
    run.add_argument("--money", type=float, help="with --size: what there is to begin with")
    run.set_defaults(handler=_run, factory=None, rule=None)

    money = commands.add_parser(
        "money", help="play the same, and say what it earned, what it cost, and why"
    )
    _add_playing_options(money)
    money.add_argument(
        "--order",
        metavar="ID",
        help='print every amount of this order or bike instead, e.g. O3 or O3-1, or "day 2 O3-1" '
        "with several days",
    )
    money.set_defaults(handler=_money, save=None)

    compare_ = commands.add_parser(
        "compare", help="play the same runs with every method and say which one is better"
    )
    compare_.add_argument(
        "--weeks",
        type=_weeks_to_compare,
        default=300,
        metavar="N",
        help=f"how many runs of each kind, {FEWEST_WEEKS} or more, and at most "
        f"{SEEN_FROM - 1} of the test pool (default: 300). Each is {WEEKS} weeks of orders",
    )
    compare_.add_argument(
        "--pool",
        choices=get_args(ComparedPool),
        default="tuning",
        help="tuning while you develop, test only for a result to keep (default: tuning)",
    )
    compare_.add_argument(
        "--all-pairs",
        action="store_true",
        help="also compare the other methods with each other (always written in the file)",
    )
    _add_cores_option(compare_)
    _add_factory_option(compare_)
    compare_.set_defaults(handler=_compare)

    advice = commands.add_parser(
        "advice", help="say which machine to buy or to sell first, and what that earns"
    )
    advice.add_argument(
        "--rule",
        choices=get_args(RuleName),
        default="expert",
        help="who runs the factory (default: expert)",
    )
    advice.add_argument(
        "--runs",
        type=_weeks_to_compare,
        default=64,
        metavar="N",
        help=f"how many runs judge, {FEWEST_WEEKS} or more, and half as many others choose "
        "(default: 64). 4 times as many take 4 times as long and halve the margins",
    )
    _add_cores_option(advice)
    _add_factory_option(advice, default=WITH_SEASONS)
    advice.set_defaults(handler=_advice)

    whatif = commands.add_parser(
        "whatif", help="break machines, miss people or add rush orders, and say what that costs"
    )
    whatif.add_argument(
        "--change",
        action="append",
        required=True,
        metavar="SENTENCE",
        help="what happens: '3 of 5 welding machines down for 4 hours', 'weld-1 down for 3 days', "
        "'weld-1 has a large breakdown' (our mechanic repairs it), 'Noah goes home' (for the rest "
        "of that day), 'Noah is ill for 5 days', 'Noah leaves', 'hire 3 for Weld in the morning', "
        "'10 more rush orders' or 'an order "
        "for 8 City bikes in red, due day 13' ('a rush order for ...'). When, if you want: 'day 8 "
        "at 10:00: weld-1 down for 4 hours'. Several times for several changes",
    )
    whatif.add_argument(
        "--week",
        type=_one_or_more,
        metavar="N",
        help="only this week of the website, once, as a visitor of the page breaks it",
    )
    whatif.add_argument(
        "--runs",
        type=_weeks_to_compare,
        default=200,
        metavar="N",
        help=f"how many runs, {FEWEST_WEEKS} or more (default: 200). 4 times as many take 4 times "
        "as long and halve the margins",
    )
    _add_cores_option(whatif)
    _add_factory_option(whatif)
    whatif.set_defaults(handler=_whatif)

    without_ = commands.add_parser(
        "without", help="say what it means if one person is ill or gone, and which lesson helps"
    )
    without_.add_argument("name", metavar="NAME", help="a worker or a mechanic of the factory file")
    without_.add_argument(
        "--days",
        type=_one_or_more,
        metavar="N",
        help="ill for so many working days (default: gone for good)",
    )
    without_.add_argument(
        "--rule",
        choices=get_args(RuleName),
        default="expert",
        help="who runs the factory (default: expert)",
    )
    without_.add_argument(
        "--runs",
        type=_weeks_to_compare,
        default=32,
        metavar="N",
        help=f"how many runs judge, {FEWEST_WEEKS} or more, and a fourth as many others choose the "
        "lesson (default: 32). 4 times as many take 4 times as long and halve the margins",
    )
    _add_cores_option(without_)
    _add_factory_option(without_)
    without_.set_defaults(handler=_without)

    tune_ = commands.add_parser("tune", help="search for the settings of the expert rule")
    tune_.add_argument("--seed", type=int, default=1, help="same seed, same settings (default: 1)")
    tune_.add_argument(
        "--save",
        type=Path,
        default=EXPERT_FILE,
        metavar="FILE",
        help=f"where the settings go (default: {EXPERT_FILE})",
    )
    tune_.add_argument(
        "--only-buying",
        action="store_true",
        help="keep the settings of that file, but for how much material to buy",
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
        "network", help="the neural network: it starts from nothing and learns by playing"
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

    everybody = whom.add_parser(
        "all",
        help="the big training: networks and genetic algorithms, one after the other",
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
        help="tuning for a rehearsal, test for the result (default: test, and tuning for a try "
        "with --generations)",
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
