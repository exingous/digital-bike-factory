"""The world changes without a word (D-077): demand, prices, wages and large orders."""

from pathlib import Path

import bikefactory_core

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY
from bikefactory.rules import RuleName, method_called
from bikefactory.runs import Run, Runs, luck_for_rust
from bikefactory.simulator import DeliveryEvent

DATA = Path(__file__).parents[1] / "data"
SURPRISES = load_factory(DATA / "factory-with-surprises.json")
CALM = load_factory(DATA / "factory-with-slow-wishes.json")  # the same without surprises
A_WEEK = 5 * MINUTES_PER_DAY


def what_happens(factory: Factory, number: int, weeks: int) -> list[tuple[int, str, int]]:
    """Week from 1, kind and size of all that happens in a run."""
    luck = luck_for_rust(factory)
    return bikefactory_core.MadeUpRun.long(
        luck, "tuning", number, "normal", weeks, None
    ).surprises()


def test_surprises_come_as_often_and_as_large_as_the_file_says() -> None:
    # One bike a day: what happens does not depend on the orders, and they are drawn much faster.
    factory = SURPRISES.model_copy(update={"bikes_per_day": 1})
    happened = [it for number in range(1, 301) for it in what_happens(factory, number, 156)]
    weeks = 300 * 156
    # Once in so many weeks, and from and to. The average size lies in the middle, and 0 percent is
    # never drawn: of -30 to 40 the 70 others add up to 355, of -10 to 25 the 35 others to 270.
    promised = {
        "demand": (90, -30, 40, 355 / 70),
        "price": (40, -10, 25, 270 / 35),
        "wages": (52, 2, 6, 4.0),
        "large order": (26, 2, 5, 3.5),
    }
    for kind, (once_in, smallest, largest, average) in promised.items():
        sizes = [size for _, its_kind, size in happened if its_kind == kind]
        # 95 times in 100 a count is within 1.96 times the square root of what is expected.
        expected = weeks / once_in
        assert abs(len(sizes) - expected) < 1.96 * expected**0.5, kind
        assert (min(sizes), max(sizes)) == (smallest, largest), kind
        # And so is the average size, within 1.96 spreads of evenly drawn numbers.
        margin = 1.96 * (largest - smallest) / (12 * len(sizes)) ** 0.5
        assert abs(sum(sizes) / len(sizes) - average) < margin, kind


def test_a_longer_run_has_the_same_surprises_and_a_run_of_3_weeks_has_none() -> None:
    short, long = what_happens(SURPRISES, 3, 30), what_happens(SURPRISES, 3, 156)
    assert short and long[: len(short)] == short
    for number in range(1, 30):  # in many of them something would happen in 3 weeks
        assert Runs(SURPRISES, "tuning").run(number).days == Runs(CALM, "tuning").run(number).days


def bikes_of_each_week(run: Run) -> list[int]:
    weeks = [0] * (len(run.days) // 5)
    for number, day in enumerate(run.days):
        weeks[number // 5] += sum(order.quantity for order in day.orders)
    return weeks


def test_the_orders_follow_a_jump_of_demand_and_a_large_order_brings_days_of_work_at_once() -> None:
    number, weeks = 5, 80
    happened = what_happens(SURPRISES, number, weeks)
    jumps = {week: size for week, kind, size in happened if kind == "demand"}
    large = {week: days for week, kind, days in happened if kind == "large order"}
    assert jumps and large
    with_them = Runs(SURPRISES, "tuning").long_run(number, weeks)
    without = Runs(CALM, "tuning").long_run(number, weeks)

    level = 1.0
    calm_weeks, its_weeks = bikes_of_each_week(without), bikes_of_each_week(with_them)
    for week, (calm, ordered) in enumerate(zip(calm_weeks, its_weeks, strict=True), start=1):
        level *= 1 + jumps.get(week, 0) / 100
        extra = ordered - calm * level
        if week in large:
            # So many days of usual orders: a day of this week is about a fifth of it, and at most
            # 15 percent more or less.
            assert 0.8 < extra / (large[week] * calm * level / 5) < 1.25
        else:
            assert abs(extra) < 2, week


def known_until(run: Run, method: RuleName, minute: int) -> tuple[list[object], int]:
    """What happened before this minute, and what a usual day was expected to bring then."""
    played = run.start()
    played.play(method_called(method, run.factory).rule)
    return [event for event in played.log() if event.minute < minute], played.season


def test_nobody_is_told_before_it_happens() -> None:
    # The first surprise of run 116 is a fall of demand in week 6, that of run 41 a price in week 7.
    for number, week, kind in ((116, 6, "demand"), (41, 7, "price")):
        happened = what_happens(SURPRISES, number, week)
        assert [(w, k) for w, k, _ in happened] == [(week, kind)]
        monday = (week - 1) * A_WEEK
        methods: tuple[RuleName, ...] = ("expert", "network", "genetic")
        for method in methods:
            with_it = Runs(SURPRISES, "tuning").long_run(number, week)
            without = Runs(CALM, "tuning").long_run(number, week)
            before = known_until(with_it, method, monday)[0]
            assert before == known_until(without, method, monday)[0], (number, method)


def test_a_jump_is_only_expected_when_the_orders_show_it() -> None:
    """Demand rises by 30 percent in every week of the run, and nothing else happens."""
    surprises = SURPRISES.surprises
    assert surprises is not None
    every_week = {"once_in_weeks": 1, "from_percent": 30, "to_percent": 30}
    never = {"once_in_weeks": 10**9}
    only_jumps = surprises.model_copy(
        update={
            "demand_jumps": surprises.demand_jumps.model_copy(update=every_week),
            "part_prices": surprises.part_prices.model_copy(update=never),
            "wage_rises": surprises.wage_rises.model_copy(update=never),
            "large_orders": surprises.large_orders.model_copy(update=never),
        }
    )
    factory = SURPRISES.model_copy(update={"surprises": only_jumps})

    def expected_in_the_last_week(factory: Factory, weeks: int) -> int:
        run = Runs(factory, "tuning").long_run(1, weeks).start()
        run.play(method_called("expert", factory).rule)
        return run.season

    # Until the orders of four weeks are there, only the season is expected, as if nothing had
    # happened, although demand is already 2.9 times as high.
    assert expected_in_the_last_week(factory, 4) == expected_in_the_last_week(CALM, 4)
    # Then the four weeks before show it: they brought 1.3, 1.7, 2.2 and 2.9 times as much.
    assert expected_in_the_last_week(factory, 5) > 1.7 * expected_in_the_last_week(CALM, 5)


def test_the_run_names_afterwards_what_happened_and_pays_the_new_prices_and_wages() -> None:
    """In the first 8 weeks of run 34 one part gets 15 percent dearer in week 3, and wages rise by 4
    percent in week 6."""
    assert what_happens(SURPRISES, 34, 8) == [(3, "price", 15), (6, "wages", 4)]
    run = Runs(SURPRISES, "tuning").long_run(34, 8).start()
    run.play(method_called("expert", SURPRISES).rule)

    price, wages = run.what_happened()
    assert price[0] == 3 and price[1].startswith("the price of ")
    assert wages == (6, "wages rise 4% for good")

    # A day's wages are 4 percent more from the Monday of week 6 on.
    entries = run.entries()
    assert entries is not None
    paid = [-entry.cents for entry in entries if entry.reason == "wages"]
    assert paid[5 * 5] == round(1.04 * paid[5 * 5 - 1])

    # From week 3 on the materials of one part cost 15 percent more, and all others what they did.
    assert SURPRISES.stock is not None
    dearer = set()
    for event in run.log():
        if isinstance(event, DeliveryEvent) and event.what == "bought":
            bought = event.delivery
            if bought.express or bought.amount < 1_000:
                continue
            more = round(100 * (bought.paid / bought.amount - 1))
            assert more in (0, 15)
            if more:
                assert event.minute >= 2 * A_WEEK
                dearer.add(bought.material)
    part = price[1].removeprefix("the price of ").split(" rises")[0]
    materials = SURPRISES.stock.materials
    names = {name for name, it in materials.items() if part in (name, it.kind_of)}
    assert dearer and all(any(material.startswith(name) for name in names) for material in dearer)
