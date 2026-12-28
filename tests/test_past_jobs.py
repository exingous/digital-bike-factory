"""A boss opens a table with the jobs that people really finished, and everybody starts with the
speed that those show (rust/src/past_jobs.rs, E20)."""

import dataclasses
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from test_large_machines import a_day, changed

from bikefactory.cli import main
from bikefactory.factory import DataError, Factory, load_factory
from bikefactory.orders import MINUTES_PER_DAY, bikes_in_a_row
from bikefactory.runs import Runs, past_jobs
from bikefactory.simulator import JobEvent, Simulation

ROOT = Path(__file__).parents[1]
FILE = ROOT / "data/factory-with-learned-speeds.json"
COLUMNS = "Person,Step,Model,Day,Minutes\n"


def two_welders(**changes: Any) -> Factory:
    """City takes 40 minutes at Weld. Ana and Ben also know Cut, 20 minutes on a large machine."""
    speeds = {"Weld": 1.0, "Cut": 1.0}
    numbers = {"usual_jobs_at_the_start": 1, "jobs_that_count": 2}
    where = dict.fromkeys(numbers, "invented")
    standard: dict[str, Any] = {
        "learned_speeds": numbers | {"where_from": where},
        "money": None,
        "machines": [{"id": "saw", "step": "Cut", "bikes": 2}, {"id": "weld", "step": "Weld"}],
        "models": {"City": {"minutes": {"Cut": 20, "Weld": 40}}, "Kids": {"minutes": {"Weld": 8}}},
        "workers": {
            "Ana": {"shift": "Day", "speed": speeds},
            "Ben": {"shift": "Day", "speed": speeds},
            "Lea": {"shift": "Day", "speed": {"Cut": 1.0}},
        },
        "mechanics": {},
        "breakdowns": {},
    }
    return changed(**standard | changes)


def test_everybody_starts_with_what_the_table_shows_and_new_jobs_count_more(tmp_path: Path) -> None:
    # As a spreadsheet may save it: the newest first, other columns, small letters.
    (tmp_path / "jobs.csv").write_text(
        "Minutes;Day;Person;Model;Step;Note\r\n"
        "60;13/3/2026;ana;city;weld;late\r\n"
        "20;2/3/2026;Ana;City;Weld;\r\n"  # the 13 above says that the day comes first: 2 March
        "4;1/3/2026;Zoe;Kids;Weld;has left\r\n"
        "30;1/3/2026;Ben;City;Cut;with Lea\r\n"
        "900;3/3/2026;Ben;City;Weld;forgot the clock\r\n"
        "0;3/3/2026;Ben;City;Weld;\r\n",
        "utf-8",
    )
    factory = two_welders()

    jobs = past_jobs(factory, tmp_path / "jobs.csv")
    day = a_day(factory, "Kids red 16:00")
    exactly = {bike.id: dict.fromkeys(factory.steps, 100) for bike in bikes_in_a_row(day)}
    expected = []
    for table in None, jobs:
        options = Simulation(factory, day, exactly, past_jobs=table).trios()
        expected.append({trio.worker: trio.planned_minutes for trio in options})

    # Without a table everybody is average. With it: Ana's jobs took 19.5 / 40 = 0.4875 and then
    # 59.5 / 40 = 1.4875 times as long as usual. After the 1 usual job at the start each counts
    # half: 0.74375, then 1.115625, speed 0.90, and 8 / 0.90 = 8.9 minutes. The other way round it
    # would be 0.87 times, and 7. None of Ben's jobs says how fast he is.
    assert expected == [{"Ana": 8, "Ben": 8}, {"Ana": 9, "Ben": 8}]
    assert jobs.in_words() == "2 jobs, 2 March to 13 March 2026"
    assert jobs.left_out() == (
        "Left out: 1 job of people who don't work here (Zoe), 1 job at steps that a large machine "
        "does here (Cut), 2 jobs with minutes that can't be right (900 where 40 are usual, 0 where "
        "40 are usual)"
    )


def test_a_table_that_makes_no_sense_is_refused_with_each_line_and_the_reason(
    tmp_path: Path,
) -> None:
    wrong = {
        "Ana,Polish,City,2026-03-02,40": "no step “Polish”. It has Cut, Weld",
        "Ana,Weld,Trike,2026-03-02,40": "no model “Trike”. It has City, Kids",
        "Ana,Cut,Kids,2026-03-02,40": "a Kids never has the step Cut",
        "Lea,Weld,City,2026-03-02,40": "Lea can't do the step Weld",
        "Ana,Weld,City,2026-02-30,40": "“2026-02-30” is no date",
        "Ana,Weld,City,2026-03-02,12.5": "“12.5” is no whole number of minutes",
        "Zoe,Weld,City,2026-03-02,-5": "“-5” is no whole number of minutes",
        "Ana,Weld,City,2026-03-02": "“Minutes” is empty",
    }
    table = tmp_path / "jobs.csv"

    def reasons(text: str, factory: Factory) -> list[str]:
        table.write_text(text, "utf-8")
        with pytest.raises(DataError) as refused:
            past_jobs(factory, table)
        return str(refused.value).splitlines()[1:]

    good = "Ana,Weld,City,2026-03-02,40\n"  # line 2
    said = reasons(COLUMNS + good + "\n".join(wrong), two_welders())
    for number, (sentence, why) in enumerate(zip(said, wrong.values(), strict=True), start=3):
        assert sentence.startswith(f"Line {number}: ")
        assert why in sentence
    assert reasons(COLUMNS + "Ana,Weld,City,2026-03-02,?\n" * 200, two_welders())[-1] == (
        "And 180 more lines that make no sense"
    )
    assert "already knows" in reasons(COLUMNS + good, two_welders(learned_speeds=None))[0]
    assert "(Zoe)" in reasons(COLUMNS + good.replace("Ana", "Zoe"), two_welders())[1]


def test_after_two_weeks_the_table_of_their_jobs_says_what_was_learned_in_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The next run begins with what is known at the end of the one that the table is from."""
    data = json.loads(load_factory(FILE).model_dump_json()) | {"money": None}
    data["paint_change"]["minutes"] = 0  # no part of the job, and the log only has the whole
    factory = Factory.model_validate(data)
    run = dataclasses.replace(Runs(factory, "tuning").run(2, days=10), breakdowns=())
    played = run.start()
    played.play("closest-deadline")

    model_of = {bike.id: bike.model for bike in bikes_in_a_row(run.days)}
    began, lines = {}, []
    for event in played.log():
        if not isinstance(event, JobEvent):
            continue
        trio = event.trio
        if event.what == "start":
            began[trio.machine] = event.minute
        if event.what == "end":
            minutes = event.minute - began[trio.machine]
            day = date(2026, 3, 2) + timedelta(event.minute // MINUTES_PER_DAY)
            lines.append(f"{trio.worker},{trio.step},{model_of[trio.order]},{day},{minutes}\n")
    table = tmp_path / "jobs.csv"
    table.write_text(COLUMNS + "".join(lines), "utf-8")

    jobs = past_jobs(factory, table)
    near = dataclasses.replace(run, past_jobs=jobs).start().how_near()
    assert near is not None
    assert near == pytest.approx(played.how_near(), abs=0.5)  # 1 of 20,933 "can't be right"
    assert near[1] < 10  # and 43 if everybody counted as average

    file = tmp_path / "factory.json"
    file.write_text(factory.model_dump_json(), "utf-8")
    options = ["--week", "1", "--days", "1", "--factory", str(file), "--past-jobs", str(table)]
    assert main(["run", *options]) == 0
    text = capsys.readouterr().out
    assert f"at the start: from {jobs.in_words()}, in " in " ".join(text.split())
    assert not [name for name in factory.workers if name in text.split("Machines")[0]]
