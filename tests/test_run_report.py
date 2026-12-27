"""What `bikefactory run` says about a day, checked against days worked out by hand."""

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from bikefactory.cli import main
from bikefactory.factory import Factory, load_factory
from bikefactory.orders import Day
from bikefactory.report import journey, summary, who_chose
from bikefactory.rules import FACTS, MORE_FACTS, Weights, load_expert, new_network
from bikefactory.runs import Runs
from bikefactory.simulator import BlockedEvent, Breakdown, JobEvent, RepairEvent, Simulation

ROOT = Path(__file__).parents[1]
TINY = ROOT / "data/tiny-factory.json"
EXPERT = ROOT / "data/expert-rule.json"
Output = pytest.CaptureFixture[str]


# An AI from before three of the facts, that likes every conversion it gets to see. It only gets
# those that the expert rule finds sensible.
NEWEST = {
    "share of its colour among the other bikes on their way to Paint",
    "broken machines that the mechanic could repair instead",
    "another machine that works stays at the old step",
}
OLD = Weights(
    dict.fromkeys((FACTS.keys() | MORE_FACTS.keys()) - NEWEST, 0.0)
    | {"a conversion: always 1": 1.0}
)


def words(text: str) -> list[str]:
    """The lines with the column padding removed."""
    return [" ".join(line.split()) for line in text.splitlines()]


def write(path: Path, data: object) -> str:
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def a_day(*lines: dict[str, object]) -> dict[str, object]:
    orders = [
        {"id": f"O{number}", "model": "City", "quantity": 1} | line
        for number, line in enumerate(lines, start=1)
    ]
    return {"id": "d", "source": "test", "orders": orders}


def factory_with(**changes: object) -> dict[str, Any]:
    tiny: dict[str, Any] = json.loads(TINY.read_text(encoding="utf-8"))
    return tiny | {"money": None} | changes  # it knows no price for other models or breakdowns


def with_a_mechanic(**changes: object) -> Factory:
    """The tiny factory, where machines can break. Max works from 08:00 to 16:00."""
    sizes = {
        size: {"average_per_day": 1, "hands_on_minutes": {"shortest": 30, "longest": 60}}
        for size in ("small", "large")
    }
    return Factory.model_validate(
        factory_with(mechanics={"Max": {"shift": "Day"}}, breakdowns=sizes, **changes)
    )


def run(factory: Factory, days: list[Day], breakdowns: list[Breakdown]) -> Simulation:
    ids = [f"day {n} {o.id}" for n, day in enumerate(days, start=1) for o in day.orders]
    if len(days) == 1:
        ids = [order.id for order in days[0].orders]
    as_planned = {order: dict.fromkeys(factory.steps, 100) for order in ids}
    played = Simulation(factory, days, as_planned, breakdowns)
    played.play()
    return played


def day_of(factory: Factory, *lines: dict[str, object]) -> Day:
    return Day.model_validate(a_day(*lines), context={"factory": factory})


def test_it_says_who_was_on_time_how_late_the_others_were_and_which_steps_were_busy(
    tmp_path: Path, capsys: Output
) -> None:
    # The tiny factory, times of D-009. O1 alone: 17 + 25 + 25 + 30 minutes, done 09:37, so
    # 37 late. O2, a Kids bike from 12:00: 9 + 13 + 20 + 17, done 12:59. O3 from 15:00 is
    # painted at 16:07, when the only assembler left has gone home.
    day = write(
        tmp_path / "day.json",
        a_day(
            {"deadline": "09:00", "rush": True},
            {"model": "Kids", "release": "12:00", "deadline": "14:00"},
            {"release": "15:00", "deadline": "15:30"},
        ),
    )

    assert main(["run", day, "--factory", str(TINY)]) == 0
    shown = words(capsys.readouterr().out)

    assert "On time: 1 of 3 bikes, 33.3%" in shown
    assert "Finished late: 1" in shown
    assert "O1 09:00 09:37 37 min" in shown
    assert "Not finished: 1, 1 of them past their deadline" in shown
    assert "O3 15:30 waiting for Assemble" in shown
    # Of the 480 minutes of the shift: weld 25 + 13 + 25 = 63. Paint 25 + 20 + the 18 before
    # 16:00 = 63. Assemble 30 + 17 = 47. Cut 17 + 9 + 17 = 43.
    # In all 216 minutes, of 4 x 480 for the machines and 3 x 480 for the workers. Nothing breaks,
    # so the machines are idle for the rest.
    assert "Busy: machines 11%, workers 15% of their shift hours" in shown
    for row in [
        "Cut 1 9% 0% 91%",
        "Weld 1 13% 0% 87%",
        "Paint 1 13% 0% 87%",
        "Assemble 1 10% 0% 90%",
    ]:
        assert row in shown


def test_the_three_parts_of_a_breakdown_add_up_to_the_time_the_machine_was_out() -> None:
    factory = with_a_mechanic()
    days = [day_of(factory, {"release": 480, "deadline": 500})] * 3
    day_3 = 2 * 1440
    breakdowns = [
        # 09:00 on day 1, the part takes 30 hours. Max starts at 15:00 on day 2, goes home at
        # 16:00 and ends the second hour on day 3 at 09:00.
        Breakdown(60, "weld", "large", 120, 30 * 60),
        Breakdown(90, "cut", "small", 30),  # Max comes at once: done 10:00
        Breakdown(100, "assemble", "small", 30),  # so this one waits 20 minutes for him
        Breakdown(day_3 + 450, "paint", "small", 60),  # 15:30: half done when the run ends
    ]

    shown = words(summary(factory, days, run(factory, days, breakdowns)))

    # In all: the part 30h; the mechanic 16h + 20 min + 8h; the work 2h + 3 x 30 min.
    assert "Breakdowns: 4. Machines were broken 57h50 in all, nights included:" in shown
    assert "30h00 waiting for a part, 24h20 waiting for a mechanic, 3h30 of hands-on work." in shown
    # Came after, waiting for the part, waiting for a mechanic, hands-on work.
    assert (
        "weld large day 1 09:00 30h00 30h00 16h00 2h00 in 2 visits day 3 09:00" in shown
    )  # 16:00 on day 2 to 08:00 on day 3 is 16 hours without Max
    assert "assemble small day 1 09:40 20 min 0 min 20 min 30 min day 1 10:30" in shown
    assert "paint small day 3 15:30 0 min 0 min 8h00 30 min of 1h00 not yet" in shown


def test_it_says_how_long_machines_were_blocked_before_which_step_and_which_bikes_were_stuck() -> (
    None
):
    # One machine to cut, 24 minutes, one to weld, 72 minutes, and one place between them.
    cramped = with_a_mechanic(
        models={"City": {"minutes": {"Cut": 24, "Weld": 72}}},
        waiting_places_per_machine={"Weld": 1},
        workers={
            "Ana": {"shift": "Day", "speed": {"Cut": 1.0}},
            "Ben": {"shift": "Day", "speed": {"Weld": 1.0}},
        },
    )
    early: list[dict[str, object]] = [{"deadline": 100 + n} for n in range(4)]
    late: list[dict[str, object]] = [{"deadline": 700 + n, "release": 312} for n in range(3)]
    days = [day_of(cramped, *early, *late)]
    breakdowns = [
        Breakdown(126, "cut", "small", 24),
        Breakdown(336, "weld", "large", 60, 30 * 60),  # until the run ends
    ]
    played = run(cramped, days, breakdowns)
    shown = words(summary(cramped, days, played))

    # O1 is welded from 24 to 96, O2 has the place from 48, O3 is cut by 72 and blocked until 96.
    # O4 is cut from 96 to 120 and blocked until O3 is started at 168. From 126 to 150 its machine
    # is also broken, which counts as broken only. O4 is welded from 240 to 312.
    # O5 is cut by 336 and has the place, O6 is cut by 360 and blocked until the end.
    # Cut, of 480 minutes: busy 6 x 24 = 144, blocked 24 + 6 + 18 + 120 = 168, broken 24, idle 144.
    # Weld: busy 4 x 72 = 288, broken from 336 = 144, idle 48.
    assert "Step Machines Busy Blocked Broken Idle" in shown
    assert "Cut 1 30% 35% 5% 30%" in shown
    assert "Weld 1 60% 0% 30% 10%" in shown
    assert "- room at the next step: Weld 2h48" in shown
    worst = shown.index("Waited for From Until Lost Blocked machines, longest first")
    assert shown[worst + 1 : worst + 4] == [
        "room at Weld 14:00 24:00 2h00 cut",  # Ana goes home at 16:00: only two hours are lost
        "room at Weld 09:12 09:36 24 min cut",
        "room at Weld 10:00 10:48 24 min cut",
    ]
    assert "O5 19:40 waiting for Weld" in shown
    assert "O6 19:41 blocked on cut, no place before Weld" in shown

    of_o4 = words(journey(cramped, days, played, "O4"))
    assert "Cut cut Ana 1h36 09:36 10:00 24 min then blocked until 10:48" in of_o4
    assert "Weld weld Ben 2h00 12:00 13:12 1h12" in of_o4
    of_o6 = words(journey(cramped, days, played, "O6"))
    assert "Cut cut Ana 24 min 13:36 14:00 24 min then blocked" in of_o6


def test_it_says_how_far_bikes_travelled_how_busy_the_carts_were_and_where_bikes_got_stuck(
    tmp_path: Path, capsys: Output
) -> None:
    # The map of the tiny factory, and one cart that needs half a minute for a square of 100 m.
    # In squares: IN to C1 3, C1 to w 3 and back, w to W1 3, W1 to p 6 and back, p to C1 10.
    # Ana cuts in 1 minute and paints in 20, Ben welds in 40, and there are two places before him.
    file = write(
        tmp_path / "factory.json",
        factory_with(
            map=factory_with()["map"] | {"metres_per_square": 100, "metres_per_minute": 200},
            carts={"number": 1},
            shifts={"Day": {"start": "08:00", "end": "08:36"}},
            waiting_places_per_machine={"Weld": 2},
            models={"City": {"minutes": {"Cut": 1, "Weld": 40, "Paint": 20}}},
            workers={
                "Ana": {"shift": "Day", "speed": {"Cut": 1.0, "Paint": 1.0}},
                "Ben": {"shift": "Day", "speed": {"Weld": 1.0}},
            },
        ),
    )
    four: list[dict[str, object]] = [{"deadline": 200 + n} for n in range(4)]
    day = write(tmp_path / "day.json", a_day(*four))
    nothing_new = write(tmp_path / "nothing-new.json", a_day())
    run_it = ["run", day, nothing_new, "--factory", file]
    assert main(run_it) == 0
    shown = words(capsys.readouterr().out)

    # Each ride: the minute it is sent, the squares empty + with the bike, when it fetches the bike
    # and arrives. In brackets since when the bike stood beside its machine.
    #   1 O1 3 + 3,  3,  4 [1]    day 2, from 1440: Ben starts O2, so O4 gets its place.
    #   4 O2 3 + 3,  6,  7 [3]        1440 O4 10 + 3, 1445, 1447 [1440]
    #   7 O3 3 + 3,  9, 10 [6]        1480 O2  3 + 6, 1482, 1485 [1480]
    #  44 O1 3 + 6, 46, 49 [44]
    # On day 1 the cart drives for 3 x 3 = 9 of the 36 minutes: at 44 everybody has gone home. Day 2
    # has no new orders, so it doesn't count, as for the machines and workers.
    # Squares: 25 empty, 24 with a bike. Waits for the cart 2 + 3 + 3 + 2 + 5 + 2 = 17 minutes.
    # Only O1 is finished, painted on day 2 by 08:20, after 9 squares. O2 has come as far but is not
    # painted, O3 and O4 only 3 squares: all four would make 600 m.
    text = " ".join(shown)
    assert "Carts: 1, driving 25% of the shift hours of day 1." in text
    assert "to its next step 6 times: 2.4 km with a bike, and 2.5 km empty" in text
    assert "has travelled 900 m on average" in text
    assert "waited 2.8 minutes on average, and 5 min at most" in text
    # The cutting machine: O2 is done at 2, but O1 stands beside it until 3. O3 at 4, O2 until 6.
    # O4 at 7, and the two places are taken until day 2: that costs the 29 minutes until 08:36.
    assert "Blocked machines stood still for 32 min" in text
    assert "- room at the next step: Weld 29 min" in shown
    assert any(line.startswith("- a cart: 3 min") for line in shown)
    worst = shown.index("Waited for From Until Lost Blocked machines, longest first")
    assert shown[worst + 1 : worst + 4] == [
        "room at Weld day 1 08:07 day 2 08:00 29 min cut",
        "a cart day 1 08:04 day 1 08:06 2 min cut",
        "a cart day 1 08:02 day 1 08:03 1 min cut",
    ]

    assert main([*run_it, "--order", "day 1 O4"]) == 0
    of_o4 = capsys.readouterr().out
    assert "then blocked until day 2 08:00, then 300 m, there day 2 08:07" in of_o4
    assert main([*run_it, "--order", "day 1 O1"]) == 0
    of_o1 = words(capsys.readouterr().out)
    assert (
        "Weld weld Ben 3 min day 1 08:04 day 1 08:44 40 min then 600 m, there day 1 08:49" in of_o1
    )


def test_the_journey_of_a_paused_job_shows_the_pause_the_wait_and_the_rest() -> None:
    # The example of D-022: a 20-minute weld starts at 09:50 and the machine breaks at 10:00.
    # The repair ends at 11:00, and the last 10 minutes at 11:10.
    welding = with_a_mechanic(
        models={"City": {"minutes": {"Weld": 20}}},
        workers={"Ben": {"shift": "Day", "speed": {"Weld": 1.0}}},
    )
    days = [day_of(welding, {"release": 110, "deadline": 180})]
    played = run(welding, days, [Breakdown(120, "weld", "small", 60)])

    shown = words(journey(welding, days, played, "O1"))

    assert "Weld weld Ben 0 min 09:50 10:00 10 min machine broke" in shown
    assert "Weld weld Ben 1h00 11:00 11:10 10 min the rest" in shown
    assert "Finished 11:10: 10 min late, counting opening hours only." in shown
    assert "Jobs stopped by a breakdown: O1 (weld)" in words(summary(welding, days, played))


def test_a_bike_that_is_late_by_more_than_a_day_says_how_many_working_days(
    tmp_path: Path, capsys: Output
) -> None:
    factory = factory_with(
        shifts={"Day": {"start": "08:00", "end": "24:00"}},
        models={"City": {"minutes": {"Cut": 1800}}},  # Ana takes 1,500: until day 2 at 09:00
    )
    path = write(tmp_path / "factory.json", factory)
    day = write(tmp_path / "day.json", a_day({"release": "08:00", "deadline": "08:05"}))
    no_orders = write(tmp_path / "no-orders.json", a_day())
    run_it = ["run", day, no_orders, "--factory", path]

    # From 08:05 to 08:05 on the next day is one day of 16 opening hours, and then 55 minutes.
    assert main(run_it) == 0
    assert "day 1 O1 day 1 08:05 day 2 09:00 1 day 55 min" in words(capsys.readouterr().out)
    assert main([*run_it, "--order", "day 1 O1"]) == 0
    late = "Finished day 2 09:00: 1 day 55 min late, counting opening hours only."
    assert late in words(capsys.readouterr().out)


def test_several_days_say_the_day_also_for_a_bike_finished_after_midnight(
    tmp_path: Path, capsys: Output
) -> None:
    factory = factory_with(
        shifts={"Day": {"start": "08:00", "end": "24:00"}},
        models={"City": {"minutes": {"Cut": 20}}},  # Ana takes 17
    )
    path = write(tmp_path / "factory.json", factory)
    day = write(tmp_path / "day.json", a_day({"release": "23:50", "deadline": "23:55"}))
    two_days = ["run", day, day, "--factory", path]

    assert main(two_days) == 0
    shown = words(capsys.readouterr().out)
    assert "day 1 O1 day 1 23:55 day 2 00:07 5 min" in shown  # late until midnight only
    assert "Cut 1 1% 0% 99%" in shown  # only the 10 minutes before midnight, of 960 a day

    assert main([*two_days, "--order", "day 2 O1"]) == 0
    assert "Cut cut Ana 0 min day 2 23:50 day 3 00:07 17 min" in words(capsys.readouterr().out)

    assert main([*two_days, "--order", "O1"]) == 2
    assert "day 1 O1" in capsys.readouterr().err  # says how to write it


def test_a_bike_that_gets_stuck_after_the_last_closing_costs_the_day_nothing() -> None:
    # Ana cuts O1 from 23:40 to 23:57 and O2 until 00:14. The cart needs 30 minutes to fetch O1, so
    # O2 finds the spot beside the saw taken, after the day is over.
    slow = Factory.model_validate(
        factory_with(
            map=factory_with()["map"] | {"metres_per_square": 600},
            carts={"number": 1},
            shifts={"Day": {"start": "08:00", "end": "24:00"}},
            models={"City": {"minutes": {"Cut": 20, "Weld": 30}}},
        )
    )
    order: dict[str, object] = {"release": 940, "deadline": 950}
    days = [day_of(slow, order, order)]
    played = run(slow, days, [])

    assert [(e.minute, e.what) for e in played.log() if isinstance(e, BlockedEvent)] == [
        (974, "spot taken"),
        (987, "moved on"),
    ]
    assert "Cut 1 2% 0% 0% 98%" in words(summary(slow, days, played))  # 20 of 960 minutes


def test_it_says_who_took_each_choice_and_what_an_ai_never_learned(capsys: Output) -> None:
    """An AI of an older version, where help can be paid for too."""
    content = json.loads((ROOT / "data/factory.json").read_text("utf-8"))
    for help_for_money in "express_parts", "mechanic_called_in", "mechanic_stays":
        content[help_for_money]["allowed"] = True
    factory = Factory.model_validate(content)
    run = Runs(factory, "tuning").run(1003).start()
    run.play(OLD)
    shown = words(who_chose(factory, run, "old AI", OLD))
    jobs, repairs, conversions, vans, calls, stays, *_ = run.choices_made()
    # Where only one job or repair could start, nobody has chosen.
    only_one = Counter(
        event.what
        for event in run.log()
        if isinstance(event, JobEvent | RepairEvent) and event.options == 1
    )
    one_job, one_repair = only_one["choice"], only_one["sent"]
    assert min(one_job, one_repair, conversions, vans, calls, stays) > 0
    # It learned to choose only where the expert rule finds one sensible: not each time it is asked.
    not_sensible = int(shown[4].split()[-5])
    assert 0 < not_sensible < conversions
    converted = sum(event.what == "converting" for event in run.log())
    assert shown[2:8] == [
        f"Which bike, worker and machine next? {jobs} {one_job} {jobs - one_job} old AI",
        f"Which broken machine to repair next? {repairs} {one_repair} {repairs - one_repair} "
        "old AI",
        f"Convert a machine, and which one? {conversions} {not_sensible} "
        f"{conversions - not_sensible} {converted} old AI",
        f"Pay for a van that brings the part? {vans} 0 0 nobody, always no",
        f"Call in the mechanic who is at home? {calls} 0 0 nobody, always no",
        f"Pay the mechanic to stay and finish? {stays} 0 0 nobody, always no",
    ]
    why = " ".join(shown[8:])
    assert "a machine could only be converted where the expert rule finds that sensible" in why
    assert "It never learned to pay to have a machine back sooner, so it never does." in why

    # One that learned all of it takes all of it, and so does the expert rule.
    for rule in new_network(1, with_more=True, with_sooner=True), load_expert(EXPERT).rule:
        shown = words(who_chose(factory, run, "it", rule))
        assert all(line.endswith(" it") for line in shown[2:8])
        assert shown[8:] == ["Nothing to choose: only one job or repair was possible."]
    # A simple rule has no answer to most of them.
    assert who_chose(factory, run, "it", "oldest-first").count("nobody, always no") == 4

    # Where material has to be bought, there is a question for each material on each morning.
    # Whoever never learned that is not said to have chosen it.
    with_stock = load_factory(ROOT / "data/factory-with-stock.json")
    run = Runs(with_stock, "tuning").run(1003).start()
    run.play("closest-deadline")
    times = run.choices_made()[6]
    assert times % len(run.stock()) == 0 < times
    for rule, who in ("closest-deadline", "the simple rule"), (load_expert(EXPERT).rule, "it"):
        text = " ".join(who_chose(with_stock, run, "it", rule).split())
        assert re.search(rf"How much to buy of this material\? {times}( \d+)+ {who}", text), text
        assert ("so the simple rule buys for it" in text) == (who == "the simple rule")

    # And this is how one asks for it.
    asked = ["run", "--week", "1001", "--pool", "tuning", "--rule", "network"]
    assert main([*asked, "--factory", str(ROOT / "data/factory.json")]) == 0
    assert "Who took the choices:" in capsys.readouterr().out


def test_an_ai_gets_no_credit_for_conversions_that_it_never_saw() -> None:
    """This one converts a machine each time that it sees one, so the log says how often it did."""
    factory = load_factory(ROOT / "data/factory.json")
    run = Runs(factory, "tuning").run(1001).start()
    run.play(OLD)
    asked, said_yes = run.choices_made()[2], sum(e.what == "converting" for e in run.log())
    assert 0 < said_yes < asked
    row = f"Convert a machine, and which one? {asked} {asked - said_yes} {said_yes} {said_yes} it"
    assert row in words(who_chose(factory, run, "it", OLD))
