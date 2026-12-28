"""What the simulator has to know about each material (D-065). rust/src/needs.rs works out how much
a bike needs, and rust/src/stock.rs has the rules.

There, an amount of a material is what it costs at the normal price, in cents: a dear bike needs
more of it than a cheap one, and its materials together cost what the money of the factory says.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property

import bikefactory_core

from bikefactory.factory import Factory, Material


@dataclass(frozen=True)
class Kind:
    """A material of the factory file, or one colour of it."""

    name: str  # "Tubes" or "Paint red"
    about: Material
    colour: str | None  # None: for bikes of all colours
    needs: Mapping[str, int]  # model -> what one bike needs, only of the models that need it
    place: tuple[int, int]  # so many cm³ hold such an amount
    used_on_a_usual_day: int

    @cached_property
    def m3_for_1(self) -> float:
        """The place that an amount of 1 takes."""
        cm3, amount = self.place
        return cm3 / amount / 1_000_000

    @property
    def m3_on_a_usual_day(self) -> float:
        return self.used_on_a_usual_day * self.m3_for_1


ABOUT_MATERIAL = {"steps", "models", "bikes_per_day", "new_orders", "money", "stock"}


def kinds(factory: Factory) -> list[Kind]:
    """In the order of the factory file; the simulator knows a material by its place in here."""
    if factory.stock is None:
        return []
    materials = list(factory.stock.materials.items())
    colours = factory.new_orders.colours if factory.new_orders else ()
    found = []
    asked = factory.model_dump(mode="json", include=ABOUT_MATERIAL)
    for place_in_file, colour, needs, place, a_day in bikefactory_core.materials(asked):
        name, material = materials[place_in_file]
        of_it = {model: need for model, need in zip(factory.models, needs, strict=True) if need}
        its_colour = None if colour is None else colours[colour]
        full_name = name if its_colour is None else f"{name} {its_colour}"
        found.append(Kind(full_name, material, its_colour, of_it, place, a_day))
    return found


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


def _cm3(m3: float) -> int:
    return round(m3 * 1_000_000)
