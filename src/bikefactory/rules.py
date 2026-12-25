"""Who can run the factory (rust/src/rules.rs), with the files that hold what the expert rule, the
genetic algorithm and the neural network need."""

import hashlib
import json
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import bikefactory_core
from pydantic import ConfigDict, Field, RootModel, model_validator

from bikefactory.factory import DataError, Factory, _load, _Record

RuleName = Literal[
    "oldest-first", "closest-deadline", "quickest-first", "expert", "genetic", "network"
]
# Relative to the repository root.
EXPERT_FILE = Path("data/expert-rule.json")
GENETIC_FILE = Path("data/genetic-algorithm.json")
NETWORK_FILE = Path("data/network.json")
COURSE_FILE = Path("data/network-training.json")  # how that network learned, to watch it again

_Marks = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class ExpertSettings(_Record):
    """How much each thing counts for the expert rule. rust/src/expert.rs explains each one."""

    work_takes_times: _Marks
    long_job_costs: _Marks
    hour_to_spare_costs: _Marks
    must_go_now_wins: _Marks
    too_late_costs: _Marks
    paint_change_minute_costs: _Marks
    speed_wins: _Marks
    next_area_full_costs: _Marks
    blocked_machine_wins: _Marks
    # Whether an order is worth its work (D-048). Not in marks: times, dollars and hours.
    new_work_takes_times: _Marks
    busiest_step_delays_times: _Marks
    other_work_delays_times: _Marks
    busy_minute_costs: _Marks
    hours_ahead_are_normal: _Marks
    conversion_must_ease: _Marks  # whether a machine is converted (D-048)


_Weight = Annotated[float, Field(strict=True, allow_inf_nan=False)]

# What the AI sees of a job and of a repair (D-029): the group of each fact, by its name. The only
# list of them is in rust/src/facts.rs.
FACTS: Mapping[str, str] = {name: group for name, group, *_ in bikefactory_core.facts()}
# And of a new order and of a conversion, in a factory that has these choices (D-048).
MORE_FACTS: Mapping[str, str] = {name: group for name, group, *_ in bikefactory_core.more_facts()}


def facts_in(factory: Factory) -> Mapping[str, str]:
    """What the AI sees in this factory."""
    return {**FACTS, **(MORE_FACTS if factory.has_more_choices else {})}


_FACTS_HAVE_CHANGED = "The facts have changed since the training, so train again"
_OTHER_FACTS = f"{_FACTS_HAVE_CHANGED}: `bikefactory train genetic`"


class Weights(RootModel[Mapping[str, _Weight]]):
    """How much each fact counts for whoever chooses by their sum: above 0, more of it is better.
    rust/src/weighted_sum.rs does the sum. Without `MORE_FACTS` all orders are accepted, and no
    machine is converted."""

    model_config = ConfigDict(frozen=True)

    @model_validator(mode="after")
    def _one_for_each_fact(self) -> "Weights":
        odd = self.root.keys() ^ FACTS.keys()
        if odd and odd != MORE_FACTS.keys():
            raise ValueError(f"missing or unknown: {', '.join(sorted(odd))}. {_OTHER_FACTS}")
        return self

    def in_order(self) -> list[float]:
        """As Rust wants them: only the numbers, in the order of its list."""
        return [self.root[name] for name in (*FACTS, *MORE_FACTS) if name in self.root]


@dataclass(frozen=True)
class Network:
    """The neural network, for one game: its numbers, and what matters today besides the points.
    rust/src/network.rs explains both, runs it, and refuses numbers that it can't count with."""

    numbers: Sequence[float]
    save_paint: float = 0  # how much few colour changes count: from 0, not at all, to 1 (D-033)


def new_network(seed: int, with_more: bool = False) -> Network:
    """Random numbers: it has learned nothing. `with_more`: for a factory that has more choices."""
    luck = random.Random(f"new network {seed}")
    sizes = bikefactory_core.network_first_sizes(with_more)
    return Network(tuple(round(luck.gauss(0, size), 4) for size in sizes))


def has_more_choices(network: Network) -> bool:
    """Whether it has numbers for `MORE_FACTS`: it can refuse orders and convert machines."""
    return len(network.numbers) > len(bikefactory_core.network_first_sizes(with_more=False))


# Who chooses: the name of a rule without settings, or what the others need.
Rule = (
    Literal["oldest-first", "closest-deadline", "quickest-first"]
    | ExpertSettings
    | Weights
    | Network
)


@dataclass(frozen=True)
class About:
    title: str
    jobs: str
    repairs: str = "the shortest repair first"


ABOUT: Mapping[RuleName, About] = {
    "oldest-first": About("oldest first", "the bike that arrived first"),
    "closest-deadline": About("closest deadline first", "the bike due first"),
    "quickest-first": About("quickest first", "the bike whose next step is the shortest"),
    "expert": About(
        "expert rule",
        "points, urgency, speed, colour and room weighed",
        "where most machines are blocked first, then the shortest repair",
    ),
    "genetic": About(
        "genetic algorithm",
        "facts weighed (`bikefactory show genetic`)",
        "facts weighed",
    ),
    "network": About(
        "neural network",
        "every possible job compared with all the others",
        "the same network",
    ),
}


@dataclass(frozen=True)
class Method:
    """Who chooses, with what is needed to know it again later: `bikefactory compare` prints the
    name and writes the rest in its results file."""

    name: str
    rule: Rule
    settings: str = ""  # in full, or a fingerprint when there are too many to read
    seed: str | int = ""  # of the training or tuning; most rules have none
    made_for: str | None = None  # fingerprint of the factory of that training or tuning
    has_learned: bool = True  # False for a new network. The simple rules have nothing to learn.

    def is_made_for(self, factory: Factory) -> bool:
        """False if it learned in another factory: it still plays, but maybe badly. Rules that
        learned nothing suit any factory."""
        return self.made_for is None or self.made_for == _factory_fingerprint(factory)


def settings_of(rule: Rule) -> str:
    """What tells it from others of its kind: in full, or a fingerprint of many numbers."""
    match rule:
        case Network():
            slider = f", saving paint at {rule.save_paint:g}" if rule.save_paint else ""
            return f"numbers with fingerprint {_fingerprint(json.dumps(rule.numbers))}{slider}"
        case Weights():
            return f"weights with fingerprint {_fingerprint(json.dumps(rule.in_order()))}"
        case ExpertSettings():
            return ", ".join(f"{name}={value}" for name, value in rule)
        case _:
            return ""


def trained_method(name: str, rule: Rule, seed: int, factory: Factory) -> Method:
    """Someone who was just trained in this factory."""
    return Method(name, rule, settings_of(rule), seed, made_for=_factory_fingerprint(factory))


def _fingerprint(content: str) -> str:
    """Short, and different as soon as anything in the content is."""
    return hashlib.sha256(content.encode()).hexdigest()[:12]


def _factory_fingerprint(factory: Factory) -> str:
    """Of what the file says, not of its spaces and line breaks. The prices only count where they
    decide which orders are refused: everybody still learns to win points (until E15-S04)."""
    if factory.orders_can_be_refused:
        return _fingerprint(factory.model_dump_json(exclude={"money": {"where_from"}}))
    return _fingerprint(factory.model_dump_json(exclude={"money"}))


def _facts_fingerprint(with_more: bool) -> str:
    """Of the names, groups, scales and limits. A fact that gets another meaning needs another
    name: that can't be seen from here."""
    more = bikefactory_core.more_facts() if with_more else []
    return _fingerprint(json.dumps(bikefactory_core.facts() + more))


def _knows_todays_facts(trained: Mapping[str, str | int]) -> bool:
    known = _facts_fingerprint(with_more=False), _facts_fingerprint(with_more=True)
    return trained.get("facts_fingerprint") in known


class _ExpertFile(_Record):
    tuned: Mapping[str, str | int]  # how, for the reader
    settings: ExpertSettings


class _GeneticFile(_Record):
    trained: Mapping[str, str | int]  # how, for the reader
    weights: Weights


class _NetworkFile(_Record):
    trained: Mapping[str, str | int]  # how, for the reader
    # How the 16 numbers for saving paint were made. Without it they are 0 (D-033).
    saving_paint: Mapping[str, str | int | float] | None = None
    numbers: tuple[_Weight, ...]


def load_expert(path: Path = EXPERT_FILE) -> Method:
    """The expert rule with the settings that `bikefactory tune` wrote."""
    file = _load(path, _ExpertFile, DataError)
    how = file.tuned
    made_for = str(how.get("factory_fingerprint", "unknown"))
    settings = settings_of(file.settings)
    return Method(ABOUT["expert"].title, file.settings, settings, how.get("seed", ""), made_for)


def save_expert(
    settings: ExpertSettings, path: Path, factory: Factory, tuned: Mapping[str, str | int]
) -> None:
    how = {**tuned, "factory_fingerprint": _factory_fingerprint(factory)}
    _save(path, {"tuned": how, "settings": settings.model_dump()})


def load_genetic(path: Path = GENETIC_FILE) -> Method:
    """The sum of facts with the weights that `bikefactory train genetic` wrote."""
    file = _load(path, _GeneticFile, DataError)
    how = file.trained
    if not _knows_todays_facts(how):
        raise DataError(f"{path}: another scale or limit. {_OTHER_FACTS}")
    made_for = str(how.get("factory_fingerprint", "unknown"))
    settings = settings_of(file.weights)
    return Method(ABOUT["genetic"].title, file.weights, settings, how.get("seed", ""), made_for)


def save_genetic(
    weights: Weights, path: Path, factory: Factory, trained: Mapping[str, str | int]
) -> None:
    how = _with_fingerprints(trained, factory)
    _save(path, {"trained": how, "weights": weights.model_dump()})


def load_network(path: Path = NETWORK_FILE) -> Method:
    """The network of the file, for points only: saving paint counts 0."""
    return load_network_and_note(path)[0]


def load_network_and_note(path: Path) -> tuple[Method, Mapping[str, str | int]]:
    """Also how it was trained. Both come from one reading, so they belong together."""
    file = _load(path, _NetworkFile, DataError)
    how = file.trained
    if not _knows_todays_facts(how):
        raise DataError(
            f"{path}: made for other facts. {_FACTS_HAVE_CHANGED}: `bikefactory train network`"
        )
    try:  # Rust knows how many numbers it needs, and which are too large to count with
        bikefactory_core.network_scores(file.numbers, 0, False, [])
    except ValueError as error:
        raise DataError(f"{path}: {error}") from error
    made_for = str(how.get("factory_fingerprint", "unknown"))
    network = Network(file.numbers)
    settings = settings_of(network)
    return Method(ABOUT["network"].title, network, settings, how.get("seed", ""), made_for), how


def save_network(
    network: Network, path: Path, factory: Factory, trained: Mapping[str, str | int | float]
) -> None:
    how = _with_fingerprints(trained, factory)
    _save(path, {"trained": how, "numbers": network.numbers})


def save_painter(
    network: Network,
    path: Path,
    trained: Mapping[str, str | int | float],
    learned: Mapping[str, str | int | float],
) -> None:
    """A network that also learned to save paint. `trained` is the note it had before that."""
    _save(path, {"trained": trained, "saving_paint": learned, "numbers": network.numbers})


def can_save_paint(network: Network) -> bool:
    """False before its second learning step: then the slider changes nothing."""
    first, end = bikefactory_core.network_numbers_for_saving_paint()
    return any(network.numbers[first:end])


def _with_fingerprints(
    trained: Mapping[str, str | int | float], factory: Factory
) -> Mapping[str, str | int | float]:
    return {
        **trained,
        "factory_fingerprint": _factory_fingerprint(factory),
        "facts_fingerprint": _facts_fingerprint(factory.has_more_choices),
    }


def _save(path: Path, content: Mapping[str, object]) -> None:
    text = json.dumps(content, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def method_called(name: RuleName) -> Method:
    if name == "expert":
        return load_expert()
    if name == "genetic":
        return load_genetic()
    if name == "network":
        if NETWORK_FILE.exists():
            return load_network()
        return Method(ABOUT[name].title, new_network(seed=1), seed=1, has_learned=False)
    return Method(ABOUT[name].title, name)
