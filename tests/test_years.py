"""Three years without filling the memory (D-077): a long run forgets its events week by week, and
plays a week again from its Monday when somebody looks at it."""

import dataclasses
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bikefactory.cli import main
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


def with_many_surprises() -> Factory:
    """Demand, prices and wages change every other week, and large orders come (D-077)."""
    surprises = load_factory(ROOT / "data/factory-with-surprises.json").surprises
    assert surprises
    often = {
        name: getattr(surprises, name).model_copy(update={"once_in_weeks": 2})
        for name in ("demand_jumps", "part_prices", "wage_rises", "large_orders")
    }
    return with_hiring().model_copy(update={"surprises": surprises.model_copy(update=often)})


def around_the_clock_without_stock() -> Factory:
    """Jobs go on from one week into the next, and a bike's material is paid when it is begun."""
    factory = with_hiring()
    hours = {"Morning": ("00:00", "12:00"), "Evening": ("12:00", "24:00")}
    shifts = {
        name: shift.model_copy(update=dict(zip(("start", "end"), hours[name], strict=True)))
        for name, shift in factory.shifts.items()
    }
    return factory.model_copy(update={"stock": None, "shifts": shifts})


def money_of_all(accounts: Any) -> tuple[object, ...]:
    """Everything that the accounts say, to the cent."""
    days = [(day.bikes, day.comes_in, day.goes_out) for day in accounts.days]
    models = [
        (place, one.bikes, one.sales, one.own_costs, one.share, one.profit)
        for place, one in accounts.models
    ]
    sums = accounts.profit, accounts.left, accounts.lateness_cost, accounts.bikes_needed
    return accounts.totals, accounts.times, days, models, accounts.paid_days, accounts.bikes, sums


@pytest.mark.parametrize(
    ("who", "factory", "weeks"),
    [
        ("expert", with_hiring, 6),
        ("network", with_hiring, 6),
        ("expert", around_the_clock_without_stock, 4),
        ("expert", with_many_surprises, 6),
    ],
)
def test_a_week_looked_at_again_and_all_together_are_as_with_everything_kept(
    who: str, factory: Callable[[], Factory], weeks: int
) -> None:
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
    runs = Runs(factory(), "tuning")
    # Somebody learns in it, people get faster, the boss buys and sells a machine, hires, lets go.
    changes = (
        "day 2: buy Welding station for row 4, column 8",
        "day 2: hire 2 for Weld in the morning",
        "day 9: sell weld-2",
        "day 17: 3 fewer in the evening",
    )
    full = dataclasses.replace(runs.long_run(3, weeks), changes=changes).start()
    full.play(rule)
    start, _ = runs.long_start(3, weeks, changes=changes)
    years = Years(start, rule)

    log = full.log()
    # What ends after the last closing belongs to the last week.
    assert years.weeks == weeks == len(years.weeks_of_bikes())
    built = sum(built for _, built, _ in years.weeks_of_bikes())
    assert built == sum(end is not None for end in full.finished().values())
    for week in (weeks, *range(1, weeks)):
        of_the_week = [e for e in log if min(e.minute // A_WEEK, weeks - 1) == week - 1]
        assert len(of_the_week) > 1_000
        assert years.week(week).log() == of_the_week

    people = [event for event in log if event.what in ("hired", "joins", "leaves", "fewer left")]
    assert {"hired", "joins", "leaves"} <= {event.what for event in people}
    assert years.log_of_people() == people
    happened = [said for _, said in full.what_happened()]
    assert [said for _, said in years.what_happened()] == happened
    if factory is with_many_surprises:
        for what in ("the price of ", "wages rise ", "demand ", "a customer orders "):
            assert any(said.startswith(what) for said in happened), what
    kept, forgot = full.accounts(), years.accounts()
    assert kept is not None and forgot is not None
    assert money_of_all(forgot) == money_of_all(kept)
    assert years.reputation() == full.reputation()
    assert years.summary() == full.summary()
    assert list(years.finished().values()) == list(full.finished().values())


def test_three_years_are_summed_up_by_quarter_and_a_week_of_them_can_be_opened(
    capsys: pytest.CaptureFixture[str],
) -> None:
    asked = ["money", "--factory", str(WITH_EVERYTHING), "--weeks", "15", "--pool", "tuning"]
    assert main(asked) == 0
    said = capsys.readouterr().out
    quarters = re.findall(r"^(\d) +(\d+ to \d+) .*?(-?)\$([\d,]+) +\d+$", said, re.MULTILINE)
    assert [(number, weeks) for number, weeks, _, _ in quarters] == [
        ("1", "1 to 13"),
        ("2", "14 to 15"),
    ]
    # What is still there at the end is a row of its own, in no quarter. With it, all of the run.
    left = re.search(r"^ +left on the last day .*?(-?)\$([\d,]+) *$", said, re.MULTILINE)
    assert left
    profit = re.search(r"^Profit: (-?)\$([\d,]+)", said, re.MULTILINE)
    assert profit
    rows = [(sign, number) for _, _, sign, number in quarters] + [(left[1], left[2])]
    together = sum(int(sign + number.replace(",", "")) for sign, number in rows)
    assert together == pytest.approx(int(profit[1] + profit[2].replace(",", "")), abs=2)

    assert main([*asked, "--show-week", "14"]) == 0
    week = capsys.readouterr().out
    assert "Week 14 of 15, played again from its Monday" in week
    assert re.findall(r"^(\d\d) ", week, re.MULTILINE) == ["66", "67", "68", "69", "70"]

    for wrong, why in [
        (["--order", "O1"], "--show-week"),
        (["--show-week", "16"], "weeks 1 to 15"),
    ]:
        assert main([*asked, *wrong]) != 0
        assert why in capsys.readouterr().err


@pytest.mark.long
def test_three_years_of_the_small_factory_need_less_than_300_mb() -> None:
    """In a program of their own, which says at its end how much it needed at most."""
    program = (
        "import resource, sys; from bikefactory.cli import main; "
        "code = main(['money', '--factory', sys.argv[1], '--weeks', '156']); "
        "print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, file=sys.stderr); "
        "sys.exit(code)"
    )
    command = [sys.executable, "-c", program, str(WITH_EVERYTHING)]
    done = subprocess.run(command, capture_output=True, text=True, check=True)
    at_most = int(done.stderr.split()[-1]) * (1 if sys.platform == "darwin" else 1024)
    assert at_most < 300e6
