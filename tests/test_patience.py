"""Nobody is hired and let go week after week (D-081, rust/src/hiring.rs)."""

import dataclasses
from pathlib import Path

import bikefactory_core
import pytest
from test_director import played
from test_hiring import played as played_days

from bikefactory.factory import DataError, load_factory, read_factory_file
from bikefactory.runs import luck_for_rust, training

PATIENT = load_factory(Path("data/factory-with-director.json"))
MINUTES_PER_WEEK = 5 * 1440


@pytest.mark.parametrize(
    ("first", "then", "not_before"),
    [
        ("day 1: hire 1 for Weld in the morning", "day 11: 1 fewer in the morning", 131),
        ("day 6: 1 fewer in the morning", "day 16: hire 1 for Weld in the evening", 136),
    ],
)
def test_nobody_is_hired_and_let_go_within_half_a_year(
    first: str, then: str, not_before: int
) -> None:
    why = f"for 26 weeks: not before day {not_before}"
    with pytest.raises(DataError, match=why):
        played_days(PATIENT, 20, first, then)
    # The quick factory has the same rules.
    run = bikefactory_core.MadeUpRun.long(luck_for_rust(PATIENT), "tuning", 1, "normal", 30, None)
    file = read_factory_file("data/factory-with-director.json")
    quick = bikefactory_core.InWeeks(
        PATIENT.model_dump(mode="json") | {"money": file["money"]}, run
    )
    with pytest.raises(ValueError, match=why):
        quick.play([first, then])


def paid_to_leave(*changes: str) -> int:
    run = played_days(PATIENT, 40, *changes)
    return -sum(entry.cents for entry in run.entries() or [] if entry.reason == "leaving")


@pytest.mark.parametrize(("second", "weeks_of_wages"), [(3, 4), (4, 8)])
def test_ten_or_more_let_go_within_8_weeks_are_each_paid_8_weeks_of_wages(
    second: int, weeks_of_wages: int
) -> None:
    # Both shifts are as long: 6 alone are paid 4 weeks each.
    a_day_of_one = paid_to_leave("day 1: 6 fewer in the morning") // (4 * 5 * 6)
    assert a_day_of_one > 0
    paid = paid_to_leave("day 1: 6 fewer in the morning", f"day 36: {second} fewer in the evening")
    assert paid == weeks_of_wages * 5 * (6 + second) * a_day_of_one


def test_the_director_looks_at_the_people_every_4_weeks_and_has_the_same_patience() -> None:
    with training(PATIENT) as runs:
        run = played(dataclasses.replace(runs.long_run(1, 40), director=("try", None)))
    people = [one for one in run.decisions() if one.asked.endswith("people")]
    weeks = [one.minute // MINUTES_PER_WEEK for one in people]
    assert all(week % 4 == 0 for week in weeks)
    hired = [week for week, one in zip(weeks, people, strict=True) if one.asked == "more people"]
    left = [week for week, one in zip(weeks, people, strict=True) if one.asked == "fewer people"]
    assert hired and left
    # The director sees that it is bound.
    assert any(0 < one.facts[-1] <= 1 for one in run.decisions())
    assert all(abs(one - other) >= 26 for one in hired for other in left)
