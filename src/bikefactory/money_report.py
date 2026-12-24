"""The text of `bikefactory show money`. The numbers come from the factory file and money.py."""

import textwrap
from pathlib import Path

from bikefactory.factory import Factory
from bikefactory.money import cents, money_of, wages_a_day
from bikefactory.text import amount, duration, table

# The names of the factory file, as a reader says them.
_TITLES = {
    "bikes": "Bikes",
    "rush_order_pays_percent_more": "Rush order",
    "late_order_costs_percent": "Late order",
    "paint_for_a_colour_change": "Colour change",
    "energy_for_a_machine_hour": "Energy",
    "repair_parts": "Repair parts",
    "hour_of_work_after_the_shift": "Work after the shift",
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
        "Materials": "as above, once work on the bike has begun",
        "Late order": f"{late.each_hour}% of its price for each opening hour, "
        f"{late.at_most}% at most",
        "Never finished": f"{late.at_most}% of its price, and it brings nothing",
        "Colour change": f"{shown(money.paint_for_a_colour_change)} of paint thrown away",
        "Energy": f"{shown(money.energy_for_a_machine_hour)} for each hour that a machine works",
        "Repair parts": f"{', '.join(parts)}: by the size of the breakdown" if parts else "none",
        "Work after the shift": f"{shown(money.hour_of_work_after_the_shift)} an hour, to end a "
        "job that was started in time",
    }

    wages, each_day = wages_a_day(factory), money.each_day
    others = {
        "Rent": each_day.rent,
        "Wear of the machines": each_day.wear_of_the_machines,
        "Insurance and office": each_day.insurance_and_office,
    }
    people = f"{len(factory.workers)} workers at {shown(money.wages_an_hour.worker)} an hour"
    if factory.mechanics:
        people += f", {len(factory.mechanics)} mechanics at {shown(money.wages_an_hour.mechanic)}"
    together = wages + sum(cents(cost) for cost in others.values())
    always = {
        "Wages": f"{amount(wages, money.currency)}: {people}",
        **{name: shown(cost) for name, cost in others.items()},
        "Together": amount(together, money.currency),
    }

    return "\n\n".join(
        [
            f"The money of {factory_file}, in {money.currency}, before tax.",
            "COMES IN, when a bike is finished:\n"
            + table(["Model", "Price", "Materials", "Left", "", "Work", "Left per hour"], bikes)
            + "\nLeft: the price without the materials. Work: base minutes, all steps together.\n"
            f"A rush order pays {money.rush_order_pays_percent_more}% more.",
            "GOES OUT, and depends on what is chosen:\n" + _lines(by_choice),
            "GOES OUT every day, whatever is chosen:\n" + _lines(always),
            "WHERE THE NUMBERS COME FROM\n"
            + _lines({_TITLES[name]: where for name, where in money.where_from.items()}),
        ]
    )


def _lines(said: dict[str, str]) -> str:
    return "\n".join(
        textwrap.fill(text, 80, initial_indent=name.ljust(_WIDEST), subsequent_indent=" " * _WIDEST)
        for name, text in said.items()
    )
