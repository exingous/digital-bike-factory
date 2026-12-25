"""What `bikefactory` shows when run from the repository root."""

import json
import shutil
from pathlib import Path

import pytest

from bikefactory.cli import main

ROOT = Path(__file__).parents[1]
TINY = ["--factory", "data/tiny-factory.json"]
Output = pytest.CaptureFixture[str]


@pytest.fixture(autouse=True)
def in_the_repository(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)


def table(text: str, first_header: str) -> list[str]:
    """The rows under a header, up to the blank line, with the column padding removed."""
    lines = [" ".join(line.split()) for line in text.splitlines()]
    start = next(n for n, line in enumerate(lines) if line.startswith(first_header + " "))
    return [*lines[start:], ""][: [*lines[start:], ""].index("")]


def test_show_factory_says_who_and_what_does_each_step_and_how_fast(capsys: Output) -> None:
    assert main(["show", "factory", "--minutes", *TINY]) == 0
    shown = capsys.readouterr().out

    assert "08:00 to 16:00" in shown
    assert table(shown, "Step") == [  # and how many workers of the Day shift can do it
        "Step Machines Day",
        "Cut cut 1",
        "Weld weld 1",
        "Paint paint 2",
        "Assemble assemble 2",
    ]
    assert table(shown, "Model") == [  # base minutes for one bike
        "Model Cut Weld Paint Assemble",
        "City 20 30 25 35",
        "Kids 10 15 20 20",
    ]
    assert table(shown, "Worker") == [
        "Worker Cut Weld Paint Assemble",
        "Ana 1.2 - - 0.8",
        "Ben - 1.2 1.0 -",
        "Chloé - - 1.0 1.2",
    ]
    assert table(shown, "Worker Step") == [  # minutes for one bike: the table of D-009
        "Worker Step Speed City Kids",
        "Ana Cut 1.2 17 9",
        "Ana Assemble 0.8 44 25",
        "Ben Weld 1.2 25 13",
        "Ben Paint 1.0 25 20",
        "Chloé Paint 1.0 25 20",
        "Chloé Assemble 1.2 30 17",
    ]


def test_show_money_says_what_everything_brings_and_costs_and_that_it_is_invented(
    capsys: Output,
) -> None:
    assert main(["show", "money"]) == 0
    shown = capsys.readouterr().out
    lines = [" ".join(line.split()) for line in shown.splitlines()]

    assert max(len(line) for line in shown.splitlines()) <= 80
    # A Road bike leaves 600 - 450 = $150, a quarter of 600. It takes 91 base minutes, so that is
    # 150 x 60 / 91 = $98.90 an hour.
    assert "Road $600 $450 $150 25% 1h31 $99" in lines
    assert len(table(shown, "Model")[1:]) == 12 + 2  # every model, and two lines of explanation
    assert "A rush order pays 15% more." in lines
    assert "Late order 5% of its price for each opening hour begun, 50% at most" in lines  # D-045
    # Everybody works 8 hours: 40 x 8 x $30 + 2 x 8 x $36 = $10,176. With 3,000 + 3,800 + 6,000 for
    # the rest, a day costs $22,976 before anybody has built a bike.
    assert "Wages $10,176: 40 workers at $30 an hour, 2 mechanics at $36" in lines
    assert "Together $22,976" in lines
    sources = lines[lines.index("WHERE THE NUMBERS COME FROM") + 1 :]
    assert sum("invented" in line for line in sources) == 12  # nearly all the entries of the file


def test_a_factory_file_without_money_still_plays(tmp_path: Path, capsys: Output) -> None:
    data = json.loads(Path("data/tiny-factory.json").read_text(encoding="utf-8"))
    del data["money"]
    file = tmp_path / "factory.json"
    file.write_text(json.dumps(data), encoding="utf-8")

    assert main(["run", "data/days/sample-day.json", "--factory", str(file)]) == 0
    without = capsys.readouterr().out
    assert main(["show", "money", "--factory", str(file)]) == 2
    assert 'no "money"' in capsys.readouterr().err
    assert main(["run", "data/days/sample-day.json", *TINY]) == 0
    lines = capsys.readouterr().out.splitlines()[1:]  # the first one names the factory file
    assert [line for line in lines if not line.startswith("Profit:")] == without.splitlines()[1:]


def test_show_factory_prints_the_settled_large_factory_in_a_normal_terminal(
    capsys: Output,
) -> None:
    assert main(["show", "factory"]) == 0  # the default
    shown = capsys.readouterr().out

    assert max(len(line) for line in shown.splitlines()) <= 80
    assert table(shown, "Shift")[1:] == [  # D-022, D-023: closed from midnight to 08:00
        "Morning 08:00 to 16:00 20 Victor",
        "Evening 16:00 to 24:00 20 Wanda",
    ]
    # D-030: 2 places for each machine of the step.
    assert (
        "each step: Cut no limit, Bend 4, Weld 10, Sand 6, Paint 6, Decals 4, Wheels 6, "
        "Drivetrain 6, Assemble 8, Test 4."
    ) in " ".join(shown.split())
    assert "Colour change at Paint: 8 minutes" in shown  # D-022
    assert "variation around these times: 20%" in shown  # D-022
    assert table(shown, "Size") == [  # D-023; a large one is 1 to 3 days, 2 h of it work
        "Size Per day Hands-on Waiting Total",
        "small 5 30 to 60 min - 0.5 to 1 h",
        "medium 1 120 to 360 min - 2 to 6 h",
        "large 0.2 120 min 22 to 70 h 24 to 72 h",  # 0.2 a day: one every 5 days
    ]


def test_a_bike_that_skips_a_step_needs_no_work_there(tmp_path: Path, capsys: Output) -> None:
    factory = json.loads(Path("data/tiny-factory.json").read_text(encoding="utf-8"))
    del factory["models"]["Kids"]["minutes"]["Weld"]
    edited = tmp_path / "factory.json"
    edited.write_text(json.dumps(factory), encoding="utf-8")

    assert main(["show", "factory", "--minutes", "--factory", str(edited)]) == 0
    shown = capsys.readouterr().out
    assert "Kids 10 - 20 20" in table(shown, "Model")
    assert "Ben Weld 1.2 25 -" in table(shown, "Worker Step")

    assert main(["show", "day", "data/days/sample-day.json", "--factory", str(edited)]) == 0
    load = capsys.readouterr().out
    assert "Weld 150" in load  # only the 5 City x 30; the 6 Kids x 15 are gone
    assert "needed 850" in load  # 940 - 90


def test_show_day_lists_the_orders_with_clock_times(capsys: Output) -> None:
    assert main(["show", "day", "data/days/sample-day.json", *TINY]) == 0

    assert table(capsys.readouterr().out, "Order") == [
        "Order Model Qty Release Deadline",
        "O1 City 2 08:00 14:00",
        "O2 Kids 1 08:00 10:00",
        "O3 City 1 08:00 11:30",
        "O4 Kids 2 08:00 12:00",
        "O5 City 1 08:00 15:00",
        "O6 Kids 1 08:00 13:00",
        "O7 City 1 08:00 16:00",
        "O8 Kids 2 08:00 15:30",
    ]


def test_show_day_lists_the_colours_of_a_day_that_has_some(tmp_path: Path, capsys: Output) -> None:
    order = {"model": "City", "quantity": 1, "deadline": "12:00"}
    orders = [order | {"id": "O1", "colour": "red"}, order | {"id": "O2"}]
    day = tmp_path / "day.json"
    day.write_text(json.dumps({"id": "d", "source": "test", "orders": orders}), encoding="utf-8")

    assert main(["show", "day", str(day), *TINY]) == 0

    assert table(capsys.readouterr().out, "Order")[1:] == [
        "O1 City 1 red 08:00 12:00",
        "O2 City 1 - 08:00 12:00",
    ]


def test_show_day_compares_the_work_ordered_with_the_minutes_available(capsys: Output) -> None:
    main(["show", "day", "data/days/sample-day.json", *TINY])
    load = capsys.readouterr().out.splitlines()[-1]

    # 5 City (O1 x 2, O3, O5, O7) and 6 Kids (O2, O4 x 2, O6, O8 x 2), in base minutes
    # because nobody is assigned yet.
    assert "Cut 160" in load  # 5 x 20 + 6 x 10
    assert "Weld 240" in load  # 5 x 30 + 6 x 15
    assert "Paint 245" in load  # 5 x 25 + 6 x 20
    assert "Assemble 295" in load  # 5 x 35 + 6 x 20
    assert "needed 940" in load  # 160 + 240 + 245 + 295
    assert "1440 available" in load  # 3 workers x 480


def test_workers_are_available_only_during_their_shift_up_to_midnight(
    tmp_path: Path, capsys: Output
) -> None:
    factory = json.loads(Path("data/tiny-factory.json").read_text(encoding="utf-8"))
    factory["shifts"]["Day"]["end"] = "15:00"
    factory["shifts"]["Evening"] = {"start": "16:00", "end": "24:00"}
    factory["workers"]["Dan"] = {"shift": "Evening", "speed": {"Cut": 1.0}}
    edited = tmp_path / "factory.json"
    edited.write_text(json.dumps(factory), encoding="utf-8")

    order = {"id": "O1", "model": "City", "quantity": 1, "deadline": "24:00"}
    late = {"id": "O2", "model": "City", "quantity": 1, "deadline": 990}  # 08:00 + 16 h 30
    day = tmp_path / "day.json"
    day.write_text(
        json.dumps({"id": "d", "source": "test", "orders": [order, late]}), encoding="utf-8"
    )

    assert main(["show", "day", str(day), "--factory", str(edited)]) == 0

    shown = capsys.readouterr().out
    assert "1740 available" in shown  # 3 workers x 420 (08:00-15:00) + 1 x 480 (16:00-24:00)
    assert table(shown, "Order")[1:] == ["O1 City 1 08:00 24:00", "O2 City 1 08:00 +1d 00:30"]

    main(["show", "factory", "--factory", str(edited)])
    assert table(capsys.readouterr().out, "Step") == [
        "Step Machines Day Evening",
        "Cut cut 1 1",  # Ana by day, Dan in the evening
        "Weld weld 1 0",
        "Paint paint 2 0",
        "Assemble assemble 2 0",
    ]


@pytest.mark.parametrize(
    ("content", "clue"),
    [
        pytest.param(None, "my-day.json", id="no such file"),
        pytest.param('{\n  "id" "d"\n}', "line 2", id="not JSON"),
        pytest.param('{"id": "d", "orders": []}', "seed or a source", id="from nowhere"),
        pytest.param("[" * 100_000, "too deeply", id="too deep"),
    ],
)
def test_a_bad_file_is_named_once_and_explained_and_exits_with_2(
    tmp_path: Path, capsys: Output, content: str | None, clue: str
) -> None:
    typed = f"{tmp_path}/./my-day.json"  # must be repeated as typed, not tidied up
    if content is not None:
        Path(typed).write_text(content, encoding="utf-8")

    assert main(["show", "day", typed]) == 2

    printed = capsys.readouterr()
    assert printed.err.count(typed) == 1
    assert clue in printed.err
    assert printed.out == ""


def test_schema_check_fails_until_the_published_schemas_match_the_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Output
) -> None:
    assert main(["schema", "--check"]) == 0  # the ones in the repository

    shutil.copytree("schemas", tmp_path / "schemas")
    monkeypatch.chdir(tmp_path)
    Path("schemas/day.schema.json").write_text("{}", encoding="utf-8")
    assert main(["schema", "--check"]) == 1
    assert "day.schema.json" in capsys.readouterr().err

    assert main(["schema"]) == 0  # writes them again
    assert main(["schema", "--check"]) == 0
