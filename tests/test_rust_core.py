"""The Rust code gives one answer, whoever asks: Python or a web page (D-020, D-024)."""

import json
import random
import subprocess
from pathlib import Path

import pytest
from bikefactory_core import facts, minutes_for_job, network_scores, play_games

from bikefactory.rules import new_network

ROOT = Path(__file__).parents[1]

# Runs the files the web page loads, and answers one list of questions.
ASK_THE_BROWSER_VERSION = """
import { readFileSync } from "node:fs";
import { initSync, minutesForJob, networkScores } from "./pkg/bikefactory_core.js";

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


def ask_python(jobs: list[tuple[str, str]]) -> list[int | str]:
    answers: list[int | str] = []
    for base, speed in jobs:
        try:
            answers.append(minutes_for_job(float(base), float(speed)))
        except ValueError as error:
            answers.append(str(error))
    return answers


def ask_browser(answer: str, questions: object) -> object:
    # Built here, so that a test never judges an old build.
    subprocess.run(["make", "--silent", "rust-browser"], cwd=ROOT, check=True)
    node = subprocess.run(
        ["node", "--input-type=module", "--eval", ASK_THE_BROWSER_VERSION % answer],
        cwd=ROOT / "rust/web",
        input=json.dumps(questions),
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    return json.loads(node.stdout)


def test_python_and_the_browser_get_the_same_exact_minutes() -> None:
    # Every speed from 0.01 to 3.00, for jobs of 1 to 240 minutes.
    grid = [(base, hundredths) for base in range(1, 241) for hundredths in range(1, 301)]
    jobs = [(str(base), str(hundredths / 100)) for base, hundredths in grid]
    # base / speed rounded up, in whole numbers only: 30 / 1.20 is 3000 / 120 = 25.
    exact = [-(-base * 100 // hundredths) for base, hundredths in grid]

    assert exact[grid.index((30, 120))] == 25
    assert ask_python(jobs) == exact
    assert ask_browser(MINUTES_FOR_JOB, jobs) == exact


def test_a_nonsense_job_is_refused_in_python_and_in_the_browser() -> None:
    nonsense = [
        *[("30", speed) for speed in ("0", "-1.2", "NaN", "Infinity", "1e-300", "1e300")],
        *[(base, "1.2") for base in ("0", "-30", "2.5", "NaN", "Infinity", "1e300")],
    ]
    answers = ask_python(nonsense)

    assert all(isinstance(answer, str) for answer in answers), answers
    assert ask_browser(MINUTES_FOR_JOB, nonsense) == answers


def test_the_network_gives_the_same_scores_to_the_last_digit_in_python_and_in_the_browser() -> None:
    luck = random.Random("facts")
    jobs = sum(group != "repair" for _, group, *_ in facts())
    questions = []
    for seed in range(20):
        are_repairs = seed % 4 == 0
        options, seen = (3, len(facts()) - jobs) if are_repairs else (40, jobs)
        shown = [luck.uniform(-2, 4) for _ in range(options * seen)]
        numbers = [luck.gauss(0, 0.2) for _ in new_network(seed).numbers]
        questions.append((numbers, luck.random(), are_repairs, shown))
    answers = [network_scores(*question) for question in questions]
    assert [len(set(scores)) > 1 for scores in answers] == [True] * 20
    assert ask_browser(NETWORK_SCORES, questions) == answers


def test_weights_that_are_not_numbers_are_refused_instead_of_played() -> None:
    # A network whose training went wrong ends with these. No sum with them can be the highest.
    for broken in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match="not a number"):
            play_games([], [[1.0] * (len(facts()) - 1) + [broken]], 1)
    # Numbers so large that their sums could be infinite are refused too.
    for broken in (float("nan"), float("inf"), 1e30, 1e300):
        numbers = (*new_network(1).numbers[:-1], broken)
        with pytest.raises(ValueError, match=f"number {len(numbers) - 1} of the network"):
            play_games([], [{"numbers": numbers, "save_paint": 0}], 1)
