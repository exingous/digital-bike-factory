"""The texts of `bikefactory show money` and `bikefactory money`. The numbers come from the factory
file and from money.py: this module only lays out text."""

import textwrap
from collections.abc import Mapping, Sequence
from fractions import Fraction
from functools import partial
from pathlib import Path

import bikefactory_core

from bikefactory.factory import Factory, Hiring
from bikefactory.money import (
    BY_CHOICE,
    EVERY_DAY,
    Reason,
    cents,
    money_of,
    paid_each_day,
    wages_a_day,
)
from bikefactory.orders import MINUTES_PER_DAY, Day, called, weeks_of_orders
from bikefactory.report import heading, how_it_moves, never_came, wages_go_on_until
from bikefactory.simulator import (
    Event,
    FewerLeftEvent,
    HiredEvent,
    JoinsEvent,
    LeavesEvent,
    Simulation,
    UsedEvent,
    Years,
)
from bikefactory.text import amount, clock, count, duration, table

# The names of the factory file, as a reader says them.
_TITLES = {
    "bikes": "Bikes",
    "rush_order_pays_percent_more": "Rush order",
    "late_order_costs_percent": "Late order",
    "paint_for_a_colour_change": "Colour change",
    "energy_for_a_machine_hour": "Energy",
    "repair_parts": "Repair parts",
    "express_part": "Express part",
    "hour_of_work_after_the_shift": "Work after the shift",
    "hour_of_a_mechanic_who_stays": "Mechanic who stays",
    "hour_of_a_mechanic_called_in": "Mechanic called in",
    "conversion_of_a_machine": "Converted machine",
    "wages_an_hour": "Wages",
    "each_day": "Rent, wear, office",
}
_WIDEST = max(map(len, _TITLES.values())) + 2


def price_list(factory: Factory, factory_file: str | Path) -> str:
    """What everything brings and costs, before anybody has worked."""
    money = money_of(factory)

    def shown(number: float) -> str:
        return amount(cents(number), money.currency)

    bikes = []
    for name, model in factory.models.items():
        price, materials = money.bikes[name].price, money.bikes[name].materials
        left, minutes = price - materials, sum(model.minutes.values())
        cells = [shown(price), shown(materials), shown(left), f"{left / price:.0%}"]
        bikes.append([name, *cells, duration(minutes), shown(round(left * 60 / minutes))])

    late = money.late_order_costs_percent
    parts = [f"{size} {shown(cost)}" for size, cost in money.repair_parts.items()]
    by_choice = {
        "Materials": "when they are bought. All the materials of a bike cost as much as above"
        if factory.stock
        else "as above, once work on the bike has begun",
        **(
            {
                "Express material": f"{factory.stock.express_costs_percent_more}% more, when it is "
                "bought. What is left at the end of a run counts with the normal price"
            }
            if factory.stock
            else {}
        ),
        "Late order": f"{late.each_day}% of its price for each working day begun, "
        f"{late.at_most}% at most",
        **_customers_lost(factory),
        "Never finished": f"{late.at_most}% of its price, and it brings nothing",
        "Colour change": f"{shown(money.paint_for_a_colour_change)} of paint thrown away",
        "Energy": f"{shown(money.energy_for_a_machine_hour)} for each hour that a machine works",
        "Repair parts": f"{', '.join(parts)}: by the size of the breakdown" if parts else "none",
        "Express part": f"{shown(money.express_part)} on top of that, if a van brings the part",
        "Work after the shift": f"{shown(money.hour_of_work_after_the_shift)} an hour, to end a "
        "job that was started in time",
        **_seasonal(factory),
        **_hiring(factory),
        "Mechanic who stays": f"{shown(money.hour_of_a_mechanic_who_stays)} an hour, to end a "
        "repair after the shift",
        "Mechanic called in": _call(factory, shown(money.hour_of_a_mechanic_called_in)),
        "Converted machine": f"{shown(money.conversion_of_a_machine)} of parts",
    }

    wages, each_day = wages_a_day(factory), money.each_day
    others = {
        "Rent": each_day.rent,
        "Wear of the machines": each_day.wear_of_the_machines,
        "Insurance and office": each_day.insurance_and_office,
    }
    always_there = len(factory.workers) - sum(map(len, map(factory.seasonal_in, factory.shifts)))
    people = f"{always_there} workers at {shown(money.wages_an_hour.worker)} an hour"
    if factory.mechanics:
        people += f", {len(factory.mechanics)} mechanics at {shown(money.wages_an_hour.mechanic)}"
    always = {
        "Wages": f"{amount(wages, money.currency)}: {people}",
        **{name: shown(cost) for name, cost in others.items()},
        "Together": amount(paid_each_day(factory), money.currency),
    }

    return "\n\n".join(
        [
            f"The money of {factory_file}, in {money.currency}, before tax.",
            "COMES IN, when a bike is finished:\n"
            + table(["Model", "Price", "Materials", "Left", "", "Work", "Left per hour"], bikes)
            + "\nLeft: the price without the materials. Work: base minutes, all steps together.\n"
            f"A rush order pays {money.rush_order_pays_percent_more}% more.",
            "GOES OUT, and depends on what is chosen:\n" + _lines(by_choice),
            "GOES OUT every day until the last bike is finished, whatever is chosen:\n"
            + _lines(always),
            "WHERE THE NUMBERS COME FROM\n"
            + _lines({_TITLES[name]: where for name, where in money.where_from.items()}),
        ]
    )


def _seasonal(factory: Factory) -> dict[str, str]:
    if factory.seasonal_people is None:
        return {}
    an_hour = amount(cents(factory.seasonal_people.wage_an_hour), money_of(factory).currency)
    return {
        "Seasonal people": f"{an_hour} an hour, for all of the shift, for each of "
        f"{len(factory.seasonal_people.people)} people, for each week for which they are asked"
    }


def _if_many_leave(hiring: Hiring) -> str:
    patience = hiring.patience
    if patience is None:
        return ""
    return (
        f"; {patience.weeks_of_wages_if_many} weeks if {patience.many_leave} or more leave within "
        f"{patience.within_weeks} weeks"
    )


def _hiring(factory: Factory) -> dict[str, str]:
    if factory.hiring is None:
        return {}
    cost = amount(cents(factory.hiring.cost_to_hire), money_of(factory).currency)
    hiring = factory.hiring
    return {
        "Hiring": f"{cost} for each person, when asked. They start {hiring.weeks_until_start} "
        "weeks later",
        "Leaving": f"{hiring.weeks_of_wages_to_leave} weeks of wages, to each one who is let go"
        + _if_many_leave(hiring),
    }


def who_came(log: Sequence[Event]) -> str:
    """Who was hired and let go, and from which day each one is there or not (D-078)."""
    said = list[tuple[int, str]]()  # the day and what happened
    joined = dict[int, list[str]]()  # by the day
    left = dict[int, list[str]]()
    for event in log:
        day = event.minute // MINUTES_PER_DAY + 1
        if isinstance(event, HiredEvent):
            starts = event.starts // MINUTES_PER_DAY + 1
            what = f"{event.people} hired for {event.step} in the shift {event.shift}, "
            said.append((day, f"{what}to start on day {starts}."))
        elif isinstance(event, JoinsEvent):
            joined.setdefault(day, []).append(event.worker)
        elif isinstance(event, LeavesEvent):
            left.setdefault(day, []).append(event.worker)
        elif isinstance(event, FewerLeftEvent):
            what = f"{event.asked} fewer asked for in the shift {event.shift}, {event.left} left. "
            said.append((day, f"{what}Each of the others is needed for a step of that shift."))
    said += [(day, f"{', '.join(names)} started.") for day, names in joined.items()]
    said += [(day, f"{', '.join(names)} left.") for day, names in left.items()]
    said.sort(key=lambda one: one[0])  # of the same day: as above
    lines = [f"- Day {day}: {what}" for day, what in said]
    return "\n".join(["People:", *lines]) if lines else ""


def _customers_lost(factory: Factory) -> dict[str, str]:
    if factory.reputation is None:
        return {}
    return {
        "Customers lost": "what an average bike leaves after its material, for each one that is "
        "not ordered after the last week of a run with orders, until the reputation is back at "
        "100% (a run of --weeks has no such line: its missing sales are all inside it). "
        f"{how_it_moves(factory, factory.reputation)}"
    }


def _call(factory: Factory, an_hour: str) -> str:
    text = f"{an_hour} an hour, to come from home for a repair"
    if factory.mechanic_called_in:
        text += f". {factory.mechanic_called_in.paid_at_least_hours} hours at least"
    return text


def _lines(said: dict[str, str]) -> str:
    return "\n".join(
        textwrap.fill(text, 80, initial_indent=name.ljust(_WIDEST), subsequent_indent=" " * _WIDEST)
        for name, text in said.items()
    )


_REASONS: dict[Reason, str] = {
    "sale": "Sales",
    "materials": "Materials",
    "express material": "Express material",
    "material left": "Material left",
    "late": "Late orders",
    "lost customers": "Customers lost",
    "paint": "Paint thrown away",
    "energy": "Energy",
    "repair parts": "Repair parts",
    "express part": "Express parts",
    "work after the shift": "Work after the shift",
    "seasonal people": "Seasonal people",
    "mechanic who stays": "Mechanics who stay",
    "mechanic called in": "Mechanics called in",
    "conversion": "Converted machines",
    "machine bought": "Machines bought",
    "machine sold": "Machines sold",
    "worth of a bought machine": "Still worth",
    "worth of a sold machine": "Worth given up",
    "unfinished bikes": "Unfinished bikes",
    "hiring": "Hiring",
    "leaving": "Leaving",
    "wages": "Wages",
    "rent": "Rent",
    "wear of the machines": "Wear of the machines",
    "insurance and office": "Insurance and office",
}


class _Shown:
    """How amounts are written: a week in whole dollars, a small day to the cent, because it can be
    checked by hand."""

    def __init__(self, currency: str, sales: int) -> None:
        self.currency = currency
        self.decimals = 0 if sales >= cents(10_000) else 2

    def __call__(self, number: float) -> str:
        return amount(number, self.currency, self.decimals)

    def for_one(self, number: float, bikes: int) -> str:
        return amount(number / bikes, self.currency, 2) if bikes else "-"


def earned(factory: Factory, days: Sequence[Day], run: Simulation) -> str:
    """What `bikefactory money` prints about a run that is over."""
    money_of(factory)  # DataError without it
    parts, sums, shown = whole_run(factory, run, weeks_of_orders(days), len(days))
    if len(days) > 1:
        parts.append(_day_by_day(sums, shown, factory.stock is not None))
    if sums.models:
        parts.append(model_by_model(factory, sums, shown))
    return "\n\n".join(filter(None, [*parts, who_came(run.log())]))


def whole_run(
    factory: Factory, run: Simulation | Years, weeks: int, how_many_days: int
) -> tuple[list[str], "bikefactory_core._Accounts", _Shown]:
    """The first parts of `bikefactory money`, about all of the run together."""
    finished, stayed_away = run.finished(), run.stayed_away()
    sums = run.accounts()
    assert sums is not None
    shown = _Shown(money_of(factory).currency, sums.totals["sale"])
    never = sum(end is None for end in finished.values())
    late = len(finished) - never - sum(run.on_time().values())
    played = run.summary()
    stopped = played.colour_changes * weeks - sums.times["paint"] if played else 0
    details: dict[Reason, str] = {
        "sale": count(sums.bikes, "bike")
        + (f", {stayed_away:,} never ordered" if stayed_away else ""),
        "materials": count(sums.times["materials"], "purchase")
        if factory.stock
        else f"{count(sums.times['materials'], 'bike')} begun",
        "express material": f"on top, for {count(sums.times['express material'], 'purchase')}",
        "material left": "in the warehouse, or on its way",
        "late": f"{late:,} late, {never:,} never finished",
        "lost customers": "until the reputation is back at 100%",
        "paint": count(sums.times["paint"], "colour change")
        # By a breakdown: the machine still has the old colour, so nothing was thrown away yet.
        + (f", {stopped:.0f} stopped" if stopped else ""),
        "repair parts": count(sums.times["repair parts"], "breakdown"),
        "express part": count(sums.times["express part"], "van"),
        "work after the shift": count(sums.times["work after the shift"], "job"),
        "seasonal people": "for all the weeks for which they were asked",
        "mechanic who stays": count(sums.times["mechanic who stays"], "repair"),
        "mechanic called in": count(sums.times["mechanic called in"], "call"),
        "conversion": count(sums.times["conversion"], "conversion"),
        "machine bought": count(sums.times["machine bought"], "machine"),
        "machine sold": count(sums.times["machine sold"], "machine"),
        "worth of a bought machine": "what was bought, at the end",
        "worth of a sold machine": "what was sold, at the end if it had stayed",
        "unfinished bikes": "the material in them, at the end",
        "hiring": "to find the new people, when they were asked for",
        "leaving": "to those who were let go",
    }
    or_never = " or never finished" if never else ""
    if run.ends_by_the_clock:
        # What is not due at the end is not late.
        minutes_late = run.minutes_late()
        late_bikes = {bike for bike, minutes in minutes_late.items() if minutes > 0}
        never = sum(end is None and bike in late_bikes for bike, end in finished.items())
        details["late"] = f"{late:,} finished late, {never:,} late and not finished"
        or_never = ""
    not_on_time = ""
    if late or never:
        not_on_time = f"{late + never:,} of {count(len(finished), 'bike')} came late{or_never}"
    parts = [
        f"Profit: {shown(sums.profit)}"
        + (f", {shown(sums.profit / weeks)} for each week of orders" if weeks > 1 else ""),
        _reason_by_reason(sums, shown, details)
        + (
            _paid_days(sums, wages_go_on_until(factory, run), run.ends_by_the_clock)
            if how_many_days > 1
            else ""
        )
        + (_who_was_lost(weeks) if sums.totals["lost customers"] else ""),
        _to_stop_losing_money(sums, shown, not_on_time),
    ]
    return parts, sums, shown


def _paid(sums: "bikefactory_core._Accounts") -> Fraction:
    """The days with wages and rent (D-067)."""
    return Fraction(*sums.paid_days)


def _reason_by_reason(
    sums: "bikefactory_core._Accounts", shown: _Shown, details: Mapping[Reason, str]
) -> str:
    def row(title: str, total: int, detail: str = "") -> list[str]:
        a_day, a_bike = shown(float(total / _paid(sums))), shown.for_one(total, sums.bikes)
        return [title, shown(total), a_day, a_bike, detail]

    def rows(reasons: Sequence[Reason]) -> list[list[str]]:
        return [row(_REASONS[why], sums.totals[why], details.get(why, "")) for why in reasons]

    only_if_any = (
        "express material",
        "material left",
        "lost customers",
        "conversion",
        "express part",
        "seasonal people",
        "mechanic who stays",
        "mechanic called in",
        "machine bought",
        "machine sold",
        "worth of a bought machine",
        "worth of a sold machine",
        "unfinished bikes",
        "hiring",
        "leaving",
    )
    by_choice = [why for why in BY_CHOICE if why not in only_if_any or sums.times[why]]
    lines = [
        *rows(["sale", *by_choice]),
        row("Left", sums.left),
        *rows(EVERY_DAY),
        row("Profit", sums.profit),
    ]
    return "What came in, and what went out:\n" + table(
        ["", "Together", "A day", "A bike", ""], lines, right=(1, 2, 3)
    )


def _paid_days(sums: "bikefactory_core._Accounts", until: str, by_the_clock: bool) -> str:
    number = f"{float(_paid(sums)):.1f}".removesuffix(".0")
    days = f"{number} day" if number == "1" else f"{number} days"
    text = f"Wages, rent and the rest are paid for {days}, {until}."
    if not by_the_clock:
        text += (
            " A day with new orders counts whole. After the last of them each minute counts that "
            "the factory is open, so being done earlier saves money."
        )
    return "\n" + textwrap.fill(text, 80)


def _who_was_lost(weeks: int) -> str:
    return "\n" + textwrap.fill(
        "Customers lost: after late bikes fewer customers order. This is what those would have "
        f"left who stay away after week {weeks}, the last one with orders, until the reputation is "
        "back at 100%. It counts on the last day. `bikefactory run` shows each week.",
        80,
    )


def _to_stop_losing_money(
    sums: "bikefactory_core._Accounts", shown: _Shown, not_on_time: str
) -> str:
    if not sums.bikes:
        return "Not one bike was finished, so nobody can say how many are needed to earn money."
    a_bike = shown.for_one(sums.left_if_on_time, sums.bikes)
    a_day = shown(float(-sums.every_day / _paid(sums)))
    if sums.bikes_needed is None:
        text = (
            f"More bikes would not help: even on time, one leaves {a_bike} on average, before "
            f"{a_day} a day for wages, rent and the rest."
        )
        return textwrap.fill(text, 80)
    text = (
        f"To stop losing money: {count(sums.bikes_needed, 'bike')} a day, all on time. Wages, "
        f"rent and the rest cost {a_day} a day, and a bike on time leaves {a_bike} for them. "
        f"Finished here: {float(sums.bikes / _paid(sums)):,.0f} a day."
    )
    if sums.profit < 0 <= sums.profit - sums.lateness_cost:
        text += (
            f" That was enough, but {not_on_time}, which cost {shown(-sums.lateness_cost)}. "
            "So it takes fewer late bikes, not more of them."
        )
    elif sums.profit < 0:
        # Never "more bikes help": this run can't say how many the factory can finish on time.
        text += (
            " That is not enough. More bikes only help if the factory can finish them on time too"
        )
        text += f": here {not_on_time}." if not_on_time else "."
    return textwrap.fill(text, 80)


def _day_by_day(sums: "bikefactory_core._Accounts", shown: _Shown, has_stock: bool) -> str:
    rows = [
        [number, day.bikes, *map(shown, (day.comes_in, day.goes_out, day.comes_in + day.goes_out))]
        for number, day in enumerate(sums.days, start=1)
    ]
    headers = ["Day", "Bikes", "Came in", "Went out", "Profit"]
    paid = (
        "Material is paid when it is bought. What is left counts on the last day"
        if has_stock
        else "A bike's materials are paid when it is begun, its price at the end"
    )
    return f"Day by day. {paid}:\n" + table(headers, rows, right=range(1, 5))


def model_by_model(factory: Factory, sums: "bikefactory_core._Accounts", shown: _Shown) -> str:
    names = list(factory.models)
    models = [(names[place], model) for place, model in sums.models]
    rows = [
        [
            name,
            model.bikes,
            *map(shown, (model.sales, model.own_costs, model.share, model.profit)),
            shown.for_one(model.profit, model.bikes),
        ]
        for name, model in sorted(models, key=lambda item: -item[1].profit)
    ]
    headers = ["Model", "Bikes", "Sales", "Own costs", "Its share", "Profit", "A bike"]
    return (
        "Each model, the most profitable first:\n"
        + table(headers, rows, right=range(1, 7))
        + "\nIts share: of what belongs to no order, like wages, rent and repair parts, by the\n"
        "base minutes of the orders."
    )


def paid_for(factory: Factory, days: Sequence[Day], run: Simulation, name: str) -> str:
    """What `bikefactory money --order` prints: every amount of an order or of one bike."""
    order, currency = called(name, days), money_of(factory).currency
    at = partial(clock, day_start=factory.opens, several_days=len(days) > 1)
    if never := never_came(order, run, at):
        return never
    amounts = [
        (entry.minute, _REASONS[entry.reason], entry.machine or "", entry.cents)
        for entry in run.entries() or []
        if entry.order in order.bikes
    ]
    amounts += [
        (event.minute, event.material, "warehouse", -event.amount)
        for event in run.log()
        if isinstance(event, UsedEvent) and event.order in order.bikes
    ]
    amounts.sort(key=lambda one: one[0])
    together = sum(cents for *_, cents in amounts)
    rows = [
        *(
            [at(minute), what, where, amount(cents, currency, 2)]
            for minute, what, where, cents in amounts
        ),
        ["", "Together", "", amount(together, currency, 2)],
    ]
    return f"{heading(order, at)}\n\n" + table(
        ["When", "What", "Machine", "Amount"], rows, right=[3]
    )
