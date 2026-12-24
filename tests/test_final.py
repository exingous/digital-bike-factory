"""The one big training and the final comparison, as D-037 fixed them before the results."""

import csv
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from bikefactory.cli import main
from bikefactory.comparison import Comparison, difference_of_averages
from bikefactory.factory import Factory, load_factory
from bikefactory.final import PARTS, BigTraining, Final, Players
from bikefactory.final_report import report
from bikefactory.genetic import begin_evolution
from bikefactory.learning import begin
from bikefactory.rules import Method, Network, Rule, load_genetic, load_network
from bikefactory.runs import Kind, Runs
from bikefactory.simulator import Summary, average, play_many

ROOT = Path(__file__).parents[1]
TRY = ["--generations", "2"]  # of each training, instead of 150 or 80
RESULTS, REPORT = Path("results/runs.tsv"), Path("results/final-comparison.md")
Output = pytest.CaptureFixture[str]


def test_a_win_is_larger_than_the_luck_of_the_weeks_and_of_the_trainings_together() -> None:
    # 25 weeks from very hard to very easy, which must not matter: everybody meets the same.
    # The gaps from week to week: 12 are 1 lower, 12 are 1 higher. Spread = √(24 / 24) = 1, and
    # the error of the weeks = 1 / √25 = 0.2.
    weeks = [4.0 * week + luck for week, luck in enumerate([-1.0, 1.0] * 12 + [0.0])]
    level = [4.0 * week for week in range(25)]

    def networks(ahead: float) -> list[list[float]]:
        """Their averages are 0.2, 0.1, 0, 0.1 and 0.2 from the middle. Spread² = 0.10 / 4 = 0.025,
        so error² = 0.025 / 5 = 0.005."""
        return [[score + ahead + luck for score in weeks] for luck in (-0.2, -0.1, 0, 0.1, 0.2)]

    # The same twice as far apart: spread² = 0.40 / 4 = 0.1, error² = 0.02.
    genetics = [[score + luck for score in level] for luck in (0.4, -0.2, 0, 0.2, -0.4)]

    # The weeks alone: 1.96 x 0.2 = 0.392, and 0.5 would be a win.
    # With the trainings: √(0.392² + 2.78² x (0.005 + 0.02)) = √(0.1537 + 0.1932) = 0.589.
    tie = difference_of_averages(networks(0.5), genetics)
    assert (tie.average, tie.margin, tie.verdict) == (0.5, 0.59, "tie")
    assert difference_of_averages(networks(0.6), genetics).verdict == "better"
    assert difference_of_averages(networks(-0.6), genetics).verdict == "worse"

    # The expert rule was not trained 5 times, so only the networks can be lucky:
    # √(0.1537 + 2.78² x 0.005) = √(0.1537 + 0.0386) = 0.4385, rounded up.
    win = difference_of_averages(networks(0.5), [level])
    assert (win.average, win.margin, win.verdict) == (0.5, 0.44, "better")


def made_up_report(averages: Mapping[Kind, tuple[float, float, float]]) -> str:
    """If the 5 networks, the 5 genetic algorithms and the expert rule had these average scores."""
    names = {"networks": "network {}", "genetics": "genetic {}", "beginners": "beginner {}"}
    names |= {"half": "{} at 0.5", "full": "{} at 1"}
    five = {
        group: tuple(Method(name.format(seed), "oldest-first") for seed in range(1, 6))
        for group, name in names.items()
    }
    expert, quickest = (
        Method("expert rule", "oldest-first"),
        Method("quickest first", "oldest-first"),
    )

    def weeks(score: float, colour_changes: float = 0) -> list[Summary]:
        """An easy one and a hard one. As many orders on time as points, to see it in the report."""
        return [Summary(score + luck, score / 100, 5.0, colour_changes) for luck in (-10, 10)]

    results = {}
    for kind, (network, genetic, rule) in averages.items():
        results[kind] = [weeks(rule), weeks(rule - 30)]
        # The 5 trainings of a method are 0.2, 0.2, 0, 0.1 and 0.1 from their average.
        for score, changes in (
            (genetic, 0),
            (network, 100),
            (network - 60, 0),
            (network - 1.5, 60),
            (network - 2.5, 40),
        ):
            results[kind] += [weeks(score + luck, changes) for luck in (-0.2, 0.2, 0, 0.1, -0.1)]
    who = Players(
        five["networks"],
        five["genetics"],
        five["beginners"],
        {0.5: five["half"], 1.0: five["full"]},
    )
    methods = (expert, quickest, *who.genetics, *who.networks, *who.beginners)
    methods += (*five["half"], *five["full"])
    final = Final(Comparison("test", methods, 301, 2, results), who, expert, (quickest,))
    return report(final, [who.networks[2], who.genetics[4]], "Played with commit abc.", None)


def test_the_report_says_who_wins_against_whom_and_in_which_weeks() -> None:
    # Against each opponent, each kind of week ends in another way. The weeks add no luck here, and
    # that of the trainings is as above: error² = 0.005 for 5 of them. So the margin is
    # 2.78 x √(0.005 + 0.005) = 0.278 against 5 others, and 2.78 x √0.005 = 0.197 against one.
    normal, calm, hard = (80.0, 81.0, 78.0), (90.0, 89.9, 93.0), (70.0, 66.0, 70.1)
    text = made_up_report({"normal": normal, "calm": calm, "hard": hard})
    rows = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in text.splitlines()
        if line.startswith("|")
    ]
    assert [row for row in rows if row[-1].startswith("**")] == [
        ["normal", "average of 5 genetic algorithms", "-1.00 ± 0.28", "0.0%", "**loss**"],
        ["normal", "expert rule", "+2.00 ± 0.20", "100.0%", "**win**"],
        ["calm", "average of 5 genetic algorithms", "+0.10 ± 0.28", "100.0%", "**tie**"],
        ["calm", "expert rule", "-3.00 ± 0.20", "0.0%", "**loss**"],
        ["hard", "average of 5 genetic algorithms", "+4.00 ± 0.28", "100.0%", "**win**"],
        ["hard", "expert rule", "-0.10 ± 0.20", "0.0%", "**tie**"],
    ]
    for row in (
        ["", "normal", "on time", "calm", "on time", "hard", "on time"],
        ["network 1", "79.80", "79.8%", "89.80", "89.8%", "69.80", "69.8%"],
        ["network 3 (published)", "80.00", "80.0%", "90.00", "90.0%", "70.00", "70.0%"],
        ["genetic 2", "81.20", "81.2%", "90.10", "90.1%", "66.20", "66.2%"],
        ["genetic 5 (published)", "80.90", "80.9%", "89.80", "89.8%", "65.90", "65.9%"],
        ["expert rule", "78.00", "78.0%", "93.00", "93.0%", "70.10", "70.1%"],
        ["quickest first", "48.00", "48.0%", "63.00", "63.0%", "40.10", "40.1%"],
        ["beginner 1", "19.80", "19.8%", "29.80", "29.8%", "9.80", "9.8%"],
        # The slider: colour changes at 0, 0.5 and 1, then what 0.5 and 1 save, and what they cost.
        ["**average of the 5**", "100", "60", "40", "40.00", "60.00", "1.50", "2.50"],
    ):
        assert row in rows
    assert text.count("(published)") == 2

    def headline(text: str) -> str:
        return text[: text.index("5 neural networks and 5 genetic algorithms learned")]

    assert "loses against the genetic algorithm: -1.00 ± 0.28 points." in headline(text)
    assert "wins against the expert rule: +2.00 ± 0.20 points." in headline(text)
    # It is about the normal weeks, so with other normal weeks it is another one.
    second = headline(made_up_report({"normal": calm, "calm": hard, "hard": normal}))
    assert "and the genetic algorithm tie: +0.10 ± 0.28 points." in second
    assert "loses against the expert rule: -3.00 ± 0.20 points." in second
    third = headline(made_up_report({"normal": hard, "calm": normal, "hard": calm}))
    assert "wins against the genetic algorithm: +4.00 ± 0.28 points." in third
    assert "and the expert rule tie: -0.10 ± 0.20 points." in third


def test_networks_and_genetic_algorithms_practise_the_same_number_of_weeks() -> None:
    factory = load_factory(ROOT / "data/factory.json")
    network, genetic = begin(factory, 1).about, begin_evolution(factory, 1).about
    # A pair is two networks. Both play its weeks.
    a_generation = 2 * int(network["pairs"]) * int(network["weeks_a_pair"])
    assert PARTS["network"] * a_generation == 54_000
    a_generation = int(genetic["candidates"]) * int(genetic["weeks_a_candidate"])
    assert int(genetic["generations"]) * a_generation == 54_000
    assert PARTS["genetic"] == genetic["generations"]


def git(*arguments: str) -> str:
    me = ["-c", "user.name=a", "-c", "user.email=a@b.c", "-c", "commit.gpgsign=false"]
    done = subprocess.run(["git", *me, *arguments], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def train_until(line: str | None, cores: int) -> str:
    """`train all`. With a line it is killed as soon as that is shown, as by the power button: it
    is then in the middle of the next generation."""
    script = "import sys; from bikefactory.cli import main; sys.exit(main(sys.argv[1:]))"
    command = ["train", "all", *TRY, "--cores", str(cores)]
    training = subprocess.Popen(
        [sys.executable, "-c", script, *command],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    assert training.stdout is not None
    shown = ""
    for text in training.stdout:
        shown += text
        if line and line in text:
            training.kill()
            break
    training.communicate()
    assert line or training.returncode == 0, shown
    return shown


@pytest.fixture(scope="module")
def after_training(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A clean clone with a small factory, where the big training was switched off twice."""
    clone = tmp_path_factory.mktemp("clone")
    shutil.copytree(ROOT / "data", clone / "data")
    shutil.copy(ROOT / ".gitignore", clone)
    tiny = json.loads((ROOT / "data/tiny-factory.json").read_text("utf-8"))
    large = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    few = {"orders_per_day": 12, "new_orders": large["new_orders"] | {"waiting_at_opening": 3}}
    few["new_orders"] |= {"last_arrival": "15:00"}
    few |= {"paint_change": {"step": "Paint", "minutes": 10}}
    (clone / "data/factory.json").write_text(json.dumps(tiny | few), "utf-8")
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(clone)
        git("init")
        git("add", ".")
        git("commit", "-m", "first")
        train_until("neural network 2 learns to win points: generation 1 of 2", cores=2)
        second = train_until("genetic algorithm 3 learns: generation 1 of 2", cores=1)
        assert "neural network 2 learns to win points: generation 1 of 2" in second
        assert "neural network 2 learns to win points: generation 0 of 2" not in second  # not again
        rest = train_until(None, cores=3)
        assert "genetic algorithm 3 learns: generation 2 of 2" in rest
        assert "Part 15 of 15" in rest
    return clone


@pytest.fixture
def clone(after_training: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy of it to work in."""
    copy = tmp_path / "clone"
    shutil.copytree(after_training, copy)
    monkeypatch.chdir(copy)
    return copy


def without_times(file: Path) -> dict[str, object]:
    content: dict[str, object] = json.loads(file.read_text("utf-8"))
    generations = content["generations"]
    assert isinstance(generations, list) and generations
    return content | {"generations": [each | {"seconds": 0} for each in generations]}


def test_the_big_training_survives_the_power_button_and_is_the_same_as_each_training_alone(
    clone: Path,
) -> None:
    folder = Path("trainings/try-2")
    names = {f"network-{seed}{step}.json" for seed in range(1, 6) for step in ("", "-paint")}
    names |= {f"genetic-{seed}.json" for seed in range(1, 6)}
    assert {file.name for file in folder.glob("*.json")} == names
    assert git("status", "--porcelain") == ""  # nothing in data/ was touched

    # Straight through, with the usual commands.
    for seed in ("2", "3"):
        options = ["--seed", seed, *TRY]
        assert main(["train", "network", *options, "--save", "network.json"]) == 0
        teach = ["train", "paint", *options, "--network", "network.json"]
        assert main([*teach, "--training", f"paint-{seed}.json"]) == 0
        assert main(["train", "genetic", *options, "--save", "genetic.json"]) == 0
        for alone, together in (
            (f"trainings/network-seed-{seed}.json", f"network-{seed}.json"),
            (f"paint-{seed}.json", f"network-{seed}-paint.json"),
            (f"trainings/genetic-seed-{seed}.json", f"genetic-{seed}.json"),
        ):
            assert without_times(Path(alone)) == without_times(folder / together), together


def test_another_training_in_the_folder_is_refused_before_anything_is_trained(
    clone: Path, capsys: Output
) -> None:
    # Longer trainings have more chances to find a good generation, so they are others too.
    shorter = ["train", "all", "--generations", "1", "--folder", "trainings/try-2"]
    assert main(shorter) == 2
    assert "2 generations, not 1" in capsys.readouterr().err

    last = Path("trainings/try-2/genetic-5.json")
    shutil.copy("trainings/try-2/genetic-4.json", last)
    Path("trainings/try-2/network-1.json").unlink()
    Path("trainings/try-2/network-1-paint.json").unlink()
    assert main(["train", "all", *TRY]) == 2
    assert "seed is 4, not 5" in capsys.readouterr().err
    last.unlink()
    factory = json.loads(Path("data/factory.json").read_text("utf-8"))
    Path("data/factory.json").write_text(json.dumps(factory | {"orders_per_day": 13}), "utf-8")
    assert main(["train", "all", *TRY]) == 2
    assert "factory fingerprint is" in capsys.readouterr().err
    assert not Path("trainings/try-2/network-1.json").exists()


def small() -> Factory:
    return load_factory("data/factory.json")


def test_the_middle_one_of_each_is_published_and_never_after_a_look_at_the_test_weeks(
    clone: Path, capsys: Output
) -> None:
    trained = BigTraining(small(), tried_with=2)
    weeks = Runs(small(), "tuning").started(range(4701, 5001))

    def middle(rules: Sequence[Rule]) -> int:
        """Its seed. The scores of all 5 are shown."""
        scores = [average(played).score for played in play_many(weeks, rules)]
        assert all(f"{score:.2f}" in shown for score in scores)
        return scores.index(statistics.median(scores)) + 1

    assert main(["publish", *TRY]) == 0
    shown = capsys.readouterr().out
    seed = middle([trained.painter(seed).best_network for seed in range(1, 6)])
    assert load_network().seed == seed
    assert load_network().rule == trained.painter(seed).best_network
    course = json.loads(Path("data/network-training.json").read_text("utf-8"))
    learned = trained.network(seed).generations
    assert course["generations"][-1]["score"] == learned[-1].score
    seed = middle([trained.genetic(seed).best_weights for seed in range(1, 6)])
    assert load_genetic().rule == trained.genetic(seed).best_weights
    for file in ("data/network.json", "data/genetic-algorithm.json"):
        chosen = json.loads(Path(file).read_text("utf-8"))["trained"]["chosen"]
        assert chosen == "the middle one of 5 on tuning weeks 4701 to 5000"
    git("add", ".")
    git("commit", "-m", "published")

    # Any comparison with one of them on test weeks is a look, also a small one.
    assert main(["compare", "--weeks", "20"]) == 0
    headers, *lines = RESULTS.read_text("utf-8").splitlines(keepends=True)
    for name in ("neural network", "genetic algorithm"):
        RESULTS.write_text(headers + "".join(x for x in lines if f"\t{name}\t" in x[:60]), "utf-8")
        for command in ("publish", "judge"):
            capsys.readouterr()
            assert main([command, *TRY]) == 1
            assert f"played already: {name} on" in capsys.readouterr().err
    assert git("status", "--porcelain", "data") == ""


def test_the_final_comparison_is_played_once_and_its_report_tells_everything(
    clone: Path, capsys: Output
) -> None:
    def refused() -> str:
        assert main(["judge", *TRY]) == 1
        return capsys.readouterr().err

    files = [Path("data", name) for name in ("network.json", "genetic-algorithm.json")]
    files.append(Path("data/network-training.json"))
    others = [file.read_bytes() for file in files]
    assert main(["publish", *TRY]) == 0
    capsys.readouterr()
    assert "Commit them first" in refused()  # the results name a commit
    git("add", ".")
    git("commit", "-m", "published")
    for file, other in zip(files, others, strict=True):  # as if `publish` had been stopped
        published = file.read_bytes()
        file.write_bytes(other)
        git("commit", "-am", "not all of it")
        assert f"{file} is not that of the middle one" in refused()
        file.write_bytes(published)
        git("commit", "-am", "all of it")
    assert not RESULTS.exists()

    REPORT.mkdir(parents=True)  # so the report can't be written
    assert main(["judge", *TRY]) == 2
    shown = capsys.readouterr().out
    assert not RESULTS.exists()  # nothing is lost: the report was shown, and it can be done again
    REPORT.rmdir()
    assert main(["judge", *TRY]) == 0
    assert capsys.readouterr().out.startswith(shown)

    lines = list(csv.DictReader(RESULTS.read_text("utf-8").splitlines(), delimiter="\t"))
    # For each kind of week: 3 simple rules, the expert rule, 5 genetic algorithms, 5 networks
    # (before they learned, and with the slider at 0, 0.5 and 1), and the 2 claims.
    assert len(lines) == 3 * (3 + 1 + 5 + 4 * 5 + 2)
    assert {line["commit"] for line in lines} == {git("rev-parse", "HEAD")}
    assert {line["uncommitted_changes"] for line in lines} == {"no"}
    assert {(line["pool"], line["first_week"], line["weeks"]) for line in lines} == {
        ("test", "301", "300")
    }

    report = REPORT.read_text("utf-8")
    assert report.strip() in shown
    assert "A TRY with 2 generations" in report  # so nobody takes it for the real one
    normal = {line["method"]: line for line in lines if line["kind"] == "normal"}
    averages, errors = [], []
    for name in ("neural network", "genetic algorithm"):
        five = [normal[f"{name} {seed}"] for seed in range(1, 6)]
        assert [line["seed"] for line in five] == ["1", "2", "3", "4", "5"]
        assert len({line["settings"] for line in five}) == 5
        scores = [float(line["score"]) for line in five]
        averages.append(statistics.fmean(scores))
        errors.append(statistics.stdev(scores) / math.sqrt(5))
        table = report[report.index(f"| {name} 1 ") :]
        for score in scores:
            assert f" {score:.2f} " in table
        for what, number in (
            (r"average of the 5\*\*", statistics.fmean(scores)),
            ("middle one of these scores", statistics.median(scores)),
            ("spread", statistics.stdev(scores)),
        ):
            found = re.search(rf"{what} *\| *([\d.]+)", table)
            assert found and float(found[1]) == pytest.approx(number, abs=0.011), what

    # The claim is about the averages. Here the trainings differ so much that the luck of the weeks
    # adds little to the margin.
    claim = next(line for line in lines if line["against"] == "average of 5 genetic algorithms")
    difference, margin = float(claim["difference"]), float(claim["margin_95"])
    assert difference == pytest.approx(averages[0] - averages[1], abs=0.011)
    assert margin == pytest.approx(2.78 * math.hypot(*errors), abs=0.2)
    words = {"better": "wins against", "worse": "loses against", "tie": "and the genetic"}
    headline = report[: report.index("## Who wins")]
    assert f"The neural network {words[claim['verdict']]}" in headline
    assert f"{difference:+.2f} ± {margin:.2f} points" in headline

    for line in lines:
        if line["against"]:
            points = rf"{float(line['difference']):+.2f} ± {line['margin_95']}"
            row = rf"\| {line['kind']} *\| {line['against']} *\| {re.escape(points)} *\|"
            assert re.search(row, report)

    # One network, played here again: as it began, as it is, and with the slider at 1.
    trained = BigTraining(small(), tried_with=2)
    numbers = trained.painter(2).best_network.numbers
    beginner = Network(trained.network(2).generations[0].numbers)
    weeks = Runs(small(), "test").started(range(301, 601))
    before, now, saving = (
        average(played)
        for played in play_many(weeks, [beginner, Network(numbers), Network(numbers, 1)])
    )

    def as_written(week: Summary) -> tuple[str, str]:
        return f"{week.score:.2f}", f"{week.on_time:.4f}"

    for name, week in (
        ("neural network 2 before learning", before),
        ("neural network 2", now),
        ("neural network 2, saving paint at 1", saving),
    ):
        assert (normal[name]["score"], normal[name]["on_time"]) == as_written(week)
    row = next(
        line for line in report.splitlines() if "| neural network 2 " in line and "±" in line
    )
    assert f" {now.colour_changes - saving.colour_changes:.2f} ± " in row
    assert f" {now.score - saving.score:.2f} ± " in row

    # A second time by accident: it says so before it plays.
    kept = RESULTS.read_text("utf-8")
    git("add", ".")
    git("commit", "-m", "results")
    assert "test weeks have been played already" in refused()
    assert RESULTS.read_text("utf-8") == kept
    # On purpose: the same results.
    assert main(["judge", *TRY, "--again"]) == 0
    again = csv.DictReader(RESULTS.read_text("utf-8").splitlines(), delimiter="\t")
    columns = ("kind", "method", "score", "against", "difference", "margin_95", "verdict")
    twice = [[line[column] for column in columns] for line in again]
    assert twice[: len(lines)] == twice[len(lines) :]
