"""A factory opens in an empty hall from its size, money and a list (D-078, rust/src/open.rs)."""

import random
import re
from pathlib import Path
from typing import Any

import bikefactory_core
import pytest

from bikefactory.cli import main
from bikefactory.factory import Factory, load_factory, read_factory_file
from bikefactory.rules import method_called
from bikefactory.runs import Runs

DATA = Path(__file__).parents[1] / "data"
PLAIN = read_factory_file(DATA / "factory-with-machines-to-buy.json")
EVERYTHING = read_factory_file(DATA / "factory-with-everything.json")
STEPS = PLAIN["steps"]
SHIFTS = list(PLAIN["shifts"])
# The cheapest offer for each step: what "one machine for each step" costs.
ONE_EACH = [
    (
        min((o for o in PLAIN["machines_to_buy"] if o["step"] == step), key=lambda o: o["price"])[
            "id"
        ],
        1,
    )
    for step in STEPS
]
ONE_PERSON_EACH = [(shift, step, 1) for shift in SHIFTS for step in STEPS]


def open_hall(
    size: tuple[int, int],
    money: float,
    bikes: int = 100,
    machines: list[tuple[str, int]] = ONE_EACH,
    people: list[tuple[str, str, int]] = ONE_PERSON_EACH,
    data: dict[str, Any] = PLAIN,
) -> tuple[dict[str, Any], int, int, int]:
    """The file, the price of the machines, the wages of 4 weeks and what is left, in cents."""
    return bikefactory_core.open_factory(data, size, money, bikes, machines, people)


def test_every_list_that_is_taken_gives_a_factory_that_works() -> None:
    luck = random.Random(2402)
    offers = [offer["id"] for offer in PLAIN["machines_to_buy"]]
    opened = 0
    for number in range(200):
        data = EVERYTHING if number % 2 else PLAIN
        size = (luck.randint(40, 300), luck.randint(18, 120))
        bikes = luck.randint(10, 600)
        money = luck.randint(200_000, 5_000_000)
        machines = [(offer, luck.choice((0, *[1, 2, 3, 6] * 8))) for offer in offers]
        people = [(shift, step, luck.choice((0, 1, 1, 2, 4))) for shift in SHIFTS for step in STEPS]
        try:
            file, cost, wages, left = open_hall(size, money, bikes, machines, people, data)
        except ValueError as why:
            refusals = "no machine for|nobody in the shift|no room for|not enough money|too little"
            assert re.search(refusals, str(why)), why
            continue
        opened += 1
        # Loading asks check.rs: each thing is once on the map, and carts can reach all of them.
        factory = Factory.model_validate(file)
        assert {
            step for machine in factory.machines for step in (machine.step, *machine.also)
        } == set(STEPS)
        for shift in SHIFTS:
            known = {
                step for who in factory.workers.values() if who.shift == shift for step in who.speed
            }
            assert known == set(STEPS), shift
        assert (cost + left, left >= wages) == (money * 100, True)
        # 3,000 a day for the 13 x 6 squares of 6 m of the small factory.
        squares = (size[0] // 6) * (size[1] // 6)
        assert file["money"]["each_day"]["rent"] == pytest.approx(3000 * squares / 78, abs=0.006)
    assert opened >= 50, "too few of the made-up lists were taken to say anything"


def test_the_small_factory_opened_again_costs_a_day_what_it_costs_today() -> None:
    # Its 30 machines, $636,000 new: 3 cutters, 2 benders, 5 welding stations and so on.
    numbers = (3, 2, 5, 3, 3, 2, 3, 3, 4, 2)
    machines = [(offer, number) for (offer, _), number in zip(ONE_EACH, numbers, strict=True)]
    file, cost, *_ = open_hall((78, 36), 900_000, 250, machines)
    assert cost == 636_000_00
    # Rent as today in a hall of this size, wear over 2,000 days (D-076), and the rest of today's
    # $3,800 of wear and $6,000 of insurance and office.
    assert file["money"]["each_day"] == {
        "rent": 3000,
        "wear_of_the_machines": 318,
        "insurance_and_office": 3800 + 6000 - 318,
    }
    assert open_hall((156, 36), 900_000, 250, machines)[0]["money"]["each_day"]["rent"] == 6000
    # And it plays like any other factory, also with all the rules on.
    factory = Factory.model_validate(
        open_hall((78, 36), 900_000, 250, machines, data=EVERYTHING)[0]
    )
    run = Runs(factory, "tuning").run(1).start()
    run.play(method_called("expert", factory).rule)
    assert run.on_time()


def test_what_the_room_or_the_money_does_not_allow_is_refused_with_the_reason() -> None:
    # 13 x 6 squares have room for 40 things, and 10 of them are the waiting areas.
    too_many = [(offer, 4) for offer, _ in ONE_EACH[:-1]] + [ONE_EACH[-1]]
    with pytest.raises(
        ValueError, match="no room for 37 machines: a hall of 78 x 36 m has room for 30"
    ):
        open_hall((78, 36), 9_000_000, machines=too_many)
    # One machine a step: $229,000. 4 weeks of 20 workers at $30 and 2 mechanics at $36, 8 hours
    # a day: $107,520.
    assert open_hall((78, 36), 336_520)[3] == 107_520_00
    with pytest.raises(ValueError, match=r"not enough money: .* which is \$1 more than \$336,519"):
        open_hall((78, 36), 336_519)
    with pytest.raises(ValueError, match="nobody in the shift 'Evening' can do Cut"):
        open_hall((78, 36), 900_000, people=[("Morning", step, 1) for step in STEPS])
    # Whatever the list says: 4 people a shift can know all 10 steps, and they cost $49,920.
    with pytest.raises(ValueError, match=r"too little: .* 4 weeks of wages need \$278,920"):
        open_hall((78, 36), 278_919, machines=[], people=[])


def test_open_says_what_it_opened_and_its_file_plays(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    saved = tmp_path / "mine.json"
    asked = ["open", "--size", "78x36", "--money", "900000", "--orders", "100"]
    asked += ["--factory", str(DATA / "factory-with-machines-to-buy.json")]
    assert main([*asked, "--save", str(saved)]) == 0
    said = capsys.readouterr().out
    assert "The machines cost $" in said and " is left" in said
    factory = load_factory(saved)
    assert factory.bikes_per_day == 100
    machines = re.search(r"(\d+) machines", said)
    assert machines and len(factory.machines) == int(machines[1])
    assert main(asked) == 0
    assert "of profit a week" in capsys.readouterr().out
