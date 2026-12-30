"""What everybody plays for: the profit of a week (D-046). The points and the bikes on time are only
shown beside it. If they play for something else one day, it changes here."""

from typing import Any, Protocol

import bikefactory_core

from bikefactory.factory import DataError, Factory
from bikefactory.money import money_of
from bikefactory.text import amount


class _Played(Protocol):
    @property
    def profit(self) -> float | None: ...


def aim(week: _Played) -> float:
    """What a training raises, of anybody who played a week, or of an average week. Which of its
    numbers that is, Rust says (rust/src/training.rs)."""
    worth: float | None = getattr(week, bikefactory_core.AIM)
    if worth is None:
        raise DataError(bikefactory_core.NO_AIM)
    return worth


def in_words(profit: float, factory: Factory) -> str:
    """ "$1,234", for the terminal."""
    return amount(profit * 100, money_of(factory).currency, 0)


def aim_for_page(factory: Factory) -> dict[str, str]:
    return {"name": bikefactory_core.AIM, "currency": money_of(factory).currency}


def refuse_what_played_for_points(training: Any) -> None:
    """For the file of a training, before it is read: one sentence instead of two mistakes for each
    generation."""
    generations = training.get("generations") if isinstance(training, dict) else None
    if generations and isinstance(generations[0], dict) and "profit" not in generations[0]:
        raise ValueError(
            "this training is from an earlier version of the program, when everybody played for "
            "points. It can't be shown or continued: move the file away and train again, or give "
            "another file with --training FILE"
        )
