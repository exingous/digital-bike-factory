"""The weeks the AI learns from and is judged on (D-028)."""

import statistics
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import get_args

import pytest
from before_carts import large_without_carts

from bikefactory.cli import main
from bikefactory.factory import Factory, load_factory
from bikefactory.orders import Order, after_open_minutes, load_day
from bikefactory.runs import Kind, Pool, PoolError, Run, Runs, training

ROOT = Path(__file__).parents[1]
KINDS: tuple[Kind, ...] = get_args(Kind)


@pytest.fixture(scope="module")
def large() -> Factory:
    return load_factory(ROOT / "data/factory.json")


def in_a_new_process[T](work: Callable[..., T], *given: object) -> T:
    with ProcessPoolExecutor(1, mp_context=get_context("spawn")) as processes:
        return processes.submit(work, *given).result()


def make_run(factory: Factory, pool: Pool, number: int) -> Run:
    return Runs(factory, pool).run(number)


def open_minutes_to_deadline(order: Order) -> int:
    """Counted one by one: the factory is open for the first 960 minutes of every 1440."""
    return sum(minute % 1440 < 960 for minute in range(order.release, order.deadline))


def test_the_same_number_is_always_the_same_run_and_a_shorter_run_is_its_beginning(
    large: Factory,
) -> None:
    week = Runs(large, "test").run(3)
    assert Runs(large, "test").run(3) == week
    assert in_a_new_process(make_run, large, "test", 3) == week  # another launch

    one_day = Runs(large, "test").run(3, days=1)
    monday = [order.id for order in week.days[0].orders]
    assert one_day.days[0] == week.days[0]
    assert one_day.variation == {f"day 1 {id}": week.variation[f"day 1 {id}"] for id in monday}
    assert one_day.breakdowns == tuple(b for b in week.breakdowns if b.minute < 1440)


def test_no_luck_comes_back_in_another_pool_number_day_or_size_of_breakdown(large: Factory) -> None:
    orders, times, breakdowns = [], [], []
    same_machine_first = 0
    with training(large) as training_runs:
        runs = [training_runs.run(number) for number in range(1, 21)]
    others: tuple[Pool, ...] = ("tuning", "test")
    runs += [Runs(large, pool).run(number) for pool in others for number in range(1, 21)]
    for run in runs:
        for number, day in enumerate(run.days[:5], start=1):
            orders.append(tuple((o.model, o.colour, o.release, o.rush) for o in day.orders))
            times.append(
                tuple(tuple(run.variation[f"day {number} {o.id}"].values()) for o in day.orders)
            )
            today = [b for b in run.breakdowns if b.minute // 1440 == number - 1]
            if today:
                breakdowns.append(tuple((b.minute % 1440, b.machine) for b in today))
        first = {b.size: b.machine for b in reversed(run.breakdowns)}
        same_machine_first += first["small"] == first.get("medium")

    assert len(set(orders)) == len(set(times)) == 3 * 20 * 5
    assert len(set(breakdowns)) == len(breakdowns) > 280  # some days have none
    # The first small and the first medium one of a run meet on 1 of 30 machines by chance.
    assert same_machine_first < 10  # of 60 runs


def test_training_gets_training_runs_and_nothing_can_make_a_test_run_meanwhile(
    large: Factory,
) -> None:
    opened_before = Runs(large, "test")
    with training(large) as runs:
        assert runs.run(1).days[0].id == "training-1-normal-day-1"
        for test_runs in (opened_before, Runs(large, "test")):
            with pytest.raises(PoolError, match="test run 1 .* during training"):
                test_runs.run(1)
        with pytest.raises(PoolError):  # a helper process of the training can't either
            in_a_new_process(make_run, large, "test", 1)
        assert in_a_new_process(make_run, large, "training", 1) == runs.run(1)
        with training(large):
            pass
        with pytest.raises(PoolError):  # the inner block ended, this one did not
            opened_before.run(1)
        Runs(large, "tuning").run(1)  # settings are compared while training
    assert opened_before.run(1).days[0].id == "test-1-normal-day-1"

    # Without the block nothing would guard the test runs, so there is nothing to train on.
    with pytest.raises(PoolError, match="with training"):
        runs.run(1)


def test_a_week_has_the_orders_decided(large: Factory) -> None:
    weeks = [Runs(large, "tuning").run(number) for number in range(1, 21)]
    assert all([len(day.orders) for day in week.days] == [200] * 5 + [0] for week in weeks)
    orders = [order for week in weeks for day in week.days for order in day.orders]

    # 20,000 orders in 100 days. The margins are about 4 times what chance does.
    assert sum(order.release == 0 for order in orders) == 100 * 15
    later = [order.release for order in orders if order.release > 0]
    assert max(later) == 14 * 60  # 22:00
    by_hour = Counter((minute - 1) // 60 for minute in later)
    assert set(by_hour) == set(range(14))
    assert all(count == pytest.approx(18_500 / 14, abs=150) for count in by_hour.values())
    assert sum(order.rush for order in orders) / 20_000 == pytest.approx(0.10, abs=0.01)
    colours = Counter(order.colour for order in orders)
    assert set(colours) == {"red", "blue", "green", "black", "white"}
    assert all(count == pytest.approx(4000, abs=230) for count in colours.values())
    models = Counter(order.model for order in orders)
    assert set(models) == set(large.models)
    assert all(count == pytest.approx(1667, abs=160) for count in models.values())


@pytest.mark.parametrize("a_ride", [1, 0], ids=["with carts", "without carts"])
def test_calm_and_hard_weeks_only_move_the_deadlines_of_the_orders_that_are_not_rush(
    large: Factory, a_ride: int
) -> None:
    if not a_ride:
        large = large_without_carts()
    weeks: dict[Kind, Run] = {kind: Runs(large, "tuning").run(4, kind) for kind in KINDS}

    waits: dict[tuple[str, bool], list[float]] = {}
    for kind, week in weeks.items():
        for order in [order for day in week.days for order in day.orders]:
            minutes = large.models[order.model].minutes.values()
            work = sum(minutes) + (len(minutes) - 1) * a_ride  # to each next step (D-035)
            waits.setdefault((kind, order.rush), []).append(open_minutes_to_deadline(order) / work)
    # Times the work, in opening minutes. Rounding to a whole minute moves it by less than 0.01.
    decided = {"calm": (2, 6), "normal": (1.5, 4), "hard": (1.5, 3)}
    for (name, rush), times in waits.items():
        shortest, longest = (1.2, 1.8) if rush else decided[name]
        assert shortest - 0.01 < min(times) < shortest + 0.1, (name, rush)
        assert longest - 0.1 < max(times) < longest + 0.01, (name, rush)
        assert statistics.mean(times) == pytest.approx((shortest + longest) / 2, abs=0.15)

    def without_deadlines(week: Run) -> list[Order]:
        return [
            order if order.rush else order.model_copy(update={"deadline": 0})
            for day in week.days
            for order in day.orders
        ]

    normal = weeks["normal"]
    for week in weeks.values():
        assert without_deadlines(week) == without_deadlines(normal)
        assert (week.variation, week.breakdowns) == (normal.variation, normal.breakdowns)


def test_a_deadline_counts_the_hours_the_factory_is_open(large: Factory) -> None:
    # Open from 08:00 to 24:00. The example of D-028: 60 min of work, twice, asked at 23:00.
    assert after_open_minutes(large, 15 * 60, 120) == 1440 + 60  # 09:00 the next day
    assert after_open_minutes(large, 15 * 60, 60) == 16 * 60  # midnight, not 08:00
    # 23:00 on day 1 + 1 h + two whole days of 16 h + 1 h: 09:00 on day 4.
    assert after_open_minutes(large, 15 * 60, 34 * 60) == 3 * 1440 + 60


def test_on_the_last_day_nothing_new_happens_but_repairs_and_late_bikes_go_on(
    large: Factory,
) -> None:
    last_morning = 5 * 1440
    repaired = finished = 0
    for number in range(1, 11):
        played = Runs(large, "tuning").run(number).start()
        played.play()
        log = played.log()
        assert not [e for e in log if e.what == "breakdown" and e.minute >= last_morning]
        repaired += sum(e.what == "repaired" and e.minute >= last_morning for e in log)
        finished += sum((end or 0) >= last_morning for end in played.finished().values())
    assert repaired and finished


def test_a_made_up_week_can_be_watched_and_kept_as_day_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    large: Factory,
) -> None:
    monkeypatch.chdir(ROOT)
    week = ["run", "--week", "3", "--pool", "test", "--kind", "hard", "--days", "2"]

    assert main(week) == 0
    assert "Test week 3, hard" in capsys.readouterr().out

    assert main([*week, "--order", "day 1 O1", "--save", str(tmp_path)]) == 0
    assert str(tmp_path) in capsys.readouterr().out  # says what it wrote, also here
    files = [tmp_path / f"test-3-hard-day-{day}.json" for day in (1, 2, 3)]
    saved = tuple(load_day(file, large) for file in files)
    assert saved == Runs(large, "test").run(3, "hard", days=2).days

    # An option that would change nothing is refused instead of ignored.
    assert main(["run", str(files[0]), "--kind", "calm"]) == 2
    assert main([*week, "--seed", "2"]) == 2
