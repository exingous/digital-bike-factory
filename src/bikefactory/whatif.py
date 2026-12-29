"""Says what a bad day costs (D-041): machines down, people missing, more rush orders. Everything is
played and worked out in rust/src/what_if.rs. Here is what a terminal adds: the cores, how far it
is, and the words."""

import math
import textwrap
from collections.abc import Callable, Sequence

import bikefactory_core

from bikefactory.factory import DataError, Factory
from bikefactory.money import cents, money_of
from bikefactory.rules import Rule
from bikefactory.runs import WEEKS, luck_for_rust
from bikefactory.simulator import factory_for_rust, rule_for_rust
from bikefactory.text import amount, table

GAMES_AT_ONCE = 20  # for each core. After them Ctrl+C can stop it


def try_out(
    factory: Factory,
    rules: Sequence[Rule],
    changes: Sequence[str],
    runs: int,
    cores: int,
    say: Callable[[str], None] = print,
) -> "bikefactory_core._Answer":
    money_of(factory)  # better before playing than after
    file, numbers = factory.model_dump(mode="json"), factory_for_rust(factory)
    of_rules = [rule_for_rust(rule) for rule in rules]
    try:
        whatif = bikefactory_core.WhatIf(
            file, numbers, luck_for_rust(factory), of_rules, changes, runs
        )
    except ValueError as problem:
        raise DataError(str(problem)) from problem
    games, played = whatif.games(), list[Sequence[float]]()
    while len(played) < games:
        now = min(GAMES_AT_ONCE * cores, games - len(played))
        played += whatif.play(len(played), now, cores)
        say(f"{len(played):,} of {games:,} runs played")
    return whatif.answer(played)


def one_week(
    factory: Factory,
    names: Sequence[str],
    rules: Sequence[Rule],
    changes: Sequence[str],
    week: int,
) -> str:
    """One week of the website, as it is and with the changes: what the page shows of it."""
    currency = money_of(factory).currency
    file, numbers = factory.model_dump(mode="json"), factory_for_rust(factory)
    luck = luck_for_rust(factory)
    head = ["", "money", "with the change", "late bikes", "with the change"]
    rows, said = list[list[str]](), list[str]()
    for name, rule in zip(names, rules, strict=True):
        played = []
        for these in ((), changes):
            try:
                played.append(
                    bikefactory_core.week_of_the_website(
                        file, numbers, luck, week, these, rule_for_rust(rule)
                    )
                )
            except ValueError as problem:
                raise DataError(str(problem)) from problem
        (before, late, _), (after, late_after, said) = played
        money = [amount(cents(value), currency, 0) for value in (before, after)]
        rows.append([name, *money, str(late), str(late_after)])
    asked = "\n".join(f"What if, on {change}?" for change in said)
    note = "One run, so luck plays a part in it. Without --week many runs are compared."
    return "\n\n".join(
        [f"Week {week} of the website\n{asked}", table(head, rows, right=(1, 2, 3, 4)), note]
    )


def what_if_text(factory: Factory, names: Sequence[str], answer: "bikefactory_core._Answer") -> str:
    methods = list(zip(names, answer["methods"], strict=True))
    cost = ", and ".join(_cost(factory, name, one["profit"]) for name, one in methods)
    asked = "\n".join(f"What if, on {change}?" for change in answer["changes"])
    return "\n\n".join(
        [
            textwrap.fill(f"{cost[0].upper()}{cost[1:]}.", 80),
            asked,
            _table(factory, methods),
            *(textwrap.fill(note, 80) for note in _notes(answer)),
        ]
    )


def _rounded(profit: "bikefactory_core._Compared") -> tuple[int, int]:
    """The margin up: so everybody sees from the two numbers what is clear and what is a tie."""
    # The last digits of a sum are never exact, and must not become a whole dollar.
    return round(profit["difference"]), max(0, math.ceil(profit["margin"] - 1e-6))


def _cost(factory: Factory, name: str, profit: "bikefactory_core._Compared") -> str:
    more, margin = _rounded(profit)
    money = f"{amount(cents(abs(more)), money_of(factory).currency)} ± {margin:,}"
    if abs(more) <= margin:
        less = "less" if more < 0 else "more"
        return f"with the {name} it makes no clear difference ({money} {less} profit a week)"
    return f"with the {name} it {'costs' if more < 0 else 'brings'} {money} a week"


def _table(factory: Factory, methods: Sequence[tuple[str, "bikefactory_core._OneMethod"]]) -> str:
    """For each question all methods below each other, so that one can compare them."""
    currency = money_of(factory).currency
    profits, late_orders, on_time = list[list[str]](), list[list[str]](), list[list[str]]()
    for name, one in methods:
        profit = one["profit"]
        more, margin = _rounded(profit)
        both = [amount(cents(round(profit[when])), currency) for when in ("before", "after")]
        profits.append(["Profit a week", name, *both, f"{more:+,} ± {margin:,}"])
        late_orders.append(["Late orders a week", name, *_in_tenths(one["late_orders"])])
        on_time.append(["Bikes on time, of 100", name, *_in_tenths(one["on_time"])])
    for rows in profits, late_orders, on_time:
        for row in rows[1:]:
            row[0] = ""
    headers = ["", "", "Before", "After", "Difference"]
    return table(headers, [*profits, *late_orders, *on_time], right=(2, 3, 4))


def _in_tenths(one: "bikefactory_core._Compared") -> list[str]:
    margin = max(0, math.ceil(10 * one["margin"] - 1e-6)) / 10
    # `+ 0`: no "-0.0".
    difference = f"{round(one['difference'], 1) + 0:+.1f} ± {margin:.1f}"
    return [f"{one['before']:.1f}", f"{one['after']:.1f}", difference]


def _notes(answer: "bikefactory_core._Answer") -> list[str]:
    return [
        f"It happens once in a run of {WEEKS} weeks of orders, and its whole cost is spread over "
        f"them: {WEEKS} times as much in all. Before and after are the same {answer['runs']} runs, "
        "equal until it happens. Nobody knows it before. ±: over endless runs it would be within "
        "that margin, 95 times out of 100.",
        "What it costs to repair a machine that you break here is not in it. The wage of whoever "
        "is ill or leaves still counts as paid: whoever comes instead is paid too.",
    ]
