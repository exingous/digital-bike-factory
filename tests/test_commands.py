"""What `bikefactory` shows when run from the repository root."""

import json
import shutil
from pathlib import Path

import pytest

from bikefactory.cli import main

ROOT = Path(__file__).parents[1]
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
    assert main(["show", "factory"]) == 0
    shown = capsys.readouterr().out

    assert "08:00 to 16:00" in shown
    assert table(shown, "Step") == [
        "Step Machines Workers",
        "Cut cut Ana",
        "Weld weld Ben",
        "Paint paint Ben, Chloé",
        "Assemble assemble Ana, Chloé",
    ]
    assert table(shown, "Model") == [  # base minutes for one bike
        "Model Cut Weld Paint Assemble",
        "City 20 30 25 35",
        "Kids 10 15 20 20",
    ]
    assert table(shown, "Worker") == [  # minutes for one bike: the table of D-009
        "Worker Step Speed City Kids",
        "Ana Cut 1.2 17 9",
        "Ana Assemble 0.8 44 25",
        "Ben Weld 1.2 25 13",
        "Ben Paint 1.0 25 20",
        "Chloé Paint 1.0 25 20",
        "Chloé Assemble 1.2 30 17",
    ]


def test_show_day_lists_the_orders_with_clock_times(capsys: Output) -> None:
    assert main(["show", "day", "data/days/sample-day.json"]) == 0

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


def test_show_day_compares_the_work_ordered_with_the_minutes_available(capsys: Output) -> None:
    main(["show", "day", "data/days/sample-day.json"])
    load = capsys.readouterr().out.splitlines()[-1]

    # 5 City (O1 x 2, O3, O5, O7) and 6 Kids (O2, O4 x 2, O6, O8 x 2), in base minutes
    # because nobody is assigned yet.
    assert "Cut 160" in load  # 5 x 20 + 6 x 10
    assert "Weld 240" in load  # 5 x 30 + 6 x 15
    assert "Paint 245" in load  # 5 x 25 + 6 x 20
    assert "Assemble 295" in load  # 5 x 35 + 6 x 20
    assert "needed 940" in load  # 160 + 240 + 245 + 295
    assert "1440 available" in load  # 3 workers x 480


def test_show_day_takes_its_numbers_from_the_factory_file_given(
    tmp_path: Path, capsys: Output
) -> None:
    factory = json.loads(Path("data/factory.json").read_text(encoding="utf-8"))
    factory["workers"]["Dan"] = {"Cut": 1.0}  # 4 workers
    factory["day"]["length_minutes"] = 420
    edited = tmp_path / "factory.json"
    edited.write_text(json.dumps(factory), encoding="utf-8")

    assert main(["show", "day", "data/days/sample-day.json", "--factory", str(edited)]) == 0

    assert "1680 available" in capsys.readouterr().out  # 4 workers x 420


@pytest.mark.parametrize(
    ("content", "clue"),
    [
        pytest.param(None, "my-day.json", id="no such file"),
        pytest.param('{\n  "id" "d"\n}', "line 2", id="not JSON"),
        pytest.param('{"id": "d", "orders": []}', "list is empty", id="no orders"),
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
