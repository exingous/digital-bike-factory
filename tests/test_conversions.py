"""Machines that a mechanic turns into one for another step (D-048), worked out by hand. The random
days of test_simulated_day.py check when somebody is asked, and about which ones."""

import json
from collections.abc import Mapping, Sequence

from test_rules import EXPERT, YES, network

from bikefactory.factory import Factory
from bikefactory.money_report import earned
from bikefactory.orders import Day, bikes_in_a_row
from bikefactory.report import summary
from bikefactory.rules import FACTS, MORE_FACTS, Rule, Weights
from bikefactory.simulator import Breakdown, Conversion, ConversionEvent, Simulation

KIDS, CARGO = {"model": "Kids"}, {"model": "Cargo"}  # an hour to assemble; 100 minutes to cut


def workshop(factory: Factory, **changes: object) -> Factory:
    """Two saws and one table to assemble, which can become each other in an hour, for $20. Ana does
    all the jobs and Max all the repairs, both from 08:00 to 16:00."""
    tiny = json.loads(factory.model_dump_json())
    machines = {"cut-1": "Cut", "cut-2": "Cut", "assemble": "Assemble"}
    machines |= {step: step for step in ("Weld", "Paint")}
    minutes = {"City": {"Cut": 10, "Assemble": 60}, "Kids": {"Assemble": 60}, "Cargo": {"Cut": 100}}
    repairs = {"average_per_day": 1, "hands_on_minutes": {"shortest": 30, "longest": 30}}
    money = {
        "bikes": {model: {"price": 200, "materials": 140} for model in minutes},
        "repair_parts": {"small": 5, "large": 80},
    }
    data = tiny | {
        "map": None,
        "conversions": {
            "allowed": True,
            "families": [["Cut", "Assemble"]],
            "minutes": 60,
            "missed_after_hours": 12,
        },
        "machines": [{"id": id, "step": step} for id, step in machines.items()],
        "models": {model: {"minutes": steps} for model, steps in minutes.items()},
        "workers": {"Ana": {"shift": "Day", "speed": dict.fromkeys(tiny["steps"], 1.0)}},
        "mechanics": {"Max": {"shift": "Day"}},
        "breakdowns": {"small": repairs, "large": repairs},
        "money": tiny["money"] | money,
    }
    return Factory.model_validate(data | changes)


def played(
    factory: Factory, rule: Rule, *waiting: Mapping[str, object], also: Sequence[Breakdown] = ()
) -> tuple[Simulation, str]:
    """Ana cuts a City bike until 08:10 and assembles it. At 09:00, with 10 minutes to go, the only
    table for it breaks, and the part comes in 20 hours. The other orders have come at 08:30."""
    city: dict[str, object] = {"id": "O1", "model": "City", "quantity": 1, "deadline": 900}
    others = [
        {**city, "release": 30, **order, "id": f"O{n}"} for n, order in enumerate(waiting, start=2)
    ]
    data = {"id": "d", "source": "test", "orders": [city, *others]}
    day = Day.model_validate(data, context={"factory": factory})
    exactly = {bike.id: dict.fromkeys(factory.steps, 100) for bike in bikes_in_a_row([day])}
    broken = Breakdown(60, "assemble", "large", 30, wait_for_part_minutes=20 * 60 + 480)
    run = Simulation(factory, day, exactly, [broken, *also])
    run.play(rule)
    text = summary(factory, [day], run) + "\n" + earned(factory, [day], run)
    return run, "\n".join(" ".join(line.split()) for line in text.splitlines())


def conversions(run: Simulation) -> list[tuple[int, str, str]]:
    return [
        (event.minute, event.what, event.conversion.machine)
        for event in run.log()
        if isinstance(event, ConversionEvent)
    ]


def test_a_mechanic_turns_a_free_machine_into_one_for_the_step_that_misses_one(
    factory: Factory,
) -> None:
    run, shown = played(workshop(factory), EXPERT, KIDS, KIDS)

    began = next(event for event in run.log() if isinstance(event, ConversionEvent))
    assert began.conversion == Conversion("cut-1", "Max", old_step="Cut", new_step="Assemble")
    assert conversions(run) == [(60, "converting", "cut-1"), (120, "converted", "cut-1")]
    # The saw stands still until 10:00. Then Ana ends the City bike on it, and assembles the others.
    assert run.finished() == {"O1": 130, "O2": 190, "O3": 250}
    assert "Converted machines: 1." in shown
    assert "\ncut-1 Cut Assemble 09:00 10:00\n" in shown
    assert "\nConverted machines -$20.00 -$20.00 -$6.67 1 conversion\n" in shown
    # Of the 8 hours with somebody there, the old table worked for 50 minutes and was broken for
    # 420. The new one worked for 130 of its 360. Together: 180 and 420 of 840 minutes.
    assert "\nAssemble 1 21% 50% 29%\n" in shown
    assert "\nCut 2 2% 0% 98%\n" in shown  # 10 of 60 + 480 minutes


def test_a_machine_that_breaks_during_its_conversion_stays_what_it_was(factory: Factory) -> None:
    # At 09:30. Max repairs it until 10:00 and begins again: another hour, and another $20.
    breaks = Breakdown(90, "cut-1", "small", 30)
    run, shown = played(workshop(factory), EXPERT, KIDS, KIDS, also=[breaks])

    assert conversions(run) == [
        (60, "converting", "cut-1"),
        (90, "not converted", "cut-1"),
        (120, "converting", "cut-1"),
        (180, "converted", "cut-1"),
    ]
    assert run.finished() == {"O1": 190, "O2": 250, "O3": 310}
    assert "\ncut-1 Cut Assemble 09:00 never: it broke\n" in shown
    assert "\ncut-1 Cut Assemble 10:00 11:00\n" in shown
    assert "\nConverted machines -$40.00 -$40.00 -$13.33 2 conversions\n" in shown


def test_who_chooses_can_also_leave_all_machines_as_they_are(factory: Factory) -> None:
    converting = workshop(factory)

    def converts(rule: Rule, *waiting: Mapping[str, object], factory: Factory = converting) -> bool:
        return bool(conversions(played(factory, rule, *waiting)[0]))

    # 130 minutes wait to be assembled. Without a table they count against a quarter of one: 240 of
    # the 960 minutes of a day, so the step is 130 / 240 = 0.54 busy. With a saw that is ready in an
    # hour it is 130 / 900 = 0.14. That is 0.397 less.
    def expert(enough: float) -> Rule:
        return EXPERT.model_copy(update={"conversion_must_ease": enough})

    assert converts(expert(0.39), KIDS, KIDS)
    assert not converts(expert(0.40), KIDS, KIDS)
    # With 300 minutes to cut, the other saw is 300 / 960 = 0.31 busy: that is only 0.229 less.
    assert converts(expert(0.22), KIDS, KIDS, CARGO, CARGO, CARGO)
    assert not converts(expert(0.23), KIDS, KIDS, CARGO, CARGO, CARGO)

    # The genetic algorithm converts if its sum is above 0, a network if it is above `YES`. They see
    # a quarter of how busy a step is: 0.54 / 4 = 0.1354.
    busy, always = "how busy the new step is for a day", "a conversion: always 1"
    nothing = dict.fromkeys((*FACTS, *MORE_FACTS), 0.0)
    for start, enough in (-0.135, True), (-0.136, False):
        weights = Weights(nothing | {busy: 1.0, always: start})
        trained = network(
            {(busy, 0): 1, (always, 0): start + YES, ("own 0", 0): 1, ("last", 0): 1}, more=True
        )
        assert converts(weights, KIDS, KIDS) == converts(trained, KIDS, KIDS) == enough
    # Nobody else ever does, and neither does one that learned where it can't be done.
    learned_without = Weights(dict.fromkeys(FACTS, 1.0))
    others: list[Rule] = ["oldest-first", "closest-deadline", "quickest-first", learned_without]
    for rule in (*others, network({})):
        assert not converts(rule, KIDS, KIDS)
    # Nor the expert, where it is not allowed.
    assert converting.conversions
    forbidden = converting.conversions.model_copy(update={"allowed": False})
    not_here = converting.model_copy(update={"conversions": forbidden})
    assert not converts(expert(0), KIDS, KIDS, factory=not_here)


def test_every_possible_one_is_offered_and_the_expert_rule_picks_the_sensible_ones(
    factory: Factory,
) -> None:
    here = workshop(factory)
    # At 08:00 nothing is broken. Still both machines can become one for the other step, and then no
    # table is left. Whether that is wise is not for the game to say.
    nothing_yet = Simulation(here, Day(id="d", seed=0, orders=()), {}, [])
    offered = [(one.machine, one.new_step) for one in nothing_yet.conversions()]
    assert offered == [("cut-1", "Assemble"), ("assemble", "Cut")]

    def begins(rule: Rule, wait: int = 20, *also: Breakdown) -> list[tuple[int, str]]:
        """The table breaks at 09:00, and its part comes in so many opening hours."""
        kids = [{"id": id, **KIDS, "quantity": 2, "deadline": 900} for id in ("O1", "O2", "O3")]
        data = {"id": "d", "source": "test", "orders": kids}
        day = Day.model_validate(data, context={"factory": here})
        days = [day, *[Day(id="d", seed=0, orders=())] * 2]
        exactly = {bike.id: dict.fromkeys(here.steps, 100) for bike in bikes_in_a_row(days)}
        table = Breakdown(60, "assemble", "large", 30, wait_for_part_minutes=60 * wait)
        run = Simulation(here, days, exactly, [table, *also])
        run.play(rule)
        return [
            (minute, machine) for minute, what, machine in conversions(run) if what == "converting"
        ]

    # The expert rule wants a step that will miss a machine for long, the last machine nowhere, and
    # no broken machine that waits for the same mechanic: at 09:00 he begins at a saw, for an hour.
    assert begins(EXPERT)[0] == (60, "cut-1")
    assert begins(EXPERT, 6) == []
    assert begins(EXPERT, 20, Breakdown(50, "cut-2", "large", 30, 20 * 60)) == []
    assert begins(EXPERT, 20, Breakdown(60, "Paint", "small", 60))[0] == (120, "cut-1")

    # An AI that learned to like every conversion begins at once. The published ones learned before
    # there were three of the facts, and only from what the expert rule finds sensible: they still
    # get no more than that.
    nothing = dict.fromkeys((*FACTS, *MORE_FACTS), 0.0)
    always = Weights(nothing | {"a conversion: always 1": 1.0})
    *_, before_last, last = MORE_FACTS
    newest = {before_last, last, "share of its colour among the other bikes on their way to Paint"}
    then = {name: weight for name, weight in always.root.items() if name not in newest}
    assert begins(always)[0] == (0, "assemble")
    assert begins(Weights(then))[0] == (60, "cut-1")
