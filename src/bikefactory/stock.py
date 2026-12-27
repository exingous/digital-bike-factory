"""What the simulator has to know about each material (D-065). rust/src/stock.rs has the rules.

There, an amount of a material is what it costs at the normal price, in cents: a dear bike needs
more of it than a cheap one, and its materials together cost what the money of the factory says.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from functools import cached_property

import bikefactory_core

from bikefactory.factory import Factory, Material
from bikefactory.money import cents, money_of


@dataclass(frozen=True)
class Kind:
    """A material of the factory file, or one colour of it."""

    name: str  # "Tubes" or "Paint red"
    about: Material
    colour: str | None  # None: for bikes of all colours
    needs: Mapping[str, int]  # model -> what one bike needs, only of the models that need it
    used_on_a_usual_day: int

    @cached_property
    def place(self) -> tuple[int, int]:
        """So many cm³ hold such an amount."""
        return _cm3(self.about.m3_for_a_bike) * len(self.needs), sum(self.needs.values())

    @cached_property
    def m3_for_1(self) -> float:
        """The place that an amount of 1 takes."""
        cm3, amount = self.place
        return cm3 / amount / 1_000_000

    @property
    def m3_on_a_usual_day(self) -> float:
        return self.used_on_a_usual_day * self.m3_for_1


def kinds(factory: Factory) -> list[Kind]:
    """In the order of the factory file; the simulator knows a material by its place in here."""
    if factory.stock is None:
        return []
    colours = factory.new_orders.colours if factory.new_orders else ()
    needs = {model: _shared_out(factory, model) for model in factory.models}
    found = []
    for name, material in factory.stock.materials.items():
        of_it = {model: shares[name] for model, shares in needs.items() if name in shares}
        # Every model is ordered as often as the others, and every colour too: see runs.py.
        a_day = sum(of_it.values()) * factory.bikes_per_day / len(factory.models)
        if material.one_for_each_colour:
            a_day /= len(colours)
        for colour in colours if material.one_for_each_colour else (None,):
            full_name = name if colour is None else f"{name} {colour}"
            # At least one bike, however few are ordered: else it could never be built.
            a_day = max(a_day, *of_it.values())
            found.append(Kind(full_name, material, colour, of_it, round(a_day)))
    return found


def _shared_out(factory: Factory, model: str) -> dict[str, int]:
    """What the materials of one bike cost, for each of those that it needs. Rounded so that they
    add up to exactly the whole."""
    assert factory.stock is not None
    shares = {
        name: material.share_of_the_price
        for name, material in factory.stock.materials.items()
        if model in factory.models_that_need(material)
    }
    whole = cents(money_of(factory).bikes[model].materials)
    parts, given, so_far = {}, 0, 0
    for name, share in shares.items():
        so_far += share
        parts[name] = round(whole * so_far / sum(shares.values())) - given
        given += parts[name]
    return parts


def stock_for_rust(factory: Factory) -> "bikefactory_core._Stock | None":
    if factory.stock is None:
        return None
    colours = factory.new_orders.colours if factory.new_orders else ()
    return {
        "warehouse_cm3": _cm3(factory.stock.warehouse_m3),
        "express_percent_more": factory.stock.express_costs_percent_more,
        "materials": [
            {
                "step": factory.steps.index(kind.about.step),
                "colour": None if kind.colour is None else colours.index(kind.colour),
                "needs": [kind.needs.get(model, 0) for model in factory.models],
                "place": kind.place,
                "used_on_a_usual_day": kind.used_on_a_usual_day,
                "buy_for_days": kind.about.buy_for_days,
                "normal_days": kind.about.normal_days,
                "express_days": kind.about.express_days,
            }
            for kind in kinds(factory)
        ],
    }


def m3_when_full(factory: Factory) -> float:
    """The room for all that the simple rule buys. Each material is rounded up to whole cm³, as in
    Rust: with a little less, the last one could never be filled up."""
    cm3 = 0
    for kind in kinds(factory):
        its_cm3, amount = kind.place
        cm3 += math.ceil(
            Fraction(kind.used_on_a_usual_day * kind.about.buy_for_days * its_cm3, amount)
        )
    return cm3 / 1_000_000


def _cm3(m3: float) -> int:
    return round(m3 * 1_000_000)
