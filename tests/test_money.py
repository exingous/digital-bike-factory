"""What a run earns and spends (D-045), against amounts worked out by hand and from the log."""

import json
import random
from collections.abc import Mapping
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest
from random_days import small_breakdowns, small_day, small_factory

from bikefactory.cli import main
from bikefactory.factory import Factory
from bikefactory.money import Entry, Reason
from bikefactory.orders import MINUTES_PER_DAY, Day, open_minutes, orders_in_a_row, parse_time
from bikefactory.results import visits
from bikefactory.simulator import Breakdown, BreakdownEvent, Simulation, draw_variation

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
    # order = 240. Out: 140, energy 4.85, and 240 x 5% x 37/60 = 7.40.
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


def money_of(folder: Path, capsys: Output, *orders: dict[str, object]) -> list[str]:
    """What `bikefactory money` prints for this day in the tiny factory, without the padding."""
    file = folder / "day.json"
    file.write_text(json.dumps(a_day(*orders)), encoding="utf-8")
    assert main(["money", str(file), "--factory", str(ROOT / "data/tiny-factory.json")]) == 0
    return [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]


def test_a_small_day_has_the_profit_worked_out_by_hand(tmp_path: Path, capsys: Output) -> None:
    shown = money_of(tmp_path, capsys, *ALONE, *TOO_LATE)

    # Wages: 3 workers x 8 h x $10. Four orders for three finished bikes.
    for line in (
        "Profit: -$493.25",
        "Sales $440.00 $440.00 $146.67 3 bikes",
        "Materials -$420.00 -$420.00 -$140.00 3 orders begun",
        "Late orders -$157.40 -$157.40 -$52.47 1 late, 2 never finished",
        "Energy -$12.85 -$12.85 -$4.28",
        "Work after the shift -$3.00 -$3.00 -$1.00 1 job",
        "Left -$153.25 -$153.25 -$51.08",
        "Wages -$240.00 -$240.00 -$80.00",
        "Rent -$50.00 -$50.00 -$16.67",
        "Wear of the machines -$30.00 -$30.00 -$10.00",
        "Insurance and office -$20.00 -$20.00 -$6.67",
        "Profit -$493.25 -$493.25 -$164.42",
    ):
        assert line in shown
    assert any(line.startswith("More bikes would not help") for line in shown)


def test_it_says_how_many_bikes_a_day_stop_the_loss_and_what_each_model_earns(
    tmp_path: Path, capsys: Output
) -> None:
    shown = money_of(tmp_path, capsys, *ALONE)

    # 87.75 + 54.10 = 141.85 is left for 3 bikes, 47.28 each. The day costs 340, so 7.2 bikes.
    assert "Profit: -$198.15" in shown
    assert any(line.startswith("To stop losing money: 8 bikes a day.") for line in shown)
    # The 340 are shared out by base minutes: 110 for the City bike, 2 x 65 for the Kids bikes.
    assert "City 1 $240.00 -$152.25 -$155.83 -$68.08 -$68.08" in shown
    assert "Kids 2 $200.00 -$145.90 -$184.17 -$130.07 -$65.03" in shown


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
) -> list[Entry]:
    days = [
        Day.model_validate(day, context={"factory": factory}) for day in (a_day(*orders), a_day())
    ]
    exactly = {order.id: {"Paint": 100} for order in orders_in_a_row(days)}
    run = Simulation(factory, days, exactly, breakdowns)
    run.play()
    entries = run.entries()
    assert entries is not None
    return entries


def test_a_late_bike_leaves_less_each_hour_that_the_factory_is_open() -> None:
    def left(minutes: int, **order: object) -> int:
        return sum(entry.cents for entry in played(one_worker(minutes), order))

    # The example of D-045, for a bike that is due as soon as it is ordered at 08:00.
    assert left(60, deadline="09:00") == 150_00
    assert left(2 * 60, deadline="08:00") == 90_00
    assert left(5 * 60, deadline="08:00") == 0
    assert left(10 * 60, deadline="08:00") == -150_00
    assert left(13 * 60, deadline="08:00") == -150_00  # no more than half of the price
    # Ordered at 23:00 and done at 01:00: only the hour before midnight counts.
    assert left(2 * 60, release="23:00", deadline="23:00") == 120_00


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

    of_blue = [
        (entry.minute, entry.reason, entry.cents)
        for entry in played(factory, red, blue, breakdowns=breakdowns)
        if entry.order == "day 1 O2"
    ]
    assert of_blue == [
        (65, "energy", -50),
        (75, "paint", -30_00),  # once: the first time, the machine still had its red paint
        (75, "materials", -450_00),
        (103, "energy", -2_80),
        (153, "energy", -4_00),
        (153, "sale", 600_00),
    ]
    parts = [e for e in played(factory, red, blue, breakdowns=breakdowns) if e.machine == "paint"]
    assert sum(entry.cents for entry in parts if entry.order is None) == -200_00


def test_every_amount_comes_from_the_log_and_none_is_counted_twice() -> None:
    """Worked out again from the journey of each order, slowly, minute by minute."""
    met = set()
    for seed in range(200):
        luck = random.Random(f"money {seed}")
        factory = small_factory(luck)
        days = [_some_rush(luck, small_day(luck, factory)) for _ in range(luck.randint(1, 2))]
        days += [Day(id="rest", seed=0, orders=())] * luck.randint(0, 1)
        variation = draw_variation(factory, days, seed)
        breakdowns = small_breakdowns(luck, factory, days, variation)
        run = Simulation(factory, days, variation, breakdowns)
        run.play()
        entries = run.entries()
        assert entries is not None
        met |= {entry.reason for entry in entries}

        by_hand = _from_the_journeys(factory, days, run)
        assert sorted(entries, key=repr) == sorted(by_hand, key=repr), seed
        summary = run.summary()
        assert summary is not None
        assert summary.profit == sum(entry.cents for entry in by_hand) / 100
    assert len(met) == 11  # every reason was compared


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
                if visit.paint_change_minutes:
                    paint = Fraction(str(money.paint_for_a_colour_change))
                    pay(visit.start, "paint", paint, *this)
                if not begun:
                    materials = Fraction(str(one.materials)) * order.quantity
                    pay(visit.start, "materials", materials, *this)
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
            penalty = min(
                Fraction(percent.each_hour * late[order.id], 60), Fraction(percent.at_most)
            )
            pay(end, "late", price * penalty / 100, order.id)
    for event in log:
        if isinstance(event, BreakdownEvent):
            parts = Fraction(str(money.repair_parts[event.breakdown.size]))
            pay(event.minute, "repair parts", parts, None, event.breakdown.machine)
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
