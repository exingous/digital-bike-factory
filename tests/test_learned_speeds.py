"""How fast people are is learned from their finished jobs (rust/src/learned_speeds.rs, E20)."""

import json
import random
from itertools import count
from pathlib import Path

from random_days import (
    in_batches,
    small_breakdowns,
    small_day,
    small_factory,
    with_carts,
    with_conversions,
    with_large_machines,
)
from test_large_machines import a_day, changed, jobs, started

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY, bikes_in_a_row
from bikefactory.report import summary
from bikefactory.rules import Network, load_expert, new_network
from bikefactory.runs import Runs
from bikefactory.simulator import (
    Breakdown,
    Event,
    JobEvent,
    MachineEvent,
    Simulation,
    draw_variation,
)

ROOT = Path(__file__).parents[1]
FILE = ROOT / "data/factory-with-learned-speeds.json"
LEARNED = load_factory(FILE).learned_speeds


def as_fast(factory: Factory, person: str, step: str, speed: float) -> Factory:
    data = json.loads(factory.model_dump_json())
    data["workers"][person]["speed"][step] = speed
    return Factory.model_validate(data)


def first_job_over(factory: Factory, log: list[Event], person: str, step: str) -> float:
    """The minute when this person's first job with this step ends, or stops because the machine
    broke: then everybody sees how far it got."""
    does = {it.id: {it.step, *it.also} if it.in_one_go else set() for it in factory.machines}
    people: dict[str, set[str]] = {}
    for event in log:
        if isinstance(event, JobEvent):
            trio, machine = event.trio, event.trio.machine
            if event.what in ("choice", "helps"):
                before = people[machine] if event.what == "helps" else set()
                people[machine] = before | {trio.worker}
            is_over = event.what in ("end", "pause") and person in people[machine]
            if is_over and step in does[machine] | {trio.step}:
                return event.minute
    return float("inf")


def test_nothing_gives_away_how_fast_somebody_is_before_a_job_shows_it() -> None:
    """One person is really 3 times as fast at one step, or 3 times as slow. Until that person's
    first job with it is over, whoever chooses knows exactly the same at every choice, and the log
    is the same."""
    expert = load_expert(ROOT / "data/expert-rule.json").rule
    compared = differ_later = 0
    for seed in range(24):
        luck = random.Random(f"learned speeds {seed}")
        factory = small_factory(luck)
        if seed % 3 < 2:
            factory = (with_carts, with_large_machines)[seed % 3](luck, factory)
        if seed % 2 == 0:
            factory = with_conversions(luck, factory)
        may_wait = seed % 4 == 0
        changes = {"learned_speeds": LEARNED, "people_may_wait": may_wait}
        factory = factory.model_copy(update=changes)
        days = [in_batches(luck, factory, small_day(luck, factory)) for _ in range(2)]
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        # Numbers by chance: it also converts machines, and lets people wait.
        new = new_network(seed, *[True] * 5).numbers
        network = Network([number or luck.gauss(0, 0.3) for number in new])

        pairs = [(who, step) for who, it in factory.workers.items() for step in it.speed]
        for person, step in luck.sample(pairs, min(4, len(pairs))):
            speed = factory.workers[person].speed[step] * luck.choice([3, 1 / 3])
            twins = factory, as_fast(factory, person, step, speed)
            for rule in network, expert:
                runs = [Simulation(twin, days, variation, breakdowns) for twin in twins]
                logs = []
                for run in runs:
                    whole = run.copy()
                    whole.play(rule)
                    logs.append(whole.log())
                until = min(first_job_over(factory, log, person, step) for log in logs)
                before = [[event for event in log if event.minute < until] for log in logs]
                assert before[0] == before[1]
                for made in count():
                    is_over = sum(runs[0].choices_made()) < made
                    if is_over or runs[0].now >= until:
                        break
                    known = [run.all_that_is_known() for run in runs]
                    assert known[0] == known[1], (seed, person, step)
                    compared += 1
                    for run in runs:
                        run.play(rule, stop_at=made + 1)
                differ_later += logs[0] != logs[1]
    assert compared > 2_000
    assert differ_later > 80  # so many times it did make a difference in the end


def test_a_day_agrees_with_the_one_worked_by_hand() -> None:
    small = {"average_per_day": 0, "hands_on_minutes": {"shortest": 1, "longest": 60}}
    factory = changed(
        learned_speeds=json.loads(FILE.read_text("utf-8"))["learned_speeds"],
        money=None,
        machines=[{"id": "weld", "step": "Weld"}],
        models={"City": {"minutes": {"Weld": 40}}},
        workers={
            "Ana": {"shift": "Day", "speed": {"Weld": 2.0}},
            "Ben": {"shift": "Day", "speed": {"Weld": 0.5}},
        },
        mechanics={"Max": {"shift": "Day"}},
        breakdowns={"small": small},
    )
    breaks = Breakdown(40, "weld", "small", hands_on_minutes=10, wait_for_part_minutes=0)
    day = started(factory, *["City red 16:00"] * 3, breakdowns=(breaks,))

    def choose(worker: str) -> dict[str, int]:
        """How long everybody is expected to take for the first bike. Then this one starts."""
        options = [trio for trio in day.trios() if trio.order == day.trios()[0].order]
        day.choose([trio.worker for trio in options].index(worker))
        return {trio.worker: trio.planned_minutes for trio in options}

    assert choose("Ben") == {"Ana": 40, "Ben": 40}  # nobody knows anything yet
    day.send_mechanic(0)
    # Ben needs 80 minutes, so after 40 half of the work is done. Everybody sees that, and not that
    # Ben would need 40 more. Whoever does it is still taken to be average.
    assert choose("Ana") == {"Ana": 20, "Ben": 20}
    # Ana needed 10 minutes, on the clock 9.5 of 20 usual ones: 0.475. With 3 usual jobs before that
    # it is (3 + 0.475) / 4 = 0.869 times the usual minutes, speed 1.15, and 40 / 1.15 = 34.8.
    # Ben has finished nothing.
    assert choose("Ben") == {"Ana": 35, "Ben": 40}
    # Ben needed 80: (3 + 79.5 / 40) / 4 = 1.247, speed 0.80.
    assert choose("Ben") == {"Ana": 35, "Ben": 50}
    ends = [(start, end, who) for start, end, _, who in jobs(day)]
    assert ends == [
        (0, 40, "Ben: O1"),
        (50, 60, "Ana: O1"),
        (60, 140, "Ben: O2"),
        (140, 220, "Ben: O3"),
    ]


def test_a_day_at_a_large_machine_agrees_with_the_one_worked_by_hand() -> None:
    """Two people do Cut and Weld in one go there, for two bikes. Nobody sees who made it slow."""
    numbers = {"usual_jobs_at_the_start": 1, "jobs_that_count": 30}
    line = {"step": "Cut", "also": ["Weld"], "in_one_go": True, "bikes": 2, "people": 2}
    factory = changed(
        learned_speeds=numbers | {"where_from": dict.fromkeys(numbers, "invented")},
        money=None,
        machines=[{"id": "saw", "step": "Cut"}, {"id": "line", **line}],
        models={"City": {"minutes": {"Cut": 20, "Weld": 20}}, "Kids": {"minutes": {"Cut": 10}}},
        workers={
            "Ana": {"shift": "Day", "speed": {"Cut": 1.0, "Weld": 1.0}},
            "Ben": {"shift": "Day", "speed": {"Cut": 1.0, "Weld": 0.5}},
        },
        mechanics={},
        breakdowns={},
    )
    kids, city = "Kids red 16:00", "City red 16:00"
    day = started(factory, kids, kids, city, city, kids, kids, city)

    def choose(machine: str, people: str, *bikes: str) -> None:
        for person, bike in [(person, bikes[0]) for person in people.split()] + [
            (people.split()[0], bike) for bike in bikes[1:]
        ]:
            options = [(trio.machine, trio.worker, trio.order) for trio in day.trios()]
            day.choose(options.index((machine, person, bike)))

    def expected(bike: str) -> dict[str, int]:
        return {
            f"{trio.worker}, {trio.machine}": trio.planned_minutes
            for trio in day.trios()
            if trio.order == bike
        }

    choose("saw", "Ana", "O1")
    # Ana cut 10 usual minutes in 10, on the clock 9.5: (1 + 0.95) / 2 = 0.975 times, speed 1.03.
    choose("line", "Ana Ben", "O2", "O3")
    # The City takes the longest, 40 usual minutes, and Ben welds at 0.5: 80. That is 79.5 / 40 =
    # 1.9875 times as long. Ana cuts faster than the others were taken to be, so it wasn't that.
    # Ben's Cut and both Welds: (1 + 1.9875) / 2 = 1.494 times, speed 0.67.
    assert day.now == 90
    assert expected("O4") == {"Ana, saw": 20, "Ben, saw": 30, "Ana, line": 60, "Ben, line": 60}
    choose("saw", "Ben", "O4")
    # Alone he shows that he cuts well: (2 x 1.494 + 19.5 / 20) / 3 = 1.321 times, speed 0.76.
    assert day.now == 110
    assert expected("O5") == {"Ana, saw": 10, "Ben, saw": 14, "Ana, line": 15, "Ben, line": 15}
    choose("line", "Ana Ben", "O5")
    day.choose(None)
    # A Kids has no Weld, but Ben is slow there all the same: 10 / 0.5 = 20 minutes, 1.95 times.
    # So both Welds are (2 x 1.494 + 1.95) / 3 = 1.646 times now, speed 0.61, and Cut is as before.
    assert day.now == 130
    assert expected("O6") == {"Ana, saw": 10, "Ben, saw": 14, "Ana, line": 17, "Ben, line": 17}
    assert expected("O7") == {"Ana, saw": 20, "Ben, saw": 27, "Ana, line": 66, "Ben, line": 66}


def test_after_two_weeks_the_speeds_are_known_and_the_report_says_how_well_but_names_nobody() -> (
    None
):
    factory = load_factory(FILE)
    run = Runs(factory, "tuning").run(2, days=10)
    played = run.start()
    played.play(load_expert(ROOT / "data/expert-rule.json").rule)
    near = played.how_near()
    assert near is not None
    # If everybody counted as average, it would be 11% in the middle and 43% for 9 of 10.
    assert near[0] < 5
    assert near[1] < 10
    text = summary(factory, run.days, played)
    assert f"{near[0]:.1f}% off in the middle" in " ".join(text.split())
    assert not [name for name in factory.workers if name in text]


def test_a_machine_that_is_bought_makes_nobody_forget_how_fast_people_are(factory: Factory) -> None:
    """A new machine is a new factory for the simulator. On the second morning everybody is expected
    to take as long as without it, and not as long as somebody of average speed."""
    offer = {"id": "Saw", "step": "Cut", "price": 400, "sold_for": 100, "where_from": "invented"}
    factory = Factory.model_validate(
        json.loads(factory.model_dump_json())
        | {
            "learned_speeds": json.loads(FILE.read_text("utf-8"))["learned_speeds"],
            "map": None,
            "machines_to_buy": [offer | {"there_after_working_days": 1, "moving_takes_hours": 1}],
            "money_to_invest": 700,
        }
    )
    lines = ["City red 16:00"] * 3
    days = [a_day(factory, *lines).model_copy(update={"id": f"day {n}"}) for n in (1, 2)]
    exactly = {bike.id: dict.fromkeys(factory.steps, 100) for bike in bikes_in_a_row(days)}
    expected = []
    for changes in [], ["day 1: buy Saw"]:
        run = Simulation(factory, days, exactly, changes=changes)
        while run.now < MINUTES_PER_DAY:
            run.play("oldest-first", stop_at=sum(run.choices_made()) + 1)
        assert any(isinstance(event, MachineEvent) for event in run.log()) == bool(changes)
        cuts = {trio.worker: trio.planned_minutes for trio in run.trios() if trio.step == "Cut"}
        expected.append(cuts)
    assert expected[0] == expected[1]
    assert expected[0]["Ana"] < 20  # 20 usual minutes, and she is quicker
