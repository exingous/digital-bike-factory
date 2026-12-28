"""Orders go up and down, like in real life (D-072)."""

import json
import random
import statistics
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from itertools import chain, combinations
from pathlib import Path
from typing import Any

import pytest
from test_money import a_day, one_worker
from test_stock import FRAMES

from bikefactory.cli import main
from bikefactory.factory import Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY, Day, Order, bikes_in_a_row
from bikefactory.rules import ALL_FACTS, ExpertSettings, Rule, Weights, load_expert, new_network
from bikefactory.runs import Run, Runs
from bikefactory.simulator import DeliveryEvent, Event, Simulation, draw_variation

ROOT = Path(__file__).parents[1]
WITH_SEASONS = load_factory(ROOT / "data/factory-with-seasons.json")
WEEK = 5 * MINUTES_PER_DAY


def with_stock(factory: Factory) -> Factory:
    stock = load_factory(ROOT / "data/factory-with-stock.json").stock
    return factory.model_copy(update={"stock": stock})


def models_of_each_week(run: Run) -> list[Counter[str]]:
    weeks: list[Counter[str]] = [Counter(), Counter(), Counter()]
    for bike in bikes_in_a_row(run.days):
        weeks[bike.release // WEEK][bike.model] += 1
    return weeks


@pytest.mark.parametrize(
    ("file", "a_day", "runs"),
    [("factory-with-seasons.json", 200, 150), ("mega-factory-with-seasons.json", 1_000, 60)],
)
def test_the_orders_go_up_and_down_around_the_average_and_the_rest_of_a_run_stays(
    file: str, a_day: int, runs: int
) -> None:
    factory = load_factory(ROOT / "data" / file)
    pool = Runs(factory, "tuning")
    played = [pool.run(number) for number in range(1, runs + 1)]
    weeks = [models_of_each_week(run) for run in played]
    bikes = [week.total() / (5 * a_day) for run in weeks for week in run]  # 1: an average week
    # The seasons differ by 23% on average, so with 60 of them the average is known to 6%.
    assert statistics.fmean(bikes) == pytest.approx(1, abs=0.06)
    assert 0.5 < min(bikes) < 0.6 and 1.45 < max(bikes) < 1.65

    # Of any two weeks of a run, how many bring as many bikes, or have the same favourite? By chance
    # hardly any, and 1 of 12.
    pairs = [pair for run in weeks for pair in combinations(run, 2)]
    assert sum(one.total() == other.total() for one, other in pairs) < len(pairs) / 20
    favourites = [[week.most_common(1)[0][0] for week in pair] for pair in pairs]
    assert sum(one == other for one, other in favourites) < len(pairs) / 5
    # An equal share would be 1.
    shares = [week[model] / week.total() * 12 for run in weeks for week in run for model in week]
    assert min(shares) < 0.5 and 1.8 < max(shares) < 4

    # The same number is the same run. Without all this it has the same breakdowns, in usual weeks.
    always_the_same = Runs(factory.model_copy(update={"orders_vary": None}), "tuning")
    for number, run in enumerate(played[:5], start=1):
        assert pool.run(number) == run
        usual = always_the_same.run(number)
        assert (usual.season, usual.breakdowns) == (100, run.breakdowns)
        assert [week.total() for week in models_of_each_week(usual)] == [5 * a_day] * 3


def test_nobody_knows_the_orders_that_have_not_come() -> None:
    """Weeks 2 and 3 bring something else: a bike for each order, all of one model, or nothing at
    all. Until then everybody does the same. In another season they don't: that is known."""
    factory = with_stock(WITH_SEASONS)
    run = Runs(factory, "tuning").run(1)
    first_week = {bike.id for bike in bikes_in_a_row(run.days) if bike.release < WEEK}
    known = {bike: percents for bike, percents in run.variation.items() if bike in first_week}

    def then_comes(change: Callable[[Order], list[Order]]) -> Run:
        later = [
            day.model_copy(update={"orders": tuple(chain.from_iterable(map(change, day.orders)))})
            for day in run.days[5:]
        ]
        days = (*run.days[:5], *later)
        return replace(run, days=days, variation={**draw_variation(factory, days, 1), **known})

    others = then_comes(lambda it: [it.model_copy(update={"quantity": 1, "model": "City"})])
    none = then_comes(lambda it: [])
    assert len(first_week) == len(none.variation) < len(others.variation) < len(run.variation) * 0.7

    def first_week_of(run: Run, rule: Rule) -> list[Event]:
        played = run.start()
        played.play(rule)
        return [event for event in played.log() if event.minute < WEEK]

    luck = random.Random(3)  # any weights: it looks at every fact
    looks_at_all = Weights({fact: luck.gauss(0, 1) for fact in ALL_FACTS})
    learns, expert = new_network(1, *[True] * 6), load_expert(ROOT / "data/expert-rule.json").rule
    for rule in ("closest-deadline", expert, learns, looks_at_all):
        log = first_week_of(run, rule)
        assert len(log) > 5_000
        assert first_week_of(others, rule) == first_week_of(none, rule) == log
        assert first_week_of(replace(run, season=140), rule) != log


def test_the_report_says_for_each_week_what_was_ordered_built_and_left(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def shown(*asked: str) -> str:
        assert main(["run", *asked]) == 0
        lines = capsys.readouterr().out.splitlines()
        return "\n".join(" ".join(line.split()) for line in lines)

    def of_ana(opens: str, ordered: dict[int, int]) -> str:
        """She builds a bike in an hour, from then until midnight. `ordered`: on which days."""
        factory = json.loads(one_worker(60).model_dump_json()) | {"breakdowns": {}}
        factory["shifts"]["Day"]["start"] = opens
        factory["money"]["repair_parts"] = {}
        (tmp_path / "factory.json").write_text(json.dumps(factory), "utf-8")
        files = []
        for number in range(1, 21):
            bikes = {"model": "City", "quantity": ordered.get(number, 0)}
            orders = [bikes | {"deadline": 15 * MINUTES_PER_DAY}] if number in ordered else []
            files.append(str(tmp_path / f"day-{number}.json"))
            Path(files[-1]).write_text(json.dumps(a_day(*orders)), "utf-8")
        return shown(*files, "--factory", str(tmp_path / "factory.json"))

    # 16 a day and 80 a week. Day 13 is the Wednesday of week 3. Week 4 brings nothing and nothing
    # is left, so it is not in the table.
    text = of_ana("08:00", {1: 100, 6: 70, 13: 5})
    assert "Week Ordered Built Left\n1 100 80 20\n2 70 80 10\n3 5 15 0\nLeft:" in text
    assert "season" not in text
    # Day and night she builds 120 a week. The last one is done at midnight, when the week ends.
    assert "Built Left\n1 130 120 10\n2 0 10 0\nLeft:" in of_ana("00:00", {1: 100, 2: 30})

    # In a made-up run it also says what season it is.
    runs = Runs(WITH_SEASONS, "tuning")
    for number, name in (1, "quiet"), (2, "usual"), (3, "busy"):
        run = runs.run(number)
        file = str(ROOT / "data/factory-with-seasons.json")
        text = shown("--week", str(number), "--pool", "tuning", "--factory", file)
        assert f"This is a {name} season: {run.season}% of the 1,000 bikes" in text
        for week, bikes in enumerate(models_of_each_week(run), start=1):
            assert f"\n{week} {bikes.total():,} " in text


def test_buying_reckons_with_this_season_but_never_with_less_than_a_usual_day() -> None:
    """A usual day needs 2 frames, and the simple rule wants enough for 3 days. In a quiet season
    the warehouse has room, and what is left costs nothing: then it wants just as many."""

    def bought(season: int, rule: Rule, room_for: int = 20) -> tuple[float, list[float]]:
        """The frames that the run begins with, and those that are bought on the first morning."""
        content: dict[str, Any] = json.loads(one_worker(60).model_dump_json())
        content |= {"bikes_per_day": 2, "breakdowns": {}}
        content["stock"] = FRAMES | {"warehouse_m3": room_for * 0.4}
        content["money"]["repair_parts"] = {}
        factory = Factory.model_validate(content)
        bike = {"model": "City", "deadline": "24:00"}
        day = Day.model_validate(a_day(bike), context={"factory": factory})
        run = Simulation(factory, [day], {"O1": {"Paint": 100}}, [], season)
        begins_with = run.stock()["Frames"].there
        run.play(rule)
        log = [event for event in run.log() if isinstance(event, DeliveryEvent)]
        frames = [it.delivery.amount / 45_000 for it in log if it.what == "bought"]
        return begins_with / 45_000, frames[1:]  # the first are those that it begins with

    assert bought(50, "closest-deadline") == bought(100, "closest-deadline") == (6, [])
    assert bought(200, "closest-deadline") == (12, [])
    assert bought(200, "closest-deadline", room_for=10) == (10, [])  # 12 don't fit

    # The expert rule, with nothing to spare: enough for today and the 4 days until the delivery.
    settings = load_expert(ROOT / "data/expert-rule.json").rule
    assert isinstance(settings, ExpertSettings)
    expert = settings.model_copy(update={"days_to_spare": 0.0, "express_days_to_spare": 0.0})
    assert bought(50, expert) == bought(100, expert) == (6, [4])
    assert bought(200, expert) == (12, [8])

    # A learner answers in days of this season, whatever it is. A sum of 0 is once what is used
    # until the delivery is there: 5 frames in the quiet one.
    zeros = dict.fromkeys(ALL_FACTS, 0.0)
    assert bought(50, Weights(zeros)) == (6, [])
    assert bought(200, Weights(zeros)) == (12, [8])
    # It sees that this one brings 100% more. With the scale of 0.5 that counts as 2, so with this
    # weight the sum is 1: twice as much. By express that is for 2 x 2 days, so 16 frames.
    sees = {"season, for buying: how much more it brings than usual": 0.5}
    assert bought(200, Weights(zeros | sees)) == (12, [4, 4])  # then the warehouse is full
