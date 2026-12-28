"""Mechanics who are called in from home for a repair (D-051), worked out by hand. The random days
of test_simulated_day.py check the same rules in odder factories."""

import json
from collections.abc import Sequence
from pathlib import Path

from test_conversions import workshop
from test_rules import EXPERT, YES, network

from bikefactory.factory import Factory, MechanicCalledIn, load_factory
from bikefactory.money_report import earned
from bikefactory.orders import Day
from bikefactory.report import summary
from bikefactory.rules import FACTS, MORE_FACTS, SOONER_FACTS, Rule, Weights, load_expert
from bikefactory.simulator import Breakdown, Call, CallEvent, RepairEvent, Simulation

Repairs = list[tuple[int, str, str, str]]


def two_shifts(tiny: Factory, **changes: object) -> Factory:
    """Two saws and one table to assemble. Max repairs until 16:00 and Mia until midnight. The one
    who is at home comes within an hour, for $18 an hour and 4 hours at least. Everybody needs 11
    hours of rest."""
    shifts = {"Day": {"start": "08:00", "end": "16:00"}, "Late": {"start": "16:00", "end": "24:00"}}
    speed = dict.fromkeys(tiny.steps, 1.0)
    calls = {"there_after_minutes": 60, "paid_at_least_hours": 4}
    both = {
        "shifts": shifts,
        "workers": {
            "Ana": {"shift": "Day", "speed": speed},
            "Eve": {"shift": "Late", "speed": speed},
        },
        "mechanics": {"Max": {"shift": "Day"}, "Mia": {"shift": "Late"}},
        "conversions": None,
        "mechanic_called_in": {"allowed": True, "hours_of_rest": 11} | calls,
    }
    return workshop(tiny, **both | changes)


def small(minute: int, machine: str, minutes: int) -> Breakdown:
    return Breakdown(minute, machine, "small", minutes)


def played(
    factory: Factory, *breakdowns: Breakdown, rule: Rule = EXPERT, days_with_orders: int = 2
) -> tuple[Simulation, str]:
    """On each day with orders a Kids bike is ordered at 08:00: an hour at the table. The last day
    is one without orders."""
    kids = {"id": "O1", "model": "Kids", "quantity": 1, "deadline": 900}
    days = [
        Day.model_validate(
            {"id": "d", "source": "test", "orders": orders}, context={"factory": factory}
        )
        for orders in ([kids],) * days_with_orders + ([],)
    ]
    exactly = {
        f"day {day} O1": dict.fromkeys(factory.steps, 100) for day in range(1, days_with_orders + 1)
    }
    run = Simulation(factory, days, exactly, breakdowns, days_with_orders=days_with_orders)
    run.play(rule)
    text = summary(factory, days, run) + "\n" + earned(factory, days, run)
    return run, "\n".join(" ".join(line.split()) for line in text.splitlines())


def calls(run: Simulation) -> list[tuple[int, str, str, int]]:
    """When, for which machine, and who comes when."""
    return [
        (event.minute, event.call.machine, event.call.mechanic, event.call.arrives)
        for event in run.log()
        if isinstance(event, CallEvent)
    ]


def repairs(run: Simulation, machines: Sequence[str] = ("assemble", "cut-1", "cut-2")) -> Repairs:
    return [
        (event.minute, event.repair.mechanic, event.what, event.repair.machine)
        for event in run.log()
        if isinstance(event, RepairEvent) and event.repair.machine in machines
    ]


def test_the_one_at_home_comes_for_this_repair_and_goes_home_and_the_report_says_it(
    factory: Factory,
) -> None:
    # Max repairs a saw from 08:00 to 13:00. At 08:30 the table breaks, and the bike on it still
    # needs half an hour. At 08:40 the other saw breaks.
    breakdowns = small(0, "cut-1", 300), small(30, "assemble", 40), small(40, "cut-2", 50)
    run, shown = played(two_shifts(factory), *breakdowns)

    # Mia went home at midnight, so she is rested from 11:00 on. She is paid for 4 hours, but
    # doesn't begin with the saw.
    assert calls(run) == [(30, "assemble", "Mia", 180)]
    assert repairs(run) == [
        (0, "Max", "sent", "cut-1"),
        (180, "Mia", "came in", "assemble"),
        (220, "Mia", "repaired", "assemble"),
        (300, "Max", "repaired", "cut-1"),
        (300, "Max", "sent", "cut-2"),
        (350, "Max", "repaired", "cut-2"),
    ]
    assert run.finished()["day 1 O1"] == 220 + 30
    # 4 x $18. Day 1 and day 2 have orders and a bike each.
    assert "\nMechanics called in from home: 1, for $72\n" in shown
    assert "\nassemble day 1 08:30 Mia day 1 11:00 day 1 11:40 day 1 13:00 $72\n" in shown
    assert "\nassemble small day 1 08:30 2h30 0 min 2h30 40 min day 1 11:40\n" in shown
    assert "\nMechanics called in -$72.00 -$36.00 -$36.00 1 call\n" in shown

    # Without it, Max comes at 13:00 as was foreseen.
    slow, shown = played(two_shifts(factory), *breakdowns, rule="oldest-first")
    assert slow.finished()["day 1 O1"] == 300 + 40 + 30
    assert "\nMechanics called in from home: none\n" in shown
    assert "Mechanics called in -" not in shown

    # From 4 hours on every minute counts: 5 hours at $18.
    longer = small(0, "cut-1", 400), small(30, "assemble", 300)
    assert "\nMechanics called in -$90.00 " in played(two_shifts(factory), *longer)[1]


def test_the_expert_rule_calls_only_if_that_wins_an_hour_and_the_step_is_missed(
    factory: Factory,
) -> None:
    def called(*breakdowns: Breakdown, bikes_per_day: int = 8) -> list[tuple[int, str, str, int]]:
        here = two_shifts(factory, bikes_per_day=bikes_per_day)
        return calls(played(here, *breakdowns)[0])

    # The table breaks at 10:00, and Mia can be there at 11:00. Max is busy with a saw until 12:00.
    table = small(120, "assemble", 40)
    assert called(small(0, "cut-1", 240), table) == [(120, "assemble", "Mia", 180)]
    assert called(small(0, "cut-1", 239), table) == []
    # A shorter repair that waits goes first, one that takes longer does not.
    assert called(small(0, "cut-1", 210), small(110, "cut-2", 30), table) != []
    assert called(small(0, "cut-1", 210), small(110, "cut-2", 41), table) == []
    # Nobody can repair it before its part is here.
    part_missing = Breakdown(120, "assemble", "large", 40, wait_for_part_minutes=1)
    assert called(small(0, "cut-1", 300), part_missing) == []

    # A saw works 960 minutes a day. A bike needs (10 + 0 + 100) / 3 = 36.7 on average, so one saw
    # is enough for 26 bikes a day, 953 minutes, and not for 27, 990 minutes.
    max_is_busy, one_saw = small(0, "assemble", 300), small(120, "cut-1", 40)
    assert called(max_is_busy, one_saw, bikes_per_day=26) == []
    assert called(max_is_busy, one_saw, bikes_per_day=27) == [(120, "cut-1", "Mia", 180)]

    # A conversion is work of a mechanic too. The table breaks at 08:00, and its part takes days.
    # Max turns a saw into a table, until 12:00 if it takes 4 hours. At 10:00 the other saw breaks.
    no_table = Breakdown(0, "assemble", "large", 40, wait_for_part_minutes=3000)
    families = {"allowed": True, "families": [["Cut", "Assemble"]], "missed_after_hours": 12}
    converts = EXPERT.model_copy(update={"conversion_must_ease": -1})
    for minutes, expected in (240, [(120, "cut-2", "Mia", 180)]), (239, []):
        here = two_shifts(factory, conversions=families | {"minutes": minutes})
        run, _ = played(here, no_table, small(120, "cut-2", 40), rule=converts)
        assert calls(run) == expected

    # Mia is busy from 17:00 to 24:00. The table breaks at 18:00, and Max can be there at 19:00: on
    # day 2, the last one that brings orders, but not on day 3, when hardly anything is left to do.
    for day, expected in (1, [(2040, "assemble", "Max", 2100)]), (2, []):
        breakdowns = small(1440 * day + 540, "cut-1", 420), small(1440 * day + 600, "assemble", 40)
        assert called(*breakdowns) == expected


def test_nobody_is_called_who_would_not_be_rested_or_not_done_before_the_own_shift(
    factory: Factory,
) -> None:
    def called(*breakdowns: Breakdown) -> list[tuple[int, str, str, int]]:
        return calls(played(two_shifts(factory), *breakdowns)[0])

    # At 18:00 Max can be there at 19:00. At 08:00 he has to be here again, so 21:00 is the end.
    mia_is_busy = small(500, "cut-1", 420)
    assert called(mia_is_busy, small(600, "assemble", 120)) == [(600, "assemble", "Max", 660)]
    assert called(mia_is_busy, small(600, "assemble", 121)) == []
    # Once is enough: at 19:10 he goes home, and nobody asks him to be back at 20:10.
    twice = small(600, "assemble", 10), small(670, "assemble", 10)
    assert called(mia_is_busy, *twice) == [(600, "assemble", "Max", 660)]
    # At 13:00 Mia can be there at 14:00. Her own shift begins at 16:00.
    max_is_busy = small(200, "cut-1", 280)
    assert called(max_is_busy, small(300, "assemble", 120)) == [(300, "assemble", "Mia", 360)]
    assert called(max_is_busy, small(300, "assemble", 121)) == []


def test_nobody_is_called_who_is_still_on_the_way_or_at_work(factory: Factory) -> None:
    rules = two_shifts(factory).mechanic_called_in
    assert rules
    short_rest = rules.model_copy(update={"hours_of_rest": 1})
    here = two_shifts(factory).model_copy(update={"mechanic_called_in": short_rest})
    # Max is busy until 15:00. At 08:30 Mia is called for the table: she comes at 09:30 and works
    # until 10:10. From then on somebody may ask again. She comes when she has rested for an hour.
    max_is_busy, table = small(0, "cut-1", 420), small(30, "assemble", 40)
    first = (30, "assemble", "Mia", 90)
    for minute in 60, 129:
        assert calls(played(here, max_is_busy, table, small(minute, "cut-2", 40))[0]) == [first]
    again = calls(played(here, max_is_busy, table, small(130, "cut-2", 40))[0])
    assert again == [first, (130, "cut-2", "Mia", 190)]


def test_the_expert_rule_knows_which_other_machines_wait_in_the_queue(factory: Factory) -> None:
    # As above, one saw is enough for 26 bikes a day. Max is busy until 13:00. At 10:00 a saw breaks
    # for 40 minutes, and nobody needs Mia. When the other one breaks at 10:10, both are out until
    # Max comes: the first one is not back after 40 minutes.
    here = two_shifts(factory, bikes_per_day=26)
    max_is_busy, first_saw = small(0, "assemble", 300), small(120, "cut-1", 40)
    second_saw = small(130, "cut-2", 50)
    assert calls(played(here, max_is_busy, first_saw, second_saw)[0]) == [
        (130, "cut-2", "Mia", 190)
    ]

    # The same in the large factory. Decals has 2 machines. Victor repairs Weld 1 until 16:00.
    # At 11:10 the first one breaks and at 11:20 the second one. Wanda could be there at 12:20.
    root = Path(__file__).parents[1]
    large = load_factory(root / "data/factory.json")
    rules = large.mechanic_called_in
    assert rules
    allowed = rules.model_copy(update={"allowed": True})
    large = large.model_copy(update={"mechanic_called_in": allowed})
    decals = small(190, "decals-1", 45), small(200, "decals-2", 50)
    no_orders = [Day(id="d", seed=0, orders=())] * 2
    run = Simulation(large, no_orders, {}, [small(180, "weld-1", 300), *decals])
    run.play(load_expert(root / "data/expert-rule.json").rule)
    assert calls(run) == [(200, "decals-2", "Wanda", 260)]


def test_who_is_asked_knows_when_our_own_mechanic_comes_if_nobody_stays(factory: Factory) -> None:
    def said_and_came(here: Factory, *breakdowns: Breakdown) -> tuple[int, int]:
        """When it was said that our own one comes for the table, as soon as it broke, and when he
        came: nobody pays, and nobody stays."""
        run = Simulation(here, [Day(id="d", seed=0, orders=())] * 3, {}, breakdowns)
        while not (isinstance(help := run.help(), Call) and help.machine == "assemble"):
            run.pay_for_help(False) if help else run.send_mechanic(0)
        run.play("oldest-first")
        [came] = [minute for minute, _, what, _ in repairs(run, ["assemble"]) if what == "sent"]
        return help.instead_of, came

    # What the mechanics will choose at the end of their shift is a guess: also where they may stay,
    # it is that they go home.
    may_stay = two_shifts(factory, mechanic_stays={"allowed": True, "at_most_hours": 4})
    for here in two_shifts(factory), may_stay:
        # Max is at a saw from 11:00, for 6 hours and a half. The table breaks at 13:59 for 40
        # minutes. At 16:00 Mia takes the shorter repair.
        a_saw = small(180, "cut-1", 390)
        assert said_and_came(here, a_saw, small(359, "assemble", 40)) == (480, 480)
        # The table needs longer than the 90 minutes that are left at the saw: she ends that first.
        assert said_and_came(here, a_saw, small(300, "assemble", 100)) == (570, 570)

        # Mia is at a saw from 16:20, for 10 hours. The table that breaks at 17:20 waits until
        # 08:00, or until Max has ended the 140 minutes that are left.
        a_saw = small(500, "cut-1", 600)
        assert said_and_came(here, a_saw, small(560, "assemble", 40)) == (1440, 1440)
        assert said_and_came(here, a_saw, small(560, "assemble", 150)) == (1580, 1580)

        # A part that comes in time counts too: at 12:00 Max is free, and begins at that saw.
        first, part_comes = small(0, "cut-1", 240), Breakdown(60, "cut-2", "large", 30, 100)
        assert said_and_came(here, first, part_comes, small(100, "assemble", 40)) == (270, 270)


def test_a_call_is_offered_again_as_soon_as_our_own_mechanic_is_busy(factory: Factory) -> None:
    # At 16:20 a saw breaks for 200 minutes and the table for 30. Mia is free, so nobody needs Max.
    # But she may also begin with the saw, or turn the other one into a table for an hour. Then the
    # table waits, and Max could be there at 17:20.
    breakdowns = small(500, "cut-1", 200), small(500, "assemble", 30)
    families = {"allowed": True, "minutes": 60, "missed_after_hours": 12}
    here = two_shifts(factory, conversions=families | {"families": [["Cut", "Assemble"]]})

    def ours_comes(run: Simulation) -> dict[str, int]:
        """When, for each machine that Max is offered for at 16:20. He is not called."""
        said = {}
        while run.now == 500 and isinstance(help := run.help(), Call):
            said[help.machine] = help.instead_of
            run.pay_for_help(False)
        return said

    run = Simulation(here, [Day(id="d", seed=0, orders=())] * 2, {}, breakdowns)
    while run.now < 500:
        run.convert(None)
    assert ours_comes(run) == {"cut-1": 530, "assemble": 500}
    she_converts = run.copy()
    she_converts.convert(0)
    assert ours_comes(she_converts) == {"cut-1": 590, "assemble": 560}

    run.convert(None)
    run.send_mechanic([repair.machine for repair in run.repairs()].index("cut-1"))
    assert run.help() == Call("assemble", "Max", arrives=560, instead_of=700, repair_minutes=30)
    run.pay_for_help(True)
    run.play("oldest-first")
    assert (590, "Max", "repaired", "assemble") in repairs(run)


def test_whoever_was_called_in_that_day_does_not_stay_too(factory: Factory) -> None:
    here = two_shifts(factory, mechanic_stays={"allowed": True, "at_most_hours": 4})
    at_midnight = small(930, "assemble", 40)
    called_in = small(200, "cut-1", 280), small(300, "cut-2", 60)

    def last_word(*breakdowns: Breakdown) -> tuple[int, str, str, str]:
        run, _ = played(here, *breakdowns)
        return next(event for event in repairs(run) if event[0] >= 960)

    assert last_word(at_midnight) == (960, "Mia", "stays", "assemble")
    assert last_word(at_midnight, *called_in) == (960, "Mia", "stopped", "assemble")


def test_nobody_is_paid_to_stay_for_a_repair_that_a_free_mechanic_can_take(
    factory: Factory,
) -> None:
    """At 16:00 Max still needs an hour for a saw. Mia was called in for the table, and is done with
    it at that very minute."""
    here = two_shifts(factory, mechanic_stays={"allowed": True, "at_most_hours": 4})
    breakdowns = small(290, "cut-1", 250), small(300, "assemble", 120)

    def at_four(*others: Breakdown) -> Repairs:
        run, _ = played(here, *breakdowns, *others)
        return [event for event in repairs(run) if event[0] == 480]

    table = (480, "Mia", "repaired", "assemble")
    assert at_four() == [
        table,
        (480, "Max", "stopped", "cut-1"),
        (480, "Mia", "sent", "cut-1"),
    ]
    # With the other saw broken too, there is one for each of them.
    assert at_four(small(470, "cut-2", 30)) == [
        table,
        (480, "Max", "stays", "cut-1"),
        (480, "Mia", "sent", "cut-2"),
    ]


def test_an_ai_calls_if_it_learned_to_and_no_rule_answers_for_one_that_did_not(
    factory: Factory,
) -> None:
    # Max is busy until 13:00. Mia is there at 11:00, so the table works again 2 hours sooner.
    breakdowns = small(0, "cut-1", 300), small(30, "assemble", 40)

    def does_call(rule: Rule, factory: Factory) -> bool:
        return bool(calls(played(factory, *breakdowns, rule=rule)[0]))

    # The expert rule calls, also where another machine can become one for this step.
    here = two_shifts(factory)
    families = {"allowed": True, "minutes": 60, "missed_after_hours": 12}
    a_saw_can = two_shifts(factory, conversions=families | {"families": [["Cut", "Assemble"]]})
    assert does_call(EXPERT, here) and does_call(EXPERT, a_saw_can)

    # The others call if their sum is above 0, or above `YES` for a network. 2 hours, of the 16 that
    # count as 1, are 0.125.
    sooner, always = "how much sooner the machine works again", "sooner for money: always 1"
    nothing = dict.fromkeys((*FACTS, *MORE_FACTS, *SOONER_FACTS), 0.0)
    for start, enough in (-0.124, True), (-0.126, False):
        numbers = {(sooner, 0): 1.0, (always, 0): start + YES, ("own 0", 0): 1.0, ("last", 0): 1.0}
        assert does_call(network(numbers, more=True, sooner=True), here) == enough
        assert does_call(Weights(nothing | {sooner: 1.0, always: start}), here) == enough
    for never_learned in network({}), Weights(dict.fromkeys(FACTS, 1.0)):
        assert not does_call(never_learned, here)


def test_where_it_is_switched_off_the_factory_is_the_one_without_it(factory: Factory) -> None:
    without = two_shifts(factory, mechanic_called_in=None)
    off = MechanicCalledIn(
        allowed=False,
        there_after_minutes=60,
        paid_at_least_hours=4,
        hours_of_rest=11,
    )
    switched_off = without.model_copy(update={"mechanic_called_in": off})
    broken = small(0, "cut-1", 300), small(30, "assemble", 40)
    assert played(switched_off, *broken)[1] == played(without, *broken)[1]
    assert "called in" not in played(switched_off, *broken)[1]
    assert json.loads(switched_off.model_dump_json()) == json.loads(without.model_dump_json())
