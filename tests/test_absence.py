"""What it means if one person is ill or gone (D-064), in a factory where a boss can work it out."""

import json
from pathlib import Path
from typing import Any

import bikefactory_core
import pytest
from test_rust_core import ask_browser
from test_whatif import file as slow_welding

from bikefactory.absence import WITH_LESSONS, without
from bikefactory.cli import main
from bikefactory.factory import load_factory
from bikefactory.rules import method_called
from bikefactory.simulator import rule_for_rust

__all__ = ["slow_welding"]  # Each frame takes Ben or Cleo an hour, on one machine: 8 a day.


def said(file: Path, capsys: pytest.CaptureFixture[str], *who: str) -> str:
    """All that the terminal says, without its line breaks."""
    assert main(["without", *who, "--runs", "20", "--factory", str(file)]) == 0
    return " ".join(capsys.readouterr().out.split())


def test_nobody_ever_looks_like_a_person_to_let_go(
    slow_welding: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Cleo welds all of it alone, so the factory would even save the $80 a day that Ben is paid.
    # That is not said (D-064): whoever comes instead of him is paid too.
    text = said(slow_welding, capsys, "Ben")
    assert "Each week without Ben costs nothing that one can measure: $0 at most. No more" in text
    assert "Weld Cleo" in text  # who can take over
    # There are only 4 people, so each step hangs on one or two of them.
    assert "know: Cut (Ana), Weld (Ben, Cleo), Paint (Dan), Assemble (Dan)." in text


def test_what_somebody_is_paid_never_counts_as_saved(
    slow_welding: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    file: dict[str, Any] = json.loads(slow_welding.read_text("utf-8"))
    file["bikes_per_day"] = 2
    file["workers"]["Cleo"]["speed"]["Weld"] = 0.8
    slow_welding.write_text(json.dumps(file), "utf-8")
    # On the last Monday 10 bikes are ordered. Ben welds from minute 10 on, 8 on that day and 2 on
    # the next: 120 minutes. Cleo takes 75 minutes for each, so 7 and 3: 225. All ends 105 minutes
    # later, for $420 a day of 480 minutes: $91.88. And the machine runs 30 x 15 minutes longer, for
    # $3 an hour: $22.50. That is $38 in each of three weeks, although Ben is paid $80 a day.
    text = said(slow_welding, capsys, "Ben")
    assert "Each week without Ben costs $38 ± 0." in text


def test_an_illness_costs_what_one_can_work_out_and_so_does_the_lesson_that_helps(
    slow_welding: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    file: dict[str, Any] = json.loads(slow_welding.read_text("utf-8"))
    # Now Ben alone can weld, and of the three who cut somebody is always free. A day costs $420,
    # and $80 for Eli.
    for name in "Cleo", "Eli":
        file["workers"][name] = {"shift": "Day", "speed": {"Cut": 1}}
    slow_welding.write_text(json.dumps(file), "utf-8")

    # Nobody welds for two days: all of it ends two days later.
    text = said(slow_welding, capsys, "Ben", "--days", "2")
    assert "If Ben is ill for 2 days, that costs $1,000 ± 0. The same orders take 2.0 ± 0.0" in text
    assert "Weld nobody" in text
    # A beginner needs 60 / 0.7 = 86 minutes. The last frame of a day is finished after midnight,
    # so there are 6 a day and not 8. The 4 that are missing take 4 hours more: $250. And the
    # machine runs 12 x 26 minutes longer, for $3 an hour: $15.60. That is $734.40 less.
    assert "That saves $734 ± 0 of it. It takes about 20 jobs together first." in text


def test_somebody_unknown_is_explained(
    slow_welding: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["without", "Noah", "--factory", str(slow_welding)]) != 0
    assert "nobody here is called 'Noah'" in capsys.readouterr().err


ABSENCE = """((asked) => {
  const absence = new Absence(asked.file, asked.rule, asked.lessons, asked.name, undefined, 20);
  let answer;
  while (absence.games() > 0) answer = absence.goOn(absence.play(0, absence.games()));
  return [skillsOf(asked.file, asked.name), answer];
})(question)"""


@pytest.mark.usefixtures("browser_version")
def test_a_web_page_says_the_same_as_the_terminal(slow_welding: Path) -> None:
    factory, rule = load_factory(slow_welding), method_called("expert").rule
    file = factory.model_dump(mode="json")
    lessons = load_factory(WITH_LESSONS).model_dump(mode="json")["lessons"]
    asked = {"file": file, "rule": rule_for_rust(rule), "lessons": lessons, "name": "Ana"}
    answer = without(factory, rule, "Ana", None, 20, 2)
    assert "best_lesson" in answer  # nobody else can cut
    skills = bikefactory_core.skills(file, "Ana")
    assert ask_browser(ABSENCE, [asked]) == [json.loads(json.dumps([skills, answer]))]
