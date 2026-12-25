"""What a run earns and spends (D-045), against amounts worked out by hand and from the log."""

import json
import random
from collections.abc import Mapping, Sequence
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
    with_mechanics_called_in,
    with_mechanics_who_stay,
)

from bikefactory.cli import main
from bikefactory.factory import Factory
from bikefactory.money import Entry, Reason
from bikefactory.money_report import earned
from bikefactory.orders import MINUTES_PER_DAY, Day, open_minutes, orders_in_a_row, parse_time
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
    # order = 240. Out: 140, energy 4.85, and 240 x 5% = 12 for the hour that has begun.
    {"deadline": "09:00", "rush": True},
    # Two bikes, 2 x (9 + 13 + 20 + 17) = 118 minutes, on time. In: 200. Out: 140 and 5.90.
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
        "Materials -$420.00 -$420.00 -$140.00 3 orders begun",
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
    assert advice(shown).endswith("here 3 of 4 orders came late or never finished.")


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


def test_a_refused_order_brings_and_costs_nothing_and_it_says_what_refusing_earned(
    tmp_path: Path, capsys: Output
) -> None:
    # Bikes for children now cost $5 more in materials than they are sold for.
    tiny = json.loads(Path(TINY).read_text(encoding="utf-8")) | {"orders_can_be_refused": True}
    tiny["money"]["bikes"]["Kids"]["materials"] = 105
    file = tmp_path / "refusing-factory.json"
    file.write_text(json.dumps(tiny), encoding="utf-8")
    # Two bikes for children beside two City bikes, of which the first is 37 minutes late.
    day: list[dict[str, object]] = [*ALONE, {"release": "13:00", "deadline": "16:00"}]
    expert = ["--rule", "expert"]
    shown = money_of(tmp_path, capsys, day, factory=str(file), more=expert)

    # Taken: 240 - 140 - 4.85, less 12 for an hour late, and 200 - 140 - 4.85. The day costs 340.
    # The two that are refused would lose 2 x 5 and 5.90 for energy.
    assert "Profit: -$201.70" in shown
    assert "Refused: 1 of 3 orders. The same run with every order accepted earns -$217.60:" in shown
    assert "refusing brought $15.90 more" in shown
    assert "Sales $440.00 $440.00 $220.00 2 bikes" in shown
    assert "Materials -$280.00 -$280.00 -$140.00 2 orders begun" in shown
    assert "Late orders -$12.00 -$12.00 -$6.00 1 late, 0 never finished" in shown
    assert "Wages -$240.00 -$240.00 -$120.00" in shown  # they are paid all the same
    # The City bikes pay for the whole day.
    assert "City 2 $440.00 -$301.70 -$340.00 -$201.70 -$100.85" in shown
    refused = "Refused when it arrived: it brought nothing and cost nothing."
    about_it = money_of(tmp_path, capsys, day, factory=str(file), order="O2", more=expert)
    assert about_it[-1] == refused

    # `bikefactory run` says the same. Everything but the score is about the accepted orders only.
    file_of_the_day = str(tmp_path / "day-1.json")
    assert main(["run", file_of_the_day, "--factory", str(file), *expert]) == 0
    shown = [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]
    assert "On time: 1 of 2 accepted orders, 50.0%" in shown
    # The rush order wins 3 x half a point, less 37 minutes of 8 hours: 1.38. With the other one it
    # is 2.38 of 5 points, because the refused order could have won one too.
    assert "Score: 47.7 of 100" in shown
    # Both bikes took 97 minutes, and one of them was 37 minutes late.
    assert any(line.startswith("Time in the factory: 1h37 ") for line in shown)
    assert any(line.startswith("Average lateness: 18 min ") for line in shown)
    assert "refusing brought $15.90 more" in shown
    assert "Finished late: 1" in shown
    assert not any(line.startswith("Not finished:") for line in shown)

    # A rule that knows nothing of money takes them all.
    shown = money_of(tmp_path, capsys, day, factory=str(file))
    assert "Profit: -$217.60" in shown
    assert "Refused: 0 of 3 orders" in shown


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
    # Out: 140, energy 734 x 0.05 = 36.70, late 200 x 10% = 20 for 2 hours begun, 8 hours of the
    # night at 15 = 120, and each day 3 x 16 h x 10 + 100 = 580.
    assert "Sales $200.00 $100.00 $200.00 1 bike" in shown
    assert "1 0 $0.00 -$580.00 -$580.00" in shown
    assert "2 1 $200.00 -$896.70 -$696.70" in shown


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
    factory: Factory, *orders: Mapping[str, object], breakdowns: tuple[Breakdown, ...] = ()
) -> tuple[list[Entry], str]:
    """Every amount of a day with these orders and one without, and what is printed about it."""
    days = [
        Day.model_validate(day, context={"factory": factory}) for day in (a_day(*orders), a_day())
    ]
    exactly = {order.id: {"Paint": 100} for order in orders_in_a_row(days)}
    run = Simulation(factory, days, exactly, breakdowns)
    run.play()
    entries = run.entries()
    assert entries is not None
    return entries, " ".join(earned(factory, days, run).split())


def test_a_late_bike_costs_5_percent_for_each_opening_hour_that_has_begun() -> None:
    def left(minutes: int, **order: object) -> int:
        return sum(entry.cents for entry in played(one_worker(minutes), order)[0])

    # The examples of D-045 and D-049, for a bike that is due as soon as it is ordered at 08:00.
    assert left(60, deadline="09:00") == 150_00
    assert left(1, deadline="08:00") == 120_00  # 1 minute late costs 5% of 600
    assert left(60, deadline="08:00") == 120_00
    assert left(61, deadline="08:00") == 90_00
    assert left(5 * 60, deadline="08:00") == 0
    assert left(9 * 60, deadline="08:00") == -120_00
    assert left(9 * 60 + 1, deadline="08:00") == -150_00
    assert left(13 * 60, deadline="08:00") == -150_00  # no more than half of the price
    # Ordered at 23:00 and done at 01:00: only the hour before midnight counts.
    assert left(2 * 60, release="23:00", deadline="23:00") == 120_00


def test_it_never_advises_more_bikes_when_late_ones_are_the_reason_of_the_loss() -> None:
    def advice(*deadlines: str, rent: int, **money: object) -> str:
        each_day = {"rent": rent, "wear_of_the_machines": 0, "insurance_and_office": 0}
        factory = one_worker(60, each_day=each_day, **money)
        return played(factory, *({"deadline": deadline} for deadline in deadlines))[1]

    # Done at 09:00, 10:00 and 11:00. On time each leaves 150, so 3 of them pay the rent of 400. But
    # 1 and 2 hours late cost 30 + 60: it lost 40. With that counted it would ask for 4 bikes.
    late = advice("09:00", "09:00", "09:00", rent=400)
    assert "Profit: -$40.00" in late
    assert "To stop losing money: 3 bikes a day, all on time." in late
    assert "2 of 3 orders came late, which cost $90.00. So it takes fewer late orders" in late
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
    refusals = 0
    for seed in range(200):
        luck = random.Random(f"money {seed}")
        factory = small_factory(luck)
        days = [_some_rush(luck, small_day(luck, factory)) for _ in range(luck.randint(1, 2))]
        days += [Day(id="rest", seed=0, orders=())] * luck.randint(0, 1)
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        factory = factory.model_copy(update={"orders_can_be_refused": seed % 2 == 0})
        if seed % 3 == 0:
            factory = with_conversions(luck, factory)
        if seed % 5 < 3:
            factory = with_express_parts(luck, factory)
        if seed % 7 < 4:
            factory = with_mechanics_who_stay(luck, factory)
        if seed % 11 < 6:
            factory = with_mechanics_called_in(luck, factory)
        run = Simulation(factory, days, variation, breakdowns)
        while (
            run.express_part()
            or run.call()
            or run.offer()
            or run.repairs()
            or run.conversions()
            or run.trios()
        ):
            if run.express_part():
                run.order_express(luck.random() < 0.5)
            elif run.call():
                run.call_in(luck.random() < 0.7)
            elif run.offer():
                run.answer(accept=luck.random() < 0.7)
            elif run.conversions():
                run.convert(0)
            else:
                (run.send_mechanic if run.repairs() else run.choose)(0)
        entries = run.entries()
        assert entries is not None
        met |= {entry.reason for entry in entries}
        refusals += sum(run.refused().values())

        by_hand = _from_the_journeys(factory, days, run)
        assert sorted(entries, key=repr) == sorted(by_hand, key=repr), seed
        summary = run.summary()
        assert summary is not None
        assert summary.profit == sum(entry.cents for entry in by_hand) / 100
    assert len(met) == 15 and refusals > 100  # every reason was compared


def _some_rush(luck: random.Random, day: Day) -> Day:
    orders = [o.model_copy(update={"rush": luck.random() < 0.3}) for o in day.orders]
    return day.model_copy(update={"orders": tuple(orders)})


def _from_the_journeys(factory: Factory, days: list[Day], run: Simulation) -> list[Entry]:
    money, log, late = factory.money, run.log(), run.minutes_late()
    assert money is not None
    entries = []
    orders = orders_in_a_row(days)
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
        if run.refused()[order.id]:
            continue
        one, begun = money.bikes[order.model], False
        for visit in visits(order, log):
            this = order.id, visit.machine
            shift = factory.shifts[factory.workers[visit.worker].shift]
            here = range(
                parse_time(shift.start, factory.opens), parse_time(shift.end, factory.opens)
            )
            minutes = range(visit.start, visit.end)
            energy = Fraction(str(money.energy_for_a_machine_hour)) * len(minutes) / 60
            pay(visit.end, "energy", energy, *this)
            after = sum(minute % MINUTES_PER_DAY not in here for minute in minutes)
            if after:
                an_hour = Fraction(str(money.hour_of_work_after_the_shift))
                pay(visit.end, "work after the shift", an_hour * after / 60, *this)
            if len(minutes) > visit.paint_change_minutes:  # the work itself has begun
                begins = visit.start + visit.paint_change_minutes
                if visit.paint_change_minutes:
                    paint = Fraction(str(money.paint_for_a_colour_change))
                    pay(begins, "paint", paint, *this)
                if not begun:
                    materials = Fraction(str(one.materials)) * order.quantity
                    pay(begins, "materials", materials, *this)
                begun = True
        more = money.rush_order_pays_percent_more if order.rush else 0
        price = Fraction(str(one.price)) * order.quantity * (100 + more) / 100
        price = Fraction(int(price * 100 + Fraction(1, 2)), 100)
        percent = money.late_order_costs_percent
        end = run.finished()[order.id]
        if end is None:
            pay(closes, "late", price * percent.at_most / 100, order.id)
            continue
        entries.append(Entry(end, "sale", int(price * 100), order.id, None))
        if late[order.id]:
            hours = -(-late[order.id] // 60)  # one that has begun counts whole
            penalty = min(Fraction(percent.each_hour * hours), Fraction(percent.at_most))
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
    with_orders = max(number for number, day in enumerate(days) if day.orders)
    for morning in range(0, (with_orders + 1) * MINUTES_PER_DAY, MINUTES_PER_DAY):
        pay(morning, "wages", wages, None)
        pay(morning, "rent", Fraction(str(money.each_day.rent)), None)
        pay(
            morning,
            "wear of the machines",
            Fraction(str(money.each_day.wear_of_the_machines)),
            None,
        )
        pay(
            morning,
            "insurance and office",
            Fraction(str(money.each_day.insurance_and_office)),
            None,
        )
    return entries
