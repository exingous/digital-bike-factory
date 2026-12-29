"""People who wait on purpose (rust/src/waiting.rs). When the question comes, what can be
answered and when it comes again is checked on random days, in test_simulated_day.py."""

import random
from pathlib import Path
from typing import Any, get_args

from random_days import (
    in_batches,
    small_breakdowns,
    small_day,
    small_factory,
    with_large_machines,
)
from test_large_machines import FILE, a_day, changed, jobs, started

from bikefactory.aim import aim
from bikefactory.factory import load_factory
from bikefactory.report import summary, who_chose
from bikefactory.results import Waited, waited_on_purpose
from bikefactory.rules import (
    ALL_FACTS,
    WAITING_FACTS,
    ExpertSettings,
    Network,
    Rule,
    RuleName,
    Weights,
    load_expert,
    method_called,
    new_network,
)
from bikefactory.runs import Runs
from bikefactory.simulator import Event, Simulation, average, draw_variation, play_many

ROOT = Path(__file__).parents[1]


def test_whoever_learned_to_wait_keeps_people_for_a_tunnel_and_waits_until_it_is_full() -> None:
    factory = changed(
        people_may_wait=True,
        money=None,
        machines=[
            {"id": "saw", "step": "Cut"},
            {"id": "left", "step": "Assemble"},
            {"id": "right", "step": "Assemble"},
            {"id": "tunnel", "step": "Paint", "bikes": 2, "people": 2, "minutes": 30},
        ],
        models={
            "City": {"minutes": {"Cut": 35, "Paint": 25}},
            "Frame": {"minutes": {"Paint": 25}},
            "Kids": {"minutes": {"Assemble": 20}},
        },
        workers={
            "Ana": {"shift": "Day", "speed": {"Cut": 1.0}},
            "Ben": {"shift": "Day", "speed": {"Paint": 1.0, "Assemble": 1.0}},
            "Chloé": {"shift": "Day", "speed": {"Paint": 1.0, "Assemble": 0.8}},
        },
    )
    lines = ["City red 16:00", *["Kids red 16:00"] * 6, "Frame red 16:00 08:05"]
    before_the_tunnel = [
        (0, 20, "left", "Ben: O2"),
        (0, 25, "right", "Chloé: O3"),  # 20 / 0.8
        (0, 35, "saw", "Ana: O1"),
    ]

    def played_with(**later: float) -> Simulation:
        names = {
            "bikes_there": "later: share of it that the bikes fill which wait there",
            "bikes_coming": "later: share of it that bikes on their way can fill",
            "always": "later: always 1",
        }
        weights = dict.fromkeys(ALL_FACTS, 0.0) | {names[it]: value for it, value in later.items()}
        day = started(factory, *lines)
        day.play(Weights(weights))
        return day

    # Nobody waits. O8 needs the tunnel from 5 on, and Ben and Chloé are never free together.
    assert jobs(played_with()) == [
        *before_the_tunnel,
        (20, 40, "left", "Ben: O4"),
        (25, 50, "right", "Chloé: O5"),
        (40, 60, "left", "Ben: O6"),
        (50, 75, "right", "Chloé: O7"),
        (75, 105, "tunnel", "Ben, Chloé: O1, O8"),
    ]

    # Ben is kept for the tunnel: a job elsewhere counts 4 x 1/2 - 1 = 1, so it is put off.
    assert jobs(played_with(bikes_there=4, always=-1)) == [
        *before_the_tunnel,
        (25, 55, "tunnel", "Ben, Chloé: O8"),
        (55, 85, "tunnel", "Ben, Chloé: O1"),
        (85, 105, "left", "Ben: O4"),
        (85, 110, "right", "Chloé: O5"),
        (105, 125, "left", "Ben: O6"),
        (110, 135, "right", "Chloé: O7"),
    ]

    # At 25 the tunnel could start too, half empty. O1 is on the saw until 35 and is red as well:
    # that counts 4 x 1/2 - 1 = 1 too. At 35 nothing more is on its way: -1.
    full = played_with(bikes_there=4, bikes_coming=4, always=-1)
    assert jobs(full) == [
        *before_the_tunnel,
        (35, 65, "tunnel", "Ben, Chloé: O1, O8"),
        (65, 85, "left", "Ben: O4"),
        (65, 90, "right", "Chloé: O5"),
        (85, 105, "left", "Ben: O6"),
        (90, 115, "right", "Chloé: O7"),
    ]
    # Ben from 20 to 35, Chloé from 25 to 35. They are said together, never by name (D-064).
    assert waited_on_purpose(full.log(), workers=True) == Waited(times=2, minutes=25)
    report = summary(factory, [a_day(factory, *lines)], full)
    assert "Workers    2 times, 25 min in all, 12 min on average\n  Mechanics  never" in report
    # 8 jobs, and a no at 20 and at 25. Also with one job there is a choice.
    asked = " ".join(who_chose(factory, full, "it", Weights(dict.fromkeys(ALL_FACTS, 0.0))).split())
    assert "Which bike, worker and machine next? 10 0 10 8 it" in asked


def expert(times: float = 2) -> ExpertSettings:
    rule = load_expert(ROOT / "data/expert-rule.json").rule
    assert isinstance(rule, ExpertSettings)
    return rule.model_copy(update={"waits_times_the_colour_change": times})


def test_the_expert_rule_waits_for_a_booth_in_the_right_colour_that_is_soon_free() -> None:
    booths: dict[str, Any] = {
        "money": None,
        "paint_change": {"step": "Paint", "minutes": 8},
        "machines": [
            {"id": "left", "step": "Paint"},
            {"id": "right", "step": "Paint"},
            {"id": "table", "step": "Assemble"},
        ],
        "models": {
            "City": {"minutes": {"Paint": 20}},
            "Kids": {"minutes": {"Paint": 10}},
            "Frame": {"minutes": {"Assemble": 15}},
        },
        "workers": {
            "Ana": {"shift": "Day", "speed": {"Paint": 1.0, "Assemble": 1.0}},
            "Ben": {"shift": "Day", "speed": {"Paint": 1.0}},
        },
    }

    def played(
        times: float, *more: str, waits: bool = True, luck: int = 100
    ) -> list[tuple[int, int, str, str]]:
        factory = changed(**booths, people_may_wait=waits)
        # Ana paints a blue bike on the left until 10, and Ben a red one on the right until 20. At
        # 10 another red one comes.
        lines = ["City red 16:00", "Kids blue 16:00", "City red 16:00 08:10", *more]
        day = started(factory, *lines, luck=luck)
        day.play(expert(times))
        # It says so where people may wait, and only there.
        assert ("It waits instead" in who_chose(factory, day, "it", expert(times))) == waits
        return [job for job in jobs(day) if job[0] > 0]

    # The red booth is free in 10 minutes. The change of colour takes 8, and then 20 to paint.
    changes_colour = [(10, 38, "left", "Ana: O3")]
    assert played(1.2) == changes_colour  # 9.6 minutes
    assert played(1.25) == [(20, 40, "right", "Ana: O3")]
    assert played(1.25, waits=False) == changes_colour
    # Ana does what else there is, instead of waiting.
    ana_has_work = [(10, 25, "table", "Ana: O4"), (20, 40, "right", "Ben: O3")]
    assert played(1.25, "Frame red 16:00 08:10") == ana_has_work
    # It only knows the plan. All jobs take half as long again: at 15 the red booth should be free
    # in 5 minutes. In truth it is 15.
    assert played(1, luck=150) == [(30, 60, "right", "Ana: O3")]


def test_the_expert_rule_never_waits_for_a_tunnel_that_lacks_people() -> None:
    """The tunnel has the right colour and stands still. Ana alone can't start it, and Ben is at
    the saw for hours. So she changes the colour of the booth."""
    factory = changed(
        people_may_wait=True,
        money=None,
        paint_change={"step": "Paint", "minutes": 8},
        machines=[
            {"id": "saw", "step": "Cut"},
            {"id": "tunnel", "step": "Paint", "bikes": 2, "people": 2, "minutes": 10},
            {"id": "booth", "step": "Paint"},
        ],
        models={"City": {"minutes": {"Paint": 20}}, "Kids": {"minutes": {"Cut": 200}}},
        workers={
            "Ana": {"shift": "Day", "speed": {"Paint": 1.0}},
            "Ben": {"shift": "Day", "speed": {"Paint": 1.0, "Cut": 1.0}},
        },
    )
    lines = ["City red 16:00", "Kids red 16:00 08:01", "City blue 16:00 08:10"]
    day = started(factory, *lines, "City red 16:00 08:40")
    day.play(expert())
    assert jobs(day) == [
        (0, 10, "tunnel", "Ana, Ben: O1"),
        (10, 30, "booth", "Ana: O3"),
        (10, 210, "saw", "Ben: O2"),
        (40, 68, "booth", "Ana: O4"),  # 8 minutes to change the colour, and 20 to paint
    ]


def test_the_expert_rule_earns_more_where_it_may_wait() -> None:
    """With few orders and with many, on runs that did not choose its setting."""
    factory = load_factory(ROOT / "data/factory-with-waiting.json")
    for bikes in 130, 270:
        earned = []
        for may_wait in False, True:
            level = {"bikes_per_day": bikes, "people_may_wait": may_wait}
            runs = Runs(factory.model_copy(update=level), "tuning").started(range(7001, 7007))
            [played] = play_many(runs, [expert()])
            earned.append(aim(average(played)))
        assert earned[1] > earned[0] + 1_000


def test_whoever_never_starts_anything_reaches_the_evening_and_pays_for_every_bike() -> None:
    factory = load_factory(FILE).model_copy(update={"people_may_wait": True})
    day = started(factory, "City red 10:00", "Kids blue 16:00", "Kids blue 16:00 09:10")
    asked_at = []
    while day.may_wait():
        asked_at.append(day.now)
        day.choose(None)
    assert asked_at == [0, 70]  # again when the third order comes, and not in between
    assert day.finished() == {"O1": None, "O2": None, "O3": None}
    # An order that is never finished costs half of what the customer pays: $200 and twice $100.
    late = [entry.cents for entry in day.entries() or () if entry.reason == "late"]
    assert late == [-10_000, -5_000, -5_000]


def a_small_run(seed: int, may_wait: bool = True) -> tuple[random.Random, Simulation]:
    luck = random.Random(f"waiting {seed}")
    factory = with_large_machines(luck, small_factory(luck))
    factory = factory.model_copy(update={"people_may_wait": may_wait})
    days = [in_batches(luck, factory, small_day(luck, factory)) for _ in range(2)]
    variation = draw_variation(factory, days, seed)
    breakdowns = small_breakdowns(luck, factory, days, variation)
    return luck, Simulation(factory, days, variation, breakdowns)


def test_whoever_never_learned_to_wait_never_does() -> None:
    """And a new network that could begins without."""
    names = [name for name in get_args(RuleName) if name != "expert"]
    rules = [*(method_called(name).rule for name in names), new_network(1, *[True] * 4)]
    for seed in range(20):
        for rule in rules:
            logs = []
            for may_wait in (False, True):
                _, run = a_small_run(seed, may_wait)
                run.play(rule)
                logs.append(run.log())
            assert logs[0] == logs[1]
        _, run = a_small_run(seed)
        run.play(new_network(seed, *[True] * 5))
        assert "waits" not in {event.what for event in run.log()}


def test_each_fact_about_waiting_can_change_what_an_ai_does() -> None:
    """Of the genetic algorithm and of the network, with numbers by chance. One fact counts nothing
    any more, and in one of the runs somebody does something else."""
    names = list(ALL_FACTS)
    unused = {kind: set(WAITING_FACTS) for kind in ("genetic", "network")}
    for seed in range(300):
        luck, start = a_small_run(seed)

        def log(rule: Rule, start: Simulation = start) -> list[Event]:
            run = start.copy()
            run.play(rule)
            return run.log()

        weights = {name: luck.gauss(0, 1) for name in names}
        # With all kinds of choices, so that its last rows are those of the last names.
        numbers = [luck.gauss(0, 0.3) for _ in new_network(1, with_lessons=True).numbers]

        def without(name: str, numbers: list[float] = numbers) -> list[float]:
            row = len(numbers) - 16 * (len(names) - names.index(name))
            return [*numbers[:row], *[0.0] * 16, *numbers[row + 16 :]]

        all_of_it = log(Weights(weights))
        unused["genetic"] -= {
            name for name in unused["genetic"] if log(Weights(weights | {name: 0.0})) != all_of_it
        }
        all_of_it = log(Network(numbers))
        unused["network"] -= {
            name for name in unused["network"] if log(Network(without(name))) != all_of_it
        }
    assert unused == {"genetic": set(), "network": set()}


def test_the_factory_of_the_website_lets_nobody_wait_and_the_example_only_adds_that() -> None:
    usual = load_factory(ROOT / "data/factory.json")
    assert not usual.people_may_wait
    example = load_factory(ROOT / "data/factory-with-waiting.json")
    assert example == usual.model_copy(update={"people_may_wait": True})
