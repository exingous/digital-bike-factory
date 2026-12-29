"""Compare methods fairly: all play exactly the same weeks, and a difference between two of them
comes with its margin of error. Numbers only; cli.py writes them out and records.py keeps them.

A `week` in here is one run: some weeks of orders and the days to finish them (runs.py)."""

import math
import statistics
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from bikefactory.aim import aim
from bikefactory.factory import DataError, Factory
from bikefactory.rules import Method
from bikefactory.runs import Kind, Runs
from bikefactory.simulator import HALF_OF_THE_CORES, Summary, average, play_many

ComparedPool = Literal["test", "tuning"]  # test for a result, tuning while developing
KINDS: tuple[Kind, ...] = ("normal", "calm", "hard")  # normal is the headline (D-028)
# `bikefactory tune` stops long before week 1001, so no setting was fitted to these tuning weeks.
FIRST_WEEK: Mapping[ComparedPool, int] = {"test": 1, "tuning": 1001}
# Of each kind, the test weeks for `bikefactory judge` alone (D-037). Older ones have been played.
FINAL_WEEKS = range(601, 901)
SEEN_FROM = 301  # `bikefactory compare` stops before it
FEWEST_WEEKS = 20  # with fewer, the margin of error is itself too uncertain


@dataclass(frozen=True)
class Difference:
    """How much more one method scores than another on the same weeks. Rounded to what a reader
    sees, the margin upwards, so that the verdict always fits the printed numbers."""

    average: float  # per week: money, or points of score
    margin: float  # 95%: the long-run difference is within average ± margin
    won: float  # share of the weeks; an equal week is won by nobody
    lost: float

    @property
    def verdict(self) -> Literal["better", "worse", "tie"]:
        if abs(self.average) <= self.margin:
            return "tie"
        return "better" if self.average > 0 else "worse"


@dataclass(frozen=True)
class Claim:
    """How one method does against another. The first can be the average of several trainings."""

    method: str
    average: Summary
    against: str
    difference: Difference
    difference_in: Literal["profit", "points"]
    seed: str | int
    settings: str


@dataclass(frozen=True)
class Comparison:
    pool: ComparedPool
    methods: tuple[Method, ...]
    first_week: int
    weeks: int  # of each kind
    results: Mapping[Kind, Sequence[Sequence[Summary]]]  # of each method, one per week

    def average(self, kind: Kind, *methods: Method) -> Summary:
        """Of one method, or of several trainings together."""
        return average([week for method in methods for week in self.played(kind, method)])

    def profits(self, kind: Kind, method: Method) -> list[float]:
        return [aim(week) for week in self.played(kind, method)]

    def difference(self, kind: Kind, method: Method, other: Method) -> Difference:
        """In profit, in whole dollars or whatever the factory file counts in."""
        return difference(self.profits(kind, method), self.profits(kind, other), decimals=0)

    def pairs(self, kind: Kind) -> list[Claim]:
        """Every method against each one that comes before it in the list."""
        return [
            Claim(
                method.name,
                self.average(kind, method),
                other.name,
                self.difference(kind, method, other),
                "profit",
                method.seed,
                method.settings,
            )
            for place, method in enumerate(self.methods)
            for other in self.methods[:place]
        ]

    def played(self, kind: Kind, method: Method) -> Sequence[Summary]:
        return self.results[kind][self.methods.index(method)]


def usual_weeks(pool: ComparedPool, how_many: int) -> range:
    """The weeks of `bikefactory compare`. It can't reach those of the final comparison."""
    weeks = range(FIRST_WEEK[pool], FIRST_WEEK[pool] + how_many)
    if pool == "test" and weeks[-1] >= SEEN_FROM:
        raise DataError(
            f"{how_many} test runs are too many, {SEEN_FROM - 1} is the most: the next ones "
            "are for the final comparison (D-037), and only `bikefactory judge` plays them"
        )
    return weeks


def compare(
    factory: Factory,
    methods: Sequence[Method],
    pool: ComparedPool,
    weeks: range,
    cores: int = HALF_OF_THE_CORES,
    say: Callable[[str], None] = print,
) -> Comparison:
    """Every method plays the same normal weeks, and the calm and hard ones with these numbers."""
    if len(weeks) < FEWEST_WEEKS:
        raise ValueError(f"a comparison needs at least {FEWEST_WEEKS} runs, not {len(weeks)}")
    if len({method.name for method in methods}) < len(methods):
        raise ValueError("two methods with the same name could not be told apart later")
    rules = [method.rule for method in methods]
    results: dict[Kind, list[list[Summary]]] = {}
    for kind in KINDS:
        met = Runs(factory, pool).started(weeks, kind)
        results[kind] = play_many(met, rules, cores)
        say(f"{len(weeks)} {kind} runs played")
    return Comparison(pool, tuple(methods), weeks[0], len(weeks), results)


def difference(scores: Sequence[float], others: Sequence[float], decimals: int = 2) -> Difference:
    """Subtracts week by week first. A hard week is hard for both, and that cancels out: what is
    left to doubt is only how much the gap itself changes from one week to the next."""
    gaps = [mine - other for mine, other in zip(scores, others, strict=True)]
    return _rounded(gaps, _margins_wide(len(gaps)) * _error(gaps), decimals)


# Student's t for a margin of 95%, by how many trainings there are of each method. The fewer there
# are, the less their spread says, and the wider the margin (D-037: 2.26 for 10, 4.30 for 3).
STUDENT_T: Mapping[int, float] = {
    2: 12.71,
    3: 4.30,
    4: 3.18,
    5: 2.78,
    6: 2.57,
    7: 2.45,
    8: 2.36,
    9: 2.31,
    10: 2.26,
}


def difference_of_averages(
    scores: Sequence[Sequence[float]], others: Sequence[Sequence[float]], decimals: int = 2
) -> Difference:
    """The same for the average of several trainings: `scores[training][week]`. A next training
    could end better or worse, so the margin covers that luck too, exactly as D-037 fixed it before
    the results. A method without several trainings, like the expert rule, comes as a single one."""
    trained = {len(scores), len(others)} - {1}
    if len(trained) > 1 or not trained <= STUDENT_T.keys():
        raise ValueError(
            "the margin of D-037 is for as many trainings of the one method as of the other, "
            f"{min(STUDENT_T)} to {max(STUDENT_T)}, or for a single one"
        )
    mine, theirs = (
        [statistics.fmean(week) for week in zip(*trainings, strict=True)]
        for trainings in (scores, others)
    )
    gaps = [one - other for one, other in zip(mine, theirs, strict=True)]
    error_of_the_trainings = math.hypot(
        *(
            _error([statistics.fmean(training) for training in trainings])
            for trainings in (scores, others)
            if len(trainings) > 1
        )
    )
    t = STUDENT_T[trained.pop()] if trained else 0.0
    margin = math.hypot(1.96 * _error(gaps), t * error_of_the_trainings)
    return _rounded(gaps, margin, decimals)


def _error(numbers: Sequence[float]) -> float:
    """How far their average typically is from that of endlessly many: spread / √how many."""
    return statistics.stdev(numbers) / math.sqrt(len(numbers))


def _rounded(gaps: Sequence[float], margin: float, decimals: int = 2) -> Difference:
    parts = 10**decimals
    return Difference(
        average=round(statistics.fmean(gaps), decimals),
        margin=math.ceil(round(margin * parts, 6)) / parts,
        won=sum(gap > 0 for gap in gaps) / len(gaps),
        lost=sum(gap < 0 for gap in gaps) / len(gaps),
    )


def _margins_wide(weeks: int) -> float:
    """How many standard errors make a 95% margin: 1.96 for many weeks, 2.09 for 20. This is
    Student's t; the usual series for it is exact to 0.001 from 20 weeks up."""
    z = statistics.NormalDist().inv_cdf(0.975)
    free = weeks - 1
    return z + (z**3 + z) / (4 * free) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * free**2)
