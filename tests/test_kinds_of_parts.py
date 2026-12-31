"""Parts that come in kinds (D-080): each model takes its own tubes, wheels, groupset and saddle."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from test_money import a_day

from bikefactory.cli import main
from bikefactory.factory import Factory, FactoryError, load_factory
from bikefactory.orders import MINUTES_PER_DAY, Day, bikes_in_a_row
from bikefactory.rules import method_called
from bikefactory.runs import Runs
from bikefactory.simulator import DeliveryEvent, MissingEvent, Simulation, UsedEvent
from bikefactory.stock import kinds
from bikefactory.website_files import factory_for_page

DATA = Path(__file__).parents[1] / "data"
WITH_KINDS = DATA / "factory-with-kinds-of-parts.json"


def changed(folder: Path, about: dict[str, dict[str, Any]], **more: Any) -> Path:
    """The same file, with something else about some materials, and maybe more entries."""
    data = json.loads(WITH_KINDS.read_text("utf-8")) | more
    data["same_as"] = str(DATA / "factory.json")
    for name, change in about.items():
        data["stock"]["materials"][name] |= change
    file = folder / "factory.json"
    file.write_text(json.dumps(data), "utf-8")
    return file


def test_a_mountain_bike_waits_for_wide_wheels_while_city_wheels_lie_there(tmp_path: Path) -> None:
    """One bike a day is usual, and everything is filled up for 100 days, but wide wheels for 2.
    A day of them is at least the dearest bike that needs them, an E-Mountain at $125. So $250 of
    them are there: wheels for 2 Mountain bikes at $100, and half of one more.

    The materials of a Mountain bike cost $400, and its shares add up to 100: tubes 25, paint 5,
    wheels 25, groupset 25 and saddle 20. So it takes $100, $20, $100, $100 and $80."""
    names = json.loads(WITH_KINDS.read_text("utf-8"))["stock"]["materials"]
    days_to_buy_for = {name: {"buy_for_days": 100} for name in names}
    days_to_buy_for["Mountain wheels"] = {"buy_for_days": 2}
    factory = load_factory(changed(tmp_path, days_to_buy_for, bikes_per_day=1))
    order = {"model": "Mountain", "quantity": 3, "colour": "red", "deadline": "24:00"}
    days = [
        Day.model_validate(a_day(*orders), context={"factory": factory})
        for orders in ([order], [], [], [], [], [])
    ]
    exactly = {bike.id: dict.fromkeys(factory.steps, 100) for bike in bikes_in_a_row(days)}
    run = Simulation(factory, days, exactly, [])
    city_wheels = run.stock()["City wheels"].there
    run.play()

    taken: dict[str, dict[str, int]] = {}
    for event in run.log():
        if isinstance(event, UsedEvent):
            taken.setdefault(event.order, {})[event.material] = event.amount
    mountain_bike = {
        "Aluminium tubes": 100_00,
        "Paint red": 20_00,
        "Mountain wheels": 100_00,
        "Mountain groupset": 100_00,
        "Sport saddle and brakes": 80_00,
    }
    assert list(taken.values()) == [mountain_bike] * 3
    waits = [e for e in run.log() if isinstance(e, MissingEvent) and e.order]
    assert {e.material for e in waits} == {"Mountain wheels"} and len({e.order for e in waits}) == 1
    # More can't be there before the morning of day 5: bought on day 2, by express in 3 days.
    first, second, third = sorted(
        minute for minute in run.finished().values() if minute is not None
    )
    assert second < MINUTES_PER_DAY and third >= 4 * MINUTES_PER_DAY
    assert city_wheels > 0 and run.stock()["City wheels"].there == city_wheels


def test_the_materials_of_each_model_still_cost_what_the_money_says() -> None:
    factory = load_factory(WITH_KINDS)
    assert factory.money
    for model, money in factory.money.bikes.items():
        its = [kind for kind in kinds(factory) if kind.colour in (None, "red")]
        cents = sum(kind.needs.get(model, 0) for kind in its)
        assert cents == round(money.materials * 100), model


def test_a_bike_without_a_kind_or_with_two_of_one_part_is_refused(tmp_path: Path) -> None:
    wrong = {
        "City wheels": {"only_for": ["City", "E-City", "Cargo"]},  # no Tandem
        "Road wheels": {"only_for": ["Road", "Gravel", "Race", "Mountain"]},  # wide ones too
    }
    with pytest.raises(FactoryError) as error:
        load_factory(changed(tmp_path, wrong))
    for words in (
        "'Tandem' needs a kind of Wheels, but none is for it",
        "'Mountain' takes one kind of Wheels, not Mountain wheels and Road wheels",
    ):
        assert words in str(error.value)


def with_everything(folder: Path) -> Factory:
    """A file that names both stands beside them, as `same_as` wants."""
    for file in DATA.glob("*.json"):
        shutil.copy(file, folder)
    both = {"same_as": ["factory-with-everything.json", WITH_KINDS.name]}
    (folder / "both.json").write_text(json.dumps(both), "utf-8")
    return load_factory(folder / "both.json")


@pytest.mark.parametrize("together", [False, True])
def test_everybody_plays_it_and_the_simple_and_the_expert_rule_buy_each_kind(
    together: bool, tmp_path: Path
) -> None:
    factory = with_everything(tmp_path) if together else load_factory(WITH_KINDS)
    names = {kind.name for kind in kinds(factory)}
    assert len(names) == 19  # 13 kinds, 5 colours of paint and the motor
    # The network and the genetic algorithm never learned it: how well they do doesn't matter.
    for who in ("closest-deadline", "expert", "network", "genetic"):
        run = Runs(factory, "tuning").run(1001, days=10).start()
        run.play(method_called(who, factory).rule)
        log = run.log()
        bought = {e.delivery.material for e in log if isinstance(e, DeliveryEvent) and e.minute}
        assert bought == names, who  # after the first morning, when all of it is filled up


def test_the_terminal_and_the_page_know_the_kinds_of_one_part(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["show", "factory", "--factory", str(WITH_KINDS)]) == 0
    shown = [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]
    assert "Wheels, 4 kinds" in shown
    assert "Mountain wheels Mountain, E-Mountain" in shown
    materials: Any = factory_for_page(load_factory(WITH_KINDS))["materials"]
    assert sum(one.get("kindOf") == "Wheels" for one in materials) == 4
