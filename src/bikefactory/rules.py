"""Who can run the factory (rust/src/rules.rs), with the files that hold what the expert rule and
the genetic algorithm need."""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import bikefactory_core
from pydantic import ConfigDict, Field, RootModel, model_validator

from bikefactory.factory import DataError, Factory, _load, _Record

RuleName = Literal["oldest-first", "closest-deadline", "quickest-first", "expert", "genetic"]
# Relative to the repository root.
EXPERT_FILE = Path("data/expert-rule.json")
GENETIC_FILE = Path("data/genetic-algorithm.json")

_Marks = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class ExpertSettings(_Record):
    """How much each thing counts for the expert rule, in marks. rust/src/expert.rs explains
    each one."""

    work_takes_times: _Marks
    long_job_costs: _Marks
    hour_to_spare_costs: _Marks
    must_go_now_wins: _Marks
    too_late_costs: _Marks
    paint_change_minute_costs: _Marks
    speed_wins: _Marks
    next_area_full_costs: _Marks
    blocked_machine_wins: _Marks


_Weight = Annotated[float, Field(strict=True, allow_inf_nan=False)]

# What the AI sees of a job and of a repair (D-029): the group of each fact, by its name. The only
# list of them is in rust/src/facts.rs.
FACTS: Mapping[str, str] = {name: group for name, group, *_ in bikefactory_core.facts()}


_OTHER_FACTS = (
    "The facts have changed since the training, so train again: `bikefactory train genetic`"
)


class Weights(RootModel[Mapping[str, _Weight]]):
    """How much each fact counts for whoever chooses by their sum: above 0, more of it is better.
    rust/src/weighted_sum.rs does the sum."""

    model_config = ConfigDict(frozen=True)

    @model_validator(mode="after")
    def _one_for_each_fact(self) -> "Weights":
        odd = self.root.keys() ^ FACTS.keys()
        if odd:
            raise ValueError(f"missing or unknown: {', '.join(sorted(odd))}. {_OTHER_FACTS}")
        return self

    def in_order(self) -> list[float]:
        """As Rust wants them: only the numbers, in the order of its list."""
        return [self.root[name] for name in FACTS]


# Who chooses: the name of a rule without settings, or what the others need.
Rule = Literal["oldest-first", "closest-deadline", "quickest-first"] | ExpertSettings | Weights


@dataclass(frozen=True)
class About:
    title: str
    jobs: str
    repairs: str = "the shortest repair first"


ABOUT: Mapping[RuleName, About] = {
    "oldest-first": About("oldest first", "the bike that arrived first"),
    "closest-deadline": About("closest deadline first", "the bike due first"),
    "quickest-first": About("quickest first", "the bike whose next step is the shortest"),
    "expert": About("expert rule", "points, urgency, speed, colour and room weighed"),
    "genetic": About(
        "genetic algorithm",
        "facts weighed (`bikefactory show genetic`)",
        "facts weighed",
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

    def is_made_for(self, factory: Factory) -> bool:
        """False if it learned in another factory: it still plays, but maybe badly. Rules that
        learned nothing suit any factory."""
        return self.made_for is None or self.made_for == _factory_fingerprint(factory)


def _fingerprint(content: str) -> str:
    """Short, and different as soon as anything in the content is."""
    return hashlib.sha256(content.encode()).hexdigest()[:12]


def _factory_fingerprint(factory: Factory) -> str:
    """Of what the file says, not of its spaces and line breaks."""
    return _fingerprint(factory.model_dump_json())


def _facts_fingerprint() -> str:
    """Of the names, groups, scales and limits. A fact that gets another meaning needs another
    name: that can't be seen from here."""
    return _fingerprint(json.dumps(bikefactory_core.facts()))


class _ExpertFile(_Record):
    tuned: Mapping[str, str | int]  # how, for the reader
    settings: ExpertSettings


class _GeneticFile(_Record):
    trained: Mapping[str, str | int]  # how, for the reader
    weights: Weights


def load_expert(path: Path = EXPERT_FILE) -> Method:
    """The expert rule with the settings that `bikefactory tune` wrote."""
    file = _load(path, _ExpertFile, DataError)
    settings = ", ".join(f"{name}={value}" for name, value in file.settings)
    how = file.tuned
    made_for = str(how.get("factory_fingerprint", "unknown"))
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
    if how.get("facts_fingerprint") != _facts_fingerprint():
        raise DataError(f"{path}: another scale or limit. {_OTHER_FACTS}")
    weights = f"weights with fingerprint {_fingerprint(json.dumps(file.weights.in_order()))}"
    made_for = str(how.get("factory_fingerprint", "unknown"))
    return Method(ABOUT["genetic"].title, file.weights, weights, how.get("seed", ""), made_for)


def save_genetic(
    weights: Weights, path: Path, factory: Factory, trained: Mapping[str, str | int]
) -> None:
    how = {
        **trained,
        "factory_fingerprint": _factory_fingerprint(factory),
        "facts_fingerprint": _facts_fingerprint(),
    }
    _save(path, {"trained": how, "weights": weights.model_dump()})


def _save(path: Path, content: Mapping[str, object]) -> None:
    text = json.dumps(content, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def method_called(name: RuleName) -> Method:
    if name == "expert":
        return load_expert()
    if name == "genetic":
        return load_genetic()
    return Method(ABOUT[name].title, name)
