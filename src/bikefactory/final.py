"""The one big training, and the final comparison (D-037).

5 neural networks and 5 genetic algorithms learn from nothing, one after the other, each with random
numbers of its own. The middle one of each is published, and tuning weeks choose it. Only then do
all of them play the test weeks, once. Numbers only; final_report.py writes them out.
"""

import statistics
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from bikefactory import genetic, learning
from bikefactory.comparison import (
    FINAL_WEEKS,
    Claim,
    ComparedPool,
    Comparison,
    compare,
    difference_of_averages,
    usual_weeks,
)
from bikefactory.factory import DataError, Factory, _load
from bikefactory.genetic import Evolution, begin_evolution, evolve
from bikefactory.learning import Training, begin, begin_saving_paint, learn
from bikefactory.rules import (
    Method,
    Network,
    RuleName,
    load_expert,
    method_called,
    trained_method,
)
from bikefactory.runs import Kind, Runs, training
from bikefactory.simulator import HALF_OF_THE_CORES, average, play_many
from bikefactory.training_file import refuse_another, save_training

SEEDS = range(1, 6)
CHOOSING_WEEKS = range(4701, 5001)  # normal tuning weeks, for nothing else than the middle one
SLIDERS = (0.5, 1.0)  # for saving paint, besides 0
SIMPLE_RULES: tuple[RuleName, ...] = ("oldest-first", "closest-deadline", "quickest-first")
FOLDER = Path("trainings/final")

Part = Literal["network", "paint", "genetic"]
# What is trained for each seed, one after the other, and for how many generations.
PARTS: Mapping[Part, int] = {
    "network": learning.GENERATIONS,
    "paint": learning.PAINT_GENERATIONS,
    "genetic": genetic.GENERATIONS,
}


@dataclass(frozen=True)
class Progress:
    """Where the big training is, after a generation."""

    place: int  # of this part among all of them, from 1
    places: int
    part: Part
    seed: int
    generation: int
    generations: int
    score: float  # on the judging weeks
    seconds_left: float | None  # roughly, for all that is still to come. None: too early to say


class BigTraining:
    """15 trainings: for each of the 5 seeds a network, its second step for saving paint, and a
    genetic algorithm. Each has a file of its own in the folder."""

    def __init__(
        self, factory: Factory, folder: Path | None = None, tried_with: int | None = None
    ) -> None:
        """`tried_with`: only so many generations for each, to try the commands."""
        self.factory = factory
        self.folder = folder or (Path(f"trainings/try-{tried_with}") if tried_with else FOLDER)
        self.tried_with = tried_with
        self._parts: list[tuple[Part, int]] = [(part, seed) for seed in SEEDS for part in PARTS]
        self._so_far: dict[tuple[Part, int], Training | Evolution] = {}
        for part, seed in self._parts:  # a file that doesn't belong here is refused now, not later
            if self._file(part, seed).exists():
                self._so_far[part, seed] = self._read(part, seed)

    def go_on(self, cores: int = HALF_OF_THE_CORES) -> Iterator[Progress]:
        """Trains all that is not trained yet. Everything is in the files after each generation, so
        it can be stopped at any moment, and the next one goes on from there."""
        for part, seed in self._parts:
            so_far = self._so_far.get((part, seed))
            if so_far:
                yield self._progress(part, seed, so_far)
            for trained in self._lessons(part, so_far or self._asked(part, seed), cores):
                save_training(trained, self._file(part, seed))
                self._so_far[part, seed] = trained
                yield self._progress(part, seed, trained)

    def network(self, seed: int) -> Training:
        """The main training, for points only."""
        found = self._finished("network", seed)
        assert isinstance(found, Training)
        return found

    def painter(self, seed: int) -> Training:
        """The second step of the same network. With the slider at 0 it plays as before."""
        found = self._finished("paint", seed)
        assert isinstance(found, Training)
        return found

    def genetic(self, seed: int) -> Evolution:
        found = self._finished("genetic", seed)
        assert isinstance(found, Evolution)
        return found

    def _finished(self, part: Part, seed: int) -> Training | Evolution:
        found, needed = self._so_far.get((part, seed)), self._generations(part)
        if found is None or found.learned < needed:
            raise DataError(
                f"{self._file(part, seed)} has {found.learned if found else 0} of its {needed} "
                "generations. First let `bikefactory train all` finish"
            )
        return found

    def _generations(self, part: Part) -> int:
        return self.tried_with or PARTS[part]

    def _file(self, part: Part, seed: int) -> Path:
        names = {"network": f"network-{seed}", "paint": f"network-{seed}-paint"}
        return self.folder / f"{names.get(part, f'genetic-{seed}')}.json"

    def _asked(self, part: Part, seed: int) -> Training | Evolution:
        """This training before its first generation: from nothing, and the paint step from the best
        network of the main training."""
        match part:
            case "network":
                return begin(self.factory, seed)
            case "paint":
                return begin_saving_paint(self.factory, seed, self.network(seed).best_network)
            case "genetic":
                return begin_evolution(self.factory, seed, self._generations(part))

    def _read(self, part: Part, seed: int) -> Training | Evolution:
        """What the file holds. Another training is refused, and so is a longer one: it had more
        chances to find a good generation."""
        file, needed = self._file(part, seed), self._generations(part)
        elsewhere = "a folder of its own: --folder FOLDER"
        main = self._so_far.get(("network", seed))
        if part == "paint" and (main is None or main.learned < self._generations("network")):
            raise DataError(
                f"{file} is of another training: {self._file('network', seed)} is not finished "
                f"yet.\nGive the new one {elsewhere}"
            )
        asked = self._asked(part, seed)
        found = _load(file, type(asked), DataError)
        refuse_another(file, found.about, asked.about, elsewhere)
        if found.learned > needed:
            raise DataError(
                f"{file} has {found.learned} generations, not {needed}.\n"
                f"Give the new training {elsewhere}"
            )
        return found

    def _lessons(
        self, part: Part, so_far: Training | Evolution, cores: int
    ) -> Iterator[Training] | Iterator[Evolution]:
        if isinstance(so_far, Training):
            return learn(self.factory, so_far, self._generations(part), cores=cores)
        return evolve(self.factory, so_far, cores=cores)

    def _progress(self, part: Part, seed: int, trained: Training | Evolution) -> Progress:
        return Progress(
            place=self._parts.index((part, seed)) + 1,
            places=len(self._parts),
            part=part,
            seed=seed,
            generation=trained.learned,
            generations=self._generations(part),
            score=trained.generations[-1].score,
            seconds_left=self._seconds_left(),
        )

    def _seconds_left(self) -> float | None:
        """If each part goes on as fast as until now, whatever the seed. One that has not begun with
        any seed is taken to be as fast as the others."""
        took: dict[Part, list[float]] = {part: [] for part in PARTS}
        for (part, _), trained in self._so_far.items():
            took[part] += trained.seconds
        known = [seconds for part in PARTS for seconds in took[part]]
        if not known:
            return None
        left = 0.0
        for part, seed in self._parts:
            so_far = self._so_far.get((part, seed))
            missing = self._generations(part) - (so_far.learned if so_far else 0)
            left += missing * statistics.fmean(took[part] or known)
        return left


@dataclass(frozen=True)
class Players:
    """What came out of the big training."""

    networks: tuple[Method, ...]
    genetics: tuple[Method, ...]
    beginners: tuple[Method, ...]  # the networks before they learned anything
    painters: Mapping[float, tuple[Method, ...]]  # the networks, by slider for saving paint


def players(big: BigTraining) -> Players:
    """An error if one of the 15 trainings is missing or not finished."""

    def network(seed: int, network: Network, what: str = "") -> Method:
        return trained_method(f"neural network {seed}{what}", network, seed, big.factory)

    trained = {seed: big.painter(seed).best_network for seed in SEEDS}
    return Players(
        networks=tuple(network(seed, trained[seed]) for seed in SEEDS),
        genetics=tuple(
            trained_method(
                f"genetic algorithm {seed}", big.genetic(seed).best_weights, seed, big.factory
            )
            for seed in SEEDS
        ),
        beginners=tuple(
            network(seed, Network(begin(big.factory, seed).now.numbers), " before learning")
            for seed in SEEDS
        ),
        painters={
            slider: tuple(
                network(
                    seed, replace(trained[seed], save_paint=slider), f", saving paint at {slider:g}"
                )
                for seed in SEEDS
            )
            for slider in SLIDERS
        },
    )


@dataclass(frozen=True)
class Choice:
    """The middle one of 5 trainings, and the scores that chose it."""

    methods: tuple[Method, ...]
    scores: tuple[float, ...]

    @property
    def middle(self) -> Method:
        from_low_to_high = sorted(range(len(self.scores)), key=lambda place: self.scores[place])
        return self.methods[from_low_to_high[len(self.scores) // 2]]


def choose(factory: Factory, methods: tuple[Method, ...], cores: int = HALF_OF_THE_CORES) -> Choice:
    with training(factory):  # no test week can be made in here
        weeks = Runs(factory, "tuning").started(CHOOSING_WEEKS)
        played = play_many(weeks, [method.rule for method in methods], cores)
    return Choice(methods, tuple(average(each).score for each in played))


@dataclass(frozen=True)
class Final:
    """The final comparison, played."""

    comparison: Comparison
    players: Players
    expert: Method
    simple: tuple[Method, ...]

    def claims(self, kind: Kind) -> list[Claim]:
        """What this comparison is for: the average of the 5 networks against that of the 5 genetic
        algorithms, and against the expert rule."""
        networks, genetics = self.players.networks, self.players.genetics
        return [
            Claim(
                method=f"average of {len(networks)} neural networks",
                average=self.comparison.average(kind, *networks),
                against=against,
                difference=difference_of_averages(
                    [self.comparison.scores(kind, network) for network in networks],
                    [self.comparison.scores(kind, other) for other in others],
                ),
                seed=f"{SEEDS[0]} to {SEEDS[-1]}",
                settings="margin for the luck of the weeks and of the trainings (D-037)",
            )
            for against, others in (
                (f"average of {len(genetics)} genetic algorithms", genetics),
                (self.expert.name, (self.expert,)),
            )
        ]


def play_final(
    factory: Factory,
    who: Players,
    pool: ComparedPool,
    cores: int = HALF_OF_THE_CORES,
    say: Callable[[str], None] = print,
) -> Final:
    """Everybody plays the same 300 normal, 300 calm and 300 hard weeks. A rehearsal on tuning weeks
    has as many."""
    weeks = FINAL_WEEKS if pool == "test" else usual_weeks(pool, len(FINAL_WEEKS))
    simple = tuple(method_called(name) for name in SIMPLE_RULES)
    expert = load_expert()
    painters = [painter for of_one_slider in who.painters.values() for painter in of_one_slider]
    methods = [*simple, expert, *who.genetics, *who.networks, *who.beginners, *painters]
    return Final(compare(factory, methods, pool, weeks, cores, say), who, expert, simple)
