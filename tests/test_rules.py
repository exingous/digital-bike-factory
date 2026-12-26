"""The rules that the AI has to beat: which job each one starts, and how the expert is tuned."""

import json
from pathlib import Path

from bikefactory.aim import aim
from bikefactory.factory import Factory, load_factory
from bikefactory.orders import Day
from bikefactory.rules import (
    FACTS,
    MORE_FACTS,
    SOONER_FACTS,
    ExpertSettings,
    Network,
    Rule,
    Weights,
    load_expert,
    load_network,
    new_network,
)
from bikefactory.runs import Runs, training
from bikefactory.simulator import Breakdown, JobEvent, Simulation, average, play_many
from bikefactory.tuning import tune

ROOT = Path(__file__).parents[1]

# Round numbers, to work the marks out by hand.
EXPERT = ExpertSettings(
    work_takes_times=2,
    long_job_costs=1,
    hour_to_spare_costs=1,
    must_go_now_wins=1,
    too_late_costs=3,
    paint_change_minute_costs=0.1,
    speed_wins=1,
    next_area_full_costs=1,
    blocked_machine_wins=1,
    # An order takes its own work and what its busiest step still has to do. A busy factory changes
    # nothing.
    new_work_takes_times=1,
    busiest_step_delays_times=1,
    other_work_delays_times=0,
    busy_minute_costs=0,
    hours_ahead_are_normal=0,
    conversion_must_ease=0.5,
    help_must_win_hours=1,
)
SIMPLE: list[Rule] = ["oldest-first", "closest-deadline", "quickest-first"]


def workshop(tiny: Factory, minutes: dict[str, dict[str, int]], **changes: object) -> Factory:
    """The tiny factory with other bikes. Its workers start at 16:00 and stay until midnight, so
    every order is there when they choose first; the mechanic comes at 08:00."""
    data = json.loads(tiny.model_dump_json()) | {
        "map": None,  # some of these factories have other machines
        "money": None,  # it has a price for each model
        "shifts": {
            "Day": {"start": "08:00", "end": "16:00"},
            "Evening": {"start": "16:00", "end": "24:00"},
        },
        "models": {name: {"minutes": steps} for name, steps in minutes.items()},
        "workers": {"Ana": {"shift": "Evening", "speed": dict.fromkeys(tiny.steps, 1.0)}},
        "mechanics": {"Max": {"shift": "Day"}},
        "breakdowns": {
            "small": {"average_per_day": 1, "hands_on_minutes": {"shortest": 30, "longest": 60}}
        },
    }
    return Factory.model_validate(data | changes)


def started(
    factory: Factory, rule: Rule, *orders: dict[str, object], breakdowns: tuple[Breakdown, ...] = ()
) -> list[tuple[str, str]]:
    """Every job in the order they start, as (order, worker), when all goes as planned."""
    data = {
        "id": "d",
        "source": "test",
        "orders": [{"model": "City", "quantity": 1, "release": 0} | order for order in orders],
    }
    day = Day.model_validate(data, context={"factory": factory})
    as_planned = {order.id: dict.fromkeys(factory.steps, 100) for order in day.orders}
    played = Simulation(factory, day, as_planned, breakdowns)
    played.play(rule)
    log = played.log()
    return [
        (event.trio.order, event.trio.worker)
        for event in log
        if isinstance(event, JobEvent) and event.what == "start"
    ]


def test_each_simple_rule_starts_the_bike_its_name_says(factory: Factory) -> None:
    # Kids is the quickest to cut but the longest in all. Quickest first looks at the next step.
    cutting = workshop(
        factory,
        {"City": {"Cut": 40}, "Kids": {"Cut": 10, "Paint": 100}, "Cargo": {"Cut": 60}},
        mechanics={"Max": {"shift": "Evening"}},
    )
    orders: list[dict[str, object]] = [
        {"id": "A", "model": "Cargo", "release": 10, "deadline": 900},
        {"id": "B", "model": "Cargo", "release": 0, "deadline": 950},
        {"id": "C", "model": "Kids", "release": 20, "deadline": 990},
        {"id": "D", "model": "City", "release": 30, "deadline": 800},
    ]

    def order_of(rule: Rule) -> str:
        # The order in which the bikes are first worked on.
        return "".join(dict.fromkeys(order for order, _ in started(cutting, rule, *orders)))

    assert order_of("oldest-first") == "BACD"
    assert order_of("closest-deadline") == "DABC"
    assert order_of("quickest-first") == "CDBA"  # A and B are as long: the older one first

    # Cutting the City starts at 480 and stops at 515, with 5 of its 40 minutes left. The machine
    # is back at 545: the 5 minutes go before the 10 of the Kids that arrived meanwhile.
    city: dict[str, object] = {"id": "city", "deadline": 900}
    kids: dict[str, object] = {"id": "kids", "model": "Kids", "release": 500, "deadline": 900}
    broken = (Breakdown(515, "cut", "small", 30),)
    starts = started(cutting, "quickest-first", city, kids, breakdowns=broken)
    assert [order for order, _ in starts] == ["city", "city", "kids", "kids"]


def test_the_simple_rules_choose_the_worker_in_the_same_way(factory: Factory) -> None:
    def worker(**speed: float) -> dict[str, object]:
        return {"shift": "Evening", "speed": speed}

    welding = workshop(
        factory,
        {"City": {"Weld": 30}},
        workers={
            "Slow": worker(Weld=0.8),
            "Fast": worker(Weld=1.2),
            "Best at cutting": worker(Weld=1.0, Cut=1.3),
        },
    )
    for rule in SIMPLE:
        assert started(welding, rule, {"id": "A", "deadline": 900}) == [("A", "Fast")]


def test_the_expert_rule_starts_the_job_with_the_most_marks(factory: Factory) -> None:
    cutting = workshop(factory, {"City": {"Cut": 60}, "Kids": {"Cut": 20}})

    def first(*orders: dict[str, object]) -> str:
        return started(cutting, EXPERT, *orders)[0][0]

    # Ana chooses at 16:00, minute 480. An hour of work is counted as two, so with a deadline of
    # 720 an order has 2 h to spare, which costs 2 marks. Both are City, unless it says Kids.
    # A rush order counts 3 times: ln(3) = 1.10 marks more, worth 1.1 h and no more.
    normal: dict[str, object] = {"id": "normal", "deadline": 720}
    assert first(normal, {"id": "rush", "rush": True, "deadline": 780}) == "rush"  # -1.90 > -2
    assert first(normal, {"id": "rush", "rush": True, "deadline": 790}) == "normal"  # -2.07
    # Kids: a third of the work, 1.10 marks more; 40 minutes counted instead of 120.
    assert first(normal, {"id": "short", "model": "Kids", "deadline": 700}) == "short"
    assert first(normal, {"id": "short", "model": "Kids", "deadline": 710}) == "normal"
    # 540 is just possible: +1, more than a rush order with half an hour to spare, 1.10 - 0.5.
    # 539 is too late: -3, so it goes after 2 h to spare and before 4 h.
    soon: dict[str, object] = {"id": "soon", "rush": True, "deadline": 630}
    assert first(soon, {"id": "now", "deadline": 540}) == "now"
    assert first(normal, {"id": "late", "deadline": 539}) == "normal"
    assert first({"id": "calm", "deadline": 840}, {"id": "late", "deadline": 539}) == "late"
    # 540 minutes late at best: it can win no point any more, so -6. That is less than -4.
    assert first({"id": "calm", "deadline": 840}, {"id": "lost", "deadline": 0}) == "calm"
    # The night doesn't count. Due at 08:01 tomorrow is 6.02 h to spare, less 1.10 for the rush:
    # before -6, due at midnight today.
    tomorrow: dict[str, object] = {"id": "rush", "rush": True, "deadline": 1441}
    assert first({"id": "today", "deadline": 960}, tomorrow) == "rush"

    # The later steps count in the time to spare. Both are cut in 20 minutes and due in 8 h, but
    # 120 minutes of work leave the City 4 h to spare (-4) and 20 leave the Kids 7.33 h.
    cutting = workshop(factory, {"City": {"Cut": 20, "Paint": 100}, "Kids": {"Cut": 20}})
    kids: dict[str, object] = {"id": "kids", "model": "Kids", "deadline": 960}
    assert first(kids, {"id": "city", "deadline": 960}) == "city"


def test_the_expert_rule_prefers_fast_people_and_saves_colour_changes(factory: Factory) -> None:
    painting = workshop(
        factory,
        {"City": {"Paint": 60}},
        machines=[{"id": "paint", "step": "Paint"}],
        paint_change={"step": "Paint", "minutes": 8},
        workers={
            "Slow": {"shift": "Evening", "speed": {"Paint": 0.8}},
            "Fast": {"shift": "Evening", "speed": {"Paint": 1.0}},
        },
    )
    red: dict[str, object] = {"id": "red", "colour": "red", "deadline": 600}  # must go now
    calm_red: dict[str, object] = {"id": "calm red", "colour": "red", "deadline": 960}
    blue: dict[str, object] = {"id": "blue", "colour": "blue", "deadline": 960}

    # Changing from red to blue costs 0.8 marks. A rush order wins 1.10 marks more.
    normal = started(painting, EXPERT, red, blue, calm_red)
    assert normal == [("red", "Fast"), ("calm red", "Fast"), ("blue", "Fast")]
    rush = started(painting, EXPERT, red, blue | {"rush": True}, calm_red)
    assert rush == [("red", "Fast"), ("blue", "Fast"), ("calm red", "Fast")]


def test_a_bike_that_would_block_its_machine_waits_and_one_that_frees_another_goes_first(
    factory: Factory,
) -> None:
    minutes = {
        "City": {"Cut": 20, "Weld": 20},
        "Kids": {"Cut": 20, "Paint": 20},
        "Cargo": {"Weld": 20},
    }

    def order_of(
        changes: dict[str, object], *orders: dict[str, object], rule: Rule = EXPERT
    ) -> str:
        starts = started(workshop(factory, minutes, **changes), rule, *orders)
        return " ".join(order for order, _ in starts)

    one_place: dict[str, object] = {"waiting_places_per_machine": {"Weld": 1}}

    def worker(shift: str, *steps: str) -> dict[str, object]:
        return {"shift": shift, "speed": dict.fromkeys(steps, 1.0)}

    # Ana cuts from 480 on, and nobody welds. The first bike takes the only place before Weld, so
    # another City would block the saw. The Kids goes to Paint: with half an hour more to spare it
    # has 0.5 marks less, and the full area costs the City 1. With 80 minutes more it has 1.33
    # marks less: the City goes first, and then the saw is blocked until the end.
    cutting: dict[str, object] = {
        "workers": {"Ana": worker("Evening", "Cut"), "Ben": worker("Day", "Weld", "Paint")}
    }
    first: dict[str, object] = {"id": "first", "release": 480, "deadline": 700}
    city: dict[str, object] = {"id": "city", "release": 480, "deadline": 800}
    kids: dict[str, object] = {"id": "kids", "release": 480, "deadline": 830, "model": "Kids"}
    assert order_of(cutting | one_place, first, city, kids) == "first kids city"
    assert order_of(cutting, first, city, kids) == "first city kids"
    assert order_of(cutting | one_place, first, city, kids | {"deadline": 880}) == "first city"
    # The same with a cart: at 500 the first bike is still on its way, but its place is taken.
    a_cart = {
        "map": json.loads(factory.model_dump_json())["map"],
        "carts": {"number": 1, "promised_minutes_per_ride": 1},
    }
    assert order_of(cutting | one_place | a_cart, first, city, kids) == "first kids city"
    assert order_of(cutting | a_cart, first, city, kids) == "first city kids"

    # Ana has cut two bikes before 480, when Ben comes to weld. The second is still on the saw,
    # because the first has the only place. The Cargo is half an hour more pressing, 0.5 marks, but
    # its order is only on paper: welding it would free no place. Welding the first one does: 1.
    welding: dict[str, object] = {
        "workers": {"Ana": worker("Day", "Cut"), "Ben": worker("Evening", "Weld", "Paint")}
    }
    one: dict[str, object] = {"id": "one", "deadline": 900}
    two: dict[str, object] = {"id": "two", "deadline": 900}
    cargo: dict[str, object] = {"id": "cargo", "model": "Cargo", "deadline": 870}
    # Weights for that fact alone say the same: the others are equal, so the oldest, the Cargo.
    frees: Rule = only({"blocked machines that wait for the place of this bike": 1})
    for rule in (EXPERT, frees):
        limited = order_of(welding | one_place, cargo, one, two, rule=rule)
        assert limited == "one two one cargo two"
        assert order_of(welding, cargo, one, two, rule=rule) == "one two cargo one two"

    # Four saws, all blocked because only one of the five City bikes found a place before Weld. That
    # is worth 3 marks, the most there is, and nothing to the Kids: it waits for Paint. So the Kids
    # is painted first if it is 3.5 hours more pressing, and not with 2.5.
    machines = [{"id": f"saw {n}", "step": "Cut"} for n in range(4)]
    machines += [{"id": step, "step": step} for step in ("Weld", "Paint", "Assemble")]
    cities: list[dict[str, object]] = [{"id": f"city {n}", "deadline": 950} for n in range(5)]

    def bens_first(deadline: int) -> str:
        orders = [*cities, {"id": "kids", "model": "Kids", "deadline": deadline}]
        saws = welding | one_place | {"machines": machines}
        starts = started(workshop(factory, minutes, **saws), EXPERT, *orders)
        return starts[len(orders)][0]  # after Ana has cut them all

    assert bens_first(950 - 210) == "kids"
    assert bens_first(950 - 150) == "city 0"


def test_every_rule_sends_the_mechanic_to_the_shortest_repair(factory: Factory) -> None:
    # Max works from 08:00 to 16:00. The bikes all wait at weld, which must not matter.
    welding = workshop(factory, {"City": {"Weld": 40}})
    orders = [{"id": f"{n}", "model": "City", "quantity": 1, "deadline": 900} for n in range(3)]
    data = [{"id": "d1", "source": "test", "orders": orders}, {"id": "d2", "seed": 1, "orders": []}]
    days = [Day.model_validate(day, context={"factory": welding}) for day in data]
    as_planned = {f"day 1 {n}": dict.fromkeys(factory.steps, 100) for n in range(3)}
    broken = [
        Breakdown(0, "paint", "small", 50),  # the only one when Max is sent to it
        Breakdown(1, "weld", "small", 60),
        Breakdown(2, "cut", "small", 40),  # shorter than weld, so before it
        # 15:20: Max does 40 of the 100 minutes before he goes home. In the morning the 60 that
        # are left go before the 70 of cut.
        Breakdown(440, "assemble", "small", 100),
        Breakdown(450, "cut", "small", 70),
    ]
    for rule in [*SIMPLE, EXPERT]:
        played = Simulation(welding, days, as_planned, broken)
        played.play(rule)
        sent = [event.repair.machine for event in played.log() if event.what == "sent"]
        assert sent == ["paint", "cut", "weld", "assemble", "assemble", "cut"]


def test_the_expert_rule_first_repairs_what_most_machines_wait_for(factory: Factory) -> None:
    # Ana cuts five bikes in the day. There is one place before Weld, so one of the two City stays
    # on its saw, and one before Assemble, so two of the three Kids do. Then only Max comes.
    machines = [{"id": f"saw {n}", "step": "Cut"} for n in range(4)]
    machines += [{"id": step.lower(), "step": step} for step in ("Weld", "Paint", "Assemble")]
    sawing = workshop(
        factory,
        {"City": {"Cut": 20, "Weld": 20}, "Kids": {"Cut": 20, "Assemble": 20}},
        machines=machines,
        waiting_places_per_machine={"Weld": 1, "Assemble": 1},
        workers={"Ana": {"shift": "Day", "speed": dict.fromkeys(factory.steps, 1.0)}},
        mechanics={"Max": {"shift": "Evening"}},
    )
    models = ["City", "City", "Kids", "Kids", "Kids"]
    orders = [
        {"id": f"{n}", "model": model, "quantity": 1, "deadline": 900}
        for n, model in enumerate(models)
    ]
    day = Day.model_validate(
        {"id": "d", "source": "test", "orders": orders}, context={"factory": sawing}
    )
    as_planned = {order.id: dict.fromkeys(factory.steps, 100) for order in day.orders}
    broken = [
        Breakdown(1, "paint", "small", 30),
        Breakdown(2, "weld", "small", 40),
        Breakdown(3, "assemble", "small", 60),
    ]

    def sent(rule: Rule) -> list[str]:
        played = Simulation(sawing, day, as_planned, broken)
        played.play(rule)
        return [event.repair.machine for event in played.log() if event.what == "sent"]

    assert sent(EXPERT) == ["assemble", "weld", "paint"]
    assert sent("quickest-first") == ["paint", "weld", "assemble"]  # the shortest


def test_the_ways_still_to_go_count_in_the_time_to_spare(factory: Factory) -> None:
    # The saw C1 of the tiny factory, squares of 60 m at 60 m a minute: a minute each. A cart comes
    # from any of the four areas, each as likely: 3 squares from c or w, 12 from a and 10 from p, so
    # 7 minutes on average. Then it has 3 to w with a City and 12 to a with a Kids: 10 and 19.
    drawn = json.loads(factory.model_dump_json())["map"]
    minutes = {"City": {"Cut": 20, "Weld": 20}, "Kids": {"Cut": 20, "Assemble": 20}}

    def first(rule: Rule, city: int, kids: int, **changes: object) -> str:
        """Ana chooses at 480 between a City and a Kids that arrived later. These are due when?"""
        orders: list[dict[str, object]] = [
            {"id": "city", "deadline": city},
            {"id": "kids", "model": "Kids", "deadline": kids},
        ]
        return started(workshop(factory, minutes, **changes), rule, *orders)[0][0]

    carts: dict[str, object] = {
        "map": drawn | {"metres_per_square": 60, "metres_per_minute": 60},
        "carts": {"number": 1, "promised_minutes_per_ride": 1},
    }
    # The work is the same, so the Kids can be due 9 minutes later and be as pressing.
    for rule in (EXPERT, only({"time to spare after work and ways": -1})):
        assert first(rule, 700, 708, **carts) == "kids"
        assert first(rule, 700, 710, **carts) == "city"
        assert first(rule, 700, 701) == "city"  # without carts, a minute later is a minute later

    # The City has 40 minutes of work and 10 of way, so it is too late if it is due before 530. The
    # Kids can still be on time.
    for rule in (EXPERT, only({"too late already": -1})):
        assert first(rule, 530, 650, **carts) == "city"
        assert first(rule, 529, 650, **carts) == "kids"
        assert first(rule, 529, 650) == "city"


def only(counts: dict[str, float]) -> Weights:
    """These facts count this much, and the others nothing."""
    return Weights(dict.fromkeys(FACTS, 0.0) | counts)


def test_with_weights_the_highest_sum_of_facts_goes_first(factory: Factory) -> None:
    cutting = workshop(factory, {"City": {"Cut": 60}, "Kids": {"Cut": 20}})

    def first(weights: dict[str, float], *orders: dict[str, object]) -> str:
        return started(cutting, only(weights), *orders)[0][0]

    # Ana chooses at 16:00, minute 480. Due at 720, an hour of work leaves 3 h to spare.
    normal: dict[str, object] = {"id": "normal", "deadline": 720}
    rush: dict[str, object] = {"id": "rush", "rush": True, "deadline": 780}  # 4 h
    assert first({"rush order": 1}, normal, rush) == "rush"
    assert first({"rush order": -1}, rush, normal) == "normal"
    # An hour to spare costs 0.8: -2.4 for the normal one, and 1 - 3.2 = -2.2 or 0.7 - 3.2 = -2.5.
    assert (
        first({"time to spare after work and ways": -0.8, "rush order": 1.0}, normal, rush)
        == "rush"
    )
    assert (
        first({"time to spare after work and ways": -0.8, "rush order": 0.7}, normal, rush)
        == "normal"
    )
    # Equal sums: the bike that arrived first.
    assert first({}, normal, rush) == "normal"

    # Two broken machines: weights can also send the mechanic, here to the longest repair.
    two_shifts = workshop(factory, {"City": {"Weld": 40}}, mechanics={"Max": {"shift": "Evening"}})
    order = {"id": "A", "model": "City", "quantity": 1, "deadline": 900}
    day = Day.model_validate(
        {"id": "d", "source": "test", "orders": [order]}, context={"factory": two_shifts}
    )
    as_planned = {"A": dict.fromkeys(factory.steps, 100)}
    broken = [Breakdown(1, "cut", "small", 30), Breakdown(2, "paint", "small", 50)]
    played = Simulation(two_shifts, day, as_planned, broken)
    played.play(only({"length of the repair": 1}))
    sent = [event.repair.machine for event in played.log() if event.what == "sent"]
    assert sent == ["paint", "cut"]


def refused(factory: Factory, rule: Rule, *orders: dict[str, object], **changes: object) -> str:
    """Which of these orders a rule refuses, by their number. All arrive at 08:00. A bike is an hour
    at the saw, sells for $600 and leaves $150 after its materials. Each hour late costs 5%, so $30.
    Ana comes at 16:00: she is there half of the day."""
    tiny_money = json.loads(factory.model_dump_json())["money"]
    bikes = {"City": {"price": 600, "materials": 450}}
    money = tiny_money | {"bikes": bikes, "repair_parts": {"small": 0}}
    settings = {"money": money, "orders_can_be_refused": True} | changes
    cutting = workshop(factory, {"City": {"Cut": 60}}, **settings)
    data = {
        "id": "d",
        "source": "test",
        "orders": [
            {"id": str(number), "model": "City", "quantity": 1, "deadline": 900} | order
            for number, order in enumerate(orders, start=1)
        ],
    }
    day = Day.model_validate(data, context={"factory": cutting})
    as_planned = {order.id: dict.fromkeys(cutting.steps, 100) for order in day.orders}
    played = Simulation(cutting, day, as_planned)
    played.play(rule)
    return " ".join(order for order, was_refused in played.refused().items() if was_refused)


def test_the_expert_rule_refuses_an_order_that_would_be_too_late_to_leave_anything(
    factory: Factory,
) -> None:
    # The first is done in an hour, the second an hour later and so on. Six are taken: the sixth is
    # 5 h late, which costs just what it leaves. The next would be 6 h late.
    due: dict[str, object] = {"deadline": "09:00"}
    assert refused(factory, EXPERT, *[due] * 6) == ""
    assert refused(factory, EXPERT, *[due] * 8) == "7 8"
    # A rush order pays 20% more: 720 - 450 - 6 x 36 leaves 54. Now there are 7 hours ahead, so the
    # next is done after 8: worth it if it is due at 11:00, but not a minute before.
    rush = due | {"rush": True}
    too_early, later = due | {"deadline": "10:59"}, due | {"deadline": "11:00"}
    assert refused(factory, EXPERT, *[due] * 6, due, rush, too_early, later) == "7 9"

    # Nobody else thinks of money, and without prices the expert can't either.
    for rule in SIMPLE:
        assert refused(factory, rule, *[due] * 8) == ""
    assert refused(factory, EXPERT, *[due] * 8, money=None) == ""
    assert refused(factory, EXPERT, *[due] * 8, orders_can_be_refused=False) == ""


def test_a_full_factory_keeps_its_hours_for_the_orders_that_leave_the_most(
    factory: Factory,
) -> None:
    # A minute costs $1 for each hour that every worker has ahead after the first three. As Ana is
    # there half of the time, an order gives her 2 hours. Each is on time and leaves $2.50 a minute.
    busy = EXPERT.model_copy(update={"busy_minute_costs": 1.0, "hours_ahead_are_normal": 3.0})
    normal: dict[str, object] = {}
    rush: dict[str, object] = {"rush": True}  # leaves 270, so $4.50 a minute
    due: dict[str, object] = {"deadline": "09:00"}
    # Ahead: 0, 2 and 4 hours, so a minute costs $0, $0 and $1. With 6 hours it is $3: too much for
    # a normal order but not for a rush order. With 8 hours it is $5.
    assert refused(factory, busy, normal, normal, normal, normal, rush, rush) == "4 6"

    # With time for everything a minute costs nothing, but nobody pays to have work either.
    quiet = busy.model_copy(update={"hours_ahead_are_normal": 100.0})
    assert refused(factory, quiet, *[normal] * 8) == ""
    assert refused(factory, quiet, *[due] * 8) == "7 8"


def test_the_genetic_algorithm_and_the_network_can_refuse_by_the_facts_of_an_order(
    factory: Factory,
) -> None:
    # Accept from an hour to spare on: 1 x the hours - 1 is then 0 or more.
    to_spare = "its time to spare after work and ways"
    weights = Weights(dict.fromkeys((*FACTS, *MORE_FACTS), 0.0) | {to_spare: 1.0, "always 1": -1.0})
    # A unit gives nothing below 0, so this one counts the part of the hour that is missing, and
    # that counts against the order.
    trained = network(
        {(to_spare, 0): -1, ("always 1", 0): 1, ("own 0", 0): 1, ("last", 0): -1}, more=True
    )
    enough: dict[str, object] = {"deadline": "10:00"}
    too_little: dict[str, object] = {"deadline": "09:59"}
    for rule in (weights, trained):
        assert refused(factory, rule, enough, too_little) == "2"
    # Those that learned without orders to refuse accept them all.
    for rule in (only({}), network({})):
        assert refused(factory, rule, enough, too_little) == ""


def network(
    numbers: dict[tuple[str, int], float], more: bool = False, sooner: bool = False
) -> Network:
    """The one that has these numbers and 0 everywhere else, to work its scores out by hand. Each
    number says how much something counts for one of the 16 units that read it. `more`: it also
    reads the facts about new orders and conversions, and `sooner`: those about express parts."""
    read_first = [*FACTS, "a repair", "start"]
    read_second = [f"{of} {unit}" for of in ("own", "average") for unit in range(16)]
    rows = [*read_first, *read_second, "second start", "last"]  # as in rust/src/network.rs
    rows += [*MORE_FACTS] * more + [*SOONER_FACTS] * sooner
    all_numbers = [0.0] * len(new_network(1, with_more=more, with_sooner=sooner).numbers)
    assert len(all_numbers) == 16 * len(rows)
    for (what, unit), number in numbers.items():
        all_numbers[16 * rows.index(what) + unit] = number
    return Network(all_numbers)


def test_the_same_network_starts_the_jobs_and_sends_the_mechanic(factory: Factory) -> None:
    # Two units of the first layer, passed on by the second, each count against the option:
    # 0: a colour change;
    # 1: a repair (1) - its length (per 2 hours), so a long repair loses less.
    numbers: dict[tuple[str, int], float] = {
        ("colour change needed", 0): 1,
        ("a repair", 1): 1,
        ("length of the repair", 1): -1,
    }
    for unit in range(2):
        numbers |= {(f"own {unit}", unit): 1, ("last", unit): -1}

    painting = workshop(
        factory,
        {"City": {"Paint": 30}},
        machines=[{"id": "paint", "step": "Paint"}],
        paint_change={"step": "Paint", "minutes": 8},
        workers={"Ana": {"shift": "Evening", "speed": {"Paint": 1.0}}},
    )
    red: dict[str, object] = {"id": "red", "colour": "red", "deadline": 900}
    blue: dict[str, object] = {"id": "blue", "colour": "blue", "deadline": 900}
    orders = [red, blue, red | {"id": "red again"}]
    for numbers_of_it, order_of in (
        ({}, ["red", "blue", "red again"]),  # all equal: as they arrived
        (numbers, ["red", "red again", "blue"]),
    ):
        jobs = started(painting, network(numbers_of_it), *orders)
        assert [order for order, _ in jobs] == order_of

    # The same network at a broken saw (30 minutes) and a broken paint machine (50).
    two_shifts = workshop(factory, {"City": {"Weld": 40}}, mechanics={"Max": {"shift": "Evening"}})
    order = {"id": "A", "model": "City", "quantity": 1, "deadline": 900}
    day = Day.model_validate(
        {"id": "d", "source": "test", "orders": [order]}, context={"factory": two_shifts}
    )
    broken = [Breakdown(1, "cut", "small", 30), Breakdown(2, "paint", "small", 50)]
    played = Simulation(two_shifts, day, {"A": dict.fromkeys(factory.steps, 100)}, broken)
    played.play(network(numbers))
    sent = [event.repair.machine for event in played.log() if event.what == "sent"]
    assert sent == ["paint", "cut"]


def test_the_expert_rule_and_the_trained_network_are_far_ahead_of_the_others() -> None:
    large = load_factory(ROOT / "data/factory.json")
    good = [load_expert(ROOT / "data/expert-rule.json"), load_network(ROOT / "data/network.json")]
    untrained = new_network(1, with_more=True)  # it refuses every order
    weeks = Runs(large, "tuning").started(range(1001, 1005))  # nobody learned from these
    played = play_many(weeks, [*(method.rule for method in good), *SIMPLE, untrained])
    for week in zip(*played, strict=True):
        expert, network, *others = (aim(one) for one in week)
        assert max(others) < -100_000
        # At least $14,136. After 10 of its generations the network never had more than $1,829.
        assert min(expert, network) > 10_000


def test_tuning_leaves_the_settings_alone_that_change_nothing_in_this_factory() -> None:
    large = load_factory(ROOT / "data/factory.json")
    assert large.conversions
    not_converting = large.conversions.model_copy(update={"allowed": False})

    def tuned(refuses: bool, converts: bool, rounds: int = 1) -> dict[str, float]:
        conversions = large.conversions if converts else not_converting
        factory = large.model_copy(
            update={"orders_can_be_refused": refuses, "conversions": conversions}
        )
        # Not seed 1: there one setting ends at 1.169 by chance, and it began at 1.17.
        return dict(tune(factory, 2, rounds, weeks=1, say=lambda line: None))

    start = tuned(True, True, rounds=0)
    for_orders = {
        *("new_work_takes_times", "busiest_step_delays_times", "other_work_delays_times"),
        *("busy_minute_costs", "hours_ahead_are_normal"),
    }
    for refuses, converts, unchanged in (
        (False, False, for_orders | {"conversion_must_ease"}),
        (True, False, {"conversion_must_ease"}),
        (False, True, for_orders),
        (True, True, set()),
    ):
        now = tuned(refuses, converts)
        never_tuned = {"help_must_win_hours"}
        assert {name for name in start if now[name] == start[name]} == unchanged | never_tuned


def test_tuning_finds_better_settings_the_same_from_the_same_seed_without_test_weeks() -> None:
    large = load_factory(ROOT / "data/factory.json")

    def quick(seed: int, rounds: int = 4) -> ExpertSettings:
        return tune(large, seed, rounds, weeks=1, say=lambda line: None)

    settings = quick(1)
    with training(large):  # a test week would be refused in here
        assert quick(1) == settings
    assert quick(2) != settings

    # Without any round, tuning gives the settings it starts from.
    rules = [quick(1, rounds=0), settings]
    weeks = Runs(large, "tuning").started(range(1001, 1005))
    before, after = (aim(average(played)) for played in play_many(weeks, rules))
    assert after > before
    # From $9,545 to $16,801 a week. Tuned for points, the seeds 1 to 4 end at $13,376 at most.
    assert after > 15_000
