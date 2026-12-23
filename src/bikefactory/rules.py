"""The rules that can run the factory (rust/src/rules.rs), and the settings of the expert rule."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from bikefactory.factory import DataError, _load, _Record

RuleName = Literal["oldest-first", "closest-deadline", "quickest-first", "expert"]
EXPERT_FILE = Path("data/expert-rule.json")  # relative to the repository root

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


# Who chooses: the name of a rule without settings, or the settings of the expert rule.
Rule = Literal["oldest-first", "closest-deadline", "quickest-first"] | ExpertSettings


@dataclass(frozen=True)
class About:
    title: str
    textbook: str
    how: str


ABOUT: Mapping[RuleName, About] = {
    "oldest-first": About("oldest first", "FIFO", "the bike that arrived first"),
    "closest-deadline": About("closest deadline first", "EDD", "the bike due first"),
    "quickest-first": About("quickest first", "SPT", "the bike whose next step is the shortest"),
    "expert": About("expert rule", "ATCS", "points, urgency, speed and colour weighed"),
}


class _ExpertFile(_Record):
    tuned: Mapping[str, str | int]  # how, for the reader
    settings: ExpertSettings


def load_expert(path: Path = EXPERT_FILE) -> ExpertSettings:
    """The settings that `bikefactory tune` wrote."""
    return _load(path, _ExpertFile, DataError).settings


def save_expert(settings: ExpertSettings, path: Path, tuned: Mapping[str, str | int]) -> None:
    content = {"tuned": dict(tuned), "settings": settings.model_dump()}
    path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")


def rule_called(name: RuleName) -> Rule:
    return load_expert() if name == "expert" else name
