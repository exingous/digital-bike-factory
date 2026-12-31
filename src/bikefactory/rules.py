"""Who can run the factory (rust/src/rules.rs), with the files that hold what the expert rule, the
genetic algorithm and the neural network need."""

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal

import bikefactory_core
from pydantic import ConfigDict, Field, RootModel, model_validator

from bikefactory.factory import DataError, Factory, _load, _Record

RuleName = Literal[
    "oldest-first", "closest-deadline", "quickest-first", "expert", "genetic", "network"
]
# Relative to the repository root.
EXPERT_FILE = Path("data/expert-rule.json")
GENETIC_FILE = Path("data/genetic-algorithm.json")
NETWORK_FILE = Path("data/network.json")
COURSE_FILE = Path("data/network-training.json")  # how that network learned, to watch it again

_Marks = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class ExpertSettings(_Record):
    """How much each thing counts for the expert rule. rust/src/expert.rs explains each one."""

    work_takes_times: _Marks
    long_job_costs: _Marks
    hour_to_spare_costs: _Marks
    must_go_now_wins: _Marks
    too_late_costs: _Marks
    paint_change_minute_costs: _Marks
    speed_wins: _Marks
    next_area_full_costs: _Marks
    blocked_machine_wins: _Marks
    conversion_must_ease: _Marks  # whether a machine is converted (D-048)
    help_must_win_hours: _Marks  # whether a van or a mechanic from home is paid for (D-051)
    waits_times_the_colour_change: _Marks  # where people may wait on purpose
    # How much material it buys (D-065). None: the simple rule buys for it.
    days_to_spare: _Marks | None = None
    express_days_to_spare: _Marks | None = None
    # The switches: `tune` tries each of the first three with yes and with no, where the factory has
    # the choice.
    # Finished bikes may wait beside their machine, every day of the run (D-075).
    bikes_may_wait_beside: bool = False
    # About conversions. Not written out while off: the published settings stay as they are.
    lends_only_if_two_stay: bool = Field(default=False, exclude_if=lambda it: not it)
    takes_lent_machines_back: bool = Field(default=False, exclude_if=lambda it: not it)
    # About material, with stock. Not tuned: it only matters where the warehouse is tight.
    leaves_room_for_each_material: bool = Field(default=False, exclude_if=lambda it: not it)


_Weight = Annotated[float, Field(strict=True, allow_inf_nan=False)]

# What the AI sees of each kind of choice (D-029), the group of each fact by its name. The only list
# of them is in rust/src/facts.rs. 0: of a job and of a repair. Then one for each kind of choice.
_OF_KIND: tuple[Mapping[str, str], ...] = tuple(
    {name: group for name, group, *_ in bikefactory_core.facts_of(kind)}
    for kind in range(bikefactory_core.KINDS_OF_CHOICES + 1)
)
FACTS = _OF_KIND[0]
MORE_FACTS = _OF_KIND[1]  # of a new order and of a conversion (D-048)
SOONER_FACTS = _OF_KIND[2]  # of a van, or a mechanic who comes from home or stays (D-051)
STOCK_FACTS = _OF_KIND[3]  # of the material that a job needs, and of what to buy (D-065)
LARGE_FACTS = _OF_KIND[4]  # of large machines (D-063)
WAITING_FACTS = _OF_KIND[5]  # of a job or a repair that could also start later
SEASON_FACTS = _OF_KIND[6]  # of orders that go up and down (D-072)
SEASONAL_FACTS = _OF_KIND[7]  # of a week for which seasonal people can be asked (D-073)
LESSON_FACTS = _OF_KIND[8]  # of somebody who could learn along with a job (D-069)
CART_FACTS = _OF_KIND[9]  # of whether bikes may wait beside their machine (D-075)
REPUTATION_FACTS = _OF_KIND[10]  # of the week, where late bikes cost reputation (D-066)
LATELY_FACTS = _OF_KIND[11]  # of what came lately, where customers' wishes move slowly (D-080)
# In the order in which Rust wants their weights.
ALL_FACTS: Mapping[str, str] = {
    name: group for of_kind in _OF_KIND for name, group in of_kind.items()
}


def facts_in(factory: Factory) -> Mapping[str, str]:
    """What the AI sees in this factory. Each of these groups comes with all those before it, also
    where there is nothing to see for one of them: then its facts say 0."""
    kinds = bikefactory_core.kinds_of_choices(factory.model_dump(mode="json"))
    return {name: group for of_kind in _OF_KIND[: kinds + 1] for name, group in of_kind.items()}


_FACTS_HAVE_CHANGED = "The facts have changed since the training, so train again"
_OTHER_FACTS = f"{_FACTS_HAVE_CHANGED}: `bikefactory train genetic`"


class Weights(RootModel[Mapping[str, _Weight]]):
    """How much each fact counts for whoever chooses by their sum: above 0, more of it is better.
    rust/src/weighted_sum.rs does the sum. Without `MORE_FACTS` no machine is
    converted. Without `SOONER_FACTS` nobody pays for a machine to work again sooner. Without
    `STOCK_FACTS` the simple rule buys. Without `LARGE_FACTS` every large machine is filled up.
    Without `WAITING_FACTS` nobody waits on purpose. Without `SEASON_FACTS` it doesn't see the
    season. Without `SEASONAL_FACTS` all seasonal people come. Without `LESSON_FACTS` nobody
    teaches anybody. Without `CART_FACTS` no bike waits beside its machine. Without
    `REPUTATION_FACTS` it doesn't see how this week stands. Without `LATELY_FACTS` it doesn't see
    what was ordered lately."""

    model_config = ConfigDict(frozen=True)

    @model_validator(mode="after")
    def _one_for_each_fact(self) -> "Weights":
        if not bikefactory_core.are_all_the_facts(list(self.root)):
            odd = self.root.keys() ^ FACTS.keys()  # `^`: what is only in one of the two
            raise ValueError(f"missing or unknown: {', '.join(sorted(odd))}. {_OTHER_FACTS}")
        return self

    def in_order(self) -> list[float]:
        """As Rust wants them: only the numbers, in the order of its list."""
        return [self.root[name] for name in ALL_FACTS if name in self.root]


@dataclass(frozen=True)
class Network:
    """The numbers of the neural network. rust/src/network.rs explains them, runs it, and refuses
    numbers that it can't count with."""

    numbers: Sequence[float]


def new_network(
    seed: int,
    with_more: bool = False,
    with_sooner: bool = False,
    with_stock: bool = False,
    with_large: bool = False,
    with_waiting: bool = False,
    with_season: bool = False,
    with_seasonal: bool = False,
    with_lessons: bool = False,
    with_carts: bool = False,
    with_reputation: bool = False,
    with_lately: bool = False,
) -> Network:
    """Random numbers: it has learned nothing. `with_more`: for a factory that has more choices.
    `with_sooner`: for one with express parts, or with mechanics who are called in or stay.
    `with_stock`: for one that has to buy its material. `with_large`: for one that has large
    machines. `with_waiting`: for one where people may wait on purpose. `with_season`: for one where
    orders go up and down. `with_seasonal`: for one with seasonal people. `with_lessons`: for one
    where people can teach each other. `with_carts`: for one where somebody says each morning
    whether bikes may wait beside their machine. `with_reputation`: for one where late bikes cost
    reputation. `with_lately`: for one where what customers want moves slowly."""
    first = with_more, with_sooner, with_stock, with_large
    then = with_waiting, with_season, with_seasonal, with_lessons, with_carts, with_reputation
    has = *first, *then, with_lately
    kinds = max((kind for kind, yes in enumerate(has, start=1) if yes), default=0)
    return Network(tuple(bikefactory_core.new_network(seed, kinds)))


# Who chooses: the name of a rule without settings, or what the others need.
Rule = (
    Literal["oldest-first", "closest-deadline", "quickest-first"]
    | ExpertSettings
    | Weights
    | Network
)


def rule_for_rust(rule: Rule) -> "bikefactory_core._Rule":
    match rule:
        case str():
            return rule
        case Weights():
            return rule.in_order()
        case Network():
            return {"numbers": rule.numbers}
        case _:
            return rule.model_dump()


# Who can do what is said in rust/src/who_can.rs. Here are only the questions, and the words.


def learned_from_few(rule: Rule) -> bool:
    """Whether it learned before the orders were as they are now (D-061), and when only a few
    conversions were offered. It still gets only those (rust/src/published.rs)."""
    return bikefactory_core.learned_from_few(rule_for_rust(rule))


def can_choose(rule: Rule, facts: str) -> bool:
    """Whether it has an answer of its own to the questions about these facts: "conversion",
    "sooner for money", "buying", "goes in too", "job later", "repair later", "seasonal people",
    "lessons" or "carts"."""
    return bikefactory_core.can_choose(rule_for_rust(rule), facts)


def what_it_cant_choose(rule: Rule, factory: Factory) -> str:
    """For `bikefactory run` and the website, in a sentence or two. Empty for whoever takes every
    choice of this factory."""
    text = []
    if learned_from_few(rule):
        text.append(
            "It has not learned with these orders: in its training an order was one or two bikes, "
            "due within hours. And a machine could only be converted where the expert rule finds "
            "that sensible, so it still only gets to choose among those conversions."
        )
    left = bikefactory_core.choices_left_out(factory.model_dump(mode="json"), rule_for_rust(rule))
    never = {
        "conversion": "convert a machine",
        "sooner for money": "pay to have a machine back sooner",
        "job later": "let people wait on purpose",
        "lessons": "let anybody learn along",
        "carts": "let finished bikes wait beside their machine",
    }
    cant = [what for choice, what in never.items() if choice in left]
    if cant:
        why = "It never learned to" if isinstance(rule, Weights | Network) else "It has no rule to"
        text.append(f"{why} {' or to '.join(cant)}, so it never does.")
    if "seasonal people" in left:
        text.append("It never learned how many seasonal people to ask for, so they all come.")
    if "buying" in left:
        text.append(
            "It never learned to buy material or to see how much is left, so the simple rule buys "
            "for it."
            if isinstance(rule, Weights | Network)
            else "It has no rule of its own to buy material, so the simple rule buys for it."
        )
    if "goes in too" in left:
        text.append(
            "It never learned with large machines. It sees that more bikes win more points there, "
            "but not how many people come or how full the machine is. So it always fills it up, "
            "with the bikes that it would start first."
        )
    return " ".join(text)


def when_it_waits(rule: Rule, factory: Factory) -> str:
    """For `bikefactory run` and the website, in a sentence. Empty if it never does here, or if it
    learned when to and nobody wrote it down."""
    if not (factory.people_may_wait and isinstance(rule, ExpertSettings)):
        return ""
    return (
        "It waits instead of changing the colour of a machine, if another one that has the right "
        f"colour already should be free within {rule.waits_times_the_colour_change:g} times the "
        "minutes that the change takes."
    )


@dataclass(frozen=True)
class About:
    title: str
    jobs: str
    repairs: str = "the shortest repair first"


ABOUT: Mapping[RuleName, About] = {
    "oldest-first": About("oldest first", "the bike that arrived first"),
    "closest-deadline": About("closest deadline first", "the bike due first"),
    "quickest-first": About("quickest first", "the bike whose next step is the shortest"),
    "expert": About(
        "expert rule",
        "points, urgency, speed, colour and room weighed",
        "where most machines are blocked first, then the shortest repair",
    ),
    "genetic": About(
        "genetic algorithm",
        "facts weighed (`bikefactory show genetic`)",
        "facts weighed",
    ),
    "network": About(
        "neural network",
        "every possible job compared with all the others",
        "the same network",
    ),
}


@dataclass(frozen=True)
class Method:
    """Who chooses, with what is needed to know it again later: `bikefactory compare` prints the
    name and writes the rest in its results file."""

    name: str
    rule: Rule
    settings: str = ""  # in full, or a fingerprint when there are too many to read
    seed: str | int = ""  # of the training or tuning; most rules have none
    made_for: str | None = None  # fingerprint of the factory of that training or tuning
    has_learned: bool = True  # False for a new network. The simple rules have nothing to learn.

    def is_made_for(self, factory: Factory) -> bool:
        """False if it learned in another factory: it still plays, but maybe badly. Rules that
        learned nothing suit any factory."""
        return self.made_for is None or self.made_for == factory_fingerprint(factory)


def settings_of(rule: Rule) -> str:
    """What tells it from others of its kind: in full, or a fingerprint of many numbers."""
    match rule:
        case Network():
            return f"numbers with fingerprint {_fingerprint(json.dumps(rule.numbers))}"
        case Weights():
            return f"weights with fingerprint {_fingerprint(json.dumps(rule.in_order()))}"
        case ExpertSettings():
            return ", ".join(f"{name}={value}" for name, value in rule.model_dump().items())
        case _:
            return ""


def trained_method(name: str, rule: Rule, seed: int, factory: Factory) -> Method:
    """Someone who was just trained in this factory."""
    return Method(name, rule, settings_of(rule), seed, made_for=factory_fingerprint(factory))


def _fingerprint(content: str) -> str:
    """Short, and different as soon as anything in the content is."""
    return hashlib.sha256(content.encode()).hexdigest()[:12]


def factory_fingerprint(factory: Factory) -> str:
    """Of all in it that can change a choice (rust/src/fingerprint.rs)."""
    return bikefactory_core.factory_fingerprint(factory.model_dump(mode="json"))


FINGERPRINTS = "factory_fingerprint", "facts_fingerprint"  # in each file of something trained


def learned_in(factory: Factory, trained: Mapping[str, str | int | float]) -> bool:
    """Whether it is still the same factory, and the program shows it the same as then."""
    same = trained.get("factory_fingerprint") == factory_fingerprint(factory)
    return same and _knows_todays_facts(trained)


def _knows_todays_facts(trained: Mapping[str, str | int | float]) -> bool:
    return bikefactory_core.are_todays_facts(str(trained.get("facts_fingerprint")))


class _ExpertFile(_Record):
    tuned: Mapping[str, str | int]  # how, for the reader
    buying_tuned: Mapping[str, str | int] = {}  # the same, if that was done on its own
    settings: ExpertSettings


class _GeneticFile(_Record):
    trained: Mapping[str, str | int]  # how, for the reader
    weights: Weights


class _NetworkFile(_Record):
    trained: Mapping[str, str | int]  # how, for the reader
    numbers: tuple[_Weight, ...]

    @model_validator(mode="before")
    @classmethod
    def _for_todays_facts(cls, file: Any) -> Any:
        """First of all: an old file can also have other mistakes, which would only confuse."""
        how = file.get("trained") if isinstance(file, dict) else None
        if isinstance(how, dict) and not _knows_todays_facts(how):
            raise ValueError(
                f"made for other facts. {_FACTS_HAVE_CHANGED}: `bikefactory train network`"
            )
        return file


def load_expert(path: Path = EXPERT_FILE) -> Method:
    """The expert rule with the settings that `bikefactory tune` wrote."""
    file = _load(path, _ExpertFile, DataError)
    how = file.tuned
    made_for = str(how.get("factory_fingerprint", "unknown"))
    settings = settings_of(file.settings)
    return Method(ABOUT["expert"].title, file.settings, settings, how.get("seed", ""), made_for)


def save_expert(
    settings: ExpertSettings, path: Path, factory: Factory, tuned: Mapping[str, str | int]
) -> None:
    how = {**tuned, "factory_fingerprint": factory_fingerprint(factory)}
    _save(path, {"tuned": how, "settings": settings.model_dump()})


def save_expert_buying(
    settings: ExpertSettings, path: Path, tuned: Mapping[str, str | int]
) -> None:
    """In a file that is there already: how its other settings were tuned stays."""
    file = _load(path, _ExpertFile, DataError)
    new = file.model_copy(update={"buying_tuned": tuned, "settings": settings})
    _save(path, new.model_dump())


def load_genetic(path: Path = GENETIC_FILE) -> Method:
    """The sum of facts with the weights that `bikefactory train genetic` wrote."""
    file = _load(path, _GeneticFile, DataError)
    how = file.trained
    if not _knows_todays_facts(how):
        raise DataError(f"{path}: another scale or limit. {_OTHER_FACTS}")
    made_for = str(how.get("factory_fingerprint", "unknown"))
    settings = settings_of(file.weights)
    return Method(ABOUT["genetic"].title, file.weights, settings, how.get("seed", ""), made_for)


def save_genetic(
    weights: Weights, path: Path, factory: Factory, trained: Mapping[str, str | int]
) -> None:
    how = _with_fingerprints(trained, factory)
    _save(path, {"trained": how, "weights": weights.model_dump()})


def load_network(path: Path = NETWORK_FILE) -> Method:
    """The network that `bikefactory train network` wrote."""
    return load_network_and_note(path)[0]


def load_network_and_note(path: Path) -> tuple[Method, Mapping[str, str | int]]:
    """Also how it was trained. Both come from one reading, so they belong together."""
    file = _load(path, _NetworkFile, DataError)
    how = file.trained
    try:  # Rust knows how many numbers it needs, and which are too large to count with
        bikefactory_core.network_scores(file.numbers, False, [])
    except ValueError as error:
        raise DataError(f"{path}: {error}") from error
    made_for = str(how.get("factory_fingerprint", "unknown"))
    network = Network(file.numbers)
    settings = settings_of(network)
    return Method(ABOUT["network"].title, network, settings, how.get("seed", ""), made_for), how


def save_network(
    network: Network, path: Path, factory: Factory, trained: Mapping[str, str | int | float]
) -> None:
    how = _with_fingerprints(trained, factory)
    _save(path, {"trained": how, "numbers": network.numbers})


def _with_fingerprints(
    trained: Mapping[str, str | int | float], factory: Factory
) -> Mapping[str, str | int | float]:
    return {
        **trained,
        "factory_fingerprint": factory_fingerprint(factory),
        "facts_fingerprint": bikefactory_core.facts_fingerprint(factory.model_dump(mode="json")),
    }


def _save(path: Path, content: Mapping[str, object]) -> None:
    text = json.dumps(content, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def expert_for(factory: Factory) -> Method:
    """The expert rule as tuned for this factory: see `_made_for`."""
    return _made_for(factory, EXPERT_FILE, load_expert)


def _made_for(factory: Factory, usual: Path, load: Callable[[Path], Method]) -> Method:
    """The one that was made for exactly this factory, if a file beside `usual` has it, like
    data/network-factory-with-everything.json. Else the usual one, and whoever uses it says so."""
    fingerprint = factory_fingerprint(factory)
    for path in sorted(usual.parent.glob(f"{usual.stem}-*.json")):
        if path.name.startswith(COURSE_FILE.stem):  # how one learned: no network to play with
            continue
        method = load(path)
        if method.made_for == fingerprint:
            return method
    return load(usual)


def method_called(name: RuleName, factory: Factory | None = None) -> Method:
    """`factory`: the one that it will play, for who was tuned for it or learned in it."""
    if name == "expert":
        return load_expert() if factory is None else expert_for(factory)
    if name == "genetic":
        return load_genetic() if factory is None else _made_for(factory, GENETIC_FILE, load_genetic)
    if name == "network":
        if NETWORK_FILE.exists():
            return (
                load_network()
                if factory is None
                else _made_for(factory, NETWORK_FILE, load_network)
            )
        return Method(ABOUT[name].title, new_network(seed=1), seed=1, has_learned=False)
    return Method(ABOUT[name].title, name)
