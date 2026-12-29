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

from bikefactory import final
from bikefactory.cli import main
from bikefactory.comparison import Comparison, difference_of_averages
from bikefactory.factory import Factory, load_factory
from bikefactory.final import PARTS, BigTraining, Final, Players, what_choices_bring
from bikefactory.final_report import report
from bikefactory.genetic import begin_evolution
from bikefactory.learning import begin
from bikefactory.rules import Method, Network, Rule, load_genetic, load_network
from bikefactory.runs import Kind, Runs
from bikefactory.simulator import Summary, average, play_many
from bikefactory.training_file import alone

ROOT = Path(__file__).parents[1]
# The big training of these tests: real, but each training gets 2 generations instead of 150.
SHORT = {"network": 2, "genetic": 2}
THREE = ["--trainings", "3"]  # of each method, as in the mega factory
FOLDER = Path("trainings/final")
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

    # With 3 trainings their spread says less: 4.30 instead of 2.78. They are 0.1 from the middle,
    # error² = 0.01 / 3, so √(0.1537 + 4.30² x 0.01 / 3) = 0.4641. With 10, half of them 0.1 below
    # and half 0.1 above: error² = 0.1 / 9 / 10, and √(0.1537 + 2.26² x 0.00111) = 0.3992.
    for lucks, margin in (((-0.1, 0, 0.1), 0.47), ((-0.1, 0.1) * 5, 0.40)):
        trained = [[score + 0.5 + luck for score in weeks] for luck in lucks]
        assert difference_of_averages(trained, [level]).margin == margin


def made_up_report(profits: Mapping[Kind, tuple[float, float, float]]) -> str:
    """If the 5 networks, the 5 genetic algorithms and the expert rule made this much a week."""
    names = {"networks": "network {}", "genetics": "genetic {}", "beginners": "beginner {}"}
    five = {
        group: tuple(Method(name.format(seed), "oldest-first") for seed in range(1, 6))
        for group, name in names.items()
    }
    expert, quickest = (
        Method("expert rule", "oldest-first"),
        Method("quickest first", "oldest-first"),
    )

    def weeks(profit: float) -> list[Summary]:
        """An easy one and a hard one. $8,000 comes with 80% on time, to see it in the report."""
        share = profit / 10_000
        return [Summary(50, share, 5.0, 300, profit + luck) for luck in (-1000, 1000)]

    results = {}
    for kind, (network, genetic, rule) in profits.items():
        results[kind] = [weeks(rule), weeks(rule - 3000)]
        # The 5 trainings of a method are $20, $20, $0, $10 and $10 from their average.
        for profit in (genetic, network, network - 6000):
            results[kind] += [weeks(profit + luck) for luck in (-20, 20, 0, 10, -10)]
    who = Players(five["networks"], five["genetics"], five["beginners"])
    methods = (expert, quickest, *who.genetics, *who.networks, *who.beginners)
    comparison = Comparison("test", methods, 601, 2, results)
    final = Final(comparison, who, expert, (quickest,))
    factory = load_factory(ROOT / "data/factory.json")
    return report(factory, final, [who.networks[2], who.genetics[4]], "Played with abc.", None)


def test_the_report_says_who_wins_in_profit_against_whom_and_in_which_weeks() -> None:
    # Against each opponent, each kind of week ends in another way. The weeks add no luck here, and
    # that of the trainings is as above: error² = 50 for 5 of them. So the margin is
    # 2.78 x √(50 + 50) = 27.8 against 5 others, and 2.78 x √50 = 19.7 against the rule.
    normal, calm, hard = (8000.0, 8100.0, 7800.0), (9000.0, 8990.0, 9300.0), (7000, 6600, 7010)
    text = made_up_report({"normal": normal, "calm": calm, "hard": hard})
    rows = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in text.splitlines()
        if line.startswith("|")
    ]
    networks, genetics, rule = "5 neural networks", "5 genetic algorithms", "expert rule"
    claimed = [row for row in rows if row[-1].startswith("**")]
    assert [row[:4] + [row[-1]] for row in claimed] == [
        ["normal", networks, genetics, "-$100 ± $28", "**loss**"],
        ["normal", networks, rule, "+$200 ± $20", "**win**"],
        ["normal", genetics, rule, "+$300 ± $20", "**win**"],
        ["calm", networks, genetics, "+$10 ± $28", "**tie**"],
        ["calm", networks, rule, "-$300 ± $20", "**loss**"],
        ["calm", genetics, rule, "-$310 ± $20", "**loss**"],
        ["hard", networks, genetics, "+$400 ± $28", "**win**"],
        ["hard", networks, rule, "-$10 ± $20", "**tie**"],
        ["hard", genetics, rule, "-$410 ± $20", "**loss**"],
    ]
    # Bikes on time of both, and in how many runs the first one earns more.
    assert claimed[0][4:6] == ["80.0% : 81.0%", "0.0%"]
    for row in (
        ["", "normal", "on time", "calm", "on time", "hard", "on time"],
        ["network 1", "$7,980", "79.8%", "$8,980", "89.8%", "$6,980", "69.8%"],
        ["network 3 (published)", "$8,000", "80.0%", "$9,000", "90.0%", "$7,000", "70.0%"],
        ["genetic 2", "$8,120", "81.2%", "$9,010", "90.1%", "$6,620", "66.2%"],
        ["genetic 5 (published)", "$8,090", "80.9%", "$8,980", "89.8%", "$6,590", "65.9%"],
        ["expert rule", "$7,800", "78.0%", "$9,300", "93.0%", "$7,010", "70.1%"],
        ["quickest first", "$4,800", "48.0%", "$6,300", "63.0%", "$4,010", "40.1%"],
        ["beginner 1", "$1,980", "19.8%", "$2,980", "29.8%", "$980", "9.8%"],
    ):
        assert row in rows
    assert text.count("(published)") == 2

    def headline(text: str) -> str:
        return text[: text.index("5 neural networks and 5 genetic algorithms learned")]

    assert "network loses against the genetic algorithm: -$100 ± $28 a week." in headline(text)
    assert "network wins against the expert rule: +$200 ± $20 a week." in headline(text)
    assert "algorithm wins against the expert rule: +$300 ± $20 a week." in headline(text)
    # It is about the normal weeks, so with other normal weeks it is another one.
    second = headline(made_up_report({"normal": calm, "calm": hard, "hard": normal}))
    assert "and the genetic algorithm tie: +$10 ± $28 a week." in second
    assert "network loses against the expert rule: -$300 ± $20 a week." in second
    third = headline(made_up_report({"normal": hard, "calm": normal, "hard": calm}))
    assert "network wins against the genetic algorithm: +$400 ± $28 a week." in third
    assert "and the expert rule tie: -$10 ± $20 a week." in third


def test_a_choice_brings_nothing_to_who_never_takes_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """What each choice brings is measured by taking it away, so the runs must stay the same. The
    rule "oldest first" never converts, pays, waits or teaches: nothing may change for it."""
    monkeypatch.setattr(final, "BRINGING_WEEKS", range(5001, 5004))
    factory = load_factory(ROOT / "data/factory-with-everything.json")
    brings = what_choices_bring(factory, [Method("oldest first", "oldest-first")])
    assert "convert a machine" in brings and "ask for seasonal people" in brings
    del brings["ask for seasonal people"]  # it asks for enough of them, so they matter to it
    assert {(gap.average, gap.margin) for [gap] in brings.values()} == {(0, 0)}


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
    script = (
        "import sys; from bikefactory import cli, final; "
        f"final.PARTS = {SHORT}; sys.exit(cli.main(sys.argv[1:]))"
    )
    command = ["train", "all", *THREE, "--cores", str(cores)]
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
    few = {"bikes_per_day": 6, "new_orders": large["new_orders"] | {"last_arrival": "15:00"}}
    few |= {"paint_change": {"step": "Paint", "minutes": 10}}
    (clone / "data/factory.json").write_text(json.dumps(tiny | few), "utf-8")
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(clone)
        patch.setattr(final, "PARTS", SHORT)
        git("init")
        git("add", ".")
        git("commit", "-m", "first")
        train_until("neural network 2 learns: generation 1 of 2", cores=2)
        second = train_until("genetic algorithm 3 learns: generation 1 of 2", cores=1)
        assert "neural network 2 learns: generation 1 of 2" in second
        assert "neural network 2 learns: generation 0 of 2" not in second  # not again
        rest = train_until(None, cores=3)
        assert "genetic algorithm 3 learns: generation 2 of 2" in rest
        assert "Part 6 of 6" in rest
    return clone


@pytest.fixture
def clone(after_training: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy of it to work in."""
    copy = tmp_path / "clone"
    shutil.copytree(after_training, copy)
    monkeypatch.chdir(copy)
    monkeypatch.setattr(final, "PARTS", SHORT)
    return copy


def without_times(file: Path) -> dict[str, object]:
    content: dict[str, object] = json.loads(file.read_text("utf-8"))
    generations = content["generations"]
    assert isinstance(generations, list) and generations
    return content | {"generations": [each | {"seconds": 0} for each in generations]}


def test_the_big_training_survives_the_power_button_and_is_the_same_as_each_training_alone(
    clone: Path,
) -> None:
    names = {f"{what}-{seed}.json" for seed in range(1, 4) for what in ("network", "genetic")}
    assert {file.name for file in FOLDER.glob("*.json")} == names
    assert git("status", "--porcelain") == ""  # nothing in data/ was touched

    # Straight through, with the usual commands.
    for seed in ("2", "3"):
        options = ["--seed", seed, "--generations", "2"]
        assert main(["train", "network", *options, "--save", "network.json"]) == 0
        assert main(["train", "genetic", *options, "--save", "genetic.json"]) == 0
        for by_itself, together in (
            (f"trainings/network-seed-{seed}.json", f"network-{seed}.json"),
            (f"trainings/genetic-seed-{seed}.json", f"genetic-{seed}.json"),
        ):
            assert without_times(Path(by_itself)) == without_times(FOLDER / together), together


def test_nothing_can_be_mixed_up_when_the_training_goes_on(
    clone: Path, capsys: Output, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(*options: str) -> str:
        capsys.readouterr()
        assert main(["train", "all", *options]) == 2
        return capsys.readouterr().err

    # How many there are is written in the folder, so no command has to say it again.
    assert "begun with 3 trainings of each, not 10" in refused("--trainings", "10")
    with alone(FOLDER):  # what a second `train all` meets
        assert "being trained by another program" in refused()
    with monkeypatch.context() as patch:  # as after a `git pull` that brought new rules
        patch.setattr(final, "RUST_CODE", clone / "data")
        assert "Rust code has changed" in refused()

    last = FOLDER / "genetic-3.json"
    shutil.copy(FOLDER / "genetic-2.json", last)
    (FOLDER / "network-1.json").unlink()
    assert "seed is 2, not 3" in refused()
    # What was learned on runs that were made up in another way can't go on with today's.
    begun = json.loads((FOLDER / "genetic-2.json").read_text("utf-8"))
    begun["about"] |= {"seed": 3, "runs_fingerprint": "older"}
    last.write_text(json.dumps(begun), "utf-8")
    assert "weeks that were made up in another way" in refused()
    last.unlink()
    factory = json.loads(Path("data/factory.json").read_text("utf-8"))
    Path("data/factory.json").write_text(json.dumps(factory | {"bikes_per_day": 7}), "utf-8")
    assert "it learned in another factory" in refused()
    assert not (FOLDER / "network-1.json").exists()  # nothing was trained


def test_a_second_factory_and_a_try_write_nothing_over_the_first(
    clone: Path, capsys: Output
) -> None:
    published = {file: file.read_bytes() for file in Path("data").glob("*.json")}
    shutil.copy("data/factory.json", "data/other.json")
    other = ["--factory", "data/other.json"]
    assert main(["train", "all", *other, "--trainings", "2"]) == 0
    assert main(["publish", *other]) == 0
    assert "git add data/network-other.json" in capsys.readouterr().out
    assert {file: file.read_bytes() for file in published} == published
    for name in ("network", "network-training", "genetic-algorithm"):
        assert Path(f"data/{name}-other.json").exists()

    # A try keeps all of it beside its trainings, and is only ever judged on tuning runs.
    before = git("status", "--porcelain")
    tried = ["--generations", "1", "--trainings", "2"]
    for command in ("train all", "publish", "judge"):
        assert main([*command.split(), *tried]) == 0
    assert "A TRY with 1 generations" in Path("trainings/try-1/final-comparison.md").read_text()
    assert git("status", "--porcelain") == before and not RESULTS.exists()
    assert main(["judge", *tried, "--pool", "test"]) == 1
    assert "is a try" in capsys.readouterr().err


def small() -> Factory:
    return load_factory("data/factory.json")


def test_the_middle_one_of_each_is_published_and_never_after_a_look_at_the_test_weeks(
    clone: Path, capsys: Output
) -> None:
    trained = BigTraining(small())
    weeks = Runs(small(), "tuning").started(range(4701, 5001))

    def middle(rules: Sequence[Rule]) -> int:
        """Its seed: the one with the middle profit. The profits of all 3 are shown."""
        profits = [average(played).profit or 0 for played in play_many(weeks, rules)]
        assert all(f"${profit:,.0f}".replace("$-", "-$") in shown for profit in profits)
        return profits.index(statistics.median(profits)) + 1

    assert main(["publish"]) == 0
    shown = capsys.readouterr().out
    seed = middle([trained.network(seed).best_network for seed in range(1, 4)])
    assert load_network().seed == seed
    assert load_network().rule == trained.network(seed).best_network
    course = json.loads(Path("data/network-training.json").read_text("utf-8"))
    learned = trained.network(seed).generations
    assert course["generations"][-1]["profit"] == learned[-1].profit
    seed = middle([trained.genetic(seed).best_weights for seed in range(1, 4)])
    assert load_genetic().rule == trained.genetic(seed).best_weights
    for file in ("data/network.json", "data/genetic-algorithm.json"):
        chosen = json.loads(Path(file).read_text("utf-8"))["trained"]["chosen"]
        assert chosen == "the middle one of 3 on tuning weeks 4701 to 5000"
    git("add", ".")
    git("commit", "-m", "published")

    # Any comparison with one of them on test weeks is a look, also a small one.
    assert main(["compare", "--weeks", "20", "--pool", "test"]) == 0
    headers, *lines = RESULTS.read_text("utf-8").splitlines(keepends=True)
    for name in ("neural network", "genetic algorithm"):
        RESULTS.write_text(headers + "".join(x for x in lines if f"\t{name}\t" in x[:60]), "utf-8")
        for command in ("publish", "judge"):
            capsys.readouterr()
            assert main([command]) == 1
            assert f"played already: {name} on" in capsys.readouterr().err
    assert git("status", "--porcelain", "data") == ""


def test_the_final_comparison_is_played_once_and_its_report_tells_everything(
    clone: Path, capsys: Output
) -> None:
    def refused() -> str:
        assert main(["judge"]) == 1
        return capsys.readouterr().err

    files = [Path("data", name) for name in ("network.json", "genetic-algorithm.json")]
    files.append(Path("data/network-training.json"))
    others = [file.read_bytes() for file in files]
    assert main(["publish"]) == 0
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
    assert main(["judge"]) == 2
    shown = capsys.readouterr().out
    assert not RESULTS.exists()  # nothing is lost: the report was shown, and it can be done again
    REPORT.rmdir()
    assert main(["judge"]) == 0
    assert capsys.readouterr().out.startswith(shown)

    lines = list(csv.DictReader(RESULTS.read_text("utf-8").splitlines(), delimiter="\t"))
    # For each kind of week: 3 simple rules, the expert rule, 3 genetic algorithms, 3 networks,
    # also before they learned, and the 3 claims.
    assert len(lines) == 3 * (3 + 1 + 3 + 2 * 3 + 3)
    assert {line["commit"] for line in lines} == {git("rev-parse", "HEAD")}
    assert {line["uncommitted_changes"] for line in lines} == {"no"}
    assert {(line["pool"], line["first_week"], line["weeks"]) for line in lines} == {
        ("test", "601", "300")
    }

    report = REPORT.read_text("utf-8")
    assert report.strip() in shown
    assert "A TRY with" not in report
    normal = {line["method"]: line for line in lines if line["kind"] == "normal"}

    def money(profit: float) -> str:
        return f"${profit:,.0f}".replace("$-", "-$")

    averages, errors = [], []
    for name in ("neural network", "genetic algorithm"):
        three = [normal[f"{name} {seed}"] for seed in range(1, 4)]
        assert [line["seed"] for line in three] == ["1", "2", "3"]
        assert len({line["settings"] for line in three}) == 3
        profits = [float(line["profit"]) for line in three]
        averages.append(statistics.fmean(profits))
        errors.append(statistics.stdev(profits) / math.sqrt(3))
        table = report[report.index(f"| {name} 1 ") :]
        for profit in profits:
            assert f" {money(profit)} " in table

    # The claim is about the averages, and 3 trainings make its margin wide.
    claim = next(line for line in lines if line["against"] == "average of 3 genetic algorithms")
    difference, margin = float(claim["difference"]), float(claim["margin_95"])
    assert claim["difference_in"] == "profit"
    assert difference == pytest.approx(averages[0] - averages[1], abs=1)
    assert margin >= 4.30 * math.hypot(*errors) - 1
    words = {"better": "wins against", "worse": "loses against", "tie": "and the genetic"}
    headline = report[: report.index("## Who wins")]
    assert f"The neural network {words[claim['verdict']]}" in headline
    sign = "-" if difference < 0 else "+"
    assert f"{sign}{money(abs(difference))} ± {money(margin)} a week" in headline

    for line in lines:
        if line["against"]:
            who, against = (line[key].removeprefix("average of ") for key in ("method", "against"))
            assert re.search(rf"\| {line['kind']} *\| {who} *\| {against} *\|", report)

    # One network, played here again: as it began, and as it is.
    trained = BigTraining(small())
    numbers = trained.network(2).best_network.numbers
    beginner = Network(trained.network(2).generations[0].numbers)
    weeks = Runs(small(), "test").started(range(601, 901))
    before, now = map(average, play_many(weeks, [beginner, Network(numbers)]))

    def as_written(week: Summary) -> tuple[str, str]:
        return f"{week.score:.2f}", f"{week.on_time:.4f}"

    for name, week in (
        ("neural network 2 before learning", before),
        ("neural network 2", now),
    ):
        assert (normal[name]["score"], normal[name]["on_time"]) == as_written(week)

    # A second time by accident: it says so before it plays.
    kept = RESULTS.read_text("utf-8")
    git("add", ".")
    git("commit", "-m", "results")
    assert "test weeks have been played already" in refused()
    assert RESULTS.read_text("utf-8") == kept
    # On purpose: the same results.
    assert main(["judge", "--again"]) == 0
    again = csv.DictReader(RESULTS.read_text("utf-8").splitlines(), delimiter="\t")
    columns = ("kind", "method", "score", "against", "difference", "margin_95", "verdict")
    twice = [[line[column] for column in columns] for line in again]
    assert twice[: len(lines)] == twice[len(lines) :]
