"""Parts that a van brings sooner for more money (D-051), worked out by hand. The random days of
test_simulated_day.py check the rules about when somebody is asked."""

import json

from test_conversions import workshop
from test_rules import EXPERT, network

from bikefactory.factory import ExpressParts, Factory
from bikefactory.money_report import earned
from bikefactory.orders import Day
from bikefactory.report import summary
from bikefactory.rules import FACTS, MORE_FACTS, SOONER_FACTS, Network, Rule, Weights
from bikefactory.simulator import Breakdown, ExpressEvent, Simulation

PART_COMES_AFTER = 28 * 60
LONG = Breakdown(60, "assemble", "large", 30, PART_COMES_AFTER)


def with_vans(tiny: Factory, **changes: object) -> Factory:
    """Two saws and one table to assemble, without conversions. A van is there after 6 hours and
    costs $30. Ana and Max work from 08:00 to 16:00."""
    vans = {"allowed": True, "there_after_hours": 6, "least_hours_won": 1}
    return workshop(tiny, **{"conversions": None, "express_parts": vans} | changes)


def played(
    factory: Factory, rule: Rule, *breakdowns: Breakdown, days_with_orders: int = 1
) -> tuple[Simulation, str]:
    """Ana cuts a City bike until 08:10 and assembles it. `LONG`: at 09:00, with 10 minutes to go,
    the only table breaks, and its usual part comes the next day at 13:00. The last day is one
    without orders."""
    order = {"id": "O1", "model": "City", "quantity": 1, "deadline": 900}
    days = [
        Day.model_validate(
            {"id": "d", "source": "test", "orders": orders}, context={"factory": factory}
        )
        for orders in ([order],) * days_with_orders + ([],)
    ]
    exactly = {
        f"day {day} O1": dict.fromkeys(factory.steps, 100) for day in range(1, days_with_orders + 1)
    }
    run = Simulation(factory, days, exactly, breakdowns or [LONG])
    run.play(rule)
    text = summary(factory, days, run) + "\n" + earned(factory, days, run)
    return run, "\n".join(" ".join(line.split()) for line in text.splitlines())


def answers(run: Simulation) -> list[tuple[int, str, str]]:
    return [
        (event.minute, event.part.machine, event.what)
        for event in run.log()
        if isinstance(event, ExpressEvent)
    ]


def test_a_van_brings_the_part_the_same_day_for_its_price_and_the_report_names_it(
    factory: Factory,
) -> None:
    run, shown = played(with_vans(factory), EXPERT)

    # The part is there at 15:00. Max repairs until 15:30, then Ana needs her last 10 minutes.
    assert answers(run) == [(60, "assemble", "express part")]
    assert run.finished() == {"day 1 O1": 7 * 60 + 40}
    assert "\nExpress parts: 1 ordered, of 1 that a van could bring for $30 more\n" in shown
    row = "assemble day 1 09:00 day 1 15:00 day 2 13:00 yes the method itself"
    assert f"\n{row}\n" in shown
    assert "\nassemble large day 1 09:00 6h00 6h00 0 min 30 min day 1 15:30\n" in shown
    # On top of the usual $80. Only day 1 has orders, so it is also the average day.
    assert "\nRepair parts -$80.00 -$80.00 -$80.00 1 breakdown\n" in shown
    assert "\nExpress parts -$30.00 -$30.00 -$30.00 1 van\n" in shown

    # Without it: Tuesday 13:00 + 30 + 10 minutes. The report says that somebody could have paid.
    slow, shown = played(with_vans(factory), "oldest-first")
    assert slow.finished() == {"day 1 O1": 1440 + 5 * 60 + 40}
    assert row.replace("yes", "no") in shown
    assert "Express parts -" not in shown


def test_somebody_is_asked_only_where_the_van_wins_an_hour_and_the_step_is_missed(
    factory: Factory,
) -> None:
    def asked(*breakdowns: Breakdown, orders_per_day: int = 20) -> list[str]:
        here = with_vans(factory, orders_per_day=orders_per_day)
        run, _ = played(here, EXPERT, *breakdowns, days_with_orders=2)
        return [machine for _, machine, _ in answers(run)]

    def table(minute: int, wait: int) -> Breakdown:
        return Breakdown(minute, "assemble", "large", 30, wait)

    # The van needs 6 hours, so with a wait of 7 it wins one.
    assert asked(table(60, 7 * 60)) == ["assemble"]
    assert asked(table(60, 7 * 60 - 1)) == []
    # Ordered at 17:00 on the last day that brings orders, it comes an hour before midnight. The run
    # goes on for another day, but only to finish what is left: that is worth no van.
    assert asked(table(1440 + 540, PART_COMES_AFTER)) == ["assemble"]
    assert asked(table(1440 + 541, PART_COMES_AFTER)) == []
    # At 19:00 it comes at 01:00. All that it wins is the hour from 08:00 to 09:00.
    assert asked(table(660, 14 * 60)) == ["assemble"]
    assert asked(table(660, 14 * 60 - 1)) == []

    # A saw works 960 minutes a day. A bike needs (10 + 0 + 100) / 3 = 36.7 on average, so one saw
    # is enough for 26 bikes a day, 953 minutes, and not for 27, 990 minutes.
    one, other = (Breakdown(60, saw, "large", 30, PART_COMES_AFTER) for saw in ("cut-1", "cut-2"))
    assert asked(one, orders_per_day=26) == []
    assert asked(one, orders_per_day=27) == ["cut-1"]
    # With both of them out, a van helps. When it is ordered for one, the other is still missed.
    assert asked(one, other) == ["cut-1", "cut-2"]
    # One that is repaired before the van could be there does count: in 30 minutes.
    assert asked(one, Breakdown(60, "cut-2", "small", 30)) == []
    # A machine that breaks again is asked about again.
    assert asked(LONG, table(1440 + 60, PART_COMES_AFTER)) == ["assemble", "assemble"]


def test_a_machine_that_is_still_being_converted_helps_if_it_is_ready_when_the_van_comes(
    factory: Factory,
) -> None:
    """At 09:00 one saw breaks, and Max begins to turn the second table into a saw. At 09:10 the
    other saw breaks. A van would bring its part at 15:10."""
    machines = {"cut-1": "Cut", "cut-2": "Cut", "assemble": "Assemble", "assemble-2": "Assemble"}
    machines |= {step: step for step in ("Weld", "Paint")}
    converts = dict.fromkeys((*FACTS, *MORE_FACTS), 0.0) | {"a conversion: always 1": 1.0}
    one = Breakdown(60, "cut-1", "large", 30, PART_COMES_AFTER)
    other = Breakdown(70, "cut-2", "large", 30, PART_COMES_AFTER)

    def asked(minutes: int) -> list[str]:
        families = {"families": [["Cut", "Assemble"]], "missed_after_hours": 12}
        here = with_vans(
            factory,
            machines=[{"id": id, "step": step} for id, step in machines.items()],
            conversions={"allowed": True, "minutes": minutes} | families,
            orders_per_day=20,  # one saw is enough for them
        )
        run, _ = played(here, Weights(converts), one, other)
        return [machine for _, machine, _ in answers(run)]

    assert asked(370) == []  # it is ready at 15:10 too
    assert asked(371) == ["cut-2"]


def test_the_expert_rule_answers_for_a_method_that_never_learned_it_and_the_report_says_so(
    factory: Factory,
) -> None:
    def decided(rule: Rule, factory: Factory) -> tuple[bool, str]:
        shown = played(factory, rule)[1]
        [row] = [
            line for line in shown.splitlines() if " day 2 13:00 " in line and "large" not in line
        ]
        answer, who = row.split(" day 2 13:00 ")[1].split(" ", 1)
        assert ("never learned" in shown) == (who == "the expert rule")
        return answer == "yes", who

    # By hand: yes, unless another machine can become one for this step.
    families = {"allowed": True, "minutes": 60, "missed_after_hours": 12}
    a_saw_can = with_vans(factory, conversions=families | {"families": [["Cut", "Assemble"]]})
    here = with_vans(factory)
    others_can = with_vans(factory, conversions=families | {"families": [["Cut", "Weld"]]})
    assert decided(EXPERT, here) == decided(EXPERT, others_can) == (True, "the method itself")
    assert decided(EXPERT, a_saw_can) == (False, "the method itself")

    # Those that learned pay if their sum is above 0. The van wins 9 hours of day 1, of the 16 that
    # count as 1, so 0.5625. The 5 hours of day 2 don't count: it brings no orders.
    sooner, always = "how much sooner the machine works again", "sooner for money: always 1"
    nothing = dict.fromkeys((*FACTS, *MORE_FACTS, *SOONER_FACTS), 0.0)
    knows_more = Weights(dict.fromkeys((*FACTS, *MORE_FACTS), 0.0))
    for start, pays in (-0.562, True), (-0.563, False):
        weights = Weights(nothing | {sooner: 1.0, always: start})
        numbers = {(sooner, 0): 1.0, (always, 0): start, ("own 0", 0): 1.0, ("last", 0): 1.0}
        trained = network(numbers, more=True, sooner=True)
        assert decided(weights, here) == decided(trained, here) == (pays, "the method itself")
        # Without its last numbers, those for these facts, the same network has not learned it.
        cut_off = Network(trained.numbers[: -16 * len(SOONER_FACTS)])
        for never_learned in (cut_off, knows_more, network({}), Weights(dict.fromkeys(FACTS, 0.0))):
            assert decided(never_learned, here) == (True, "the expert rule")
            assert decided(never_learned, a_saw_can) == (False, "the expert rule")


def test_where_it_is_switched_off_the_factory_is_the_one_without_it(factory: Factory) -> None:
    off = ExpressParts(allowed=False, there_after_hours=6, least_hours_won=1)
    without = with_vans(factory, express_parts=None)
    switched_off = without.model_copy(update={"express_parts": off})
    assert played(switched_off, EXPERT)[1] == played(without, EXPERT)[1]
    assert "Express" not in played(switched_off, EXPERT)[1]
    assert json.loads(switched_off.model_dump_json()) == json.loads(without.model_dump_json())
