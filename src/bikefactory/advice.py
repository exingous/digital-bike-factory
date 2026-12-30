"""Says which machine to buy or to sell first (D-059). rust/src/advice.rs tries them all and
decides. Here is what a terminal adds: the cores, how far it is, and the words."""

import textwrap
from collections.abc import Callable
from pathlib import Path

import bikefactory_core

from bikefactory.factory import DataError, Factory
from bikefactory.money import cents, money_of
from bikefactory.rules import Rule, rule_for_rust
from bikefactory.runs import WEEKS, luck_for_rust
from bikefactory.simulator import factory_for_rust
from bikefactory.text import amount, count, table

GAMES_AT_ONCE = 20  # for each core. After them Ctrl+C can stop it


def advise(
    factory: Factory, rule: Rule, judging: int, cores: int, say: Callable[[str], None] = print
) -> "bikefactory_core._Advice":
    """`judging`: how many runs judge. Half as many choose."""
    money_of(factory)  # better before playing than after
    numbers = factory_for_rust(factory), luck_for_rust(factory)
    file = factory.model_dump(mode="json")
    try:
        search = bikefactory_core.Advice(file, *numbers, rule_for_rust(rule), judging)
    except ValueError as problem:
        raise DataError(str(problem)) from problem
    advice = None
    while advice is None:
        games, earned = search.games(), list[float]()
        while len(earned) < games:
            now = min(GAMES_AT_ONCE * cores, games - len(earned))
            earned += search.play(len(earned), now, cores)
            say(f"{len(earned):,} of {games:,} runs played")
        advice = search.go_on(earned)
    return advice


def advice_text(factory: Factory, file: str | Path, advice: "bikefactory_core._Advice") -> str:
    tried = f"What was tried, each one alone in the factory of {file}:\n{_table(factory, advice)}"
    parts = [
        *(textwrap.fill(line, 80) for line in _answer(factory, advice)),
        *([tried] if advice["tried"] else []),
        *(textwrap.fill(note, 80) for note in _notes(factory, advice)),
    ]
    return "\n\n".join(parts)


def _money(factory: Factory, dollars: float) -> str:
    return amount(cents(dollars), money_of(factory).currency)


def _a(name: str) -> str:
    return f"{'an' if name[:1].upper() in 'AEIOU' else 'a'} {name}"


def _answer(factory: Factory, advice: "bikefactory_core._Advice") -> list[str]:
    found, doubtful = advice["found"], advice["only_looked_good"]
    said = [_in_a_sentence(factory, one) for one in found]
    said[1:] = [f"Then: {one[0].lower()}{one[1:]}" for one in said[1:]]
    money = _money(factory, advice["money_left"])
    if advice["there_may_be_more"]:
        said.append(
            f"That is enough at once. {money} is left. Put these machines in the file, then ask "
            "again."
        )
    elif found:
        said.append(f"Then nothing else that {money} can buy is sure to pay, so keep what is left.")
    else:
        said.append(f"Buy nothing and sell nothing: keep your {money}. Nothing is sure to pay.")
    if doubtful:
        name = doubtful["name"]
        what = f"Selling {name}" if doubtful["is_sale"] else f"Buying {_a(name)}"
        said.append(
            f"{what} looked best on the runs that choose. On the others it is "
            f"{doubtful['extra']:+,.0f} ± {doubtful['margin']:,.0f} a week, which can be luck."
        )
    if found:
        return said
    sure = [one for one in advice["tried"] if one["pays"]]
    for one in sure:
        if one["is_too_expensive"]:
            price = _money(factory, one["price"])
            said.append(f"It would pay to buy {_a(one['name'])}, but that costs {price}.")
    if any(not one["is_too_expensive"] for one in sure):
        said.append(
            "What pays in the table can be luck too, because so much was tried. More runs would "
            f"tell: --runs {4 * advice['judged_on']}."
        )
    elif not sure and any(not one["is_sale"] for one in advice["tried"]):
        said.append(
            "If orders are late all the same, people are missing and not machines: nobody is hired "
            "for a new machine, so there it brings nothing."
        )
    return said


def _in_a_sentence(factory: Factory, one: "bikefactory_core._Tried") -> str:
    currency = money_of(factory).currency
    more = f"{currency}{one['extra']:,.0f} ± {one['margin']:,.0f} more profit a week"
    weeks = count(round(one["weeks_until_paid_back"] or 0), "week")
    if one["is_sale"]:
        return (
            f"Sell {one['name']} for {_money(factory, one['sold_for'])}: that is {more}, and after "
            f"{weeks} it has made up for the machine you no longer have."
        )
    return (
        f"Buy {_a(one['name'])} for {_money(factory, one['price'])}: it brings {more} and is paid "
        f"back in {weeks}."
    )


def _table(factory: Factory, advice: "bikefactory_core._Advice") -> str:
    rows = []
    for one in sorted(advice["tried"], key=lambda one: -one["extra"]):
        weeks = one["weeks_until_paid_back"]
        paid_back = "a tie" if weeks is None else count(round(weeks), "week")
        rows.append(
            [
                f"{'Sell' if one['is_sale'] else 'Buy'} {one['name']}",
                _money(factory, one["sold_for"] if one["is_sale"] else one["price"]),
                f"{one['extra']:+,.0f} ± {one['margin']:,.0f}",
                "never" if one["costs"] else paid_back,
                "not enough money" if one["is_too_expensive"] else "",
            ]
        )
    headers = ["", "Price", "Extra profit a week", "Paid back in", ""]
    return table(headers, rows, right=(1, 2, 3))


def _notes(factory: Factory, advice: "bikefactory_core._Advice") -> list[str]:
    tried, chosen_on, judged_on = advice["tried"], advice["chosen_on"], advice["judged_on"]
    notes = []
    buying = [one for one in tried if not one["is_sale"]]
    if buying:
        one = max(buying, key=lambda one: one["extra"])
        brings = one["extra"] + one["wears_off"]
        notes.append(
            "Buy: the extra profit is what the machine brings, less what it wears off. For "
            f"{_a(one['name'])} that is {_money(factory, round(brings))} less "
            f"{_money(factory, one['wears_off'])}. The weeks count from the order on, and "
            f"{one['weeks_until_it_is_there']:g} of them go by until it is delivered. It "
            "breaks down as often as the others, and nobody is hired for it."
        )
    if len(buying) < len(tried):
        notes.append(
            "Sell: the money for it, spread over the weeks that the machine would still last, less "
            "what it no longer brings. The last machine for a step is never sold."
        )
    no_place = {offer.id for offer in factory.machines_to_buy} - {one["name"] for one in buying}
    if no_place:
        notes.append(f"No place is free in the hall for: {', '.join(sorted(no_place))}.")
    if factory.planned_changes:
        notes.append("What is planned in the file is left out: this is about the factory of today.")
    year = (
        "as many in a quiet season as in a busy one"
        if advice["orders_vary"]
        else "all with about as many orders: this file knows no seasons"
    )
    if advice["orders_vary"]:
        notes.append(
            f"A run has {WEEKS} weeks of orders. When a busy season lasts longer, bikes pile up, "
            "and a machine that they wait for is worth more than here."
        )
    notes.append(
        f"Judged on {judged_on} runs of {WEEKS} weeks of orders, {year}. {chosen_on} others chose "
        "what is best. ±: over endless runs it would be within that margin, 95 times out of 100. A "
        "tie: the margin includes zero, so these runs don't say if it pays."
    )
    return notes
