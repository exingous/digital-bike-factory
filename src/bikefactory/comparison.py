"""Compare methods fairly: all play exactly the same weeks, and a difference between two of them
comes with its margin of error. Numbers only; cli.py writes them out and records.py keeps them."""

import math
import statistics
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from itertools import repeat
from typing import Literal

from bikefactory.factory import Factory
from bikefactory.rules import Method, Rule
from bikefactory.runs import Kind, Runs

ComparedPool = Literal["test", "tuning"]  # test for a result, tuning while developing
KINDS: tuple[Kind, ...] = ("normal", "calm", "hard")  # normal is the headline (D-028)
# `bikefactory tune` stops long before week 1001, so no setting was fitted to these tuning weeks.
FIRST_WEEK: Mapping[ComparedPool, int] = {"test": 1, "tuning": 1001}
FEWEST_WEEKS = 20  # with fewer, the margin of error is itself too uncertain


@dataclass(frozen=True)
class Result:
    """One method on one week, or on average over several."""

    score: float
    on_time: float  # share of the orders


@dataclass(frozen=True)
class Difference:
    """How much more one method scores than another on the same weeks. Rounded to what a reader
    sees, the margin upwards, so that the verdict always fits the printed numbers."""

    average: float  # points of score per week
    margin: float  # 95%: the long-run difference is within average ± margin
    won: float  # share of the weeks; a week with equal scores is won by nobody
    lost: float

    @property
    def verdict(self) -> Literal["better", "worse", "tie"]:
        if abs(self.average) <= self.margin:
            return "tie"
        return "better" if self.average > 0 else "worse"


@dataclass(frozen=True)
class Comparison:
    pool: ComparedPool
    methods: tuple[Method, ...]
    first_week: int
    weeks: int  # of each kind
    results: Mapping[Kind, Sequence[Sequence[Result]]]  # of each week, one per method

    def average(self, kind: Kind, method: Method) -> Result:
        mine = self._of(kind, method)
        return Result(
            statistics.fmean(result.score for result in mine),
            statistics.fmean(result.on_time for result in mine),
        )

    def difference(self, kind: Kind, method: Method, other: Method) -> Difference:
        return difference(
            [result.score for result in self._of(kind, method)],
            [result.score for result in self._of(kind, other)],
        )

    def _of(self, kind: Kind, method: Method) -> list[Result]:
        place = self.methods.index(method)
        return [week[place] for week in self.results[kind]]


def compare(
    factory: Factory,
    methods: Sequence[Method],
    pool: ComparedPool,
    weeks: int,
    say: Callable[[str], None] = print,
) -> Comparison:
    """Every method plays the same `weeks` normal weeks, and the same calm and hard ones."""
    if weeks < FEWEST_WEEKS:
        raise ValueError(f"a comparison needs at least {FEWEST_WEEKS} weeks, not {weeks}")
    if len({method.name for method in methods}) < len(methods):
        raise ValueError("two methods with the same name could not be told apart later")
    first = FIRST_WEEK[pool]
    play = partial(play_week, factory, [method.rule for method in methods], pool)
    results: dict[Kind, list[list[Result]]] = {}
    with ProcessPoolExecutor() as processes:  # one for each core
        for kind in KINDS:
            played = processes.map(play, range(first, first + weeks), repeat(kind))
            results[kind] = list(played)
            say(f"{weeks} {kind} weeks played")
    return Comparison(pool, tuple(methods), first, weeks, results)


def play_week(
    factory: Factory, rules: Sequence[Rule], pool: ComparedPool, number: int, kind: Kind = "normal"
) -> list[Result]:
    """Every rule starts from a copy of the same week: same orders, step times and breakdowns."""
    start = Runs(factory, pool).run(number, kind).start()
    results = []
    for rule in rules:
        played = start.copy()
        played.play(rule)
        score = played.score()
        assert score is not None  # a week always has orders
        late, finished = played.minutes_late(), played.finished()
        on_time = sum(finished[order] is not None and not late[order] for order in finished)
        results.append(Result(score, on_time / len(finished)))
    return results


def difference(scores: Sequence[float], others: Sequence[float]) -> Difference:
    """Subtracts week by week first. A hard week is hard for both, and that cancels out: what is
    left to doubt is only how much the gap itself changes from one week to the next."""
    gaps = [mine - other for mine, other in zip(scores, others, strict=True)]
    margin = _margins_wide(len(gaps)) * statistics.stdev(gaps) / math.sqrt(len(gaps))
    return Difference(
        average=round(statistics.fmean(gaps), 2),
        margin=math.ceil(round(margin * 100, 6)) / 100,
        won=sum(gap > 0 for gap in gaps) / len(gaps),
        lost=sum(gap < 0 for gap in gaps) / len(gaps),
    )


def _margins_wide(weeks: int) -> float:
    """How many standard errors make a 95% margin: 1.96 for many weeks, 2.09 for 20. This is
    Student's t; the usual series for it is exact to 0.001 from 20 weeks up."""
    z = statistics.NormalDist().inv_cdf(0.975)
    free = weeks - 1
    return z + (z**3 + z) / (4 * free) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * free**2)
