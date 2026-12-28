"""The Rust code gives one answer, whoever asks: Python or a web page (D-020, D-024)."""

import json
import random
import subprocess
from copy import deepcopy
from itertools import islice
from pathlib import Path
from typing import Any, cast

import pytest
from bikefactory_core import Training, facts, minutes_for_job, network_scores, play_games

from bikefactory.factory import FactoryError, load_factory
from bikefactory.generations import play_generations
from bikefactory.genetic import JUDGING_WEEKS, begin_evolution
from bikefactory.learning import begin
from bikefactory.rules import new_network
from bikefactory.runs import luck_for_rust, training
from bikefactory.simulator import factory_for_rust
from bikefactory.website_files import factory_for_page

ROOT = Path(__file__).parents[1]

# Runs the files the web page loads, and answers one list of questions.
ASK_THE_BROWSER_VERSION = """
import { readFileSync } from "node:fs";
import {
  beginTraining, factoryMistakes, initSync, minutesForJob, networkScores, pageNumbers, Training
} from "./pkg/bikefactory_core.js";

initSync({ module: readFileSync("pkg/bikefactory_core_bg.wasm") });
const answers = JSON.parse(readFileSync(0, "utf8")).map((question) => {
  try {
    return %s;
  } catch (error) {
    return error.message;
  }
});
console.log(JSON.stringify(answers));
"""
# Numbers travel as text because JSON has no NaN.
MINUTES_FOR_JOB = "minutesForJob(...question.map(Number))"
# `Array.from`: JSON knows no Float32Array. Every f32 has an exact text, so no digit gets lost.
NETWORK_SCORES = "Array.from(networkScores(...question))"
# As two Web Workers would do it: the second one plays two thirds of the games and is ready first.
# Then both learn from all of them.
LEARN = """((asked) => {
  const file = asked.file ?? beginTraining(asked.who, asked.factory, asked.luck, 3);
  const open = () => new Training(asked.factory, asked.luck, file, asked.learned);
  const workers = [open(), open()];
  const judged = [];
  while (judged.length < asked.generations) {
    const games = workers[0].games();
    const cut = Math.floor(games / 3);
    const last = workers[1].play(cut, games);
    const played = new Float64Array([...workers[0].play(0, cut), ...last]);
    const [generation] = workers.map((worker) => worker.goOn(played));
    if (generation) judged.push(generation);
  }
  return { about: file.about, now: workers[1].now(), judged };
})(question)"""
FACTORY_MISTAKES = "factoryMistakes(question).map((it) => `${it.place}: ${it.sentence}`)"


def ask_python(jobs: list[tuple[str, str]]) -> list[int | str]:
    answers: list[int | str] = []
    for base, speed in jobs:
        try:
            answers.append(minutes_for_job(float(base), float(speed)))
        except ValueError as error:
            answers.append(str(error))
    return answers


def read_factory(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((ROOT / "data" / name).read_text("utf-8"))
    return read_factory(data.pop("same_as")) | data if "same_as" in data else data


def refusal(folder: Path, factory: object) -> list[str]:
    """What Python says about a file with this factory, a line for each mistake."""
    file = folder / "factory.json"
    file.write_text(json.dumps(factory), "utf-8")
    try:
        load_factory(file)
    except FactoryError as refused:
        return [line.removeprefix("  ") for line in str(refused).splitlines()[1:]]
    return []


def break_somewhere(luck: random.Random, factory: Any) -> None:
    """Leave an entry out, or write something else there."""
    here, name = factory, luck.choice(list(factory))
    while isinstance(here[name], dict | list) and here[name] and luck.random() < 0.8:
        here = here[name]
        name = luck.choice(list(here)) if isinstance(here, dict) else luck.randrange(len(here))
    if luck.random() < 0.3:
        del here[name]
    else:
        others: list[object] = [
            None,
            True,
            0,
            -1,
            2.5,
            40.0,
            1e300,
            "",
            "Cut",
            "Chloe\u0301",
            "24:00",
            [],
            {},
        ]
        here[name] = luck.choice([*others, ["Weld", "Weld"], {"Weld": 1}])


def ask_browser(answer: str, questions: object) -> object:
    node = subprocess.run(
        ["node", "--input-type=module", "--eval", ASK_THE_BROWSER_VERSION % answer],
        cwd=ROOT / "rust/web",
        input=json.dumps(questions),
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    return json.loads(node.stdout)


@pytest.mark.usefixtures("browser_version")
def test_python_and_the_browser_get_the_same_exact_minutes() -> None:
    # Every speed from 0.01 to 3.00, for jobs of 1 to 240 minutes.
    grid = [(base, hundredths) for base in range(1, 241) for hundredths in range(1, 301)]
    jobs = [(str(base), str(hundredths / 100)) for base, hundredths in grid]
    # base / speed rounded up, in whole numbers only: 30 / 1.20 is 3000 / 120 = 25.
    exact = [-(-base * 100 // hundredths) for base, hundredths in grid]

    assert exact[grid.index((30, 120))] == 25
    assert ask_python(jobs) == exact
    assert ask_browser(MINUTES_FOR_JOB, jobs) == exact


@pytest.mark.usefixtures("browser_version")
def test_a_nonsense_job_is_refused_in_python_and_in_the_browser() -> None:
    nonsense = [
        *[("30", speed) for speed in ("0", "-1.2", "NaN", "Infinity", "1e-300", "1e300")],
        *[(base, "1.2") for base in ("0", "-30", "2.5", "NaN", "Infinity", "1e300")],
    ]
    answers = ask_python(nonsense)

    assert all(isinstance(answer, str) for answer in answers), answers
    assert ask_browser(MINUTES_FOR_JOB, nonsense) == answers


@pytest.mark.usefixtures("browser_version")
def test_python_and_the_browser_refuse_the_same_factories_with_the_same_words(
    tmp_path: Path,
) -> None:
    one = read_factory("factory-with-stock.json")
    others = "reputation", "seasons", "machines-to-buy"
    for more in (f"factory-with-{other}.json" for other in others):
        one |= read_factory(more) | {"stock": one["stock"]}
    one["machines"][13] |= {"bikes": 4, "people": 2, "minutes": 40}  # a paint booth: a large one
    five_ways = deepcopy(one)
    five_ways["bikes_per_day"] = 0
    five_ways["workers"]["Adam"]["shift"] = "Night"
    # The same name twice: "é" as one sign, and as an "e" and an accent.
    five_ways["workers"] |= dict.fromkeys(
        ["Chlo\u00e9", "Chloe\u0301"], five_ways["workers"]["Alice"]
    )
    five_ways["money"]["bikes"]["City"]["price"] = 4.999
    five_ways["stock"]["materials"]["Paint"]["express_days"] = 2  # no sooner than normally
    luck, broken = random.Random(1810), [one, five_ways]
    for number in range(400):
        broken.append(deepcopy(one))
        for _ in range(1 + number % 2):
            break_somewhere(luck, broken[-1])

    answers = [refusal(tmp_path, factory) for factory in broken]

    assert ask_browser(FACTORY_MISTAKES, broken) == answers
    assert answers[0] == []
    assert {line.split(":")[0] for line in answers[1]} == {
        "bikes_per_day",
        "workers.Adam.shift",
        "workers",
        "money.bikes.City.price",
        "stock.materials.Paint.express_days",
    }


@pytest.mark.usefixtures("browser_version")
def test_a_factory_file_becomes_the_same_numbers_in_python_and_in_the_browser(
    tmp_path: Path,
) -> None:
    names = (
        "factory",
        "factory-with-stock",
        "factory-with-reputation",
        "mega-factory-with-seasons",
    )
    files = [read_factory(f"{name}.json") for name in names]
    # A browser puts "1" before "12", wherever they stand in the file.
    sizes = files[0]["new_orders"]["orders_by_size"]
    files[0]["new_orders"]["orders_by_size"] = dict(reversed(sizes.items()))
    answers = []
    for file in files:
        (tmp_path / "factory.json").write_text(json.dumps(file), "utf-8")
        factory = load_factory(tmp_path / "factory.json")
        answers.append(json.loads(json.dumps(factory_for_page(factory))))

    assert ask_browser("pageNumbers(question)", files) == answers
    # By hand: 20 people for 8 hours in each of 2 shifts, for $30 an hour, and 2 mechanics for $36.
    assert answers[0]["numbers"]["money"]["each_day"]["wages"] == 100 * (40 * 8 * 30 + 2 * 8 * 36)


@pytest.mark.usefixtures("browser_version")
def test_the_network_gives_the_same_scores_to_the_last_digit_in_python_and_in_the_browser() -> None:
    luck = random.Random("facts")
    jobs = sum(group != "repair" for _, group, *_ in facts())
    questions = []
    for seed in range(20):
        are_repairs = seed % 4 == 0
        options, seen = (3, len(facts()) - jobs) if are_repairs else (40, jobs)
        shown = [luck.uniform(-2, 4) for _ in range(options * seen)]
        numbers = [luck.gauss(0, 0.2) for _ in new_network(seed).numbers]
        questions.append((numbers, are_repairs, shown))
    answers = [network_scores(*question) for question in questions]
    assert [len(set(scores)) > 1 for scores in answers] == [True] * 20
    assert ask_browser(NETWORK_SCORES, questions) == answers


@pytest.mark.usefixtures("browser_version")
@pytest.mark.parametrize("who", ["neural network", "genetic algorithm"])
def test_a_method_learns_the_same_in_python_and_in_the_browser_and_each_goes_on_for_the_other(
    who: str, small_file: Path
) -> None:
    small = load_factory(small_file)
    numbers = {"factory": factory_for_rust(small), "luck": luck_for_rust(small)}

    def in_python(about: Any = None, now: Any = None, learned: int = 0) -> list[Any]:
        """The first four generations, or those of them that are missing."""
        begun: Any = begin(small, seed=3) if who == "neural network" else begin_evolution(small, 3)
        start = now or begun.now.model_dump()
        played = play_generations(small, about or begun.about, start, learned, JUDGING_WEEKS, 3)
        return list(islice(played, 4 - learned))

    def in_the_browser(generations: int, file: object = None, learned: int = 0) -> Any:
        question = {"who": who, "file": file, "learned": learned, "generations": generations}
        [answer] = cast(list[Any], ask_browser(LEARN, [question | numbers]))
        assert isinstance(answer, dict), answer
        return answer

    first, second, _, last = here = in_python()
    there = in_the_browser(4)
    assert there["now"] == json.loads(json.dumps(last.now))
    assert there["judged"] == json.loads(json.dumps([each.judged for each in here]))
    assert last.now != first.now

    begun = in_the_browser(2)
    assert in_python(begun["about"], begun["now"], learned=2)[-1].now == last.now
    file = {"about": begun["about"], "now": second.now}
    assert in_the_browser(2, file, learned=2)["now"] == there["now"]


@pytest.mark.parametrize("who", ["neural network", "genetic algorithm"])
def test_a_generation_that_is_not_over_is_not_saved_and_a_hole_in_the_answers_is_refused(
    who: str, small_file: Path
) -> None:
    """A web page can be closed at any moment, and a Web Worker can fail."""
    small = load_factory(small_file)
    begun: Any = begin(small, seed=3) if who == "neural network" else begin_evolution(small, 3)
    file: Any = {"about": dict(begun.about), "now": begun.now.model_dump()}
    numbers = factory_for_rust(small), luck_for_rust(small)
    with training(small):
        going_on = Training(*numbers, [641], file, 1)
        lesson = going_on.play(2)
        with pytest.raises(ValueError, match="game 5 ended with something that is not a number"):
            going_on.go_on([*lesson[:5], (float("nan"), *lesson[5][1:]), *lesson[6:]])
        assert going_on.go_on(lesson) is None  # it has learned, but was not judged yet
        assert going_on.now() == file["now"]
        assert going_on.go_on(going_on.play(2))
        assert going_on.now() != file["now"]


def test_weights_that_are_not_numbers_are_refused_instead_of_played() -> None:
    # A network whose training went wrong ends with these. No sum with them can be the highest.
    for broken in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match="not a number"):
            play_games([], [[1.0] * (len(facts()) - 1) + [broken]], 1)
    # Numbers so large that their sums could be infinite are refused too.
    for broken in (float("nan"), float("inf"), 1e30, 1e300):
        numbers = (*new_network(1).numbers[:-1], broken)
        with pytest.raises(ValueError, match=f"number {len(numbers) - 1} of the network"):
            play_games([], [{"numbers": numbers}], 1)
