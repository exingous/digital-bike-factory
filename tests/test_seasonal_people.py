"""Some people only work in the weeks when they are asked for (D-073)."""

import json
import math
import random
import statistics
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from test_money import a_day, one_worker

from bikefactory.cli import main
from bikefactory.factory import Factory, FactoryError, load_factory
from bikefactory.genetic import begin_evolution
from bikefactory.orders import MINUTES_PER_DAY, Day, bikes_in_a_row
from bikefactory.rules import (
    ALL_FACTS,
    CART_FACTS,
    LATELY_FACTS,
    LESSON_FACTS,
    REPUTATION_FACTS,
    SEASONAL_FACTS,
    Network,
    Rule,
    Weights,
    can_choose,
    facts_in,
    load_expert,
    new_network,
)
from bikefactory.runs import Runs
from bikefactory.simulator import AskedForEvent, Ill, JobEvent, Simulation, play_games

ROOT = Path(__file__).parents[1]
WEEK = 5 * MINUTES_PER_DAY
FILES = "factory-with-seasons.json", "mega-factory-with-seasons.json"


def three_people() -> dict[str, Any]:
    """The factory is open from 08:00 to midnight, and a bike takes one of three people an hour. Ana
    always works. Ben and Cleo are seasonal, and Ben comes first. A usual week brings 80 bikes."""
    ana = {"shift": "Day", "speed": {"Paint": 1.0}}
    content: dict[str, Any] = json.loads(one_worker(60).model_dump_json())
    content["money"] |= {"wages_an_hour": {"worker": 30, "mechanic": 0}, "repair_parts": {}}
    return content | {
        "bikes_per_day": 16,
        "breakdowns": {},
        "machines": [{"id": f"paint-{n}", "step": "Paint"} for n in (1, 2, 3)],
        "workers": {"Ana": ana, "Cleo": ana, "Ben": ana},
        "seasonal_people": {
            "people": ["Ben", "Cleo"],
            "wage_an_hour": 33,
            "where_from": {"people": "invented", "wage_an_hour": "invented"},
        },
    }


def factory_and_days(
    ordered: dict[int, int], days: int, due_after_days: int = 15, helpers: int = 2
) -> tuple[Factory, list[Day]]:
    """`ordered`: how many bikes on which day, each in the morning. `helpers`: seasonal people."""
    content = three_people()
    names = ["Ben", "Cleo", *(f"Helper {n}" for n in range(3, helpers + 1))]
    content["workers"] |= dict.fromkeys(names, content["workers"]["Ana"])
    content["seasonal_people"]["people"] = names
    factory = Factory.model_validate(content)
    due = {"deadline": due_after_days * MINUTES_PER_DAY}
    # Ten bikes for each customer, or what is left of them.
    sizes = [range(ordered.get(day, 0), 0, -10) for day in range(1, days + 1)]
    each = [a_day(*({"quantity": min(left, 10)} | due for left in day)) for day in sizes]
    return factory, [Day.model_validate(day, context={"factory": factory}) for day in each]


def a_run(
    ordered: dict[int, int],
    days: int,
    days_with_orders: int,
    season: int,
    due_after_days: int = 15,
    helpers: int = 2,
    ill: Sequence[Ill] = (),
) -> Simulation:
    factory, played = factory_and_days(ordered, days, due_after_days, helpers)
    exactly = {bike.id: {"Paint": 100} for bike in bikes_in_a_row(played)}
    return Simulation(factory, played, exactly, [], season, days_with_orders, illnesses=ill)


def test_seasonal_people_work_and_are_paid_only_in_the_weeks_when_they_are_asked_for() -> None:
    # 49 bikes come on Monday of week 3. Three people build 48 that day, and one more by 09:00 on
    # day 12.
    run = a_run({1: 40, 6: 10, 11: 49}, days=25, days_with_orders=11, season=100)
    asked, answers = [], {1: 1, 2: 0, 3: 2, 4: 1}
    while question := run.to_plan():
        week, shift = question
        asked.append((run.now // MINUTES_PER_DAY + 1, week, shift))
        with pytest.raises(ValueError, match="there are 2"):
            run.ask_for(3)
        run.ask_for(answers[week])
        while run.trios():
            run.choose(0)
    # A week ahead, on Monday morning. Only the first week of a run has no Monday before it. On day
    # 16 nothing is left to do, so nobody is asked for week 5.
    assert asked == [(1, 1, "Day"), (1, 2, "Day"), (6, 3, "Day"), (11, 4, "Day")]

    worked = defaultdict(set)
    for event in run.log():
        if isinstance(event, JobEvent):
            worked[event.minute // WEEK + 1].add(event.trio.worker)
    assert worked == {1: {"Ana", "Ben"}, 2: {"Ana"}, 3: {"Ana", "Ben", "Cleo"}}

    paid: defaultdict[str, int] = defaultdict(int)
    for entry in run.entries() or []:
        paid[entry.reason] -= entry.cents
    # 16 hours a day. Ana for 11 days and the first hour of day 12: 177 x $30. A seasonal person
    # costs 80 x $33 = $2,640 a week. Ben for week 1. Both for all of week 3, although nothing is
    # left to do on its second day. And Ben for week 4, which was promised to him before.
    assert paid["wages"] == 5_310_00
    assert paid["seasonal people"] == 4 * 2_640_00


def test_the_built_in_rules_ask_for_enough_people_for_the_work_that_is_known() -> None:
    """A bike is an hour of work. Each person is there for 80 hours a week, and works for 90% of
    them: 72 bikes."""

    def come(ordered: int, season: int = 100, ill: Sequence[Ill] = ()) -> list[int]:
        """In week 1, and in week 2, which brings no orders."""
        run = a_run({1: ordered}, days=10, days_with_orders=5, season=season, ill=ill)
        run.play()
        return [event.people for event in run.log() if isinstance(event, AskedForEvent)]

    # A usual week brings 80 bikes. 20 are there, so 60 more should come: too many for Ana alone.
    assert come(20) == [1, 0]
    # 80% of it are 64 bikes. She can do that.
    assert come(20, season=80) == [0, 0]
    # 108 more than she can do. By the next Monday three people can build 216.
    assert come(180) == [2, 0]
    # Then 64 are left, enough for her alone. Or 84, or 184.
    assert come(280) == [2, 0]
    # Ana is ill that Monday, and nobody knows for how long. The others can build 144: 136 are left.
    assert come(280, ill=[Ill("Ana", 1, 1)]) == [2, 1]
    assert come(300) == [2, 1]
    assert come(400) == [2, 2]


def weighing(**more: float) -> Weights:
    """Weights that only look at some of the facts about seasonal people, by the words after the
    colon."""
    counts = {f"seasonal people: {fact}": weight for fact, weight in more.items()}
    assert counts.keys() <= SEASONAL_FACTS.keys()
    return Weights(dict.fromkeys(ALL_FACTS, 0.0) | counts)


def test_those_who_learn_see_what_a_boss_would_look_at_and_answer_with_a_share() -> None:
    def come(rule: Rule) -> int:
        """Ana builds 80 of the 100 bikes in week 1, alone, so 20 are too late. Then 40 more come.
        It is a busy season, 130% of 80 bikes a week, and the last week with orders. How many of 100
        helpers come in week 3?"""
        run = a_run({1: 100, 6: 40}, 15, 10, season=130, due_after_days=3, helpers=100)
        while question := run.to_plan():
            if question[0] == 3:
                break
            run.ask_for(0)
            while run.trios():
                run.choose(0)
        run.play(rule, stop_at=sum(run.choices_made()) + 1)
        return [event.people for event in run.log() if isinstance(event, AskedForEvent)][-1]

    # Everybody at 0, and half of them at -0.5. So "always 1" at -1 shows any other fact in percent.
    assert come(weighing()) == 100
    assert come(weighing(**{"always 1": -0.5})) == 50
    percent = {
        # 60 bikes are there and 64 more should come. Ana does 72, so 52 are left for her 80 hours.
        "more work than those who always come can do": 0,
        "less work than those who always come can do": 35,
        "more work than even everybody can do": 0,
        "work of the orders that are known, for those who always come": 75,
        "how much more the season brings than usual": 60,  # 30%, in steps of 50%
        "share of the bikes that are too late already": 33,
        "for next week, not for this one": 100,
        "no new orders come that week": 100,
    }
    assert len(percent) + 1 == len(SEASONAL_FACTS)
    for fact, expected in percent.items():
        assert come(weighing(**{fact: 1, "always 1": -1})) == expected, fact


def test_a_new_ai_begins_with_everybody_and_a_small_change_can_send_somebody_home() -> None:
    factory = load_factory(ROOT / "data" / FILES[0])
    pool = Runs(factory, "tuning")

    def come(rule: Rule) -> list[int]:
        """On the first morning, for two shifts and two weeks."""
        run = pool.run(1).start()
        run.play(rule, stop_at=4)
        return [event.people for event in run.log() if isinstance(event, AskedForEvent)]

    # Those who learned before this choice was there are in the second half.
    names, everybody = list(facts_in(factory)), [4, 4, 4, 4]
    first = begin_evolution(factory, 1).now.candidates[0]
    later = (
        SEASONAL_FACTS.keys() | LESSON_FACTS.keys() | CART_FACTS.keys() | REPUTATION_FACTS.keys()
    ) | LATELY_FACTS.keys()
    before = dict.fromkeys(ALL_FACTS.keys() - later, 1.0)
    new = new_network(1, with_seasonal=True)
    for rule in Weights(dict(zip(names, first, strict=True))), new:
        assert can_choose(rule, "seasonal people") and come(rule) == everybody
    for rule in Weights(before), new_network(1, with_season=True):
        assert not can_choose(rule, "seasonal people") and come(rule) == everybody

    # A training of the network tries copies like these, and 6 to 17 of 20 send somebody home. If
    # all or none did, there would be nothing to compare.
    luck, others = random.Random(1), []
    for seed in range(1, 7):
        numbers = new_network(seed, with_seasonal=True).numbers
        copies = [Network([it + luck.gauss(0, 0.05) for it in numbers]) for _ in range(20)]
        others.append(sum(come(copy) != everybody for copy in copies))
    assert 30 <= sum(others) <= 90, others


@pytest.mark.parametrize("file", FILES)
def test_nobody_works_in_a_real_factory_who_was_not_asked_for(file: str) -> None:
    """With any answers, and every rule of the game switched on that asks for people."""
    factory = load_factory(ROOT / "data" / file).model_copy(update={"people_may_wait": True})
    expert = load_expert(ROOT / "data/expert-rule.json").rule
    run = Runs(factory, "tuning").run(1).start()
    luck = random.Random(1)
    there: defaultdict[int, set[str]] = defaultdict(
        lambda: set(factory.workers) - set(factory.seasonal_people.people)  # type: ignore[union-attr]
    )
    while True:
        while question := run.to_plan():
            week, shift = question
            people = factory.seasonal_in(shift)
            asked_for = luck.randint(0, len(people))
            there[week] |= set(people[:asked_for])
            run.ask_for(asked_for)
        before = sum(run.choices_made())
        run.play(expert, stop_at=before + 1)
        if sum(run.choices_made()) == before:
            break
    worked = defaultdict(set)
    for event in run.log():
        if isinstance(event, JobEvent) and event.what in ("choice", "helps"):
            worked[event.minute // WEEK + 1].add(event.trio.worker)
    assert len(worked) >= 3
    for week, people_at_work in worked.items():
        assert people_at_work <= there[week]
        assert people_at_work & set(factory.seasonal_people.people)  # type: ignore[union-attr]


def test_a_file_is_refused_if_a_week_without_seasonal_people_would_stop_a_step(
    tmp_path: Path,
) -> None:
    """In the morning only Daniel and Farid can sand."""
    content = json.loads((ROOT / "data/factory-with-seasons.json").read_text("utf-8"))
    content["same_as"] = str(ROOT / "data/factory.json")
    content["seasonal_people"]["people"] += ["Daniel", "Farid"]
    (tmp_path / "factory.json").write_text(json.dumps(content), "utf-8")
    with pytest.raises(FactoryError, match="only seasonal people can do 'Sand' in the shift 'Morn"):
        load_factory(tmp_path / "factory.json")


def test_the_report_says_how_many_came_each_week_and_what_they_cost(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "factory.json").write_text(json.dumps(three_people()), "utf-8")
    ordered = {1: [10] * 10, 6: [1]}
    files = []
    for number in range(1, 11):
        orders = [{"quantity": n, "deadline": "24:00"} for n in ordered.get(number, [])]
        files.append(str(tmp_path / f"day-{number}.json"))
        Path(files[-1]).write_text(json.dumps(a_day(*orders)), "utf-8")
    assert main(["run", *files, "--factory", str(tmp_path / "factory.json")]) == 0
    text = "\n".join(" ".join(line.split()) for line in capsys.readouterr().out.splitlines())
    # 100 bikes in week 1, and 80 that week 2 could bring: more than the 72 that Ana can build in a
    # week, so one person helps her. 5 days of 16 hours at $33, also in week 2 with its one bike.
    assert "Week Day Cost\n1 1 of 2 $2,640\n2 1 of 2 $2,640\nAll $5,280\n" in text


@pytest.mark.parametrize("file", [FILES[0], pytest.param(FILES[1], marks=pytest.mark.long)])
def test_a_quiet_season_earns_money_and_a_usual_one_3_to_8_percent_of_its_sales(file: str) -> None:
    """When the expert rule runs the factory, and by more than the margin of error."""
    pool = Runs(load_factory(ROOT / "data" / file), "tuning")
    runs = [pool.run(number) for number in range(1, 41)]
    expert = load_expert(ROOT / "data/expert-rule.json").rule

    def earned(seasons: range) -> tuple[float, float, float]:
        """A week on average, its margin of error, and what the bikes of a week sell for."""
        those = [run for run in runs if run.season in seasons]
        profits = [it.profit for it in play_games([(run.start(), expert) for run in those])]
        money = [profit for profit in profits if profit is not None]
        prices = pool.factory.money.bikes  # type: ignore[union-attr]
        sales = [
            prices[bike.model].price * (1.15 if bike.rush else 1) / 3
            for run in those
            for bike in bikes_in_a_row(run.days)
        ]
        margin = 1.96 * statistics.stdev(money) / math.sqrt(len(money))
        return statistics.fmean(money), margin, sum(sales) / len(those)

    quiet, margin, _ = earned(range(60, 87))
    assert quiet > margin
    usual, _, sales = earned(range(94, 107))
    assert 0.03 < usual / sales < 0.08
