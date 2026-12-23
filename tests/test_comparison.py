"""What `bikefactory compare` claims, and what it writes down."""

import csv
import shutil
import subprocess
from pathlib import Path

import pytest

from bikefactory.cli import main
from bikefactory.comparison import compare, difference
from bikefactory.factory import Factory, load_factory
from bikefactory.rules import Method, load_expert

ROOT = Path(__file__).parents[1]


@pytest.fixture
def quiet() -> Factory:
    """The large factory with few orders, so that a week is quick to play."""
    return load_factory(ROOT / "data/factory.json").model_copy(update={"orders_per_day": 30})


def test_a_difference_is_a_win_only_if_its_margin_of_error_leaves_out_zero() -> None:
    # 25 weeks from very hard to very easy, which must not matter: both methods meet the same.
    theirs = [4.0 * week for week in range(25)]

    def ahead_by(low: float, middle: float, high: float) -> list[float]:
        gaps = [low, high] * 12 + [middle]
        return [score + gap for score, gap in zip(theirs, gaps, strict=True)]

    # 24 gaps are 1 away from their middle: standard deviation = root of 24 / (25 - 1) = 1.
    # Student's t for 25 weeks is 2.064 in the tables: margin = 2.064 x 1 / root of 25 = 0.413.
    tie = difference(ahead_by(-0.6, 0.4, 1.4), theirs)
    assert (tie.average, tie.margin, tie.verdict) == (0.4, 0.42, "tie")  # margin rounded up
    assert (tie.won, tie.lost) == (13 / 25, 12 / 25)

    better = difference(ahead_by(-0.5, 0.5, 1.5), theirs)
    assert (better.average, better.margin, better.verdict) == (0.5, 0.42, "better")
    assert difference(theirs, ahead_by(-0.5, 0.5, 1.5)).verdict == "worse"

    # 12 weeks with equal scores: won by nobody.
    equal = difference(ahead_by(0, 1, 2), theirs)
    assert (equal.won, equal.lost) == (13 / 25, 0)


def test_all_methods_play_the_same_weeks_and_a_result_can_be_seen_again_with_run(
    capsys: pytest.CaptureFixture[str],
) -> None:
    twins = [Method("one", "quickest-first"), Method("other", "quickest-first")]
    factory_file = ROOT / "data/factory.json"
    comparison = compare(load_factory(factory_file), twins, "test", 20, say=lambda line: None)

    for kind in ("normal", "calm", "hard"):
        same = comparison.difference(kind, *twins)
        assert (same.average, same.margin, same.won, same.lost) == (0, 0, 0, 0)
        assert same.verdict == "tie"
        for number in (1, 20):
            result = comparison.results[kind][number - 1][0]
            week = ["--week", str(number), "--kind", kind, "--pool", "test"]
            rule = ["--rule", "quickest-first", "--factory", str(factory_file)]
            assert main(["run", *week, *rule]) == 0
            shown = capsys.readouterr().out
            assert f"Score: {result.score:.1f} of 100" in shown
            assert f"of 1000 orders, {result.on_time:.1%}" in shown
            assert "Finished late: " in shown  # a late order is not on time, though finished


def test_every_comparison_is_added_to_the_file_with_its_commit_settings_and_seed(
    quiet: Factory,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def git(*arguments: str) -> str:
        me = ["-c", "user.name=a", "-c", "user.email=a@b.c", "-c", "commit.gpgsign=false"]
        done = subprocess.run(["git", *me, *arguments], capture_output=True, text=True, check=True)
        return done.stdout.strip()

    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    shutil.copy(ROOT / "data/expert-rule.json", "data")
    Path("data/factory.json").write_text(quiet.model_dump_json(exclude_none=True), "utf-8")
    git("init")
    git("add", ".")
    git("commit", "-m", "first")
    commit = git("rev-parse", "HEAD")

    assert main(["compare", "--weeks", "20"]) == 0
    assert "not a result" not in capsys.readouterr().out
    first = Path("results/runs.tsv").read_text("utf-8")
    assert main(["compare", "--weeks", "20", "--pool", "tuning"]) == 0
    assert "not a result" in capsys.readouterr().out
    Path("data/new.json").touch()
    assert main(["compare", "--weeks", "20", "--pool", "tuning"]) == 0
    everything = Path("results/runs.tsv").read_text("utf-8")
    assert everything.startswith(first)

    lines = list(csv.DictReader(everything.splitlines(), delimiter="\t"))
    # 3 kinds of weeks, each with 4 methods and 4 x 3 / 2 pairs.
    assert [line["pool"] for line in lines] == ["test"] * 30 + ["tuning"] * 60
    # The file itself changed since the commit, but it changes no result.
    assert [line["uncommitted_changes"] for line in lines] == ["no"] * 60 + ["yes"] * 30
    assert {line["commit"] for line in lines} == {commit}
    # `bikefactory tune` plays tuning weeks 1 to 640: they would flatter the expert rule.
    assert {int(line["first_week"]) > 640 for line in lines[30:]} == {True}

    pairs = {(line["kind"], line["method"], line["against"]) for line in lines[:30]}
    assert ("hard", "expert rule", "quickest first") in pairs
    assert len(pairs) == 30
    expert = next(line for line in lines if line["method"] == "expert rule")
    tuned = load_expert(ROOT / "data/expert-rule.json").rule
    assert not isinstance(tuned, str)
    assert f"speed_wins={tuned.speed_wins}" in expert["settings"]
    assert expert["seed"] == "1"
