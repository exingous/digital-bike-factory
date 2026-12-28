"""The machines that can be bought and sold (D-058, D-059). Nothing is bought in a run yet."""

import json
from pathlib import Path
from typing import Any

import pytest

from bikefactory.cli import main
from bikefactory.factory import FactoryError, load_factory
from bikefactory.rules import trained_method

DATA = Path(__file__).parents[1] / "data"
FILE = DATA / "factory-with-machines-to-buy.json"


def a_file(folder: Path, offers: list[dict[str, Any]], **changes: object) -> Path:
    """The small factory, with these offers."""
    factory = json.loads((DATA / "factory.json").read_text("utf-8"))
    file = folder / "mine.json"
    file.write_text(json.dumps(factory | {"machines_to_buy": offers} | changes), "utf-8")
    return file


def offer(name: str, step: str, **more: object) -> dict[str, Any]:
    prices = {"price": 1000, "sold_for": 400}
    times = {"there_after_working_days": 5, "moving_takes_hours": 2}
    return {"id": name, "step": step, **prices, **times, "where_from": "invented", **more}


def test_there_is_one_offer_for_each_step_and_for_each_large_machine_of_the_mega_factory() -> None:
    small = load_factory(FILE)
    assert [offer.steps for offer in small.machines_to_buy] == [(step,) for step in small.steps]

    mega = load_factory(DATA / "mega-factory-with-machines-to-buy.json")
    ordinary, large = mega.machines_to_buy[:10], mega.machines_to_buy[10:]
    assert ordinary[0].price == small.machines_to_buy[0].price
    assert [offer.steps for offer in ordinary] == [(step,) for step in mega.steps]
    # As they stand in that factory, so that one more of them is the same machine.
    there = {m.model_copy(update={"id": ""}) for m in mega.machines if m.is_large}
    assert {offer.machine.model_copy(update={"id": ""}) for offer in large} == there
    assert len(large) == len(there) == 7


def test_a_boss_sees_the_prices_of_his_own_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mine = [
        offer("Booth of Lee", "Paint", price=31_999.5, sold_for=0, there_after_working_days=1),
        offer("Tunnel", "Paint", bikes=12, people=2, minutes=9, price=2_500_000),
    ]
    file = a_file(tmp_path, mine)
    assert main(["show", "machines", "--factory", str(file)]) == 0
    rows = [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]
    # The factory has 3 paint booths (kb/01), and no tunnel.
    assert "Booth of Lee Paint $31,999.50 $0 1 day 2 hours 3" in rows
    assert "Tunnel Paint $2,500,000 $400 5 days 2 hours 0" in rows
    assert "Tunnel Paint 12 2 9 min 8 min" in rows  # what makes it a large one

    # Offers change nothing in a run, so whoever learned in this factory still knows it.
    learned = trained_method("somebody", "quickest-first", 1, load_factory(DATA / "factory.json"))
    assert learned.is_made_for(load_factory(file))


def reasons(folder: Path, offers: list[dict[str, Any]], **changes: object) -> list[str]:
    with pytest.raises(FactoryError) as refused:
        load_factory(a_file(folder, offers, **changes))
    return [line.strip() for line in str(refused.value).splitlines()[1:]]


def test_an_impossible_offer_is_refused_with_the_reason(tmp_path: Path) -> None:
    several = [
        offer("Saw", "Cut", sold_for=1000.01),  # buy, sell, buy, sell ...
        offer("Dryer", "Dry"),
        offer("Bench", "Test"),
        offer("Bench", "Assemble"),
    ]
    saw, dryer, bench = reasons(tmp_path, several)
    assert saw.startswith("machines_to_buy.Saw") and "1000.01" in saw and "buying and sell" in saw
    assert dryer.startswith("machines_to_buy.Dryer") and "unknown step 'Dry'" in dryer
    assert bench.startswith("machines_to_buy.Bench") and "two offers" in bench

    [no_money] = reasons(tmp_path, [offer("Saw", "Cut")], money=None)
    assert no_money.startswith("machines_to_buy") and "money" in no_money
    at_once = offer("Saw", "Cut", price=0, sold_for=0, there_after_working_days=0)
    free, today = reasons(tmp_path, [at_once])
    assert "price: must be greater than 0" in free
    assert "there_after_working_days" in today


def test_a_large_machine_that_nobody_can_work_at_is_not_offered(tmp_path: Path) -> None:
    [nobody] = reasons(tmp_path, [offer("Tunnel", "Paint", bikes=12, people=30)])
    assert nobody.startswith("machines_to_buy.Tunnel.people") and "needs 30 who know" in nobody
