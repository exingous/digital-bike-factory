"""Why did the network start this job? The answer on the page (E06-S05), measured in Rust."""

import json
from pathlib import Path

import pytest
from test_money import a_day, one_worker
from test_web_page import ask_node, for_page, website_week, with_large, with_waiting

from bikefactory.factory import Factory
from bikefactory.orders import Day, bikes_in_a_row
from bikefactory.rules import ALL_FACTS, load_network, new_network
from bikefactory.runs import Run
from bikefactory.simulator import JobEvent, rule_for_rust

ROOT = Path(__file__).parents[1]
pytestmark = pytest.mark.usefixtures("browser_version")

ASK_WHY = """
import { askWhy } from "./src/why/ask.ts";

const { week, numbers, rule, expert, jobs } = asked;
const start = openWeek({ numbers }, week);
for (const job of jobs) {
  console.log(JSON.stringify(await askWhy(start, [{ rule }, { rule: expert }], job, () => true)));
}
"""


def that_likes(**facts: float) -> list[float]:
    """A network that only looks at these facts: the score of a job is their sum, each times its
    number here. One unit of each layer passes the sum on."""
    numbers = [0.0] * len(new_network(1).numbers)
    last_rows = len(numbers) - 34 * 16
    names = list(ALL_FACTS)
    for name, counts in facts.items():
        numbers[16 * names.index(name.replace("_", " "))] = counts
    numbers[last_rows] = 1.0  # the second layer reads the first unit of the first one
    numbers[len(numbers) - 16] = 1.0  # and its own first unit is the score
    return numbers


@pytest.mark.parametrize(
    ("likes", "decided", "two_decided", "reasons", "scores"),
    [
        # As without the rush: 0 points, like the others.
        ({"rush_order": 1}, ["rush"], False, ["rush"], [1, 0, 0]),
        # 20 minutes are 1/3 of an hour, 10 are 1/6. So bike 2 has 1 + 2 = 3, and the others have 1.
        # Without the rush it has 2, with 10 minutes it has 2 too: more. With neither it has 1.
        ({"rush_order": 1, "work_left": 6}, [], True, ["rush", "work left"], [3, 1, 1]),
        # The length of the job is counted in tens of minutes: 1 more for bike 2, and 1 more reason.
        (
            {"rush_order": 1, "work_left": 6, "length_of_this_job": 1},
            [],
            False,
            ["rush", "work left", "length"],
            [5, 2, 2],
        ),
    ],
)
def test_what_mattered_is_what_would_have_changed_the_choice(
    likes: dict[str, float],
    decided: list[str],
    two_decided: bool,
    reasons: list[str],
    scores: list[int],
) -> None:
    """Ana can begin one of three bikes. Bike 2 is a rush order and takes 20 minutes, the others
    take 10. Bike 1 is due first, so that is what the simple rule would have picked."""
    content = json.loads(one_worker(10).model_dump_json())
    content["models"]["Cargo"] = {"minutes": {"Paint": 20}}
    content["money"]["bikes"]["Cargo"] = content["money"]["bikes"]["City"]
    factory = Factory.model_validate(content)
    orders: list[dict[str, object]] = [
        {"deadline": "12:00"},
        {"deadline": "24:00", "rush": True, "model": "Cargo"},
        {"deadline": "18:00"},
    ]
    day = Day.model_validate(a_day(*orders), context={"factory": factory})
    exactly = {bike.id: {"Paint": 100} for bike in bikes_in_a_row([day])}
    asked = {
        "rule": {"numbers": that_likes(**likes)},
        "expert": "closest-deadline",
        "jobs": [{"minute": 0, "machine": 0}],
    }

    [answer] = ask_node(ASK_WHY, for_page(Run(factory, (day,), exactly, ())) | asked)
    why = json.loads(answer)

    assert (why["options"], why["rivals"]) == (3, 2)
    assert [(job["bike"], job["points"]) for job in why["best"]] == [(1, 100), (0, 0), (2, 0)]
    assert (why["expert"]["bike"], why["expert"]["points"]) == (0, 0)
    assert [one["thing"] for one in why["mattered"]] == reasons
    assert [one["thing"] for one in why["mattered"] if one["decided"]] == decided
    assert why["twoDecided"] == two_decided
    # It is a rush order while the others are none.
    assert (why["mattered"][0]["here"], why["mattered"][0]["others"]) == (1, 0)
    # What is drawn for each of the three jobs: the signals into the score add up to its score, which
    # here is the sum in the comments above. Each thing that the network likes adds its part.
    drawings = why["drawings"]
    drawn = [sum(line["adds"] for line in one["toScore"]) for one in drawings]
    assert drawn == pytest.approx(scores)
    facts = {fact["name"]: fact["adds"] for fact in drawings[0]["facts"]}
    assert facts.keys() == {name.replace("_", " ") for name in likes}
    assert sum(facts.values()) == pytest.approx(scores[0])


def test_the_job_that_is_explained_is_the_one_that_was_started() -> None:
    """In the week of the trained network, and with one that knows of large machines and waiting."""
    knows_all = new_network(3, *[True] * 7)
    for run, network in [
        (website_week(1), load_network(ROOT / "data/network.json").rule),
        (with_waiting(with_large(website_week(7))), knows_all),
    ]:
        played = run.start()
        played.play(network)
        choices = [
            event
            for event in played.log()
            if isinstance(event, JobEvent) and event.what == "choice"
        ]
        machines = [machine.id for machine in run.factory.machines]
        workers = list(run.factory.workers)
        bikes = [bike.id for bike in bikes_in_a_row(run.days)]
        some = choices[:: len(choices) // 25]
        jobs = [{"minute": it.minute, "machine": machines.index(it.trio.machine)} for it in some]
        asked = {"rule": rule_for_rust(network), "expert": "closest-deadline", "jobs": jobs}
        answers = map(json.loads, ask_node(ASK_WHY, for_page(run) | asked))
        for choice, why in zip(some, answers, strict=True):
            chosen, *others = why["best"]
            assert why["options"] == choice.options
            assert bikes[chosen["bike"]] == choice.trio.order
            assert workers[chosen["worker"]] == choice.trio.worker
            assert machines[chosen["machine"]] == choice.trio.machine
            points = [100] + [job["points"] for job in others]
            assert chosen["points"] == 100
            assert points == sorted(points, reverse=True)
            assert len(points) == min(1 + why["rivals"] - why["putOff"], 5)
            # Only a job that keeps the chosen one from starting is a rival.
            for job in others:
                assert any(job[what] == chosen[what] for what in ("worker", "bike", "machine"))
