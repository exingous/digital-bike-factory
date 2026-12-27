"""Who buys the material, and how much of it (D-065)."""

import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pytest
from test_money import a_day, one_worker
from test_rules import network
from test_stock import FRAMES

from bikefactory.aim import aim
from bikefactory.factory import Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY, Day, bikes_in_a_row
from bikefactory.rules import (
    FACTS,
    MORE_FACTS,
    SOONER_FACTS,
    STOCK_FACTS,
    ExpertSettings,
    Rule,
    Weights,
    load_expert,
    new_network,
)
from bikefactory.runs import Runs
from bikefactory.simulator import Delivery, DeliveryEvent, Event, Simulation, play_many

ROOT = Path(__file__).parents[1]
WITH_STOCK = load_factory(ROOT / "data/factory-with-stock.json")
NEEDED = "needed by all orders that are known"


def weights(changed: dict[str, float]) -> Weights:
    """The genetic algorithm that has these weights, and 0 for every other fact."""
    names = *FACTS, *MORE_FACTS, *SOONER_FACTS, *STOCK_FACTS
    return Weights(dict.fromkeys(names, 0.0) | changed)


def bought(run: Simulation) -> Iterator[tuple[int, Delivery]]:
    """The day and the purchase. What the run begins with was there before."""
    for event in run.log():
        if isinstance(event, DeliveryEvent) and event.what == "bought":
            day = event.minute // MINUTES_PER_DAY + 1
            yield from [(day, event.delivery)] if event.delivery.arrives > event.minute else []


# A usual day needs one frame. It is there after 4 days, or after 1 day by express. The run begins
# with 3, and the warehouse holds 10. One bike is ordered on day 1 and two on day 2, and all are
# built on the same day. In the lists: day, frames, whether by express.
EXAMPLES: dict[str, tuple[list[Rule], list[tuple[int, int, bool]]]] = {
    # Up to 3 frames. By express what could be missing today and tomorrow, 2 in all.
    "whoever never learned to buy leaves it to the simple rule": (
        [
            "closest-deadline",
            Weights(dict.fromkeys(FACTS, 0.0)),
            new_network(1, with_more=True, with_sooner=True),
        ],
        [(2, 1, False), (3, 2, True)],
    ),
    # A score of 0 is once what is used until the delivery is there, today included: 5 frames, and 2
    # by express. Day 1: 3 are there. Day 2: 2 are there and 2 on their way. Day 3: none is there,
    # and 3 come later than an express delivery.
    "a score of 0 buys for the days until the delivery": (
        [weights({}), network({}, stock=True)],
        [(1, 2, False), (2, 1, False), (3, 2, True)],
    ),
    # A score of -1 is half of that, here only by express: 1 frame.
    "a lower score buys less": (
        [
            weights({"by express": -1}),
            network({("by express", 0): 1, ("own 0", 0): 1, ("last", 0): -1}, stock=True),
        ],
        [(1, 2, False), (2, 1, False), (3, 1, True), (3, 1, False)],
    ),
    # 1 more for each day of use that the known orders need. Day 1: one bike, so twice as much, up
    # to 4 by express and to 10 in all. Day 2: two bikes, so 4 times as much, but only one more
    # fits.
    # Day 3: none is ordered, 2 are there and 6 on their way.
    "a higher score buys more, until the warehouse is full": (
        [
            weights({NEEDED: 10}),
            network({(NEEDED, 0): 10, ("own 0", 0): 1, ("last", 0): 1}, stock=True),
        ],
        [(1, 1, True), (1, 6, False), (2, 1, True)],
    ),
}


@pytest.mark.parametrize("example", EXAMPLES)
def test_everybody_buys_as_worked_out_by_hand(example: str) -> None:
    content = json.loads(one_worker(60).model_dump_json())
    stock = FRAMES | {"warehouse_m3": 4}
    content |= {"bikes_per_day": 1, "breakdowns": {}, "stock": stock}
    content["money"]["repair_parts"] = {}
    factory = Factory.model_validate(content)
    bike = {"model": "City", "deadline": "24:00"}
    days = [
        Day.model_validate(a_day(*orders), context={"factory": factory})
        for orders in ([bike], [bike, bike], [], [])
    ]
    exactly = {"day 1 O1": {"Paint": 100}, "day 2 O1": {"Paint": 100}, "day 2 O2": {"Paint": 100}}

    rules, expected = EXAMPLES[example]
    for rule in rules:
        run = Simulation(factory, days, exactly, [])
        run.play(rule)
        frames = [(day, one.amount / 45_000, one.express) for day, one in bought(run)]
        assert frames == expected, type(rule).__name__
        assert run.choices_made()[-1] == 4  # one material on 4 mornings


def test_the_last_room_goes_to_what_covers_the_smallest_share_of_its_delivery() -> None:
    """A usual day needs the frame and the paint of one bike, $225 each. A normal delivery of paint
    is there after 2 days and one of frames after 8: with today, 3 days and 9 days. The run begins
    with paint for 2 of the 3 and frames for 7 of the 9. More days of frames are missing, two and
    not one, but the paint covers less: 67%, and the frames 78%.

    There they take 0.2 and 2.8 m³, so 0.5 of the 3.5 m³ are free. The paint for one day takes 0.1,
    and the rest holds one of the two frames. If frames came first, they would take all of it."""
    content = json.loads(one_worker(60).model_dump_json())
    [about] = FRAMES["materials"].values()
    frames = about | {"normal_days": 8, "express_days": 2, "m3_for_a_bike": 0.4, "buy_for_days": 7}
    paint = about | {"normal_days": 2, "express_days": 1, "m3_for_a_bike": 0.1, "buy_for_days": 2}
    stock = FRAMES | {"warehouse_m3": 3.5, "materials": {"Frames": frames, "Paint": paint}}
    content |= {"bikes_per_day": 1, "breakdowns": {}, "stock": stock}
    content["money"]["repair_parts"] = {}
    factory = Factory.model_validate(content)
    day = Day.model_validate(
        a_day({"model": "City", "deadline": "24:00"}), context={"factory": factory}
    )
    for rule in (weights({}), network({}, stock=True)):  # both want what is used until then
        run = Simulation(factory, [day], {"O1": {"Paint": 100}}, [])
        run.play(rule)
        purchases = [(one.material, one.amount, one.express) for _, one in bought(run)]
        assert purchases == [("Paint", 22_500, False), ("Frames", 22_500, False)]


def test_no_fact_about_material_can_be_taken_away_without_changing_what_an_ai_does() -> None:
    """It plays once with all these facts at 0, and once with a single one that counts."""
    [start] = Runs(WITH_STOCK, "tuning").started([1001])

    def plays(rule: Rule) -> list[Event]:
        run = start.copy()
        run.play(rule, stop_at=6_000)  # three days
        return run.log()

    # The facts about a job only matter where something runs out, so there it buys a 64th.
    little = weights({"buying: always 1": -6})
    numbers: dict[tuple[str, int], float] = {
        ("buying: always 1", 1): 6,
        ("own 1", 1): 1,
        ("last", 1): -1,
    }
    without = {
        "material": (plays(little), plays(network(numbers, stock=True))),
        "buying": (plays(weights({})), plays(network({}, stock=True))),
    }
    changes_nothing = []
    for name, group in STOCK_FACTS.items():
        about_a_job = group == "material"
        one_counts = weights({**(little.root if about_a_job else {}), name: 10})
        passed_on = {(name, 0): 10, ("own 0", 0): 1, ("last", 0): 1}
        one_is_read = network({**(numbers if about_a_job else {}), **passed_on}, stock=True)
        both: list[Rule] = [one_counts, one_is_read]
        for rule, log in zip(both, without[group], strict=True):
            if plays(rule) == log:
                changes_nothing.append((name, type(rule).__name__))
    assert changes_nothing == []


def test_a_new_network_buys_enough_to_learn_from_and_each_one_differently() -> None:
    """If it bought nothing, every run would be the same disaster, and nothing in it would tell a
    good change from a bad one. If all came by express, it would be another one.

    The limits have room: 40 new networks had 1.05 times what is needed or more without express, and
    by express at most 0.22 of what they bought normally. When the answer was tried as a number of
    days, 12 of them had at most 0.6 of what is needed: hardly more than what a run begins with."""
    run = Runs(WITH_STOCK, "tuning").run(1001)
    assert WITH_STOCK.money
    prices = WITH_STOCK.money.bikes
    needed = sum(100 * prices[bike.model].materials for bike in bikes_in_a_row(run.days))
    start = run.start()
    begins_with = sum(one.there for one in start.stock().values())
    seen = set()
    for seed in range(1, 11):
        played = start.copy()
        played.play(new_network(seed, with_stock=True))
        amounts = Counter[bool]()
        for _, one in bought(played):
            amounts[one.express] += one.amount
        assert begins_with + amounts[False] > 0.8 * needed, seed
        assert amounts[True] < amounts[False], seed
        seen.add((amounts[False], amounts[True]))
    assert len(seen) == 10


def test_the_expert_rule_earns_more_by_buying_than_when_the_simple_rule_buys_for_it() -> None:
    expert = load_expert(ROOT / "data/expert-rule.json").rule
    assert isinstance(expert, ExpertSettings)
    no_way_to_buy = {"days_to_spare": None, "express_days_to_spare": None}
    runs = Runs(WITH_STOCK, "tuning").started(range(1001, 1005))  # not tuned on these
    played = play_many(runs, [expert, expert.model_copy(update=no_way_to_buy)])
    for buys, simple in zip(*played, strict=True):
        assert aim(buys) > aim(simple) + 5_000
