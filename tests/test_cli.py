import io
import json
import sys
from pathlib import Path

import pytest

from bikefactory.cli import _clock, _table, main

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data"
SNAPSHOTS = Path(__file__).parent / "snapshots"


def snapshot(name: str) -> str:
    return (SNAPSHOTS / name).read_text(encoding="utf-8")


def test_show_factory_matches_snapshot(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["show", "factory", "--factory", str(DATA / "factory.json")]) == 0
    assert capsys.readouterr().out == snapshot("show-factory.txt")


def test_factory_option_defaults_to_data_factory_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(ROOT)
    assert main(["show", "factory"]) == 0
    assert capsys.readouterr().out == snapshot("show-factory.txt")


def test_missing_factory_exits_2_with_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "nope.json"
    assert main(["show", "factory", "--factory", str(missing)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "nope.json" in captured.err
    assert "Traceback" not in captured.err


def test_invalid_factory_exits_2_with_validation_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "factory.json"
    bad.write_text(json.dumps({"steps": ["Cut"]}), encoding="utf-8")
    assert main(["show", "factory", "--factory", str(bad)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("bikefactory: error: ")
    assert "Traceback" not in captured.err


def test_no_command_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        main([])
    assert caught.value.code == 2


def test_table_aligns_accents_written_as_combining_marks() -> None:
    composed = _table(["Worker", "Speed"], [["Chloé", "1.2"], ["Ana", "0.8"]])
    decomposed = _table(["Worker", "Speed"], [["Chloe\u0301", "1.2"], ["Ana", "0.8"]])
    assert decomposed == composed
    lines = composed.splitlines()
    assert lines[1].index("1.2") == lines[2].index("0.8") == lines[0].index("Speed")


@pytest.mark.parametrize(
    ("minutes", "text"),
    [(0, "08:00"), (480, "16:00"), (960, "+1d 00:00"), (990, "+1d 00:30")],
)
def test_clock_shows_past_midnight_as_plus_days(minutes: int, text: str) -> None:
    assert _clock(minutes, "08:00") == text


def test_show_day_matches_snapshot(capsys: pytest.CaptureFixture[str]) -> None:
    day = DATA / "days" / "sample-day.json"
    assert main(["show", "day", str(day), "--factory", str(DATA / "factory.json")]) == 0
    assert capsys.readouterr().out == snapshot("show-day-sample.txt")


def test_show_day_prints_a_deadline_after_midnight(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 990 minutes after the 08:00 start is 00:30 the next day; deadlines may be past midnight.
    day = tmp_path / "late.json"
    order = {"id": "L1", "model": "City", "quantity": 1, "deadline": 990}
    day.write_text(json.dumps({"id": "late", "source": "test", "orders": [order]}))
    assert main(["show", "day", str(day), "--factory", str(DATA / "factory.json")]) == 0
    assert "+1d 00:30" in capsys.readouterr().out


def test_bad_day_file_exits_2_without_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    day = tmp_path / "bad.json"
    day.write_text(json.dumps({"id": "bad", "orders": []}), encoding="utf-8")
    assert main(["show", "day", str(day), "--factory", str(DATA / "factory.json")]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("bikefactory: error: ")
    assert "Traceback" not in captured.err


def test_schema_writes_then_check_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "schemas").mkdir()
    assert main(["schema"]) == 0
    for name in ["factory.schema.json", "day.schema.json"]:
        written = (tmp_path / "schemas" / name).read_bytes()
        assert written == (ROOT / "schemas" / name).read_bytes()
    capsys.readouterr()
    assert main(["schema", "--check"]) == 0
    assert capsys.readouterr().err == ""


def test_schema_check_names_the_stale_file_and_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "schemas").mkdir()
    assert main(["schema"]) == 0
    stale = tmp_path / "schemas" / "day.schema.json"
    stale.write_text("{}\n", encoding="utf-8")
    capsys.readouterr()
    assert main(["schema", "--check"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "day.schema.json" in captured.err
    assert "factory.schema.json" not in captured.err
    assert stale.read_text(encoding="utf-8") == "{}\n"  # --check writes nothing


@pytest.mark.parametrize("stream_name", ["stdout", "stderr"])
def test_an_ascii_only_stream_escapes_instead_of_crashing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, stream_name: str
) -> None:
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="ascii")
    monkeypatch.setattr(sys, stream_name, stream)
    if stream_name == "stdout":
        assert main(["show", "factory", "--factory", str(DATA / "factory.json")]) == 0
    else:
        assert main(["show", "factory", "--factory", str(tmp_path / "é.json")]) == 2
    stream.flush()
    assert rb"\xe9" in raw.getvalue()


def test_a_stream_without_reconfigure_is_fine(monkeypatch: pytest.MonkeyPatch) -> None:
    stream = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stream)
    assert main(["show", "factory", "--factory", str(DATA / "factory.json")]) == 0
    assert "Chloé" in stream.getvalue()


@pytest.mark.parametrize("flags", [[], ["--check"]])
def test_schema_without_a_schemas_folder_exits_2_and_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    flags: list[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["schema", *flags]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "run from the repository root" in captured.err
    assert list(tmp_path.iterdir()) == []
