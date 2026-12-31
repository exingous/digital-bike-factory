"""Finished bikes that may wait beside their machine (D-075), worked out by hand."""

import json
import random
from collections import Counter
from pathlib import Path

from random_days import (
    cramped,
    small_breakdowns,
    small_day,
    small_factory,
    with_carts,
    with_conversions,
    with_large_machines,
)
from test_simulated_day import as_planned, orders, rides, story_of, with_a_mechanic, with_one_cart

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import Day
from bikefactory.report import summary
from bikefactory.rules import (
    ALL_FACTS,
    CART_FACTS,
    LATELY_FACTS,
    REPUTATION_FACTS,
    ExpertSettings,
    Rule,
    Weights,
    load_expert,
)
from bikefactory.simulator import (
    BlockedEvent,
    Breakdown,
    CartRuleEvent,
    Event,
    RideEvent,
    Simulation,
    draw_variation,
)

ROOT = Path(__file__).parents[1]
EXPERT = load_expert(ROOT / "data/expert-rule.json").rule


def one_place_before_the_weld(**changes: object) -> Factory:
    """The tiny factory with one cart: a minute to cut, 40 to weld, one place before the weld."""
    return with_one_cart(
        load_factory(ROOT / "data/tiny-factory.json"),
        **changes,
        bikes_may_wait_beside=True,
        waiting_places_per_machine={"Weld": 1},
        models={"City": {"minutes": {"Cut": 1, "Weld": 40}}},
        workers={
            "Ana": {"shift": "Day", "speed": {"Cut": 1.0}},
            "Ben": {"shift": "Day", "speed": {"Weld": 1.0}},
        },
    )


def four_bikes(rule: Rule) -> Simulation:
    factory = one_place_before_the_weld()
    day = orders(factory, {}, {}, {}, {})
    run = Simulation(factory, day, as_planned(factory, day), ())
    run.play(rule)
    return run


def test_with_a_yes_the_machine_goes_on_and_the_bike_still_reaches_its_next_step() -> None:
    assert isinstance(EXPERT, ExpertSettings)
    today = four_bikes(EXPERT.model_copy(update={"bikes_may_wait_beside": False}))
    # As always: O2 has no place until Ben starts O1 at 4, O3 none until he starts O2 at 44, and
    # O4 none until 84. The machine that cuts them can do nothing else meanwhile.
    assert story_of("cut", today) == [
        *[(0, "start"), (1, "end")],
        *[(1, "start"), (2, "end"), (2, "blocked"), (4, "moved on")],
        *[(4, "start"), (5, "end"), (5, "blocked"), (44, "moved on")],
        *[(44, "start"), (45, "end"), (45, "blocked"), (84, "moved on")],
    ]
    # With a yes O2 goes beside the machine as soon as the cart has taken O1 from there, at 3. O3 is
    # cut by 4, but O2 stands there, without a place. It gets one at 4 and is fetched at 6, so O3
    # goes beside and O4 is cut by 7, not by 45. There is room for one, so O4 stays on the machine
    # until O3 has been fetched at 46.
    run = four_bikes(EXPERT)
    assert story_of("cut", run) == [
        *[(0, "start"), (1, "end")],
        *[(1, "start"), (2, "end"), (2, "blocked"), (3, "put beside")],
        *[(3, "start"), (4, "end"), (4, "blocked"), (4, "moved on"), (6, "put beside")],
        *[(6, "start"), (7, "end"), (7, "blocked"), (44, "moved on"), (46, "put beside")],
        (84, "moved on"),
    ]
    assert rides(run) == rides(today)  # the carts fetch each of them as before
    assert run.finished() == today.finished() == {"O1": 44, "O2": 84, "O3": 124, "O4": 164}
    said = " ".join(summary(run.factory, [orders(run.factory, {}, {}, {}, {})], run).split())
    assert "may wait beside their machine every day. Bikes waited beside their machine 3" in said


def test_it_takes_a_clear_yes_and_whoever_never_learned_it_says_no() -> None:
    def says_yes(rule: Rule) -> bool:
        [said] = [e.what for e in four_bikes(rule).log() if isinstance(e, CartRuleEvent)]
        return said == "may wait beside"

    def weighing(weight: float) -> Weights:
        return Weights(dict.fromkeys(ALL_FACTS, 0.0) | {"carts: always 1": weight})

    assert says_yes(EXPERT)
    assert not says_yes("oldest-first")
    assert not says_yes("closest-deadline")
    assert not says_yes("quickest-first")
    assert says_yes(weighing(0.6))
    assert not says_yes(weighing(0.4))
    later = CART_FACTS.keys() | REPUTATION_FACTS.keys() | LATELY_FACTS.keys()
    assert not says_yes(Weights(dict.fromkeys(ALL_FACTS.keys() - later, 1.0)))


def test_the_report_says_on_which_days_bikes_might_wait_beside_and_on_the_others_none_does() -> (
    None
):
    factory = one_place_before_the_weld()
    days = [orders(factory, {}, {}, {}, {}) for _ in range(5)]
    run = Simulation(factory, days, draw_variation(factory, days, 0), ())
    answers = iter([True, True, False, False, False])
    while run.asks_about_carts() or run.trios():
        if run.asks_about_carts():
            run.say_for_carts(next(answers))
        else:
            run.choose(0)
    put = [e.minute // 1440 for e in run.log() if e.what == "put beside"]
    assert set(put) == {0, 1}
    said = " ".join(summary(factory, days, run).split())
    assert "may wait beside their machine on Monday and Tuesday, not from Wednesday on." in said


def test_a_machine_is_not_converted_while_a_bike_waits_beside_it_for_room() -> None:
    conversions = {
        "allowed": True,
        "families": [["Cut", "Weld"]],
        "minutes": 30,
        "missed_after_hours": 1,
    }
    with_max = with_a_mechanic(load_factory(ROOT / "data/tiny-factory.json"))
    factory = one_place_before_the_weld(
        mechanics=json.loads(with_max.model_dump_json())["mechanics"],
        breakdowns=json.loads(with_max.model_dump_json())["breakdowns"],
        conversions=conversions,
    )
    day = orders(factory, {}, {}, {}, {})
    # The paint machine breaks at 3, so the mechanic is asked again what to do then.
    breaks = Breakdown(3, "paint", "small", hands_on_minutes=30)
    run = Simulation(factory, day, as_planned(factory, day), (breaks,))
    offered: dict[int, list[str]] = {}
    while run.asks_about_carts() or run.conversions() or run.repairs() or run.trios():
        if run.asks_about_carts():
            run.say_for_carts(True)
        elif changes := run.conversions():
            offered.setdefault(run.now, []).extend(change.machine for change in changes)
            run.convert(None)
        elif run.repairs():
            run.send_mechanic(0)
        else:
            run.choose(0)
    assert sorted(offered[0]) == ["cut", "weld"]
    assert offered[3] == ["weld"]  # O2 stands beside the machine that cut it, without a place


def check_spots(factory: Factory, log: list[Event]) -> int:
    """Nobody is put beside on a no, and never more beside a machine than it works on at once.
    Returns how many were put there."""
    works_on = {machine.id: machine.bikes for machine in factory.machines}
    # Machine -> those that were put beside it, and when a cart takes each away.
    spots: dict[str, dict[str, int | None]] = {machine: {} for machine in works_on}
    allowed, put = False, 0
    for event in log:
        if isinstance(event, CartRuleEvent):
            allowed = event.what == "may wait beside"
        elif isinstance(event, BlockedEvent) and event.what == "put beside":
            spot = spots[event.machine]
            for order, gone in list(spot.items()):
                if gone is not None and gone <= event.minute:
                    del spot[order]
            spot[event.order] = None
            put += 1
            assert allowed and len(spot) <= works_on[event.machine], event
        elif isinstance(event, RideEvent) and event.ride.order in spots[event.ride.machine]:
            spots[event.ride.machine][event.ride.order] = event.ride.fetches
    return put


def test_the_factory_never_locks_up_with_bikes_beside_the_machines() -> None:
    """Cramped factories with slow carts, large machines, breakdowns and conversions, where
    everything is answered by chance, also whether bikes may wait beside. All get finished."""
    rest = [Day(id="rest", seed=0, orders=())] * 90
    put = 0
    for seed in range(300):
        luck = random.Random(f"beside {seed}")
        factory = cramped(luck, small_factory(luck))
        if seed % 2:
            factory = with_conversions(luck, factory)
        if seed % 3 == 0:
            factory = with_large_machines(luck, factory)
        factory = with_carts(luck, factory).model_copy(update={"bikes_may_wait_beside": True})
        days = [small_day(luck, factory) for _ in range(3)]
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        run = Simulation(factory, [*days, *rest], variation, breakdowns)
        # A step gives away one of its two machines at most: without any, bikes can wait for ever,
        # also without this rule.
        spare = {
            step
            for step, number in Counter(m.step for m in factory.machines).items()
            if number == 2
        }
        while True:
            if run.asks_about_carts():
                run.say_for_carts(luck.random() < 0.7)
            elif changes := run.conversions():
                wanted = [place for place, it in enumerate(changes) if it.old_step in spare]
                place = luck.choice(wanted) if wanted and luck.random() < 0.5 else None
                if place is not None:
                    spare.discard(changes[place].old_step)
                run.convert(place)
            elif repairs := run.repairs():
                run.send_mechanic(luck.randrange(len(repairs)))
            elif trios := run.trios():
                run.choose(luck.randrange(len(trios)))
            else:
                break
        assert None not in run.finished().values(), seed
        put += check_spots(factory, run.log())
    assert put > 500
