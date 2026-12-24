"""The map of the factory: where everything stands, and how far it is (D-036)."""

import json
from pathlib import Path
from typing import Any

import pytest

from bikefactory.cli import main

ROOT = Path(__file__).parents[1]
LARGE, TINY = "data/factory.json", "data/tiny-factory.json"
Output = pytest.CaptureFixture[str]


@pytest.fixture(autouse=True)
def in_the_repository(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)


def show_floor(capsys: Output, *arguments: str) -> str:
    assert main(["show", "floor", *arguments]) == 0
    return capsys.readouterr().out


def drawing(shown: str) -> list[list[str]]:
    """The squares, without the numbers of the rows and columns around them."""
    rows = [*(line.split() for line in shown.splitlines()), []]
    top = next(n for n, row in enumerate(rows) if row[:3] == ["1", "2", "3"])
    return [row[1:] for row in rows[top + 1 : rows.index([], top)]]


def with_squares(
    folder: Path, factory: str, *changes: tuple[int, int, str], metres: int = 6
) -> str:
    """The same factory with other signs on some squares: row, column (from 1), sign."""
    data: Any = json.loads(Path(factory).read_text(encoding="utf-8"))
    rows = [row.split() for row in data["map"]["squares"]]
    for row, column, sign in changes:
        rows[row - 1][column - 1] = sign
    data["map"]["metres_per_square"] = metres
    data["map"]["squares"] = [" ".join(row) for row in rows]
    file = folder / "edited.json"
    file.write_text(json.dumps(data), encoding="utf-8")
    return str(file)


def test_the_floor_shows_every_machine_and_waiting_area_and_says_which_is_which(
    capsys: Output,
) -> None:
    shown = show_floor(capsys)

    # The machines of kb/01, and one waiting area for each step.
    count = {"C": 3, "B": 2, "W": 5, "S": 3, "P": 3, "D": 2, "H": 3, "R": 3, "A": 4, "T": 2}
    machines = [f"{letter}{n + 1}" for letter, many in count.items() for n in range(many)]
    things = [sign for row in drawing(shown) for sign in row if sign not in "#."]
    assert sorted(things) == sorted([*machines, *"cbwspdhrat", "IN", "OUT"])
    assert "W5 weld-5" in shown
    assert max(len(line) for line in shown.splitlines()) <= 80


def test_the_way_from_one_machine_to_another_follows_the_aisles(capsys: Output) -> None:
    # By hand, in squares of 6 m. The tiny factory: C1 has A1 right behind it, and the aisle
    # goes around both:   IN  .   .   .   .   .   #
    #                     #   c   C1  w   W1  .   #
    #                     #   a   A1  p   P1  .   #
    #                     OUT .   .   .   .   .   #
    # A1: 1 up to the aisle, 3 right, 3 down, 3 left, 1 up = 11 = 66 m, not 6.
    # P1 stands beside the aisle on the right: 1 up, 3 right, 2 down, 1 left = 7 = 42 m.
    # w, the neighbour: 1 up, 1 right, 1 down = 3 = 18 m.
    assert drawing(show_floor(capsys, "--factory", TINY, "--from", "C1")) == [
        ["#", "#", "#", "#", "#", "#", "#"],
        ["18", ".", ".", ".", ".", ".", "#"],
        ["#", "18", "0", "18", "24", ".", "#"],
        ["#", "72", "66", "60", "42", ".", "#"],
        ["72", ".", ".", ".", ".", ".", "#"],
        ["#", "#", "#", "#", "#", "#", "#"],
    ]
    # The large factory has three aisles from its upper half to its lower one. From C1:
    # to A1 by the left one: 1 down, 1 left, 3 down, 2 right, 1 up = 8 = 48 m, not 14 by the middle.
    # to R1 by the middle one: 1 down, 5 right, 2 down, 1 left = 9 = 54 m, not 11 by the left.
    signs, metres = drawing(show_floor(capsys)), drawing(show_floor(capsys, "--from", "C1"))
    assert (signs[4][3], metres[4][3]) == ("A1", "48")
    assert (signs[4][6], metres[4][6]) == ("R1", "54")


def test_moving_a_machine_in_the_file_is_enough_to_change_its_distances(
    tmp_path: Path, capsys: Output
) -> None:
    # A1 changes places with P1, so it is now the one beside the aisle on the right: 7 squares
    # from C1. This time a square is 5 m.
    edited = with_squares(tmp_path, TINY, (4, 3, "P1"), (4, 5, "A1"), metres=5)

    assert drawing(show_floor(capsys, "--factory", edited))[3] == [*"#a", "P1", "p", "A1", *".#"]
    metres = drawing(show_floor(capsys, "--factory", edited, "--from", "C1"))
    assert metres[3] == ["#", "60", "55", "50", "35", ".", "#"]
    metres = drawing(show_floor(capsys, "--factory", edited, "--from", "A1"))
    # C1, from the other side. The door OUT: 1 down, 4 left = 5 squares; it was 3.
    assert (metres[2][2], metres[4][0]) == ("35", "25")


@pytest.mark.parametrize(
    ("changes", "clues"),
    [
        pytest.param(
            [(3, 3, "C1W1"), (3, 5, ".")], ("C1 and W1", "row 3, column 3"), id="two on one place"
        ),
        pytest.param([(3, 3, "W1")], ("weld (W1)", "row 3, column 3", "column 5"), id="twice"),
        pytest.param([(3, 3, ".")], ("cut (C1)", "not on the map"), id="missing"),
        pytest.param(
            [(3, 3, "."), (1, 3, "C1")],
            ("cut (C1)", "outside the walls", "row 1, column 3"),
            id="outside",
        ),
        # A wall in the only way to the lower aisle.
        pytest.param(
            [(3, 6, "#")], ("paint (P1)", "row 4, column 5", "does not lead"), id="cut off"
        ),
        # A wall below A1. Left and right of it stand a and p.
        pytest.param(
            [(5, 3, "#")], ("assemble (A1)", "row 4, column 3", "no aisle beside"), id="walled in"
        ),
    ],
)
def test_a_map_that_makes_no_sense_is_refused_and_says_what_and_where(
    tmp_path: Path, capsys: Output, changes: list[tuple[int, int, str]], clues: tuple[str, ...]
) -> None:
    edited = with_squares(tmp_path, TINY, *changes)

    assert main(["show", "floor", "--factory", edited]) == 2

    lines = capsys.readouterr().err.splitlines()
    assert any(all(clue in line for clue in clues) for line in lines), lines


def test_without_carts_a_map_is_only_a_drawing_and_carts_without_a_map_are_refused(
    tmp_path: Path, capsys: Output
) -> None:
    large = json.loads(Path(LARGE).read_text(encoding="utf-8"))
    file = tmp_path / "factory.json"
    week = ["run", "--week", "3", "--days", "1", "--rule", "quickest-first", "--factory", str(file)]

    def play_without(*parts: str) -> tuple[int, str]:
        kept = {name: part for name, part in large.items() if name not in parts}
        file.write_text(json.dumps(kept), encoding="utf-8")
        code = main(week)
        shown = capsys.readouterr()
        return code, shown.out + shown.err

    as_before = play_without("map", "carts")
    assert as_before[0] == 0
    assert play_without("carts") == as_before
    assert play_without() != as_before
    code, message = play_without("map")
    assert code == 2 and "carts: they need a map" in message
