"""How well can the share of each kind of part over the next 4 weeks be foreseen? (E27-S02, D-080)

Only orders are made up, no factory is played. From the repository:
    uv run python research_notes/wishes/forecast.py          # a minute or less
"""

import math
from pathlib import Path

import bikefactory_core

from bikefactory.factory import Factory, load_factory
from bikefactory.runs import luck_for_rust

WEEKS = 52
WEEK = 5 * 24 * 60  # minutes: a week has 5 working days
JUDGED = range(0, 200)  # tuning runs
AVERAGE_FROM = range(1000, 1200)  # others say what "the average" is


def shares_by_week(
    factory: Factory, luck: object, number: int
) -> tuple[list[list[int]], list[int]]:
    """Of each week: how many bikes need each kind of part, and how many bikes there are."""
    models = list(factory.models)
    kinds = [m.only_for for m in factory.stock.materials.values() if m.kind_of]
    weeks = [[0] * len(kinds) for _ in range(WEEKS)]
    bikes = [0] * WEEKS
    made = bikefactory_core.MadeUpRun.long(luck, "tuning", number, "normal", WEEKS, None)
    for quantity, model, release, *_ in made.orders():
        week = release // WEEK
        bikes[week] += quantity
        for kind, only_for in enumerate(kinds):
            if models[model] in only_for:
                weeks[week][kind] += quantity
    return weeks, bikes


def share(weeks: list[list[int]], bikes: list[int], first: int, after: int) -> list[float]:
    total = sum(bikes[first:after])
    return [sum(week[k] for week in weeks[first:after]) / total for k in range(len(weeks[0]))]


def mean_and_margin(values: list[float]) -> str:
    n = len(values)
    mean = sum(values) / n
    spread = math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1))
    return f"{mean:5.2f} ± {1.97 * spread / math.sqrt(n):4.2f}"  # 95 times out of 100


def measure(factory: Factory) -> None:
    luck = luck_for_rust(factory)
    wholes = [share(*shares_by_week(factory, luck, n), 0, WEEKS) for n in AVERAGE_FROM]
    average = [sum(of_kind) / len(wholes) for of_kind in zip(*wholes)]
    errors: dict[str, list[float]] = {}
    for number in JUDGED:
        weeks, bikes = shares_by_week(factory, luck, number)
        of_run: dict[str, list[float]] = {}
        for now in range(4, WEEKS - 3):  # each Monday with 4 weeks behind and 4 ahead
            to_come = share(weeks, bikes, now, now + 4)
            last = share(weeks, bikes, now - 4, now)
            guesses = {
                "the average": average,
                "the last 4 weeks": last,
                "half of each": [(a + b) / 2 for a, b in zip(average, last)],
            }
            for name, guess in guesses.items():
                off = sum(abs(g - t) for g, t in zip(guess, to_come)) / len(to_come)
                of_run.setdefault(name, []).append(100 * off)
        for name, offs in of_run.items():
            errors.setdefault(name, []).append(sum(offs) / len(offs))
    for name, of_runs in errors.items():
        line = f"  {name:18} {mean_and_margin(of_runs)}"
        if name != "the average":
            gains = [a - e for a, e in zip(errors["the average"], of_runs)]
            line += f"   closer than the average by {mean_and_margin(gains)}"
        print(line)


if __name__ == "__main__":
    wishes = load_factory(Path("data/factory-with-slow-wishes.json"))
    anew = wishes.orders_vary.model_copy(update={"slow_wishes": None})
    print("How far off, in points of all bikes, about the share of a kind over the next 4 weeks")
    print("Each week drawn anew, as before:")
    measure(wishes.model_copy(update={"orders_vary": anew}))
    print("Slow wishes:")
    measure(wishes)
