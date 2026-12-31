"""Three years without filling the memory (D-077): a long run forgets its events week by week, and
plays a week again from its Monday when somebody looks at it."""

import dataclasses
from pathlib import Path
from typing import Any

import pytest

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY, WORKING_DAYS
from bikefactory.rules import Rule, load_expert, new_network
from bikefactory.runs import Runs
from bikefactory.simulator import Years

ROOT = Path(__file__).parents[1]
WITH_EVERYTHING = ROOT / "data/factory-with-everything.json"
A_WEEK = WORKING_DAYS * MINUTES_PER_DAY


def with_hiring() -> Factory:
    """The small factory with everything, where people can also be hired and let go."""
    hiring = load_factory(ROOT / "data/factory-with-hiring.json").hiring
    assert hiring
    soon = hiring.model_copy(update={"weeks_until_start": 1})
    return load_factory(WITH_EVERYTHING).model_copy(update={"hiring": soon})


def money_of_all(accounts: Any) -> tuple[object, ...]:
    """Everything that the accounts say, to the cent."""
    days = [(day.bikes, day.comes_in, day.goes_out) for day in accounts.days]
    models = [
        (place, one.bikes, one.sales, one.own_costs, one.share, one.profit)
        for place, one in accounts.models
    ]
    sums = accounts.profit, accounts.left, accounts.lateness_cost, accounts.bikes_needed
    return accounts.totals, accounts.times, days, models, accounts.paid_days, accounts.bikes, sums


@pytest.mark.parametrize("who", ["expert", "network"])
def test_a_week_looked_at_again_and_all_together_are_as_with_everything_kept(who: str) -> None:
    rule: Rule = load_expert().rule
    if who == "network":  # random numbers, so it looks at every fact that there is
        rule = new_network(
            seed=3,
            with_more=True,
            with_sooner=True,
            with_stock=True,
            with_waiting=True,
            with_season=True,
            with_seasonal=True,
            with_lessons=True,
            with_carts=True,
            with_reputation=True,
        )
    runs = Runs(with_hiring(), "tuning")
    # Somebody learns in it, people get faster, the boss buys and sells a machine, hires, lets go.
    changes = (
        "day 2: buy Welding station for row 4, column 8",
        "day 2: hire 2 for Weld in the morning",
        "day 9: sell weld-2",
        "day 17: 3 fewer in the evening",
    )
    full = dataclasses.replace(runs.long_run(3, 6), changes=changes).start()
    full.play(rule)
    start, _ = runs.long_start(3, 6, changes=changes)
    years = Years(start, rule)

    log = full.log()
    # What ends after the last closing belongs to the last week.
    for week in (6, 1, 2, 3, 4, 5):
        of_the_week = [event for event in log if min(event.minute // A_WEEK, 5) == week - 1]
        assert len(of_the_week) > 1_000
        assert years.week(week).log() == of_the_week

    people = [event for event in log if event.what in ("hired", "joins", "leaves", "fewer left")]
    assert {"hired", "joins", "leaves"} <= {event.what for event in people}
    assert years.log_of_people() == people
    kept, forgot = full.accounts(), years.accounts()
    assert kept is not None and forgot is not None
    assert money_of_all(forgot) == money_of_all(kept)
    assert years.reputation() == full.reputation()
    assert years.summary() == full.summary()
    assert list(years.finished().values()) == list(full.finished().values())
