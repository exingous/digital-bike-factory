"""One person teaches another (rust/src/lessons.rs, D-069)."""

import json
import math
import random
from collections import Counter
from fractions import Fraction
from pathlib import Path
from typing import Any

from random_days import (
    in_batches,
    small_breakdowns,
    small_day,
    small_factory,
    with_carts,
    with_conversions,
    with_large_machines,
)
from test_large_machines import a_day, changed, started

from bikefactory.factory import Factory, load_factory
from bikefactory.orders import bikes_in_a_row
from bikefactory.report import summary
from bikefactory.rules import (
    ALL_FACTS,
    LESSON_FACTS,
    Network,
    Rule,
    Weights,
    load_expert,
    new_network,
)
from bikefactory.runs import Runs
from bikefactory.simulator import (
    Breakdown,
    Event,
    Ill,
    JobEvent,
    LessonEvent,
    Simulation,
    Trio,
    draw_variation,
)

ROOT = Path(__file__).parents[1]
FILE = ROOT / "data/factory-with-lessons.json"
EXPERT = load_expert(ROOT / "data/expert-rule.json").rule
CLEAR_YES = 1.0  # so much is needed for a lesson, see LESSON in rust/src/weighted_sum.rs


def lessons(needed: int, first_speed: float, jobs_to_usual_speed: int) -> dict[str, Any]:
    numbers = {
        "lessons_needed": needed,
        "takes_percent_longer": 50,
        "first_speed": first_speed,
        "jobs_to_usual_speed": jobs_to_usual_speed,
    }
    return numbers | {"where_from": dict.fromkeys(numbers, "invented")}


def welders(ana_welds_at: float = 1.0, **changes: Any) -> Factory:
    """Two machines, and 40 minutes to weld a bike. In the day shift only Ana can, and in the late
    one only Eve. After 2 lessons one welds alone, at half the speed, and after 2 more jobs at the
    usual speed. An hour of work after the shift costs $15."""
    money = json.loads(load_factory(ROOT / "data/tiny-factory.json").model_dump_json())["money"]
    money |= {"bikes": {"City": money["bikes"]["City"]}, "repair_parts": {"small": 0}}
    hours = {"Day": {"start": "08:00", "end": "16:00"}, "Late": {"start": "16:00", "end": "24:00"}}
    return changed(
        shifts=hours,
        money=money,
        machines=[{"id": "weld-1", "step": "Weld"}, {"id": "weld-2", "step": "Weld"}],
        models={"City": {"minutes": {"Weld": 40}}},
        workers={
            "Ana": {"shift": "Day", "speed": {"Weld": ana_welds_at}},
            "Ben": {"shift": "Day", "speed": {"Cut": 1.0}},
            "Eve": {"shift": "Late", "speed": {"Weld": 1.0}},
            "Fay": {"shift": "Late", "speed": {"Cut": 1.0}},
        },
        mechanics={"Max": {"shift": "Day"}},
        breakdowns={
            "small": {"average_per_day": 0, "hands_on_minutes": {"shortest": 1, "longest": 60}}
        },
        lessons=lessons(2, 0.5, 2),
        **changes,
    )


def choose(run: Simulation, worker: str) -> dict[str, int]:
    """How long everybody is expected to take for the first bike. Then this one starts."""
    options = [trio for trio in run.trios() if trio.order == run.trios()[0].order]
    run.choose([trio.worker for trio in options].index(worker))
    return {trio.worker: trio.planned_minutes for trio in options}


def test_a_lesson_keeps_both_busy_and_then_the_learner_is_slow_at_first_and_faster_each_time() -> (
    None
):
    bikes = ["City red 16:00"] * 7
    run = started(welders(), *bikes)
    for number in range(2):
        assert run.now == number * 60  # 40 minutes and half of that, twice
        assert choose(run, "Ana") == {"Ana": 40}
        job, who = run.could_learn() or (None, [])
        assert job and job.worker == "Ana" and who == ["Ben"]  # Fay is not there
        run.teach(0)
    # The other machine stood still, because nobody else can weld. Now Ben welds alone too.
    assert run.now == 120
    assert choose(run, "Ben") == {"Ana": 40, "Ben": 80}
    assert run.could_learn() is None
    choose(run, "Ana")
    assert (run.now, choose(run, "Ana")) == (160, {"Ana": 40})
    # Ben has welded one bike alone: half way from 0.5 to 1.0 it is 0.75, and 40 / 0.75 = 53.3.
    assert run.now == 200
    assert choose(run, "Ben") == {"Ana": 40, "Ben": 54}
    choose(run, "Ana")
    ends = [event.minute for event in run.log() if event.what == "end"]
    assert ends == [60, 120, 160, 200, 200, 240, 254]
    assert run.speeds()["Ben"] == {"Cut": 1.0, "Weld": 1.0}
    text = summary(run.factory, [a_day(run.factory, *bikes)], run)
    assert "- Weld, Ben: can do it now, at 1.00 of the usual speed, after 2 lessons" in text
    assert "Weld  Day    Ana, Ben" in text


def test_what_becomes_of_a_lesson_when_the_machine_breaks_or_the_shift_ends() -> None:
    late = ["City red 24:00 15:30"]
    breaks = Breakdown(30, "weld-1", "small", hands_on_minutes=10, wait_for_part_minutes=0)
    run = started(welders(), "City red 16:00", *late, breakdowns=(breaks,))
    choose(run, "Ana")
    run.teach(0)
    # It broke after 30 of 60 minutes. Half of the work is left: 20 minutes for Ana alone.
    run.send_mechanic(0)
    assert (run.now, choose(run, "Ana")) == (30, {"Ana": 20})
    assert run.could_learn() is None  # nobody learns from the rest of a job
    # The other bike comes half an hour before both go home. They stay until it is done, at 16:30.
    # Of the two lessons it was the first that counts, so Ben can't weld alone.
    assert (run.now, choose(run, "Ana")) == (450, {"Ana": 40})
    run.teach(0)
    whole = [(event.minute, event.lesson) for event in run.log() if event.what == "lesson over"]
    assert whole == [(510, 1)]
    assert "Weld" not in run.speeds()["Ben"]
    late_work = [e.cents for e in run.entries() or [] if e.reason == "work after the shift"]
    assert late_work == [-2 * 7_50]  # half an hour of each of the two


def test_where_speeds_are_learned_lessons_and_beginners_give_nothing_away() -> None:
    """Ana is really twice as fast as usual, and nobody knows it."""
    numbers = {"usual_jobs_at_the_start": 3, "jobs_that_count": 30}
    learned = numbers | {"where_from": dict.fromkeys(numbers, "invented")}
    run = started(welders(2.0, learned_speeds=learned), *["City red 16:00"] * 5)
    for number in range(2):
        assert run.now == number * 30  # she needs 20, and half of that more with Ben
        assert choose(run, "Ana") == {"Ana": 40}  # and is still taken to be average
        run.teach(0)
    # Ben too, although he really starts at half the speed and needs 80. Then it is known:
    # (3 + 79.5 / 40) / 4 = 1.247 times as long, speed 0.80, and 40 / 0.80 = 50.
    assert (run.now, choose(run, "Ben")) == (60, {"Ana": 40, "Ben": 40})
    choose(run, "Ana")
    assert (run.now, run.speeds()["Ben"]["Weld"]) == (80, 1.0)
    choose(run, "Ana")
    assert run.speeds()["Ben"]["Weld"] == 0.8


def weighing(**more: float) -> Weights:
    """Weights that only look at some of the facts about lessons, by the words after the colon."""
    counts = {f"lesson: {fact}": weight for fact, weight in more.items()}
    assert counts.keys() <= LESSON_FACTS.keys()
    return Weights(dict.fromkeys(ALL_FACTS, 0.0) | counts)


def test_those_who_learn_see_what_a_boss_would_look_at() -> None:
    """A bike is cut for 20 minutes and welded for 20. In the day shift Ben and Cleo can cut, and
    Cleo paints too. Ana and Dan can weld, but Dan is ill. It takes 4 lessons."""
    content = json.loads(welders().model_dump_json())
    content["models"]["City"]["minutes"] = {"Cut": 20, "Weld": 20}
    for machine, name, step in zip(
        content["machines"], ("cut", "weld"), ("Cut", "Weld"), strict=True
    ):
        machine |= {"id": name, "step": step}
    content["lessons"]["lessons_needed"] = 4
    can = {"Ana": ["Weld"], "Dan": ["Weld"], "Ben": ["Cut"], "Cleo": ["Cut", "Paint"]}
    can_late = {"Eve": ["Cut", "Weld"]}
    content["workers"] = {
        name: {"shift": shift, "speed": dict.fromkeys(steps, 1.0)}
        for shift, people in (("Day", can), ("Late", can_late))
        for name, steps in people.items()
    }
    factory = Factory.model_validate(content)
    days = [a_day(factory, *["City red 24:00"] * 12), a_day(factory, "City red 24:00")]
    exactly = {bike.id: dict.fromkeys(factory.steps, 100) for bike in bikes_in_a_row(days)}
    run = Simulation(factory, days, exactly, illnesses=[Ill("Dan", 1, 1)])
    # Ben learns in the first lesson, then Cleo in two. Whoever doesn't learn cuts.
    pupils = ["Ben", "Cleo", "Cleo"]
    while pupils or not (asked := run.could_learn()) or asked[0].step == "Cut":
        if asked := run.could_learn():
            learns = pupils and asked[0].step == "Weld" and pupils[0] in asked[1]
            run.teach(asked[1].index(pupils.pop(0)) if learns else None)
        else:
            cuts = "Cleo" if pupils[:1] == ["Ben"] else "Ben"
            who = [trio.worker for trio in run.trios()]
            run.choose(who.index(cuts) if cuts in who else 0)
    assert run.now == 130 and asked[0].worker == "Ana" and asked[1] == ["Cleo"]

    def learns_along(rule: Rule) -> bool:
        another = run.copy()
        another.play(rule, stop_at=sum(run.choices_made()) + 1)
        return any(event.minute == 130 and event.what == "lesson" for event in another.log())

    seen = {
        # Of a bike 10 minutes for each who can weld, 10 for each who can cut, and 0 for the two
        # other steps. An average step has 5, so it is 100% more. Counted in halves.
        "how much busier than others those of the shift are who can do the step": 2,
        "share of them who are ill today": 1 / 2,
        "share of the lessons that the learner has had": 2 / 4,
        "share that another one of the shift has had, who can't do it yet": 1 / 4,
        # Cleo knows 2, and the four of them 5 in all. Counted in pairs.
        "how many steps more than others of the shift the learner knows": (2 - 5 / 4) / 2,
        "how much longer the job takes": 10 / 10,
        # Two bikes wait to be welded by Ana, and five to be cut by Ben or Cleo. In 2 hours.
        "work that waits at the step for each who can do it": 2 * 20 / 120,
        "work that waits for the learner at another step": 5 * 20 / 2 / 120,
        "days left with new orders": (2 - 130 / 960) / 10,
    }
    assert len(seen) + 1 == len(LESSON_FACTS)
    for fact, expected in seen.items():
        for less, yes in (-0.005, True), (0.005, False):
            weights = weighing(**{fact: 1, "always 1": CLEAR_YES - expected - less})
            assert learns_along(weights) == yes, fact


def test_whoever_never_teaches_plays_as_if_nobody_could_learn() -> None:
    """The expert rule stays what it is, and so do the methods that learned before there were
    lessons. Also a copy of a run in which somebody learns: the two go their own ways."""
    with_lessons = load_factory(FILE)
    without = load_factory(ROOT / "data/factory-with-ill-people.json")
    runs = [Runs(factory, "tuning").run(3, days=2).start() for factory in (with_lessons, without)]
    another = runs[0].copy()
    teach_everybody_to_sand(another)
    for run in runs:
        run.play(EXPERT)
    assert runs[0].log() == runs[1].log()
    assert runs[0].entries() == runs[1].entries()
    can = [
        {name for name, can in run.speeds().items() if "Sand" in can} for run in (another, *runs)
    ]
    assert len(can[0]) > len(can[1]) == len(can[2]) == 4


def teach_everybody_to_sand(run: Simulation) -> None:
    made = -1
    while made < (made := sum(run.choices_made())):
        while asked := run.could_learn():
            run.teach(0 if asked[0].step == "Sand" else None)
        run.play(EXPERT, stop_at=sum(run.choices_made()) + 1)


class Follower:
    """Follows everybody by the log and the factory file alone, and fails at the first job that
    can't be. `bikes`: the model of each."""

    def __init__(self, factory: Factory, bikes: dict[str, str]) -> None:
        self.factory = factory
        self.bikes = bikes
        self.machines = {machine.id: machine for machine in factory.machines}
        self.practice = Counter[tuple[str, str]]()  # of who and which step
        self.busy: dict[str, str] = {}  # who -> at which machine
        self.learners: dict[str, str] = {}  # machine -> who learns along
        self.rests: set[str] = set()  # the bikes with a job that was stopped
        self.jobs_alone = 0

    def speed(self, who: str, step: str) -> Fraction | None:
        if speed := self.factory.workers[who].speed.get(step):
            return Fraction(str(speed))
        rules = self.factory.lessons
        assert rules
        alone = self.practice[who, step] - rules.lessons_needed
        if alone < 0:
            return None
        first = Fraction(str(rules.first_speed))
        share = min(Fraction(alone, rules.jobs_to_usual_speed), Fraction(1))
        return Fraction(round((first + (1 - first) * share) * 1000), 1000)

    def steps_of(self, trio: Trio) -> list[str]:
        """More than one where a large machine does several in one go."""
        machine, steps = self.machines[trio.machine], self.factory.steps
        later = steps[steps.index(trio.step) :]
        in_one_go = {machine.step, *machine.also} if machine.in_one_go else {trio.step}
        return [step for step in later if step in in_one_go]

    def read(self, event: Event) -> None:
        if isinstance(event, LessonEvent):
            who, step = event.learner, event.trio.step
            if event.what == "lesson":
                assert self.speed(who, step) is None and who not in self.busy
                assert event.lesson == self.practice[who, step] + 1
                self.busy[who], self.learners[event.trio.machine] = event.trio.machine, who
            else:
                self.practice[who, step] += 1
        elif isinstance(event, JobEvent) and event.what in ("choice", "helps"):
            trio = event.trio
            speed = self.speed(trio.worker, trio.step)
            assert speed and trio.worker not in self.busy
            self.busy[trio.worker] = trio.machine
            if not self.machines[trio.machine].is_large and trio.order not in self.rests:
                minutes = self.factory.models[self.bikes[trio.order]].minutes[trio.step]
                assert trio.planned_minutes == math.ceil(minutes / speed)
                self.jobs_alone += trio.step not in self.factory.workers[trio.worker].speed
        elif isinstance(event, JobEvent) and event.what in ("end", "pause"):
            trio = event.trio
            learner = self.learners.pop(trio.machine, None)
            # Of several bikes on a machine only the first one still finds people there.
            for who in [who for who, machine in self.busy.items() if machine == trio.machine]:
                del self.busy[who]
                if event.what == "end" and who != learner:
                    self.practice.update((who, step) for step in self.steps_of(trio))
            change = self.rests.add if event.what == "pause" else self.rests.discard
            change(trio.order)


def test_nobody_works_alone_at_a_step_that_was_not_learned_on_many_random_days() -> None:
    """Everything is asked and answered by chance. Who could learn along, who can do what, how fast,
    and nobody is ever in two places: worked out again by `Follower`."""
    lessons_given = jobs_alone = 0
    for seed in range(120):
        luck = random.Random(f"lessons {seed}")
        factory = small_factory(luck)
        if seed % 3 < 2:
            factory = (with_carts, with_large_machines)[seed % 3](luck, factory)
        if seed % 2 == 0:
            factory = with_conversions(luck, factory)
        rules = lessons(luck.randint(1, 3), luck.choice([0.5, 0.7, 1.0]), luck.randint(1, 4))
        content = json.loads(factory.model_dump_json())
        content |= {"lessons": rules, "people_may_wait": seed % 4 == 0}
        factory = Factory.model_validate(content)
        days = [in_batches(luck, factory, small_day(luck, factory)) for _ in range(3)]
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        ill = {worker for worker in factory.workers if luck.random() < 0.2}  # on day 2
        illnesses = [Ill(worker, 2, 1) for worker in ill]
        run = Simulation(factory, days, variation, breakdowns, illnesses=illnesses)
        new = new_network(seed, *[True] * 5).numbers
        network = Network([number or luck.gauss(0, 0.3) for number in new])

        follower = Follower(factory, {bike.id: bike.model for bike in bikes_in_a_row(days)})
        read, made = 0, -1
        while made < (made := sum(run.choices_made())):
            for event in run.log(since=read):
                follower.read(event)
                read += 1
            if asked := run.could_learn():
                trio, who = asked
                shift, is_day_2 = factory.workers[trio.worker].shift, 1440 <= run.now < 2880
                assert who == [
                    name
                    for name, worker in factory.workers.items()
                    if worker.shift == shift
                    and follower.speed(name, trio.step) is None
                    and name not in follower.busy
                    and not (is_day_2 and name in ill)
                ]
                run.teach(luck.choice([None, *range(len(who))]))
            else:
                run.play(network if seed % 5 else EXPERT, stop_at=made + 1)
        assert not follower.busy
        lessons_given += sum(taught.lessons for taught in run.who_taught_whom())
        jobs_alone += follower.jobs_alone
    assert lessons_given > 500 and jobs_alone > 500
