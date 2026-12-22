"""How long work takes. Every later result is built on these minutes (D-009, D-010)."""

import json
from pathlib import Path

import pytest

from bikefactory.durations import DurationError, effective_duration, eligible_workers
from bikefactory.factory import Factory, load_factory

ROOT = Path(__file__).parents[1]


def test_a_step_takes_base_time_over_worker_speed_rounded_up(factory: Factory) -> None:
    worked_by_hand = {
        # worker, step: (one City, one Kids)
        ("Ana", "Cut"): (17, 9),  # 20 / 1.2 = 16.67, 10 / 1.2 = 8.33
        ("Ana", "Assemble"): (44, 25),  # 35 / 0.8 = 43.75, 20 / 0.8 = 25
        ("Ben", "Weld"): (25, 13),  # 30 / 1.2 = 25, 15 / 1.2 = 12.5
        ("Ben", "Paint"): (25, 20),  # speed 1.0: the base time
        ("Chloé", "Paint"): (25, 20),
        ("Chloé", "Assemble"): (30, 17),  # 35 / 1.2 = 29.17, 20 / 1.2 = 16.67
    }
    assert {
        (worker, step): (
            effective_duration(factory, "City", step, worker),
            effective_duration(factory, "Kids", step, worker),
        )
        for worker, step in worked_by_hand
    } == worked_by_hand


def test_two_bikes_are_one_batch_that_takes_twice_the_time_of_one(factory: Factory) -> None:
    def alone_in_the_factory(model: str, quantity: int) -> int:
        """Minutes from first to last step, each done by the fastest worker who can."""
        return sum(
            min(
                effective_duration(factory, model, step, worker, quantity)
                for worker in eligible_workers(factory, step)
            )
            for step in factory.steps
        )

    # Ana cuts, Ben welds, Ben or Chloé paints, Chloé assembles.
    assert alone_in_the_factory("City", 1) == 97  # 17 + 25 + 25 + 30
    # Each bike is rounded before doubling: 2 x 30 to assemble, not 70 / 1.2 = 58.3 -> 59.
    assert alone_in_the_factory("City", 2) == 194  # 34 + 50 + 50 + 60


def test_a_time_that_is_already_whole_gets_no_extra_minute(tmp_path: Path) -> None:
    # 21 / 0.7 is exactly 30, but computers' decimal arithmetic gives 30.000000000000004.
    data = json.loads((ROOT / "data/tiny-factory.json").read_text(encoding="utf-8"))
    data["models"]["City"]["minutes"]["Cut"] = 21
    data["workers"]["Ana"]["speed"]["Cut"] = 0.7
    file = tmp_path / "factory.json"
    file.write_text(json.dumps(data), encoding="utf-8")

    assert effective_duration(load_factory(file), "City", "Cut", "Ana") == 30


def test_a_step_is_only_done_by_workers_with_the_skill(factory: Factory) -> None:
    assert {step: eligible_workers(factory, step) for step in factory.steps} == {
        "Cut": ("Ana",),
        "Weld": ("Ben",),
        "Paint": ("Ben", "Chloé"),
        "Assemble": ("Ana", "Chloé"),
    }
    with pytest.raises(DurationError, match="Ana.*Weld"):
        effective_duration(factory, "City", "Weld", "Ana")
