"""The factory for the big training (E15-S10): the two example files that switch every new rule on,
and that whoever learns there gets every choice that it brings."""

from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

import pytest

from bikefactory import final
from bikefactory.factory import Factory, load_factory
from bikefactory.genetic import begin_evolution
from bikefactory.learning import begin
from bikefactory.rules import (
    ALL_FACTS,
    LATELY_FACTS,
    REPUTATION_FACTS,
    ExpertSettings,
    Network,
    Rule,
    Weights,
    expert_for,
    factory_fingerprint,
    load_expert,
    new_network,
)
from bikefactory.runs import Run, Runs
from bikefactory.simulator import ConversionEvent, Event

ROOT = Path(__file__).parents[1]
SMALL = load_factory(ROOT / "data/factory-with-everything.json")
MEGA = load_factory(ROOT / "data/mega-factory-with-everything.json")


@pytest.mark.parametrize("factory", [SMALL, MEGA], ids=["small", "mega"])
def test_the_file_with_everything_switches_on_every_rule_that_a_factory_can_have(
    factory: Factory,
) -> None:
    # A rule that is off is not written out. So a new rule that is missing here fails this test.
    left_out = set(Factory.model_fields) - factory.model_dump().keys()
    # Hiring is left out: no method asks for people yet, and the website can't show them yet (E24).
    # Surprises too: they only happen in long runs, and these files are for runs of 3 weeks.
    assert left_out <= {"planned_changes", "where_from", "hiring", "surprises"}
    # D-074: only the tables and benches can become each other.
    assert factory.conversions
    [family] = factory.conversions.families
    assert set(family) == {"Decals", "Drivetrain", "Assemble"}
    assert any(machine.is_large for machine in factory.machines) == (factory is MEGA)


# Each choice that came after the first two: a fact that says nothing but "this choice is asked", or
# one about the season, and what then happens in the factory or not.
CHOICES = {
    "buying: always 1": ["bought"],
    "a conversion: always 1": ["converting"],
    "sooner for money: always 1": ["express part", "called in", "stays"],
    "later: always 1": ["waits"],
    "repair later: always 1": ["a mechanic waits"],
    "season, for buying: how much more it brings than usual": ["bought"],
    "seasonal people: always 1": ["asked for"],
    "lesson: always 1": ["lesson"],
    "carts: always 1": ["may wait beside"],
    "goes in too: always 1": ["goes in too"],  # only the mega factory has large machines
}
# And the facts about a late bike and about this week's reputation (D-066), which only say something
# once bikes are late: after more than two weeks. Those about a job that are the same for every job
# can't change which one a weighted sum picks, only what a network picks.
SAME_FOR_EVERY_JOB = {
    "reputation lost",
    "bikes of this week that are late already",
    "bikes of this week that are still to finish in time",
}
LATE = dict.fromkeys(REPUTATION_FACTS, ["start"]) | {
    "reputation lost, for buying": ["bought"],
    "seasonal people: reputation lost": ["asked for"],
}


# All but what only a factory shows where what customers want moves slowly.
SEEN_HERE = [fact for fact in ALL_FACTS if fact not in LATELY_FACTS]


def of_a_genetic_algorithm(fact: str) -> Iterator[Rule]:
    """First one for whom every fact is worth nothing, then ones that care about this fact."""
    for value in (0.0, 5.0, -5.0):
        yield Weights(dict.fromkeys(ALL_FACTS, 0.0) | {fact: value})


def of_a_network(fact: str) -> Iterator[Rule]:
    """First a new one, then ones with one of the 16 numbers of this fact changed. The rows of the
    later facts are the last ones of a network, in the order of the facts."""
    # A score only goes down where the numbers of the next layer let it: with seed 1 they do.
    numbers = new_network(1, with_reputation=True).numbers
    yield Network(numbers)
    row = len(numbers) - 16 * (len(SEEN_HERE) - SEEN_HERE.index(fact))
    for place in range(row, row + 16):
        yield Network((*numbers[:place], 5.0, *numbers[place + 1 :]))


def happened(factory: Factory, log: Sequence[Event], what: str) -> list[Event]:
    if what == "a mechanic waits":
        return [e for e in log if e.what == "waits" and e.person in factory.mechanics]
    return [e for e in log if e.what == what]


def play(run: Run, rule: Rule) -> list[Event]:
    played = run.start()
    played.play(rule)
    return played.log()


@pytest.mark.parametrize("learner", [of_a_genetic_algorithm, of_a_network])
def test_each_new_choice_and_fact_is_one_that_whoever_learns_can_see_and_use(
    learner: Callable[[str], Iterator[Rule]],
) -> None:
    facts = CHOICES | LATE
    if learner is of_a_genetic_algorithm:
        facts = {fact: what for fact, what in facts.items() if fact not in SAME_FOR_EVERY_JOB}
    for fact, events in facts.items():
        # Tuning run 1 is a quiet season, so the season has something to say. Run 2 is a busy one,
        # where bikes are late.
        factory = MEGA if fact.startswith("goes in too") else SMALL
        number, days = (2, 20) if fact in LATE else (1, 2 if factory is MEGA else 5)
        run = Runs(factory, "tuning").run(number, days=days)
        rules = learner(fact)
        neutral = play(run, next(rules))
        unseen = set(events)
        for rule in rules:
            log = play(run, rule)
            unseen = {
                w for w in unseen if happened(factory, log, w) == happened(factory, neutral, w)
            }
            if not unseen:
                break
        assert not unseen, fact


@pytest.mark.parametrize("factory", [SMALL, MEGA], ids=["small", "mega"])
def test_a_training_there_begins_with_numbers_for_every_choice(factory: Factory) -> None:
    network = begin(factory, seed=1).now.numbers
    assert len(network) == len(new_network(1, with_reputation=True).numbers)
    assert len(begin_evolution(factory, 1).now.candidates[0]) == len(SEEN_HERE)


def test_the_expert_rule_there_gets_back_a_machine_that_it_lent_or_lends_none() -> None:
    """The published rule makes one of the two Decals machines work for another step, and leaves it
    there: when the other one breaks, no bike gets its decals. Where it is tuned, it may bring the
    machine back, or lend only from a step where two stay."""
    run = Runs(SMALL, "tuning").run(2, days=10)
    published = load_expert().rule
    assert isinstance(published, ExpertSettings)

    def lent(**switches: bool) -> list[tuple[str, str]]:
        log = play(run, published.model_copy(update=switches))
        converted = [e for e in log if isinstance(e, ConversionEvent) and e.what == "converting"]
        return [(e.conversion.machine, e.conversion.new_step) for e in converted]

    assert lent() == [("decals-1", "Drivetrain")]
    assert lent(takes_lent_machines_back=True) == [
        ("decals-1", "Drivetrain"),
        ("decals-1", "Decals"),
    ]
    assert lent(lends_only_if_two_stay=True) == []


# Long: it only matters before a training. A change to a factory asks for tuning again.
@pytest.mark.long
@pytest.mark.parametrize("factory", [SMALL, MEGA], ids=["small", "mega"])
def test_the_expert_rule_there_is_the_one_that_was_tuned_for_it(
    factory: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It is the opponent to beat (D-053), also in the comparison that judges the big training.
    After a change to such a factory: `bikefactory tune --factory <file> --save data/<settings>`."""
    expert = expert_for(factory)
    assert expert.made_for == factory_fingerprint(factory)
    monkeypatch.setattr(final, "compare", lambda *asked: None)  # who would play, without playing
    assert final.play_final(factory, final.Players((), (), ()), "tuning").expert == expert
