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

from bikefactory.factory import DataError, _load, _Record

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


_Weight = Annotated[float, Field(strict=True, allow_inf_nan=False)]

# What the AI sees of a job and of a repair (D-029): the group of each fact, by its name. The only
# list of them is in rust/src/facts.rs.
FACTS: Mapping[str, str] = dict(bikefactory_core.facts())


class Weights(RootModel[Mapping[str, _Weight]]):
    """How much each fact counts for whoever chooses by their sum: above 0, more of it is better.
    rust/src/weighted_sum.rs does the sum."""

    model_config = ConfigDict(frozen=True)

    @model_validator(mode="after")
    def _one_for_each_fact(self) -> "Weights":
        odd = self.root.keys() ^ FACTS.keys()
        if odd:
            raise ValueError(
                f"missing or unknown: {', '.join(sorted(odd))}. The list of facts has changed "
                "since the training, so train again: `bikefactory train genetic`"
            )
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
    "expert": About("expert rule", "points, urgency, speed and colour weighed"),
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
    return Method(ABOUT["expert"].title, file.settings, settings, file.tuned.get("seed", ""))


def save_expert(settings: ExpertSettings, path: Path, tuned: Mapping[str, str | int]) -> None:
    _save(path, {"tuned": dict(tuned), "settings": settings.model_dump()})


def load_genetic(path: Path = GENETIC_FILE) -> Method:
    """The sum of facts with the weights that `bikefactory train genetic` wrote."""
    file = _load(path, _GeneticFile, DataError)
    numbers = json.dumps(file.weights.in_order())
    fingerprint = hashlib.sha256(numbers.encode()).hexdigest()[:12]
    return Method(
        ABOUT["genetic"].title,
        file.weights,
        f"weights with fingerprint {fingerprint}",
        file.trained.get("seed", ""),
    )


def save_genetic(weights: Weights, path: Path, trained: Mapping[str, str | int]) -> None:
    _save(path, {"trained": dict(trained), "weights": weights.model_dump()})


def _save(path: Path, content: Mapping[str, object]) -> None:
    text = json.dumps(content, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def method_called(name: RuleName) -> Method:
    if name == "expert":
        return load_expert()
    if name == "genetic":
        return load_genetic()
    return Method(ABOUT[name].title, name)
