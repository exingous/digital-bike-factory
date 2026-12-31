"""Orders never stop, and a run ends on its last day (D-077)."""

from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

import pytest

from bikefactory.cli import main
from bikefactory.factory import load_factory
from bikefactory.orders import MINUTES_PER_DAY, bikes_in_a_row
from bikefactory.rules import Rule, load_expert, new_network
from bikefactory.runs import Run, Runs
from bikefactory.simulator import AskedForEvent, UsedEvent

ROOT = Path(__file__).parents[1]
WITH_EVERYTHING = load_factory(ROOT / "data/factory-with-everything.json")
OPEN = 16 * 60  # minutes: 08:00 to 24:00


def closing_of(day: int) -> int:
    """Minutes from the first morning, which is when the factory opens."""
    return (day - 1) * MINUTES_PER_DAY + OPEN


def bikes_of_each_week(run: Run) -> list[int]:
    weeks = Counter(bike.release // (5 * MINUTES_PER_DAY) for bike in bikes_in_a_row(run.days))
    return [weeks[week] for week in range(len(run.days) // 5)]


@pytest.mark.parametrize("who", ["expert", "network"])
def test_nobody_can_tell_when_a_long_run_ends_or_what_its_curve_does_later(who: str) -> None:
    """20 weeks and 30 weeks of the same run, with curves that only differ after day 100. Whoever
    runs the factory does the same in both, up to the last minute of the shorter one."""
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
    runs = Runs(WITH_EVERYTHING, "tuning")
    short = runs.long_run(1, 20, "day 1: 30, day 100: 60")
    long = runs.long_run(1, 30, "day 1: 30, day 100: 60, day 105: 200")

    # The same number brings the same orders, step times, breakdowns, ill people and seasons.
    assert long.days[:100] == short.days
    assert all(long.variation[bike] == steps for bike, steps in short.variation.items())
    assert long.breakdowns[: len(short.breakdowns)] == short.breakdowns
    assert tuple(ill for ill in long.illnesses if ill.first_day <= 100) == short.illnesses
    assert short.seasons_of_weeks and long.seasons_of_weeks
    assert long.seasons_of_weeks[:20] == short.seasons_of_weeks

    logs = []
    for run in (short, long):
        played = run.start()
        played.play(rule)
        logs.append([event for event in played.log() if event.minute < closing_of(100)])
    assert logs[0] == logs[1]
    # Also the question about next week on the last Monday, though that week never comes.
    assert any(isinstance(event, AskedForEvent) and event.week == 21 for event in logs[0])


def test_a_bike_that_is_left_is_never_worth_more_than_a_finished_one() -> None:
    """400 bikes a day, due within 1 to 2 weeks, are far too many, so much is left on day 15."""
    for factory in (WITH_EVERYTHING, load_factory(ROOT / "data/factory.json")):
        money = factory.money
        assert money is not None
        run = Runs(factory, "tuning").long_run(1, 3, "day 1: 400", "hard")
        played = run.start()
        played.play("closest-deadline")
        entries = played.entries()
        assert entries is not None
        amounts: defaultdict[tuple[str | None, str], int] = defaultdict(int)
        for entry in entries:
            amounts[entry.order, entry.reason] += entry.cents
        used: Counter[str] = Counter()  # cents of material that the jobs took from the warehouse
        for event in played.log():
            if isinstance(event, UsedEvent):
                used[event.order] += event.amount

        finished = played.finished()
        bikes = {bike.id: bike for bike in bikes_in_a_row(run.days) if bike.id in finished}
        kinds = Counter[str]()
        for name, bike in bikes.items():
            if finished[name] is not None:
                assert not amounts[name, "unfinished bikes"]
                continue
            price = round(money.bikes[bike.model].price * 100 * (1.15 if bike.rush else 1))
            # 5% of the price for each working day of lateness that has begun by the closing of
            # day 15, at most 50% (D-071): as if it were finished at that moment, never less.
            day, minute = divmod(bike.deadline, MINUTES_PER_DAY)
            late = max(0, closing_of(15) - (day * MINUTES_PER_DAY + min(minute, OPEN)))
            late -= max(0, 14 - day) * (MINUTES_PER_DAY - OPEN)  # nights don't count
            penalty = round(price * min(5 * -(-late // OPEN), 50) / 100)
            assert -amounts[name, "late"] == penalty
            # Its material counts, no more: what the jobs took, or what was paid when it began.
            worth = amounts[name, "unfinished bikes"]
            assert worth == (used[name] if factory.stock else -amounts[name, "materials"])
            materials = round(money.bikes[bike.model].materials * 100)
            assert worth <= materials < price
            kinds["late" if penalty else "not due"] += 1
            kinds["begun"] += worth > 0
        assert min(kinds["late"], kinds["not due"]) > 100 and kinds["begun"] > 20, kinds

        # Wages are paid for the 15 days, not a minute more, and seasonal people for 3 weeks.
        wages = [entry for entry in entries if entry.reason == "wages"]
        assert len(wages) == 15
        assert len({entry.cents for entry in wages}) == 1
        seasonal = [entry for entry in entries if entry.reason == "seasonal people"]
        assert len(seasonal) == (3 * 2 if factory.seasonal_people else 0)  # 2 shifts
        # A bike that is not due on day 15 costs no reputation: it is not late. And no customers
        # are taken off for the time after the run: a bad reputation costs in the sales inside it.
        assert not [entry for entry in entries if entry.reason == "lost customers"]
        if weeks := played.reputation():
            due = sum(1 for bike in bikes.values() if bike.deadline < closing_of(15))
            assert (len(weeks), sum(week.due for week in weeks)) == (3, due)


def test_in_a_long_run_a_late_bike_costs_its_share_of_the_week_that_the_curve_brings() -> None:
    # 500 bikes a day, twice the 250 of this factory: a usual week is 2,500 bikes, so 100 late ones
    # take off 25 x 100 / 2,500 = 1 point, and in a run of 3 weeks they would take off 2.
    factory = load_factory(ROOT / "data/factory-with-reputation.json")
    run = Runs(factory, "tuning").long_run(1, 4, "day 1: 500", "hard")
    played = run.start()
    played.play("closest-deadline")
    weeks = played.reputation()
    assert weeks is not None and len(weeks) == 4
    for before, after in pairwise(weeks):
        fallen = max(before.reputation - 25 * before.late / 2_500, 0)
        risen = min(before.reputation + 2, 100)
        assert after.reputation == pytest.approx(fallen if before.late else risen)
    assert weeks[-1].reputation < 99

    # The factory lived by the same numbers: exactly these customers ordered.
    came = played.finished().keys()
    for bike in bikes_in_a_row(run.days):
        week = weeks[bike.release // (5 * MINUTES_PER_DAY)]
        assert (bike.id in came) == (bike.needs_reputation <= week.reputation)


def test_the_orders_follow_the_curve_and_the_season_goes_through_the_year() -> None:
    # Without seasons a week brings the sum of its days: straight from 100 on day 6 to 190 on day
    # 15, flat before and after. 5 x 100, 100+110+..+140, 150+160+..+190, 5 x 190.
    runs = Runs(load_factory(ROOT / "data/factory.json"), "tuning")
    run = runs.long_run(1, 4, "day 6: 100, day 15: 190")
    assert bikes_of_each_week(run) == [500, 600, 850, 950]
    # Whoever chooses knows what a day brings these weeks, in percent of the 250 of this factory:
    # 100 on the first Monday, 190 on the last one, day 16.
    played = run.start()
    assert played.season == 40
    played.play("closest-deadline")
    assert played.season == 76

    # With seasons of up to 40%, a year of 200 bikes a day has a busy and a quiet quarter.
    seasons = Runs(load_factory(ROOT / "data/factory-with-seasons.json"), "tuning")
    busiest = []
    for number in (1, 2, 3):
        year = seasons.long_run(number, 52)
        weeks = bikes_of_each_week(year)
        # Whoever chooses hears the season too: in percent, from 100 - 40 to 100 + 40 in a year.
        heard = year.seasons_of_weeks or ()
        assert (min(heard), max(heard)) == (60, 140)
        quarters = [sum((weeks * 2)[start : start + 13]) / 13 for start in range(52)]
        assert max(quarters) > 1_200 and min(quarters) < 800
        assert sum(weeks) / 52 == pytest.approx(1_000, rel=0.05)
        busiest.append(quarters.index(max(quarters)))
    assert len(set(busiest)) == 3  # each run begins at another moment of the year


def test_a_long_run_is_asked_for_in_the_terminal(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["money", "--weeks", "2", "--orders", "day 1: 20, day 10: 30"]) == 0
    said = " ".join(capsys.readouterr().out.split())
    assert "in 10 days" in said and "The run ends on day 10, whatever is left then." in said
    assert "paid for 10 days, until the end of day 10, when the run ends." in said

    for asked, why in [
        (["--weeks", "157"], "from 1 to 156 weeks"),
        (["--weeks", "2", "--orders", "100 a day"], "day 1: 100, day 260: 150"),
        (["--week", "1", "--orders", "day 1: 5"], "goes with --weeks"),
    ]:
        assert main(["run", *asked]) != 0
        assert why in capsys.readouterr().err
