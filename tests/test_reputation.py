"""Late orders cost reputation, and with it future orders (D-066)."""

import json
import random
from collections import Counter
from pathlib import Path

import pytest
from random_days import needing_reputation, small_day, small_factory, with_reputation
from test_money import a_day, one_worker

from bikefactory.cli import main
from bikefactory.factory import load_factory
from bikefactory.orders import (
    MINUTES_PER_DAY,
    Order,
    bikes_in_a_row,
    open_minutes,
    orders_in_a_row,
)
from bikefactory.rules import load_expert
from bikefactory.runs import Runs
from bikefactory.simulator import Simulation, draw_variation

ROOT = Path(__file__).parents[1]
WITH_REPUTATION = ROOT / "data/factory-with-reputation.json"
WEEK = 5 * MINUTES_PER_DAY


def test_three_weeks_and_the_pay_at_the_end_agree_with_the_example_worked_by_hand(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Ana builds a bike in an hour. It is sold for $600 and its material costs $450, so it leaves
    $150. A usual week brings 5 x 2 = 10 bikes, so each late one takes off 25 / 10 = 2.5 points."""
    factory = json.loads(one_worker(60).model_dump_json())
    factory |= {"bikes_per_day": 2, "breakdowns": {}}
    factory["money"]["repair_parts"] = {}
    factory["reputation"] = json.loads(WITH_REPUTATION.read_text("utf-8"))["reputation"]
    (tmp_path / "factory.json").write_text(json.dumps(factory), "utf-8")

    def bikes(name: str, quantity: int, due_day: int, at: int, needs: float) -> dict[str, object]:
        """`at`: minutes after the opening, on the so many-th day after the order."""
        due = due_day * MINUTES_PER_DAY + at
        about = {"id": name, "model": "City", "needs_reputation": needs}
        return about | {"quantity": quantity, "deadline": due}

    mondays = {
        1: [bikes("late", 2, 0, 30, 100), bikes("in-time", 3, 1, 0, 100)],
        # 2 are due on the next Monday. Those that never came would have been late.
        6: [bikes("exactly", 2, 5, 0, 95), bikes("too-much", 3, 0, 0, 95.01)],
        11: [
            bikes("late-too", 2, 0, 30, 0),
            bikes("fine", 1, 1, 0, 97),
            bikes("gone", 2, 0, 0, 98),
        ],
    }
    files = []
    for day in range(1, 16):
        files.append(str(tmp_path / f"day-{day}.json"))
        Path(files[-1]).write_text(json.dumps(a_day(*mondays.get(day, []))), "utf-8")

    def shown(command: str, *more: str) -> str:
        assert main([command, *files, "--factory", str(tmp_path / "factory.json"), *more]) == 0
        return "\n".join(" ".join(line.split()) for line in capsys.readouterr().out.splitlines())

    run = shown("run")
    for line in (
        "On time: 6 of 10 bikes, 60.0%",
        # A late bike wins half a point, and nothing from 8 hours on: 30 minutes late 0.469, and 90
        # minutes 0.406. Both twice: 1.75. With the 6 on time 7.75 of 10. Nobody else counts.
        "Score: 77.5 of 100",
        # On the 3 Mondays 1 + 2 + 3 + 4 + 5, 1 + 2 and 1 + 2 + 3: 24 hours for 10 bikes.
        "Time in the factory: 2h24 per bike on average, from its order, nights left out",
        # Reputation, ordered, stayed away, lost at $150, due, late.
        "1 100.0% 5 0 $0 5 2",  # 2 x 2.5 = 5 points less, however many were due
        "2 95.0% 2 3 $450 0 0",  # none was late: 2 points more
        "3 97.0% 3 2 $300 5 2",  # the 2 of week 2 are due now, and 3 new ones: 5 points less
        # 92, 94, 96 and 98%: 8 + 6 + 4 + 2 = 20% of a usual week are 2 bikes. Then it is at 100%.
        "4 to 7 from 92.0% - 2 $300 - -",
    ):
        assert line in run.splitlines(), run
    assert (
        "This customer only orders with a reputation of 95.01% or more,\n"
        "and in week 2 it was at 95.00%." in shown("run", "--order", "day 6 too-much")
    )
    # Late by 30 and by 90 minutes, twice: 6 hours that have begun, for 5% of $600 each.
    # 10 x 150 - 180 - 300 = 1,020.
    money = shown("money")
    assert "\nProfit: $1,020.00" in money
    assert "who stay away after week 3, the last one with orders" in " ".join(money.split())
    for amount in (
        "Sales $6,000.00 $545.45 $600.00 10 bikes, 5 never ordered",
        "Late orders -$180.00 -$16.36 -$18.00 4 late, 0 never finished",
        "Customers lost -$300.00 -$27.27 -$30.00 until the reputation is back at 100%",
    ):
        assert amount in money.splitlines(), money


def test_an_order_comes_as_a_whole_and_only_if_the_weeks_before_it_were_good_enough() -> None:
    """In small factories with odd numbers, against the rule written a second time."""
    met = Counter[str]()
    for seed in range(60):
        luck = random.Random(seed)
        factory = with_reputation(luck, small_factory(luck))
        days = [small_day(luck, factory) for _ in range(luck.choice([4, 12, 16]))]
        days = needing_reputation(luck, days)
        run = Simulation(factory, days, draw_variation(factory, days, seed))
        run.play(luck.choice(["closest-deadline", "quickest-first"]))

        rules, on_time = factory.reputation, run.on_time()
        assert rules and factory.money
        prices = factory.money.bikes.values()
        a_bike = sum(100 * (bike.price - bike.materials) for bike in prices) / len(prices)
        orders, bikes = orders_in_a_row(days), bikes_in_a_row(days)
        closes = (len(days) - 1) * MINUTES_PER_DAY + open_minutes(factory)
        last_order = max(order.release for order in orders) // WEEK
        last_due = max(bike.deadline for bike in bikes) // WEEK
        reputation, week, lost = float(rules.starts_at), 0, 0.0
        while week <= max(last_order, last_due) or reputation < 100:
            for order in orders:
                if order.release // WEEK == week:
                    came = {bike in on_time for bike in order.bikes}
                    # After the last closing nobody hears of an order: it counts as not built.
                    comes = order.needs_reputation <= reputation or order.release > closes
                    assert came == {comes}, (seed, order)
                    met["came" if True in came else "stayed away"] += 1
            if week > last_order:
                lost += factory.bikes_per_day * 5 * (100 - reputation) / 100 * a_bike
            due = [on_time[b.id] for b in bikes if b.deadline // WEEK == week and b.id in on_time]
            met["a week with some late"] += 0 < sum(due) < len(due)
            if all(due):
                reputation = min(100, reputation + rules.rises_if_none_is_late)
            else:
                a_late_bike = rules.falls_if_all_are_late / (factory.bikes_per_day * 5)
                reputation = max(0, reputation - a_late_bike * due.count(False))
                met["nothing left"] += reputation == 0
            week += 1
        entries, summary = run.entries(), run.summary()
        assert entries and summary and summary.profit is not None
        paid = [entry.cents for entry in entries if entry.reason == "lost customers"]
        assert -sum(paid) == pytest.approx(lost, abs=0.5 * week)  # each week is rounded
        met["paid at the end"] += len(paid)
    assert len(met) == 5 and min(met.values()) >= 5, met


def test_two_methods_with_the_same_reputation_meet_the_same_orders() -> None:
    """In the large factory, that begins with 80%. One method has every bike on time, the other one
    not. In the first two weeks nobody can tell them apart."""
    factory = load_factory(WITH_REPUTATION)
    assert factory.reputation
    factory = factory.model_copy(
        update={"reputation": factory.reputation.model_copy(update={"starts_at": 80})}
    )
    runs = Runs(factory, "tuning")
    planned = runs.run(1)

    def met(rule: str) -> tuple[list[float], list[set[str]]]:
        [quick], slow = runs.started([1]), planned.start()  # made up by Rust, or from the days
        for run in (quick, slow):
            run.play(rule)  # type: ignore[arg-type]
        assert quick.log() == slow.log() and quick.entries() == slow.entries()
        came, weeks = quick.finished(), quick.reputation()
        assert weeks
        by_week: list[set[str]] = [set(), set(), set()]
        for bike in bikes_in_a_row(planned.days):
            if bike.id in came:
                by_week[bike.release // WEEK].add(bike.id)
        return [week.reputation for week in weeks[:3]], by_week

    (good, of_good), (bad, of_bad) = met("closest-deadline"), met("quickest-first")
    assert good == [80, 82, 84] and bad[:2] == [80, 82] and bad[2] < 82
    assert of_good[:2] == of_bad[:2]
    assert of_bad[2] < of_good[2]  # it loses some, and gets none that the other one doesn't
    # 80, 82 and 84 of 100 customers order. An order is for up to 25 bikes, so it is not exact.
    came = [len(bikes) / 1250 for bikes in of_good]
    assert came == pytest.approx([0.80, 0.82, 0.84], abs=0.06)


def test_a_method_that_is_never_late_plays_and_earns_as_without_the_rule() -> None:
    rule = load_expert(ROOT / "data/expert-rule.json").rule
    kinds = (ROOT / "data/factory.json", WITH_REPUTATION)
    without, with_rule = (Runs(load_factory(file), "tuning").run(2) for file in kinds)
    # The same orders, and the same luck with everything else.
    assert with_rule.variation == without.variation
    assert with_rule.breakdowns == without.breakdowns

    def but_for_the_reputation(orders: list[Order]) -> list[Order]:
        return [order.model_copy(update={"needs_reputation": 0}) for order in orders]

    orders = [orders_in_a_row(run.days) for run in (without, with_rule)]
    assert orders[0] != orders[1]
    assert orders[0] == but_for_the_reputation(orders[1])

    played = [run.start() for run in (without, with_rule)]
    for run in played:
        run.play(rule)
    assert all(played[0].on_time().values())
    assert played[0].log() == played[1].log()
    assert played[0].entries() == played[1].entries()


def test_a_run_that_is_stopped_and_copied_keeps_its_reputation() -> None:
    [original] = Runs(load_factory(WITH_REPUTATION), "tuning").started([3])
    original.play("quickest-first", stop_at=2 * WEEK + 100)  # after the first fall
    copy = original.copy()
    copy.play("quickest-first")
    original.play("quickest-first")

    [whole] = Runs(load_factory(WITH_REPUTATION), "tuning").started([3])
    whole.play("quickest-first")
    weeks = whole.reputation()
    assert weeks and weeks[2].reputation < 100
    assert original.reputation() == copy.reputation() == weeks
    assert original.log() == copy.log() == whole.log()
