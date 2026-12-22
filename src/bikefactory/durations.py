"""Who can do what and how long it takes (D-009, D-010). The only place speed is applied."""

import math
from collections.abc import Iterable
from fractions import Fraction

from bikefactory.factory import Factory


class DurationError(ValueError):
    """An unknown model, step or worker, or a worker without the skill for a step."""


def _check_known(kind: str, name: str, known: Iterable[str]) -> None:
    if name not in known:
        raise DurationError(f"unknown {kind} '{name}'")


def effective_duration(
    factory: Factory, model: str, step: str, worker: str, quantity: int = 1
) -> int:
    """Whole minutes for `worker` to do `step` on `quantity` bikes of `model`.

    The time for one bike is ceil(base / speed) (D-009), then multiplied by the
    quantity (D-010): round first, then multiply.
    """
    _check_known("model", model, factory.models)
    _check_known("step", step, factory.steps)
    _check_known("worker", worker, factory.workers)
    if step not in factory.workers[worker]:
        raise DurationError(f"worker '{worker}' cannot do step '{step}'")
    # The speed's decimal text, not its binary float: 21 / 0.7 must be 30, not 30.000...04.
    speed = Fraction(str(factory.workers[worker][step]))
    return quantity * math.ceil(factory.models[model][step] / speed)


def eligible_workers(factory: Factory, step: str) -> tuple[str, ...]:
    """The workers who can do `step`, in file order."""
    _check_known("step", step, factory.steps)
    return tuple(name for name, skills in factory.workers.items() if step in skills)
