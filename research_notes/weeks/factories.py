"""Made-up factories, and two plans for each, from a seed. For the quick factory (E24-S03).

Every factory is opened in an empty hall (`bikefactory open`) with a made-up size, budget, list of
machines and people, and orders that stay, grow or shrink. Most are near what `reckon` says, some
much too small or too large, as a director meets them. The two plans differ in machines or people.
"""

import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import bikefactory_core
from bikefactory.factory import Factory, read_factory_file

DATA = Path(__file__).parents[2] / "data"
WEEKS = 52


@dataclass
class Made:
    seed: int
    file: dict[str, Any]
    orders: str | None  # the bikes of a usual day, like "day 1: 100, day 260: 150"
    bikes: int
    plan_a: list[str]
    plan_b: list[str]
    kind: str  # what B changes
    # For the guess "the one nearer to what reckon says": how far each plan is from it.
    off_a: float
    off_b: float
    more: float  # how much more (or less, below 0) B has than A, in dollars of machines and pay
    size: float  # the machines of the list against those of reckon, as made
    busy: float  # the work of the orders against what the busiest step can do


def opened(data: dict[str, Any], seed: int) -> tuple[dict[str, Any], int, float, random.Random]:
    """The file of a factory, its bikes a day, its size against `reckon`, and the luck to go on."""
    luck = random.Random(f"factory {seed}")
    bikes = round(math.exp(luck.uniform(math.log(40), math.log(300))))
    machines, people = bikefactory_core.reckon_factory(data, bikes)
    drawn = luck.random()
    size = (
        luck.uniform(0.55, 0.75)
        if drawn < 0.1
        else luck.uniform(1.35, 1.8)
        if drawn < 0.2
        else luck.uniform(0.85, 1.2)
    )

    def of_it(number: int) -> int:
        return max(1, round(number * size * luck.uniform(0.8, 1.25)))

    machines = [(name, of_it(number)) for name, number in machines]
    people = [(shift, step, of_it(number)) for shift, step, number in people]
    wide, long = 60, 36
    money = 400_000.0
    while True:
        try:
            file = bikefactory_core.open_factory(
                data, (wide, long), money, bikes, machines, people
            )[0]
        except ValueError as why:
            if "no room" in str(why):
                wide, long = (wide + 18, long) if wide < 3 * long else (wide, long + 18)
            elif "money" in str(why) or "too little" in str(why):
                money *= 1.2
            elif "nobody in the shift" in str(why):
                people = [(shift, step, number + 1) for shift, step, number in people]
            else:
                raise
            continue
        break
    # Room for what a plan buys, and money for it.
    money = money + luck.uniform(100_000, 400_000)
    wide += 18
    file = bikefactory_core.open_factory(data, (wide, long), money, bikes, machines, people)[0]
    return file, bikes, size, luck


def curve(bikes: int, luck: random.Random) -> str | None:
    drawn = luck.random()
    if drawn < 0.5:
        return None
    times = luck.uniform(1.25, 1.7) if drawn < 0.75 else luck.uniform(0.55, 0.8)
    return f"day 1: {bikes}, day {luck.randrange(150, 261)}: {round(bikes * times)}"


class Plans:
    """Says what a plan does with one factory: the sentences of the real commands."""

    def __init__(self, file: dict[str, Any], luck: random.Random) -> None:
        self.file = file
        self.luck = luck
        self.steps = list(file["steps"])
        self.shifts = list(file["shifts"])
        rows = [row.split() for row in file["map"]["squares"]]
        self.free = [
            (r, c)
            for r, row in enumerate(rows)
            for c, sign in enumerate(row)
            if sign == "." and 0 < r < len(rows) - 1 and 0 < c < len(row) - 1
        ]
        self.offers = {offer["step"]: offer for offer in file["machines_to_buy"]}
        own = [m["step"] for m in file["machines"]]
        self.machines = {step: own.count(step) for step in self.steps}
        work = {
            step: sum(m["minutes"].get(step, 0) for m in file["models"].values())
            for step in self.steps
        }
        # The step whose machines have the most to do.
        self.tightest = sorted(self.steps, key=lambda s: -work[s] / self.machines[s])

    def step(self) -> str:
        if self.luck.random() < 0.6:
            return self.luck.choice(self.tightest[:3])
        return self.luck.choice(self.steps)

    def valid(self, plan: list[str]) -> bool:
        try:
            bikefactory_core.Changes(self.file, plan, (WEEKS * 5, WEEKS * 5), "nobody")
        except ValueError:
            return False
        return True

    def buy(self, plan: list[str], step: str, how_many: int, day: int) -> list[str]:
        name = self.offers[step]["id"]
        for _ in range(how_many):
            # The lanes fill from the left, so a free square beside one is found soon.
            for row, column in self.free:
                line = f"day {day}: buy {name} for row {row + 1}, column {column + 1}"
                if self.valid([*plan, line]):
                    plan = [*plan, line]
                    break
        return plan

    def sell(self, plan: list[str], step: str, how_many: int, day: int) -> list[str]:
        for number in range(self.machines[step], max(0, self.machines[step] - how_many), -1):
            line = f"day {day}: sell {step.lower()}-{number}"
            if self.valid([*plan, line]):
                plan = [*plan, line]
        return plan

    def change(self, plan: list[str], kind: str) -> list[str]:
        """The plan with one more change of this kind."""
        luck = self.luck
        day = luck.choice([1, 1, luck.randrange(2, 40), luck.randrange(40, 120)])
        shift = luck.choice(self.shifts)
        step = self.step()
        if kind == "buy":
            return self.buy(plan, step, luck.choice([1, 1, 2, 3]), day)
        if kind == "sell":
            return self.sell(plan, step, luck.choice([1, 1, 2, 3]), day)
        if kind == "hire":
            people = luck.randrange(1, 6)
            shifts = self.shifts if luck.random() < 0.7 else [shift]
            return [*plan, *(f"day {day}: hire {people} for {step} in the {s}" for s in shifts)]
        if kind == "let go":
            people = luck.randrange(1, 6)
            shifts = self.shifts if luck.random() < 0.7 else [shift]
            return [*plan, *(f"day {day}: {people} fewer in the {s}" for s in shifts)]
        if kind == "buy and hire":
            plan = self.buy(plan, step, luck.choice([1, 2]), day)
            people = luck.randrange(1, 4)
            return [
                *plan,
                *(f"day {day}: hire {people} for {step} in the {s}" for s in self.shifts),
            ]
        raise ValueError(kind)


KINDS = ["buy", "buy", "hire", "hire", "let go", "let go", "sell", "buy and hire"]


def made(data: dict[str, Any], seed: int) -> Made:
    file, bikes, size, luck = opened(data, seed)
    orders = curve(bikes, luck)
    plans = Plans(file, luck)
    plan_a = plans.change([], luck.choice(KINDS)) if luck.random() < 0.35 else []
    while True:
        kind = luck.choice(KINDS)
        plan_b = plans.change(plan_a, kind)
        if plan_b != plan_a:
            break
    reckoned, people = bikefactory_core.reckon_factory(data, bikes)
    off_a = distance(file, plan_a, reckoned, people)
    off_b = distance(file, plan_b, reckoned, people)
    return Made(
        seed, file, orders, bikes, plan_a, plan_b, kind, off_a, off_b,
        worth(file, plan_b) - worth(file, plan_a), size, busy(file, bikes),
    )  # fmt: skip


def placed(data: dict[str, Any], seed: int) -> Made:
    """The same change at two different steps: the fullest one and another. A plain guess of which
    pays (`more`): the fuller step for what is added, the emptier one for what is sold."""
    file, bikes, size, luck = opened(data, seed)
    orders = curve(bikes, luck)
    plans = Plans(file, luck)
    kind = luck.choice(["buy", "buy", "sell", "hire"])
    day = luck.choice([1, 1, luck.randrange(2, 40)])
    how_many = 3 if kind == "hire" else luck.choice([1, 2])

    def at(step: str) -> list[str]:
        if kind == "buy":
            return plans.buy([], step, how_many, day)
        if kind == "sell":
            return plans.sell([], step, 1, day)
        return [f"day {day}: hire {how_many} for {step} in the {shift}" for shift in plans.shifts]

    fullest = plans.tightest[0]
    others = [step for step in plans.tightest[1:] if at(step) != []]
    if not others or at(fullest) == []:  # No free square, or nothing that can be sold.
        kind, how_many, others = "hire", 3, plans.tightest[1:]
    other = luck.choice(others)
    steps = [fullest, other]
    luck.shuffle(steps)
    plan_a, plan_b = at(steps[0]), at(steps[1])
    reckoned, people = bikefactory_core.reckon_factory(data, bikes)
    off_a = distance(file, plan_a, reckoned, people)
    off_b = distance(file, plan_b, reckoned, people)
    b_is_fullest = 1.0 if steps[1] == fullest else -1.0
    return Made(
        seed, file, orders, bikes, plan_a, plan_b, f"{kind} where", off_a, off_b,
        -b_is_fullest if kind == "sell" else b_is_fullest, size, busy(file, bikes),
    )  # fmt: skip


def counts(file: dict[str, Any], plan: list[str]) -> tuple[dict[str, int], int]:
    """The machines of each step and the people after the plan, roughly: for the trivial guesses."""
    machines = {step: 0 for step in file["steps"]}
    for machine in file["machines"]:
        machines[machine["step"]] += 1
    offers = {offer["id"]: offer["step"] for offer in file["machines_to_buy"]}
    people = len(file["workers"])
    for line in plan:
        _, what = line.split(": ", 1)
        if what.startswith("buy "):
            machines[offers[what[4:].split(" for row ")[0]]] += 1
        elif what.startswith("sell "):
            step = what[5:].rsplit("-", 1)[0]
            machines[next(s for s in machines if s.lower() == step)] -= 1
        elif what.startswith("hire "):
            people += int(what.split()[1])
        else:
            people -= int(what.split()[0])
    return machines, people


def distance(file: Any, plan: list[str], reckoned: Any, staff: Any) -> float:
    machines, people = counts(file, plan)
    offers = {offer["id"]: offer["step"] for offer in file["machines_to_buy"]}
    wanted = {offers[name]: number for name, number in reckoned}
    off = sum(abs(machines[step] - wanted[step]) / wanted[step] for step in machines)
    enough = sum(number for _, _, number in staff)
    return off / len(machines) + abs(people - enough) / enough


def worth(file: dict[str, Any], plan: list[str]) -> float:
    """Machines and people of a plan in dollars, a person as half a year of pay."""
    machines, people = counts(file, plan)
    price = {offer["step"]: offer["price"] for offer in file["machines_to_buy"]}
    return sum(price[s] * n for s, n in machines.items()) + people * 30 * 8 * 125


def busy(file: dict[str, Any], bikes: int) -> float:
    """The work of a day's orders against what the machines of the busiest step can do in a day."""
    machines, _ = counts(file, [])
    models = file["models"].values()
    return max(
        bikes * sum(m["minutes"].get(step, 0) for m in models) / len(models) / (960 * number)
        for step, number in machines.items()
    )


def data_file() -> dict[str, Any]:
    """All the rules of the example files, and hiring. Kinds of parts stay off."""
    data = read_factory_file(DATA / "factory-with-everything.json")
    data["hiring"] = read_factory_file(DATA / "factory-with-hiring.json")["hiring"]
    Factory.model_validate(data)
    return data
