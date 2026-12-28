"""Parts that a van brings sooner for more money (D-051), worked out by hand. The random days of
test_simulated_day.py check when somebody is asked."""

import json

from test_conversions import workshop
from test_rules import EXPERT, YES, network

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
    vans = {"allowed": True, "there_after_hours": 6}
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
    broken = breakdowns or [LONG]
    run = Simulation(factory, days, exactly, broken, days_with_orders=days_with_orders)
    run.play(rule)
    text = summary(factory, days, run) + "\n" + earned(factory, days, run)
    return run, "\n".join(" ".join(line.split()) for line in text.splitlines())


def vans(run: Simulation) -> list[tuple[int, str]]:
    return [
        (event.minute, event.part.machine) for event in run.log() if isinstance(event, ExpressEvent)
    ]


def test_a_van_brings_the_part_the_same_day_for_its_price_and_the_report_names_it(
    factory: Factory,
) -> None:
    run, shown = played(with_vans(factory), EXPERT)

    # The part is there at 15:00. Max repairs until 15:30, then Ana needs her last 10 minutes.
    assert vans(run) == [(60, "assemble")]
    assert run.finished() == {"day 1 O1": 7 * 60 + 40}
    assert "\nExpress parts: 1, each for $30 more\n" in shown
    assert "\nassemble day 1 09:00 day 1 15:00 day 2 13:00\n" in shown
    assert "\nassemble large day 1 09:00 6h00 6h00 0 min 30 min day 1 15:30\n" in shown
    # On top of the usual $80. Only day 1 has orders, so it is also the average day.
    assert "\nRepair parts -$80.00 -$80.00 -$80.00 1 breakdown\n" in shown
    assert "\nExpress parts -$30.00 -$30.00 -$30.00 1 van\n" in shown

    # Without it: Tuesday 13:00 + 30 + 10 minutes.
    slow, shown = played(with_vans(factory), "oldest-first")
    assert slow.finished() == {"day 1 O1": 1440 + 5 * 60 + 40}
    assert "\nExpress parts: none\n" in shown
    assert "Express parts -" not in shown


def test_the_expert_rule_pays_only_where_the_van_wins_an_hour_and_the_step_is_missed(
    factory: Factory,
) -> None:
    def ordered(*breakdowns: Breakdown, bikes_per_day: int = 20) -> list[str]:
        here = with_vans(factory, bikes_per_day=bikes_per_day)
        run, _ = played(here, EXPERT, *breakdowns, days_with_orders=2)
        return [machine for _, machine in vans(run)]

    def table(minute: int, wait: int) -> Breakdown:
        return Breakdown(minute, "assemble", "large", 30, wait)

    # The van needs 6 hours, so with a wait of 7 it wins one.
    assert ordered(table(60, 7 * 60)) == ["assemble"]
    assert ordered(table(60, 7 * 60 - 1)) == []
    # Ordered at 17:00 on the last day that brings orders, it comes an hour before midnight. The run
    # goes on for another day, but only to finish what is left: that is worth no van.
    assert ordered(table(1440 + 540, PART_COMES_AFTER)) == ["assemble"]
    assert ordered(table(1440 + 541, PART_COMES_AFTER)) == []
    # At 19:00 it comes at 01:00. All that it wins is the hour from 08:00 to 09:00.
    assert ordered(table(660, 14 * 60)) == ["assemble"]
    assert ordered(table(660, 14 * 60 - 1)) == []

    # A saw works 960 minutes a day. A bike needs (10 + 0 + 100) / 3 = 36.7 on average, so one saw
    # is enough for 26 bikes a day, 953 minutes, and not for 27, 990 minutes.
    one, other = (Breakdown(60, saw, "large", 30, PART_COMES_AFTER) for saw in ("cut-1", "cut-2"))
    assert ordered(one, bikes_per_day=26) == []
    assert ordered(one, bikes_per_day=27) == ["cut-1"]
    # With both of them out, a van helps. When it is ordered for one, the other is still missed.
    assert ordered(one, other) == ["cut-1", "cut-2"]
    # One that is repaired before the van could be there does count: in 30 minutes.
    assert ordered(one, Breakdown(60, "cut-2", "small", 30)) == []
    # A machine that breaks again gets another one.
    assert ordered(LONG, table(1440 + 60, PART_COMES_AFTER)) == ["assemble", "assemble"]


def test_no_van_is_offered_that_would_come_after_the_usual_part(factory: Factory) -> None:
    def is_offered(wait: int) -> bool:
        broken = Breakdown(60, "assemble", "large", 30, wait)
        run = Simulation(with_vans(factory), Day(id="d", seed=0, orders=()), {}, [broken])
        return run.help() is not None

    # It needs 6 hours. Whether so little is worth the price is not for the game to say.
    assert is_offered(6 * 60 + 1)
    assert not is_offered(6 * 60)


def test_the_expert_rule_would_rather_convert_a_machine_and_an_ai_pays_if_it_learned_to(
    factory: Factory,
) -> None:
    def pays(rule: Rule, factory: Factory) -> bool:
        return bool(vans(played(factory, rule)[0]))

    # The expert rule pays, unless another machine can become one for this step.
    families = {"allowed": True, "minutes": 60, "missed_after_hours": 12}
    a_saw_can = with_vans(factory, conversions=families | {"families": [["Cut", "Assemble"]]})
    here = with_vans(factory)
    others_can = with_vans(factory, conversions=families | {"families": [["Cut", "Weld"]]})
    assert pays(EXPERT, here) and pays(EXPERT, others_can)
    assert not pays(EXPERT, a_saw_can)

    # The others pay if their sum is above 0, or above `YES` for a network. The van wins 9 hours of
    # day 1, of the 16 that count as 1, so 0.5625. The 5 hours of day 2 don't count: it brings no
    # orders.
    sooner, always = "how much sooner the machine works again", "sooner for money: always 1"
    nothing = dict.fromkeys((*FACTS, *MORE_FACTS, *SOONER_FACTS), 0.0)
    for start, enough in (-0.562, True), (-0.563, False):
        numbers = {(sooner, 0): 1.0, (always, 0): start + YES, ("own 0", 0): 1.0, ("last", 0): 1.0}
        trained = network(numbers, more=True, sooner=True)
        assert pays(trained, here) == enough
        assert pays(Weights(nothing | {sooner: 1.0, always: start}), here) == enough
        # Without its last numbers, those for these facts, the same network has not learned it. No
        # rule answers for it: it never pays.
        cut_off = Network(trained.numbers[: -16 * len(SOONER_FACTS)])
        assert not pays(cut_off, here)
    knows_more = Weights(dict.fromkeys((*FACTS, *MORE_FACTS), 1.0))
    for never_learned in knows_more, network({}), Weights(dict.fromkeys(FACTS, 1.0)):
        assert not pays(never_learned, here)


def test_where_it_is_switched_off_the_factory_is_the_one_without_it(factory: Factory) -> None:
    off = ExpressParts(allowed=False, there_after_hours=6)
    without = with_vans(factory, express_parts=None)
    switched_off = without.model_copy(update={"express_parts": off})
    assert played(switched_off, EXPERT)[1] == played(without, EXPERT)[1]
    assert "Express" not in played(switched_off, EXPERT)[1]
    assert json.loads(switched_off.model_dump_json()) == json.loads(without.model_dump_json())
