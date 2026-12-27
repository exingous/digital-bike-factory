"""What a run earns and spends (D-045), against amounts worked out by hand and from the log."""

import json
import random
from collections.abc import Mapping, Sequence
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest
from random_days import (
    small_breakdowns,
    small_day,
    small_factory,
    with_conversions,
    with_express_parts,
    with_large_machines,
    with_mechanics_called_in,
    with_mechanics_who_stay,
)

from bikefactory.cli import main
from bikefactory.factory import Factory
from bikefactory.money import Entry, Reason
from bikefactory.money_report import earned
from bikefactory.orders import MINUTES_PER_DAY, Day, bikes_in_a_row, open_minutes, parse_time
from bikefactory.results import visits
from bikefactory.simulator import (
    Breakdown,
    BreakdownEvent,
    CallEvent,
    ConversionEvent,
    ExpressEvent,
    RepairEvent,
    Simulation,
    draw_variation,
)

ROOT = Path(__file__).parents[1]
Output = pytest.CaptureFixture[str]


def a_day(*orders: Mapping[str, object]) -> dict[str, Any]:
    numbered = enumerate(orders, start=1)
    each = [
        {"id": f"O{number}", "model": "City", "quantity": 1, **line} for number, line in numbered
    ]
    return {"id": "d", "source": "test", "orders": each}


# Each order is alone in the tiny factory. Minutes of D-009, energy at 5 cents a minute.
ALONE: list[dict[str, object]] = [
    # 17 + 25 + 25 + 30 = 97 minutes, done at 09:37, so 37 minutes late. In: 200 and 20% for a rush
    # order = 240. Out: 140, energy 4.85, and 240 x 5% = 12 for the working day that has begun.
    {"deadline": "09:00", "rush": True},
    # Two bikes, each 9 + 13 + 20 + 17 = 59 minutes, on time. In: 200. Out: 140 and 5.90.
    {"model": "Kids", "quantity": 2, "release": "10:00", "deadline": "16:00"},
]
TOO_LATE: list[dict[str, object]] = [
    # Cut from 15:30 to 15:47, welded until 16:12, then everybody is at home. In: nothing. Out: 140,
    # energy 42 x 0.05 = 2.10, 12 minutes after the shift at 0.25 = 3, and half of 200.
    {"release": "15:30", "deadline": "23:00"},
    # Nobody is there to begin it, and it is due tomorrow. All the same: half of 100.
    {"model": "Kids", "release": "17:00", "deadline": MINUTES_PER_DAY},
]


TINY = str(ROOT / "data/tiny-factory.json")


def money_of(
    folder: Path,
    capsys: Output,
    *days: Sequence[Mapping[str, object]],
    factory: str = TINY,
    order: str | None = None,
    more: Sequence[str] = (),
) -> list[str]:
    """What `bikefactory money` prints for these days in a row, without the padding."""
    files = []
    for number, orders in enumerate(days, start=1):
        files.append(str(folder / f"day-{number}.json"))
        Path(files[-1]).write_text(json.dumps(a_day(*orders)), encoding="utf-8")
    one_order = [] if order is None else ["--order", order]
    assert main(["money", *files, "--factory", factory, *one_order, *more]) == 0
    return [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]


def advice(shown: Sequence[str]) -> str:
    """What it says about the bikes that are needed: the paragraph after the first table."""
    first = next(i for i, line in enumerate(shown) if line.startswith(("To stop", "More bikes")))
    return " ".join(shown[first : shown.index("", first)])


def test_a_small_day_has_the_profit_worked_out_by_hand(tmp_path: Path, capsys: Output) -> None:
    shown = money_of(tmp_path, capsys, [*ALONE, *TOO_LATE])

    # Wages: 3 workers x 8 h x $10. Four orders for three finished bikes.
    for line in (
        "Profit: -$497.85",
        "Sales $440.00 $440.00 $146.67 3 bikes",
        "Materials -$420.00 -$420.00 -$140.00 4 bikes begun",
        "Late orders -$162.00 -$162.00 -$54.00 1 late, 2 never finished",
        "Energy -$12.85 -$12.85 -$4.28",
        "Work after the shift -$3.00 -$3.00 -$1.00 1 job",
        "Left -$157.85 -$157.85 -$52.62",
        "Wages -$240.00 -$240.00 -$80.00",
        "Rent -$50.00 -$50.00 -$16.67",
        "Wear of the machines -$30.00 -$30.00 -$10.00",
        "Insurance and office -$20.00 -$20.00 -$6.67",
        "Profit -$497.85 -$497.85 -$165.95",
    ):
        assert line in shown
    # What went into the bike that was never finished is lost because it was late, so it doesn't
    # count here: 440 - 280 - 10.75 = 149.25 for 3 bikes, and 340 a day to pay.
    assert advice(shown).startswith("To stop losing money: 7 bikes a day, all on time.")
    assert advice(shown).endswith("here 3 of 5 bikes came late or never finished.")


def test_it_says_how_many_bikes_a_day_stop_the_loss_and_what_each_model_earns(
    tmp_path: Path, capsys: Output
) -> None:
    shown = money_of(tmp_path, capsys, ALONE)

    # On time, 95.15 + 54.10 = 149.25 would be left for 3 bikes, 49.75 each. The day costs 340, so
    # it takes 6.8 bikes.
    assert "Profit: -$202.75" in shown
    assert advice(shown).startswith("To stop losing money: 7 bikes a day, all on time.")
    assert "a bike on time leaves $49.75 for them. Finished here: 3 a day." in advice(shown)
    # The 340 are shared out by base minutes: 110 for the City bike, 2 x 65 for the Kids bikes.
    assert "City 1 $240.00 -$156.85 -$155.83 -$72.68 -$72.68" in shown
    assert "Kids 2 $200.00 -$145.90 -$184.17 -$130.07 -$65.03" in shown


def test_several_days_are_added_up_each_on_its_own_day(tmp_path: Path, capsys: Output) -> None:
    # The second bike is welded until 16:12 on day 1, and painted and finished on day 2 at 08:55.
    over_night = {"release": "15:30", "deadline": 2 * MINUTES_PER_DAY}
    days: list[list[dict[str, object]]] = [[ALONE[0], over_night], [ALONE[1]], []]
    shown = money_of(tmp_path, capsys, *days)

    # Day 1. In: 240. Out: 12 late, 2 x 140, energy 4.85 + 2.10, 3 after the shift, 340.
    # Day 2. In: 2 x 200. Out: 140, energy 2.75 + 5.90, 340. Day 3 has no new orders: no wages.
    assert "1 1 $240.00 -$641.95 -$401.95" in shown
    assert "2 3 $400.00 -$488.65 -$88.65" in shown
    assert "3 0 $0.00 $0.00 $0.00" in shown
    # "A day" is one of the two days that have wages.
    assert "Sales $640.00 $320.00 $160.00 4 bikes" in shown
    assert "Wages -$480.00 -$240.00 -$120.00" in shown
    assert "Profit -$490.60 -$245.30 -$122.65" in shown
    # On time, 640 - 420 - 15.60 - 3 = 201.40 would be left for 4 bikes. 340 / 50.35 = 6.8.
    assert advice(shown).startswith("To stop losing money: 7 bikes a day, all on time.")
    assert "cost $340.00 a day, and a bike on time leaves $50.35 for them." in advice(shown)
    assert "Finished here: 2 a day. That is not enough." in advice(shown)

    # Every amount of the second bike, when it came in or went out.
    shown = money_of(tmp_path, capsys, *days, order="day 1 O2")
    assert shown[shown.index("When What Machine Amount") + 1 :] == [
        "day 1 15:30 Materials cut -$140.00",
        "day 1 15:47 Energy cut -$0.85",
        "day 1 16:12 Energy weld -$1.25",
        "day 1 16:12 Work after the shift weld -$3.00",
        "day 2 08:25 Energy paint -$1.25",
        "day 2 08:55 Energy assemble -$1.50",
        "day 2 08:55 Sales $200.00",
        "Together $52.15",
    ]


def test_a_job_that_ends_the_morning_after_the_run_counts_on_the_last_day(
    tmp_path: Path, capsys: Output
) -> None:
    tiny = json.loads(Path(TINY).read_text(encoding="utf-8"))
    tiny["shifts"]["Day"]["end"] = "24:00"
    tiny["models"]["City"]["minutes"]["Assemble"] = 800
    file = tmp_path / "late-factory.json"
    file.write_text(json.dumps(tiny), encoding="utf-8")

    # 67 minutes until 22:07, then 800 / 1.2 = 667 more: done at 09:14, 74 minutes late.
    order = {"release": "21:00", "deadline": "24:00"}
    shown = money_of(tmp_path, capsys, [], [order], factory=str(file))
    # Out: 140, energy 734 x 0.05 = 36.70, late 200 x 5% = 10 for the day that has begun, 8 hours
    # of the night at 15 = 120, and each day 3 x 16 h x 10 + 100 = 580.
    assert "Sales $200.00 $100.00 $200.00 1 bike" in shown
    assert "1 0 $0.00 -$580.00 -$580.00" in shown
    assert "2 1 $200.00 -$886.70 -$686.70" in shown


def one_worker(minutes: int, **money: object) -> Factory:
    """The factory is open from 08:00 to midnight, and Ana is there all the time. A bike is one job.
    It sells for $600 and its materials cost $450, as in the example of D-045. Nothing else costs
    anything but what `money` says."""
    tiny = json.loads((ROOT / "data/tiny-factory.json").read_text(encoding="utf-8"))
    prices = tiny["money"] | {
        "bikes": {"City": {"price": 600, "materials": 450}},
        "energy_for_a_machine_hour": 0,
        "repair_parts": {"small": 0},
        "hour_of_work_after_the_shift": 0,
        "conversion_of_a_machine": 0,
        "wages_an_hour": {"worker": 0, "mechanic": 0},
        "each_day": {"rent": 0, "wear_of_the_machines": 0, "insurance_and_office": 0},
    }
    shift = {"shift": "Day"}
    changes = {
        "shifts": {"Day": {"start": "08:00", "end": "24:00"}},
        "steps": ["Paint"],
        "paint_change": {"step": "Paint", "minutes": 8},
        "machines": [{"id": "paint", "step": "Paint"}],
        "map": None,
        "models": {"City": {"minutes": {"Paint": minutes}}},
        "workers": {"Ana": shift | {"speed": {"Paint": 1.0}}},
        "mechanics": {"Max": shift},
        "breakdowns": {
            "small": {"average_per_day": 1, "hands_on_minutes": {"shortest": 10, "longest": 10}}
        },
        "money": prices | money,
    }
    return Factory.model_validate(tiny | changes)


def played(
    factory: Factory,
    *orders: Mapping[str, object],
    breakdowns: tuple[Breakdown, ...] = (),
    days: int = 2,
) -> tuple[list[Entry], str]:
    """Every amount of a day with these orders and of days without, and what is printed."""
    all_days = [
        Day.model_validate(day, context={"factory": factory})
        for day in (a_day(*orders), *[a_day()] * (days - 1))
    ]
    exactly = {order.id: {"Paint": 100} for order in bikes_in_a_row(all_days)}
    run = Simulation(factory, all_days, exactly, breakdowns)
    run.play()
    entries = run.entries()
    assert entries is not None
    return entries, " ".join(earned(factory, all_days, run).split())


def test_a_late_bike_costs_5_percent_for_each_working_day_that_has_begun() -> None:
    def left(done: str, days_later: int = 0, due_on_day: int = 1) -> int:
        """Of a bike that is due at 15:00. Ana begins it on the first morning."""
        due = parse_time("15:00", "08:00") + (due_on_day - 1) * MINUTES_PER_DAY
        ends = parse_time(done, "08:00") + (due_on_day - 1 + days_later) * MINUTES_PER_DAY
        entries, _ = played(one_worker(ends), {"deadline": due}, days=due_on_day + days_later)
        return sum(entry.cents for entry in entries)

    # The example of D-045: on time it leaves $150, and each day late costs 5% of $600 = $30.
    assert left("15:00") == 150_00
    assert left("15:01") == 120_00
    assert left("24:00") == 120_00
    assert left("08:00", days_later=1) == 120_00  # nobody was there in the night
    # A day has 16 opening hours: 9 on the first day and 7 on the next one, until 15:00.
    assert left("15:00", days_later=1) == 120_00
    assert left("15:01", days_later=1) == 90_00
    assert left("15:00", days_later=5) == 0
    # Never more than half of the price: that is reached when the tenth day begins.
    assert left("15:00", days_later=9) == -120_00
    assert left("15:01", days_later=9) == -150_00
    assert left("15:01", days_later=12) == -150_00
    # Day 5 is a Friday and day 6 the Monday after it. The weekend is no delay.
    assert left("15:00", days_later=1, due_on_day=5) == 120_00
    assert left("15:01", days_later=1, due_on_day=5) == 90_00


def test_wages_and_rent_go_on_until_the_last_bike_is_finished() -> None:
    def rent(minutes: int, bikes: int) -> tuple[int, str]:
        order = {"deadline": "24:00"}
        a_dollar_a_minute = {"rent": 960, "wear_of_the_machines": 0, "insurance_and_office": 0}
        entries, shown = played(one_worker(minutes, each_day=a_dollar_a_minute), *[order] * bikes)
        return -sum(entry.cents for entry in entries if entry.reason == "rent"), shown

    # Two bikes on day 1. The third is begun at 08:00 on day 2, which brings no orders.
    dollars, shown = rent(500, bikes=3)
    assert dollars == (960 + 500) * 100
    assert "paid for 1.5 days, until the last bike was finished, day 2 16:20." in shown
    # Done a minute earlier, it costs a minute less.
    assert rent(499, bikes=3)[0] == (960 + 499) * 100

    # A day with orders counts whole. The second bike is done at 00:40, when the factory is closed.
    for bikes in 1, 2:
        dollars, shown = rent(500, bikes=bikes)
        assert dollars == 960 * 100
        assert "paid for 1 day, until the end of day 1." in shown

    # Four are finished in the two days, and the fifth never is.
    dollars, shown = rent(500, bikes=5)
    assert dollars == 2 * 960 * 100
    assert "for 2 days, until the end of the run, because 1 bike was never finished." in shown


def test_it_never_advises_more_bikes_when_late_ones_are_the_reason_of_the_loss() -> None:
    def advice(*deadlines: str, rent: int, **money: object) -> str:
        each_day = {"rent": rent, "wear_of_the_machines": 0, "insurance_and_office": 0}
        factory = one_worker(60, each_day=each_day, **money)
        return played(factory, *({"deadline": deadline} for deadline in deadlines))[1]

    # Done at 09:00, 10:00 and 11:00. On time each leaves 150, so 3 of them pay the rent of 400. But
    # 1 and 2 hours late cost 30 each: it lost 10. With that counted it would ask for 4 bikes.
    late = advice("09:00", "09:00", "09:00", rent=400)
    assert "Profit: -$10.00" in late
    assert "To stop losing money: 3 bikes a day, all on time." in late
    assert "2 of 3 bikes came late, which cost $60.00. So it takes fewer late bikes" in late
    assert "More bikes" not in late

    too_few = advice("09:00", "10:00", rent=400)
    assert "To stop losing money: 3 bikes a day, all on time." in too_few
    assert "Finished here: 2 a day. That is not enough. More bikes only help if" in too_few
    enough = advice("09:00", "10:00", "11:00", rent=400)
    assert "Finished here: 3 a day. " in enough
    assert "enough" not in enough
    dear = advice("09:00", rent=400, bikes={"City": {"price": 600, "materials": 601}})
    assert "More bikes would not help: even on time, one leaves -$1.00 on average" in dear


def test_a_breakdown_makes_nobody_pay_twice_for_the_same_paint_materials_or_minute() -> None:
    factory = one_worker(
        60,
        energy_for_a_machine_hour=6,  # 10 cents a minute
        paint_for_a_colour_change=30,
        repair_parts={"small": 100},
    )
    red, blue = {"colour": "red", "deadline": "09:00"}, {"colour": "blue", "deadline": "24:00"}
    # Red from 08:00 to 09:00. The change to blue would last until 09:08, but the machine breaks at
    # 09:05 and is repaired at 09:15. Changed until 09:23, painted until it breaks again at 09:43.
    # Repaired at 09:53, and the 40 minutes that were left end at 10:33.
    breakdowns = Breakdown(65, "paint", "small", 10), Breakdown(103, "paint", "small", 10)

    entries, shown = played(factory, red, blue, breakdowns=breakdowns)
    assert [(e.minute, e.reason, e.cents) for e in entries if e.order == "day 1 O2"] == [
        (65, "energy", -50),
        (83, "paint", -30_00),  # once: the first time, the machine still had its red paint
        (83, "materials", -450_00),
        (103, "energy", -2_80),
        (153, "energy", -4_00),
        (153, "sale", 600_00),
    ]
    assert [(e.minute, e.cents) for e in entries if e.reason == "repair parts"] == [
        (65, -100_00),
        (103, -100_00),
    ]
    assert " 1 colour change, 1 stopped " in shown


def test_every_amount_comes_from_the_log_and_none_is_counted_twice() -> None:
    """Worked out again from the journey of each order, slowly, minute by minute."""
    met = set()
    shared = 0
    for seed in range(300):  # the last 100 have large machines (D-063)
        luck = random.Random(f"money {seed}")
        factory = small_factory(luck)
        if seed >= 200:
            factory = with_large_machines(luck, factory)
        days = [_some_rush(luck, small_day(luck, factory)) for _ in range(luck.randint(1, 2))]
        days += [Day(id="rest", seed=0, orders=())] * luck.randint(0, 1)
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        if seed % 3 == 0:
            factory = with_conversions(luck, factory)
        if seed % 5 < 3:
            factory = with_express_parts(luck, factory)
        if seed % 7 < 4:
            factory = with_mechanics_who_stay(luck, factory)
        if seed % 11 < 6:
            factory = with_mechanics_called_in(luck, factory)
        run = Simulation(factory, days, variation, breakdowns)
        while run.help() or run.repairs() or run.conversions() or run.trios():
            if run.help():
                run.pay_for_help(luck.random() < 0.6)
            elif run.conversions():
                run.convert(0)
            else:
                (run.send_mechanic if run.repairs() else run.choose)(0)
        entries = run.entries()
        assert entries is not None
        met |= {entry.reason for entry in entries}

        by_hand = _from_the_journeys(factory, days, run)
        one_for_each_job = _with_shares_added_up(entries)
        shared += len(one_for_each_job) < len(entries)
        assert sorted(one_for_each_job, key=repr) == sorted(by_hand, key=repr), seed
        summary = run.summary()
        assert summary is not None
        assert summary.profit == sum(entry.cents for entry in by_hand) / 100
    assert len(met) == 15  # every reason was compared
    assert shared > 30  # so many runs had several bikes on one machine


def _with_shares_added_up(entries: Sequence[Entry]) -> list[Entry]:
    """Bikes that are on one machine together share the paint, the energy and the extra hours: each
    pays the same, to the cent. Here the job pays, and no order."""
    jobs: dict[tuple[int, Reason, str | None], list[Entry]] = {}
    others = []
    for entry in entries:
        if entry.reason in ("paint", "energy", "work after the shift"):
            jobs.setdefault((entry.minute, entry.reason, entry.machine), []).append(entry)
        else:
            others.append(entry)
    for shares in jobs.values():
        cents = [entry.cents for entry in shares]
        assert max(cents) - min(cents) <= 1, shares
        order = shares[0].order if len(shares) == 1 else None
        others.append(replace(shares[0], cents=sum(cents), order=order))
    return others


def _some_rush(luck: random.Random, day: Day) -> Day:
    orders = [o.model_copy(update={"rush": luck.random() < 0.3}) for o in day.orders]
    return day.model_copy(update={"orders": tuple(orders)})


def _from_the_journeys(factory: Factory, days: list[Day], run: Simulation) -> list[Entry]:
    money, log, late = factory.money, run.log(), run.minutes_late()
    assert money is not None
    entries = []
    jobs_paid: set[tuple[str, int]] = set()  # machine and start
    orders = bikes_in_a_row(days)
    closes = (len(days) - 1) * MINUTES_PER_DAY + open_minutes(factory)

    def pay(
        minute: int,
        reason: Reason,
        dollars: Fraction,
        order: str | None,
        machine: str | None = None,
    ) -> None:
        cents = int(dollars * 100 + Fraction(1, 2))  # to the nearest one, a half goes up
        entries.append(Entry(minute, reason, -cents, order, machine))

    for order in orders:
        one, begun = money.bikes[order.model], False
        for visit in visits(order, log, factory):
            this = order.id, visit.machine
            minutes = range(visit.start, visit.end)
            # The job pays once for all the bikes that are in it.
            is_paid = (visit.machine, visit.start) in jobs_paid
            jobs_paid.add((visit.machine, visit.start))
            job = order.id if visit.bikes == 1 else None, visit.machine
            energy = Fraction(str(money.energy_for_a_machine_hour)) * len(minutes) / 60
            if not is_paid:
                pay(visit.end, "energy", energy, *job)
            after = 0
            for worker in (visit.worker, *visit.helpers):
                shift = factory.shifts[factory.workers[worker].shift]
                here = range(
                    parse_time(shift.start, factory.opens), parse_time(shift.end, factory.opens)
                )
                after += sum(minute % MINUTES_PER_DAY not in here for minute in minutes)
            if after and not is_paid:
                an_hour = Fraction(str(money.hour_of_work_after_the_shift))
                pay(visit.end, "work after the shift", an_hour * after / 60, *job)
            if len(minutes) > visit.paint_change_minutes:  # the work itself has begun
                begins = visit.start + visit.paint_change_minutes
                if visit.paint_change_minutes and not is_paid:
                    paint = Fraction(str(money.paint_for_a_colour_change))
                    pay(begins, "paint", paint, *job)
                if not begun:
                    materials = Fraction(str(one.materials))
                    pay(begins, "materials", materials, *this)
                begun = True
        more = money.rush_order_pays_percent_more if order.rush else 0
        price = Fraction(str(one.price)) * (100 + more) / 100
        price = Fraction(int(price * 100 + Fraction(1, 2)), 100)
        percent = money.late_order_costs_percent
        end = run.finished()[order.id]
        if end is None:
            pay(closes, "late", price * percent.at_most / 100, order.id)
            continue
        entries.append(Entry(end, "sale", int(price * 100), order.id, None))
        if late[order.id]:
            # A working day that has begun counts whole.
            days_late = -(-late[order.id] // open_minutes(factory))
            penalty = min(Fraction(percent.each_day * days_late), Fraction(percent.at_most))
            pay(end, "late", price * penalty / 100, order.id)
    came: dict[str, int] = {}
    called: dict[str, int] = {}
    for event in log:
        if isinstance(event, CallEvent) and event.what == "called in":
            called[event.call.machine] = event.minute
        if isinstance(event, RepairEvent) and event.what in ("sent", "came in"):
            came[event.repair.machine] = event.minute
        if isinstance(event, RepairEvent) and event.what == "repaired":
            if (since := called.pop(event.repair.machine, None)) is not None:
                assert factory.mechanic_called_in
                at_least = factory.mechanic_called_in.paid_at_least_hours
                paid = max(event.minute - came[event.repair.machine], 60 * at_least)
                an_hour = Fraction(str(money.hour_of_a_mechanic_called_in))
                pay(since, "mechanic called in", an_hour * paid / 60, None, event.repair.machine)
                continue
            shift = factory.shifts[factory.mechanics[event.repair.mechanic].shift]
            opens, closes_again = (parse_time(it, factory.opens) for it in (shift.start, shift.end))
            machine = event.repair.machine
            after_shift = [
                minute
                for minute in range(came[machine], event.minute)
                if not opens <= minute % MINUTES_PER_DAY < closes_again
            ]
            if after_shift:
                an_hour = Fraction(str(money.hour_of_a_mechanic_who_stays))
                pay(
                    after_shift[0],
                    "mechanic who stays",
                    an_hour * len(after_shift) / 60,
                    None,
                    machine,
                )
        if isinstance(event, BreakdownEvent):
            parts = Fraction(str(money.repair_parts[event.breakdown.size]))
            pay(event.minute, "repair parts", parts, None, event.breakdown.machine)
        if isinstance(event, ExpressEvent) and event.what == "express part":
            van = Fraction(str(money.express_part))
            pay(event.minute, "express part", van, None, event.part.machine)
        if isinstance(event, ConversionEvent) and event.what == "converting":
            parts = Fraction(str(money.conversion_of_a_machine))
            pay(event.minute, "conversion", parts, None, event.conversion.machine)
    shifts = [
        (factory.shifts[w.shift], money.wages_an_hour.worker) for w in factory.workers.values()
    ]
    shifts += [
        (factory.shifts[m.shift], money.wages_an_hour.mechanic) for m in factory.mechanics.values()
    ]
    wages = sum((Fraction(str(wage)) * shift.minutes / 60 for shift, wage in shifts), Fraction(0))
    others = money.each_day
    a_day: dict[Reason, Fraction] = {
        "wages": wages,
        "rent": Fraction(str(others.rent)),
        "wear of the machines": Fraction(str(others.wear_of_the_machines)),
        "insurance and office": Fraction(str(others.insurance_and_office)),
    }
    # Whole days until the last one with orders, then each minute until the last bike is finished.
    with_orders = max(number for number, day in enumerate(days) if day.orders)
    ends = [closes if end is None else end for end in run.finished().values()]
    for morning in range(0, len(days) * MINUTES_PER_DAY, MINUTES_PER_DAY):
        minutes = range(morning, morning + open_minutes(factory))
        is_whole = morning <= with_orders * MINUTES_PER_DAY
        paid = sum(is_whole or minute < max(ends) for minute in minutes)
        for reason, price in a_day.items():
            if paid:
                price = Fraction(int(price * 100 + Fraction(1, 2)), 100)
                pay(morning, reason, price * paid / len(minutes), None)
    return entries
