"""What `bikefactory compare` claims, and what it writes down."""

import csv
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from bikefactory.cli import main
from bikefactory.comparison import compare, difference
from bikefactory.factory import Factory, load_factory
from bikefactory.records import code_version
from bikefactory.rules import ExpertSettings, Method, load_expert, load_network
from bikefactory.runs import Runs
from bikefactory.simulator import average, play_many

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
    quiet: Factory, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Not with the 220 orders of the real factory: its test weeks are for results only.
    factory_file = tmp_path / "factory.json"
    busier = quiet.model_copy(update={"orders_per_day": 90})
    factory_file.write_text(busier.model_dump_json(exclude_none=True), "utf-8")
    twins = [Method("one", "quickest-first"), Method("other", "quickest-first")]
    comparison = compare(
        load_factory(factory_file), twins, "test", range(1, 21), say=lambda line: None
    )

    for kind in ("normal", "calm", "hard"):
        same = comparison.difference(kind, *twins)
        assert (same.average, same.margin, same.won, same.lost) == (0, 0, 0, 0)
        assert same.verdict == "tie"
        for number in (1, 20):
            result = comparison.results[kind][0][number - 1]
            week = ["--week", str(number), "--kind", kind, "--pool", "test"]
            rule = ["--rule", "quickest-first", "--factory", str(factory_file)]
            assert main(["run", *week, *rule]) == 0
            shown = capsys.readouterr().out
            assert f"Score: {result.score:.1f} of 100" in shown
            assert result.profit is not None  # more than $1,000, so without the cents
            assert f"Profit: {result.profit:,.0f}".replace(" -", " -$") in shown
            assert f"of 450 accepted orders, {result.on_time:.1%}" in shown
            assert "Finished late: " in shown  # a late order is not on time, though finished


def git(*arguments: str) -> str:
    me = ["-c", "user.name=a", "-c", "user.email=a@b.c", "-c", "commit.gpgsign=false"]
    done = subprocess.run(["git", *me, *arguments], capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.fixture
def clone(quiet: Factory, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A clean clone to run commands in, with one comparison already in results/runs.tsv."""
    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    for trained in ("expert-rule.json", "genetic-algorithm.json", "network.json"):
        shutil.copy(ROOT / "data" / trained, "data")
    shutil.copy(ROOT / ".gitignore", ".")
    Path("data/factory.json").write_text(quiet.model_dump_json(exclude_none=True), "utf-8")
    git("init")
    git("add", ".")
    git("commit", "-m", "first")
    assert main(["compare", "--weeks", "20"]) == 0
    git("add", ".")
    git("commit", "-m", "results")
    return tmp_path


def lines_of(file: str) -> list[dict[str, str]]:
    return list(csv.DictReader(Path(file).read_text("utf-8").splitlines(), delimiter="\t"))


def test_every_comparison_on_test_weeks_is_kept_with_its_commit_settings_and_seed(
    clone: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first = Path("results/runs.tsv").read_text("utf-8")
    capsys.readouterr()
    assert main(["compare", "--weeks", "20"]) == 0
    shown = capsys.readouterr().out
    assert "not a result" not in shown
    assert "results/runs.tsv" in shown
    assert Path("results/runs.tsv").read_text("utf-8").startswith(first)

    lines = lines_of("results/runs.tsv")
    # 3 kinds of weeks, each with 6 methods and 6 x 5 / 2 pairs.
    assert [line["pool"] for line in lines] == ["test"] * 126
    commits = [git("rev-parse", "HEAD~1"), git("rev-parse", "HEAD")]
    assert [line["commit"] for line in lines] == [commits[0]] * 63 + [commits[1]] * 63
    assert {line["uncommitted_changes"] for line in lines} == {"no"}

    pairs = {(line["kind"], line["method"], line["against"]) for line in lines[:63]}
    assert ("hard", "neural network", "genetic algorithm") in pairs
    assert len(pairs) == 63
    expert = next(line for line in lines if line["method"] == "expert rule")
    tuned = load_expert(ROOT / "data/expert-rule.json").rule
    assert isinstance(tuned, ExpertSettings)
    assert f"speed_wins={tuned.speed_wins}" in expert["settings"]
    assert expert["seed"] == "1"


def test_compare_never_plays_the_weeks_of_the_final_comparison(
    clone: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = Path("results/runs.tsv").read_text("utf-8")
    capsys.readouterr()
    assert main(["compare", "--weeks", "301"]) == 2
    assert "300 is the most" in capsys.readouterr().err
    assert Path("results/runs.tsv").read_text("utf-8") == before


def test_a_comparison_on_tuning_weeks_shows_the_profit_and_is_kept_apart(
    clone: Path, quiet: Factory, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["compare", "--weeks", "20", "--pool", "tuning"]) == 0
    shown = capsys.readouterr().out
    assert "not a result" in shown
    assert "results/tuning.tsv" in shown
    assert git("status", "--porcelain") == ""

    # What the expert rule earns, and how much more the network does.
    weeks = Runs(quiet, "tuning").started(range(1001, 1021))
    rules = [load_expert().rule, load_network().rule]
    expert, network = (average(played).profit for played in play_many(weeks, rules, cores=2))
    assert expert is not None and network is not None
    averages, differences = shown.split("Average profit per week")[1].split("The difference in $")
    normal = next(line.split()[2] for line in averages.splitlines() if line.startswith("expert"))
    assert normal == f"${expert:,.0f}".replace("$-", "-$")
    against_expert = next(line for line in differences.splitlines() if "expert rule" in line)
    assert f" {network - expert:+,.0f} ± " in against_expert

    lines = lines_of("results/tuning.tsv")
    assert lines[0].keys() == lines_of("results/runs.tsv")[0].keys()
    assert [line["pool"] for line in lines] == ["tuning"] * 63
    # `bikefactory tune` plays tuning weeks 1 to 640: they would flatter the expert rule.
    assert {int(line["first_week"]) > 640 for line in lines} == {True}


def test_who_earns_more_wins_and_the_refused_orders_stand_beside_those_on_time(
    clone: Path, quiet: Factory, capsys: pytest.CaptureFixture[str]
) -> None:
    # Every cargo bike is sold at a loss here, so the expert rule refuses them all. That wins fewer
    # points than the simple rules do, who have time for every bike, but more money.
    content = json.loads(quiet.model_dump_json(exclude_none=True)) | {"orders_can_be_refused": True}
    content["money"]["bikes"]["Cargo"] = {"price": 100, "materials": 200}
    Path("refusing.json").write_text(json.dumps(content), "utf-8")
    tuning = ["--pool", "tuning", "--weeks", "20", "--factory", "refusing.json"]
    assert main(["compare", *tuning]) == 0
    shown = capsys.readouterr().out
    weeks = Runs(load_factory(Path("refusing.json")), "tuning").started(range(1001, 1021))
    [expert] = map(average, play_many(weeks, [load_expert().rule]))
    assert expert.refused > 10
    beside = f"{expert.on_time:.1%}, {expert.refused:.1f} refused"
    assert beside in next(
        line for line in shown.splitlines()[::-1] if line.startswith("expert rule")
    )
    kept = {
        (line["method"], line["against"]): line
        for line in lines_of("results/tuning.tsv")
        if line["kind"] == "normal"
    }
    alone, oldest = kept["expert rule", ""], kept["oldest first", ""]
    assert (alone["on_time"], alone["refused"]) == (
        f"{expert.on_time:.4f}",
        f"{expert.refused:.2f}",
    )
    assert alone["profit"] == f"{expert.profit:.2f}"
    assert float(alone["score"]) < float(oldest["score"])
    against = kept["expert rule", "oldest first"]
    assert (against["difference_in"], against["verdict"]) == ("profit", "better")
    assert float(against["difference"]) > 0


def test_only_a_change_that_can_change_a_result_marks_a_comparison(clone: Path) -> None:
    def uncommitted(factory_file: str = "data/factory.json") -> str:
        return code_version(factory_file)[1]

    # The results of the comparison before, and what `run --week 3 --save my-days` leaves.
    with Path("results/runs.tsv").open("a") as file:
        file.write("one more line\n")
    Path("my-days").mkdir()
    shutil.copy("data/factory.json", "my-days/other.json")
    assert uncommitted() == "no"

    assert uncommitted("my-days/other.json") == "yes"  # --factory with a file git doesn't have
    for new in ("src/new.py", "rust/src/new.rs", "data/new.json"):
        Path(new).parent.mkdir(parents=True, exist_ok=True)
        Path(new).touch()
        assert uncommitted() == "yes", new
        Path(new).unlink()
    assert uncommitted() == "no"
    with Path("data/factory.json").open("a") as file:
        file.write("\n")
    assert uncommitted() == "yes"
