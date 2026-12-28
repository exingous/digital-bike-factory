"""Everybody is ill now and then (rust/src/illness.rs, D-070)."""

import json
import random
from dataclasses import replace
from itertools import count
from pathlib import Path

import pytest
from random_days import (
    in_batches,
    small_breakdowns,
    small_day,
    small_factory,
    with_carts,
    with_conversions,
    with_large_machines,
)
from test_seasonal_people import a_run, factory_and_days

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY
from bikefactory.report import summary
from bikefactory.results import run_numbers
from bikefactory.rules import Network, load_expert, new_network
from bikefactory.runs import Runs
from bikefactory.simulator import Ill, IllEvent, JobEvent, Simulation, WaitEvent, draw_variation

ROOT = Path(__file__).parents[1]
FILE = ROOT / "data/factory-with-ill-people.json"


def ill_on(illnesses: list[Ill], day: int) -> set[str]:
    return {it.worker for it in illnesses if it.first_day <= day < it.first_day + it.days}


def test_nobody_knows_who_will_be_ill_nor_for_how_long_and_nobody_ill_does_anything() -> None:
    """Two runs with the same ill people until one morning, and others from then on. Before that
    morning whoever chooses knows exactly the same at every choice."""
    expert = load_expert(ROOT / "data/expert-rule.json").rule
    compared = differ_later = were_ill = 0
    for seed in range(24):
        luck = random.Random(f"ill people {seed}")
        factory = small_factory(luck)
        factory = (with_carts, with_large_machines, with_conversions)[seed % 3](luck, factory)
        factory = factory.model_copy(update={"people_may_wait": seed % 4 == 0})
        days = [in_batches(luck, factory, small_day(luck, factory)) for _ in range(3)]
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        new = new_network(seed, *[True] * 5).numbers
        network = Network([number or luck.gauss(0, 0.3) for number in new])

        other_from = luck.choice([2, 3])
        today, tomorrow = [], []
        for worker in factory.workers:
            first, length = luck.randint(1, other_from - 1), luck.randint(1, 3)
            if luck.random() < 0.4:
                today.append(Ill(worker, first, length))
                # Some are back on that morning, and others are not.
                is_over = first + length <= other_from - 1
                other = length if is_over else other_from - first + luck.randint(0, 2)
                tomorrow.append(Ill(worker, first, other))
            elif luck.random() < 0.5:
                (today if luck.random() < 0.5 else tomorrow).append(Ill(worker, other_from, length))
        both = today, tomorrow
        for day in range(1, other_from):
            assert ill_on(today, day) == ill_on(tomorrow, day)

        until = (other_from - 1) * MINUTES_PER_DAY
        for rule in network, expert:
            runs = [Simulation(factory, days, variation, breakdowns, illnesses=it) for it in both]
            logs = []
            for run, illnesses in zip(runs, both, strict=True):
                whole = run.copy()
                whole.play(rule)
                logs.append(whole.log())
                for event in whole.log():
                    day = event.minute // MINUTES_PER_DAY + 1
                    if isinstance(event, JobEvent) and event.what in ("choice", "helps"):
                        assert event.trio.worker not in ill_on(illnesses, day)
                    elif isinstance(event, WaitEvent) and event.what == "waits":
                        assert event.person not in ill_on(illnesses, day)
                    were_ill += isinstance(event, IllEvent)
            before = [[event for event in log if event.minute < until] for log in logs]
            assert before[0] == before[1]
            for made in count():
                if sum(runs[0].choices_made()) < made or runs[0].now >= until:
                    break
                known = [run.all_that_is_known() for run in runs]
                assert known[0] == known[1], seed
                compared += 1
                for run in runs:
                    run.play(rule, stop_at=made + 1)
            differ_later += logs[0] != logs[1]
    assert compared > 1_000
    assert differ_later > 30  # of 48
    assert were_ill > 100


def test_ill_people_are_paid_and_the_report_says_who_was_missing_and_when() -> None:
    """A bike is an hour of work, and the factory is open for 16 hours. Ana always works, Ben is
    asked for the first week and Cleo is not."""
    ill = [Ill("Ana", 2, 1), Ill("Cleo", 2, 1), Ill("Ben", 3, 2), Ill("Ana", 7, 1)]
    ordered = {1: 40, 3: 10}
    factory, days = factory_and_days(ordered, 10)
    run = a_run(ordered, 10, days_with_orders=5, season=100, ill=ill)
    while question := run.to_plan():
        run.ask_for(1 if question[0] == 1 else 0)
        while run.trios():
            run.choose(0)

    done: dict[int, dict[str, int]] = {}
    for event in run.log():
        if isinstance(event, JobEvent) and event.what == "end":
            of_today = done.setdefault((event.minute - 1) // MINUTES_PER_DAY + 1, {})
            of_today[event.trio.worker] = of_today.get(event.trio.worker, 0) + 1
    assert done == {1: {"Ana": 16, "Ben": 16}, 2: {"Ben": 8}, 3: {"Ana": 10}}

    paid = dict.fromkeys(("wages", "seasonal people"), 0)
    for entry in run.entries() or []:
        if entry.reason in paid:
            paid[entry.reason] -= entry.cents
    # The three days that bring orders are paid whole: 48 hours of Ana at $30, although she was ill
    # in 16 of them. And the whole week that Ben was asked for: 80 hours at $33.
    assert paid == {"wages": 1_440_00, "seasonal people": 2_640_00}

    # Cleo would not have been there on day 2. After day 3 nothing was left to do.
    assert "Ill, and paid all the same: Ana (day 2), Ben (day 3)." in summary(factory, days, run)
    # 50 hours of work on days 1 to 3, and each of the two was there for two of these days.
    assert run_numbers(factory, days, run).busy.workers == 50 / 64


def test_every_method_meets_the_same_ill_people_and_illness_changes_no_other_luck() -> None:
    factory = load_factory(FILE)
    runs = Runs(factory, "tuning")
    run = runs.run(4)
    assert run.illnesses
    healthy = Runs(factory.model_copy(update={"illness": None}), "tuning").run(4)
    assert replace(healthy, factory=factory, illnesses=run.illnesses) == run
    # A shorter run begins like the longer one. In that one somebody can be ill for longer.
    began = [it for it in run.illnesses if it.first_day <= 16]
    assert [it for it in runs.run(4, days=5).illnesses if it.first_day <= 16] == began

    drawn = {(who, day) for day in range(1, 16) for who in ill_on(list(run.illnesses), day)}
    for rule in load_expert(ROOT / "data/expert-rule.json").rule, new_network(1):
        for start in run.start(), *runs.started([4]):  # as one plays it, and as one learns from it
            start.play(rule)
            news = [event for event in start.log() if isinstance(event, IllEvent)]
            met = {(event.worker, event.minute // MINUTES_PER_DAY + 1) for event in news}
            assert {(who, day) for who, day in met if day <= 15} == drawn


def test_a_file_with_an_impossible_illness_is_refused() -> None:
    data = json.loads(load_factory(FILE).model_dump_json())
    data["illness"] |= {
        "working_days": {"shortest": 3, "longest": 2},
        "where_from": {"x": "invented"},
    }
    with pytest.raises(ValueError) as refused:
        Factory.model_validate(data)
    assert "illness.working_days: longest (2) is below shortest (3)" in str(refused.value)
    assert "illness.where_from: needs one entry for each of days_a_year" in str(refused.value)
