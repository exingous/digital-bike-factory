"""The one big training, and the final comparison (D-037).

10 neural networks and 10 genetic algorithms (3 and 3 in the mega factory) learn from nothing,
one after the other, each with random numbers of its own. The middle one of each is published, and
tuning weeks choose it. Only then do all of them play the test weeks, once. Numbers only;
final_report.py writes them out.

Each factory has a folder, published files and a report of its own, named after its file.
"""

import hashlib
import statistics
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from bikefactory import genetic, learning
from bikefactory.aim import aim
from bikefactory.comparison import (
    FINAL_WEEKS,
    Claim,
    ComparedPool,
    Comparison,
    Difference,
    compare,
    difference,
    difference_of_averages,
    usual_weeks,
)
from bikefactory.factory import DataError, Factory, _load, _Record
from bikefactory.genetic import Evolution, begin_evolution, evolve
from bikefactory.learning import Training, begin, learn
from bikefactory.records import REPORT_FILE, code_version
from bikefactory.rules import (
    COURSE_FILE,
    GENETIC_FILE,
    NETWORK_FILE,
    Method,
    Network,
    RuleName,
    expert_for,
    method_called,
    trained_method,
)
from bikefactory.runs import Kind, Runs, training
from bikefactory.simulator import HALF_OF_THE_CORES, average, play_many
from bikefactory.training_file import alone, refuse_another, save_training

TRAININGS = 10  # of each method (D-037). The mega factory gets 3: `--trainings 3`
CHOOSING_WEEKS = range(4701, 5001)  # normal tuning weeks, for nothing else than the middle one
BRINGING_WEEKS = range(5001, 5101)  # normal tuning weeks, for what each choice brings
# A try judges on so few, or it would take a night in the mega factory.
TRY_WEEKS, TRY_BRINGING = 20, 5
SIMPLE_RULES: tuple[RuleName, ...] = ("oldest-first", "closest-deadline", "quickest-first")
# What a folder is for. Not a .json: the training room takes each of those for a training.
PLAN = "what-is-trained.txt"
RUST_CODE = Path(__file__).parents[2] / "rust/src"  # where all the rules are (D-068)

# Each choice that a factory can have, and what its file says without it.
CHOICES: Mapping[str, Mapping[str, object]] = {
    "convert a machine": {"conversions": None},
    "pay for an express part": {"express_parts": None},
    "pay a mechanic to stay": {"mechanic_stays": None},
    "call in the other mechanic": {"mechanic_called_in": None},
    "let people wait on purpose": {"people_may_wait": False},
    "let bikes wait beside their machine": {"bikes_may_wait_beside": False},
    "let somebody learn a second step": {"lessons": None},
    "ask for seasonal people": {"seasonal_people": None},
}

Part = Literal["network", "genetic"]
# What is trained for each seed, one after the other, and for how many generations.
PARTS: Mapping[Part, int] = {
    "network": learning.GENERATIONS,
    "genetic": genetic.GENERATIONS,
}


def usual_folder(factory_file: Path | str, tried_with: int | None) -> Path:
    name = f"try-{tried_with}" if tried_with else "final"
    return Path("trainings") / f"{name}{_of(factory_file)}"


def _of(factory_file: Path | str) -> str:
    """What tells the files of one factory from those of another. Nothing for data/factory.json."""
    name = Path(factory_file).stem
    return "" if name == "factory" else f"-{name}"


class Plan(_Record):
    """Written into the folder when its training begins. Going on, `publish` and `judge` read it, so
    that nobody can mix up how many there are."""

    trainings: int  # of each method
    generations: int | None  # only so many, to try the commands. None: the real one
    commit: str  # for the reader
    program: str  # fingerprint of the Rust code


def program_fingerprint() -> str:
    """Of the code that decides how the factory runs and how anybody learns."""
    code = hashlib.sha256()
    for file in sorted(RUST_CODE.rglob("*.rs")):
        code.update(file.relative_to(RUST_CODE).as_posix().encode() + file.read_bytes())
    return code.hexdigest()[:12]


@dataclass(frozen=True)
class Progress:
    """Where the big training is, after a generation."""

    place: int  # of this part among all of them, from 1
    places: int
    part: Part
    seed: int
    generation: int
    generations: int
    profit: float  # on the judging weeks
    seconds_left: float | None  # roughly, for all that is still to come. None: too early to say


class BigTraining:
    """For each seed a network and a genetic algorithm, each in a file of its own in the folder."""

    def __init__(
        self,
        factory: Factory,
        folder: Path | None = None,
        tried_with: int | None = None,
        trainings: int | None = None,
    ) -> None:
        """`tried_with`: only so many generations for each, to try the commands. `trainings`: of
        each method. A folder that was begun says both itself, and another answer is refused."""
        self.factory = factory
        self.folder = folder or usual_folder("factory", tried_with)
        written = self.folder / PLAN
        self.plan = _load(written, Plan, DataError) if written.exists() else None
        if self.plan:
            for asked, was, what in (
                (trainings, self.plan.trainings, "trainings of each"),
                (tried_with, self.plan.generations, "generations"),
            ):
                if asked is not None and asked != was:
                    raise DataError(
                        f"{self.folder}/ was begun with {was or 'all its'} {what}, not {asked}. "
                        "Leave that option out, or give another folder: --folder FOLDER"
                    )
            trainings, tried_with = self.plan.trainings, self.plan.generations
        self.tried_with = tried_with
        self.seeds = range(1, (trainings or TRAININGS) + 1)
        self._parts: list[tuple[Part, int]] = [
            (part, seed) for seed in self.seeds for part in PARTS
        ]
        self._so_far: dict[tuple[Part, int], Training | Evolution] = {}
        self._load_files()

    def _load_files(self) -> None:
        for part, seed in self._parts:  # a file that doesn't belong here is refused now, not later
            if self._file(part, seed).exists():
                self._so_far[part, seed] = self._read(part, seed)

    def go_on(self, cores: int = HALF_OF_THE_CORES) -> Iterator[Progress]:
        """Trains all that is not trained yet. Everything is in the files after each generation, so
        it can be stopped at any moment, and the next one goes on from there. Only one program at a
        time does this in a folder."""
        with alone(self.folder):
            self._begin_or_go_on()
            self._load_files()  # again: another program may have gone on until a moment ago
            for part, seed in self._parts:
                so_far = self._so_far.get((part, seed))
                if so_far:
                    yield self._progress(part, seed, so_far)
                for trained in self._lessons(part, so_far or self._asked(part, seed), cores):
                    save_training(trained, self._file(part, seed))
                    self._so_far[part, seed] = trained
                    yield self._progress(part, seed, trained)

    def _begin_or_go_on(self) -> None:
        program = program_fingerprint()
        if self.plan is None:
            self.plan = Plan(
                trainings=len(self.seeds),
                generations=self.tried_with,
                commit=code_version("data")[0],
                program=program,
            )
            save_training(self.plan, self.folder / PLAN)
        elif self.plan.program != program:
            raise DataError(
                f"The Rust code has changed since the training in {self.folder}/ began (a `git "
                "pull`?). Going on\nwould mix two versions in one comparison. Go back with `git "
                f"checkout {self.plan.commit[:7]}`, or begin again\nin another folder: --folder "
                "FOLDER. Only if the change can't change how anybody plays or learns,\ntake the "
                f'"program" out of {self.folder / PLAN} and put "{program}" there.'
            )

    def network(self, seed: int) -> Training:
        found = self._finished("network", seed)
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
        return self.folder / f"{part}-{seed}.json"

    def _asked(self, part: Part, seed: int) -> Training | Evolution:
        """This training before its first generation: it knows nothing yet."""
        if part == "network":
            return begin(self.factory, seed)
        return begin_evolution(self.factory, seed, self._generations(part))

    def _read(self, part: Part, seed: int) -> Training | Evolution:
        """What the file holds. Another training is refused, and so is a longer one: it had more
        chances to find a good generation."""
        file, needed = self._file(part, seed), self._generations(part)
        elsewhere = "a folder of its own: --folder FOLDER"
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
            profit=trained.generations[-1].profit,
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

    @property
    def seeds(self) -> str:
        return f"1 to {len(self.networks)}"


def players(big: BigTraining) -> Players:
    """An error if one of the trainings is missing or not finished."""

    def network(seed: int, network: Network, what: str = "") -> Method:
        return trained_method(f"neural network {seed}{what}", network, seed, big.factory)

    return Players(
        networks=tuple(network(seed, big.network(seed).best_network) for seed in big.seeds),
        genetics=tuple(
            trained_method(
                f"genetic algorithm {seed}", big.genetic(seed).best_weights, seed, big.factory
            )
            for seed in big.seeds
        ),
        beginners=tuple(
            network(seed, Network(begin(big.factory, seed).now.numbers), " before learning")
            for seed in big.seeds
        ),
    )


@dataclass(frozen=True)
class Choice:
    """The middle one of the trainings, and the profits that chose it. Of an even number, the lower
    one of the two in the middle."""

    methods: tuple[Method, ...]
    profits: tuple[float, ...]
    weeks: range  # that the profits are from

    @property
    def middle(self) -> Method:
        from_low_to_high = sorted(range(len(self.profits)), key=lambda place: self.profits[place])
        return self.methods[from_low_to_high[(len(self.profits) - 1) // 2]]


def choose(
    factory: Factory, methods: tuple[Method, ...], weeks: range, cores: int = HALF_OF_THE_CORES
) -> Choice:
    with training(factory):  # no test week can be made in here
        met = Runs(factory, "tuning").started(weeks)
        played = play_many(met, [method.rule for method in methods], cores)
    return Choice(methods, tuple(aim(average(each)) for each in played), weeks)


def choosing_weeks(tried_with: int | None) -> range:
    return CHOOSING_WEEKS[:TRY_WEEKS] if tried_with else CHOOSING_WEEKS


def bringing_weeks(tried_with: int | None) -> range:
    return BRINGING_WEEKS[:TRY_BRINGING] if tried_with else BRINGING_WEEKS


@dataclass(frozen=True)
class Final:
    """The final comparison, played."""

    comparison: Comparison
    players: Players
    expert: Method
    simple: tuple[Method, ...]

    def claims(self, kind: Kind) -> list[Claim]:
        """What this comparison is for, in profit (D-046): the average of the networks against that
        of the genetic algorithms, and each of the two against the expert rule."""
        networks, genetics = self.players.networks, self.players.genetics
        many = len(networks)
        ours = (f"average of {many} neural networks", networks)
        theirs = (f"average of {many} genetic algorithms", genetics)
        by_hand = (self.expert.name, (self.expert,))
        return [
            Claim(
                method=method,
                average=self.comparison.average(kind, *trained),
                against=against,
                difference=difference_of_averages(
                    [self.comparison.profits(kind, one) for one in trained],
                    [self.comparison.profits(kind, one) for one in others],
                    decimals=0,
                ),
                difference_in="profit",
                seed=self.players.seeds,
                settings="margin for the luck of the weeks and of the trainings (D-037)",
            )
            for (method, trained), (against, others) in (
                (ours, theirs),
                (ours, by_hand),
                (theirs, by_hand),
            )
        ]


@dataclass(frozen=True)
class Places:
    """Where the middle ones and the report go."""

    network: Path
    course: Path  # how that network learned, to watch it again
    genetic: Path
    report: Path


def places(factory_file: Path | str, big: BigTraining) -> Places:
    """A try keeps them in its own folder. The real one names them after its factory, so that the
    mega factory writes nothing over the small one."""
    of = _of(factory_file)

    def place(file: Path) -> Path:
        if big.tried_with:
            inside = big.folder if file == REPORT_FILE else big.folder / "published"
            return inside / file.name
        return file.with_name(f"{file.stem}{of}{file.suffix}")

    return Places(*map(place, (NETWORK_FILE, COURSE_FILE, GENETIC_FILE, REPORT_FILE)))


def what_choices_bring(
    factory: Factory, who: Sequence[Method], weeks: range, cores: int = HALF_OF_THE_CORES
) -> dict[str, list[Difference]]:
    """For each choice of this factory: how much more profit each of these makes a week than in the
    same factory without that choice. On the same tuning weeks, with the same luck."""

    def profits(where: Factory) -> list[list[float]]:
        with training(where):  # no test week can be made in here
            met = Runs(where, "tuning").started(weeks)
            played = play_many(met, [method.rule for method in who], cores)
        return [[aim(week) for week in each] for each in played]

    there = profits(factory)
    brings = {}
    for choice, change in CHOICES.items():
        without = factory.model_copy(update=change)
        if without != factory:
            brings[choice] = [
                difference(with_it, without_it, decimals=0)
                for with_it, without_it in zip(there, profits(without), strict=True)
            ]
    return brings


def play_final(
    factory: Factory,
    who: Players,
    pool: ComparedPool,
    cores: int = HALF_OF_THE_CORES,
    say: Callable[[str], None] = print,
    tried_with: int | None = None,
) -> Final:
    """Everybody plays the same 300 normal, 300 calm and 300 hard weeks. A rehearsal on tuning weeks
    has as many, and one of a try only a few."""
    how_many = TRY_WEEKS if tried_with else len(FINAL_WEEKS)
    weeks = FINAL_WEEKS if pool == "test" else usual_weeks(pool, how_many)
    simple = tuple(method_called(name) for name in SIMPLE_RULES)
    expert = expert_for(factory)
    methods = [*simple, expert, *who.genetics, *who.networks, *who.beginners]
    return Final(compare(factory, methods, pool, weeks, cores, say), who, expert, simple)
