"""The weeks the AI learns from and is judged on (D-028, D-061)."""

import statistics
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import get_args

import pytest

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
    monday = [bike for order in week.days[0].orders for bike in order.bikes]
    assert one_day.days[0] == week.days[0]
    assert one_day.variation == {f"day 1 {id}": week.variation[f"day 1 {id}"] for id in monday}
    assert one_day.breakdowns == tuple(b for b in week.breakdowns if b.minute < 1440)


def test_no_luck_comes_back_in_another_pool_number_day_or_size_of_breakdown(large: Factory) -> None:
    orders, times, breakdowns = [], [], []
    same_machine_first = 0
    with training(large) as training_runs:
        runs = [training_runs.run(number) for number in range(1, 21)]
    others: tuple[Pool, ...] = ("tuning", "test", "website")
    runs += [Runs(large, pool).run(number) for pool in others for number in range(1, 21)]
    for run in runs:
        for number, day in enumerate(run.days[:15], start=1):
            orders.append(tuple((o.model, o.colour, o.release, o.rush) for o in day.orders))
            times.append(
                tuple(
                    tuple(run.variation[f"day {number} {o.bikes[0]}"].values()) for o in day.orders
                )
            )
            today = [b for b in run.breakdowns if b.minute // 1440 == number - 1]
            if today:
                breakdowns.append(tuple((b.minute % 1440, b.machine) for b in today))
        first = {b.size: b.machine for b in reversed(run.breakdowns)}
        same_machine_first += first["small"] == first.get("medium")

    assert len(set(orders)) == len(set(times)) == 4 * 20 * 15
    assert len(set(breakdowns)) == len(breakdowns) > 1150  # some days have none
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


def test_over_many_weeks_the_orders_are_those_that_were_decided(large: Factory) -> None:
    runs = [Runs(large, "tuning").run(number) for number in range(1, 41)]
    assert all(len(run.days) == 15 + 11 for run in runs)
    assert not [order for run in runs for day in run.days[15:] for order in day.orders]
    weeks = [
        [(place, order) for place in range(5) for order in run.days[first + place].orders]
        for run in runs
        for first in (0, 5, 10)
    ]
    assert all(sum(order.quantity for _, order in week) == 5 * 250 for week in weeks)

    # About 41,000 orders in 120 weeks. The margins are about 4 times what chance does.
    orders = [order for week in weeks for _, order in week]
    many = len(orders)
    how_often = {1: 30, 2: 18, 3: 12, 4: 12, 6: 12, 8: 8, 10: 5, 12: 3}  # percent
    sizes = Counter(order.quantity for order in orders)
    assert set(sizes) <= set(range(1, 13))  # the last one of a week is what is left of the 1,250
    for size, percent in how_often.items():
        assert sizes[size] / many == pytest.approx(percent / 100, abs=0.01), size
    assert sum(order.rush for order in orders) / many == pytest.approx(0.10, abs=0.006)
    for name, known in (("colour", 5), ("model", 12)):
        counted = Counter(getattr(order, name) for order in orders)
        assert len(counted) == known
        assert all(n / many == pytest.approx(1 / known, abs=0.01) for n in counted.values())

    # On Monday morning 70% of the bikes are there. The others come at any moment until 22:00.
    first = sum(
        order.quantity for week in weeks for day, order in week if day == order.release == 0
    )
    assert first / (120 * 1250) == pytest.approx(0.70, abs=0.015)
    later = [(day, order.release) for week in weeks for day, order in week if day or order.release]
    assert min(minute for _, minute in later) >= 1 and max(minute for _, minute in later) == 14 * 60
    by_day = Counter(day for day, _ in later)
    assert all(by_day[day] / len(later) == pytest.approx(0.2, abs=0.015) for day in range(5))


@pytest.mark.parametrize("kind", KINDS)
def test_an_order_is_due_after_as_many_working_days_as_decided(large: Factory, kind: Kind) -> None:
    normal = Runs(large, "tuning").run(4)
    run = Runs(large, "tuning").run(4, kind)
    waits: dict[bool, list[float]] = {True: [], False: []}
    for order in [order for day in run.days for order in day.orders]:
        waits[order.rush].append(open_minutes_to_deadline(order) / 960)
    decided = {"calm": (15, 20), "normal": (10, 15), "hard": (5, 10)}
    for rush, days in waits.items():
        shortest, longest = (5, 10) if rush else decided[kind]
        assert shortest - 0.01 < min(days) < shortest + 0.3
        assert longest - 0.3 < max(days) < longest + 0.01
        assert statistics.mean(days) == pytest.approx((shortest + longest) / 2, abs=0.5)

    # Nothing else is different, and the rush orders are due at the same time.
    def without_deadlines(run: Run) -> list[Order]:
        return [
            order if order.rush else order.model_copy(update={"deadline": 0})
            for day in run.days
            for order in day.orders
        ]

    assert without_deadlines(run) == without_deadlines(normal)
    assert (run.variation, run.breakdowns) == (normal.variation, normal.breakdowns)


def test_a_deadline_counts_the_hours_the_factory_is_open(large: Factory) -> None:
    # Open from 08:00 to 24:00. The example of D-028: 60 min of work, twice, asked at 23:00.
    assert after_open_minutes(large, 15 * 60, 120) == 1440 + 60  # 09:00 the next day
    assert after_open_minutes(large, 15 * 60, 60) == 16 * 60  # midnight, not 08:00
    # 23:00 on day 1 + 1 h + two whole days of 16 h + 1 h: 09:00 on day 4.
    assert after_open_minutes(large, 15 * 60, 34 * 60) == 3 * 1440 + 60


def test_after_the_last_new_order_nothing_breaks_but_repairs_and_bikes_go_on(
    large: Factory,
) -> None:
    last_morning = 15 * 1440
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
    week = ["run", "--week", "3", "--pool", "tuning", "--kind", "hard", "--days", "2"]

    assert main(week) == 0
    assert "Tuning run 3, hard" in capsys.readouterr().out

    assert main([*week, "--order", "day 1 O1", "--save", str(tmp_path)]) == 0
    assert str(tmp_path) in capsys.readouterr().out  # says what it wrote, also here
    files = [tmp_path / f"tuning-3-hard-day-{day}.json" for day in range(1, 14)]
    saved = tuple(load_day(file, large) for file in files)
    assert saved == Runs(large, "tuning").run(3, "hard", days=2).days

    # An option that would change nothing is refused instead of ignored.
    assert main(["run", str(files[0]), "--kind", "calm"]) == 2
    assert main([*week, "--seed", "2"]) == 2
