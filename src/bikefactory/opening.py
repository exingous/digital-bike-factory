"""Opens a factory in an empty hall and says what it opened (D-078). What goes where, what it costs
and who knows what is decided in rust/src/open.rs: this only asks and lays out the text."""

from collections import Counter
from pathlib import Path
from typing import Any

import bikefactory_core

from bikefactory.factory import DataError, Factory, load_factory, read_factory_file
from bikefactory.text import amount, count, table


def open_hall(
    data_file: Path, size: tuple[int, int], money: float, bikes_per_day: int
) -> tuple[Factory, dict[str, Any], str]:
    """The factory, its whole file, and what to say about it. Everything else than what is asked for
    here (bikes, prices, breakdowns) is as in `data_file`."""
    load_factory(data_file)  # a wrong file is explained, with its name
    data = read_factory_file(data_file)
    try:
        machines, people = bikefactory_core.reckon_factory(data, bikes_per_day)
        file, cost, wages, left = bikefactory_core.open_factory(
            data, size, money, bikes_per_day, machines, people
        )
    except ValueError as why:
        raise DataError(str(why)) from why
    factory = Factory.model_validate(file)
    return factory, file, _said(file, size, money, machines, cost, wages, left)


def _said(
    file: dict[str, Any],
    size: tuple[int, int],
    money: float,
    machines: list[tuple[str, int]],
    cost: int,
    wages: int,
    left: int,
) -> str:
    currency = file["money"]["currency"]
    each_day = file["money"]["each_day"]
    metres = file["map"]["metres_per_square"]
    wide, long = (side // metres * metres for side in size)  # whole squares only
    offers = {offer["id"]: offer for offer in file["machines_to_buy"]}
    shifts = len(file["shifts"])
    know = Counter(step for worker in file["workers"].values() for step in worker["speed"])
    rows = [
        # The same in every shift: the reckoning asks for as many in each.
        [offers[name]["step"], name, number, know[offers[name]["step"]] // shifts]
        for name, number in machines
    ]

    def dollars(cents: float) -> str:
        return amount(cents, currency, 0)

    return "\n\n".join(
        [
            f"A hall of {wide} x {long} m and {dollars(money * 100)}, for "
            f"{file['bikes_per_day']:,} bikes a day.",
            table(["Step", "Machine", "Machines", "Know it, in a shift"], rows, right={2, 3}),
            f"{count(sum(number for _, number in machines), 'machine')}, "
            f"{count(len(file['workers']), 'worker')} in {count(shifts, 'shift')} and "
            f"{count(len(file['mechanics']), 'mechanic')}. Every worker knows 3 steps.",
            f"The machines cost {dollars(cost)}. {dollars(left)} is left: the wages of the first "
            f"4 weeks are {dollars(wages)}, and the rest is for later wages, material and rent.\n"
            f"A day costs {dollars(each_day['rent'] * 100)} of rent, "
            f"{dollars(each_day['wear_of_the_machines'] * 100)} of wear of the machines and "
            f"{dollars(each_day['insurance_and_office'] * 100)} of insurance and office.",
        ]
    )
