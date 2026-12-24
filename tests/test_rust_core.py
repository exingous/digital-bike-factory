"""The Rust code gives one answer, whoever asks: Python or a web page (D-020, D-024)."""

import json
import subprocess
from pathlib import Path

import pytest
from bikefactory_core import facts, minutes_for_job, play_many

ROOT = Path(__file__).parents[1]

# Runs the files the web page loads. Numbers travel as text because JSON has no NaN.
ASK_THE_BROWSER_VERSION = """
import { readFileSync } from "node:fs";
import { initSync, minutesForJob } from "./pkg/bikefactory_core.js";

initSync({ module: readFileSync("pkg/bikefactory_core_bg.wasm") });
const answers = JSON.parse(readFileSync(0, "utf8")).map(([base, speed]) => {
  try {
    return minutesForJob(Number(base), Number(speed));
  } catch (error) {
    return error.message;
  }
});
console.log(JSON.stringify(answers));
"""


def ask_python(jobs: list[tuple[str, str]]) -> list[int | str]:
    answers: list[int | str] = []
    for base, speed in jobs:
        try:
            answers.append(minutes_for_job(float(base), float(speed)))
        except ValueError as error:
            answers.append(str(error))
    return answers


def ask_browser(jobs: list[tuple[str, str]]) -> list[int | str]:
    # Built here, so that a test never judges an old build.
    subprocess.run(["make", "--silent", "rust-browser"], cwd=ROOT, check=True)
    node = subprocess.run(
        ["node", "--input-type=module", "--eval", ASK_THE_BROWSER_VERSION],
        cwd=ROOT / "rust/web",
        input=json.dumps(jobs),
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    answers: list[int | str] = json.loads(node.stdout)
    return answers


def test_python_and_the_browser_get_the_same_exact_minutes() -> None:
    # Every speed from 0.01 to 3.00, for jobs of 1 to 240 minutes.
    grid = [(base, hundredths) for base in range(1, 241) for hundredths in range(1, 301)]
    jobs = [(str(base), str(hundredths / 100)) for base, hundredths in grid]
    # base / speed rounded up, in whole numbers only: 30 / 1.20 is 3000 / 120 = 25.
    exact = [-(-base * 100 // hundredths) for base, hundredths in grid]

    assert exact[grid.index((30, 120))] == 25
    assert ask_python(jobs) == exact
    assert ask_browser(jobs) == exact


def test_a_nonsense_job_is_refused_in_python_and_in_the_browser() -> None:
    nonsense = [
        *[("30", speed) for speed in ("0", "-1.2", "NaN", "Infinity", "1e-300", "1e300")],
        *[(base, "1.2") for base in ("0", "-30", "2.5", "NaN", "Infinity", "1e300")],
    ]
    answers = ask_python(nonsense)

    assert all(isinstance(answer, str) for answer in answers), answers
    assert ask_browser(nonsense) == answers


def test_weights_that_are_not_numbers_are_refused_instead_of_played() -> None:
    # A network whose training went wrong ends with these. No sum with them can be the highest.
    for broken in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match="not a number"):
            play_many([], [[1.0] * (len(facts()) - 1) + [broken]])
