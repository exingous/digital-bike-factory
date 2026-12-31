"""What customers want moves slowly (D-080): the last weeks say something about the next ones."""

from collections import Counter
from pathlib import Path

from test_money import a_day

from bikefactory.factory import Factory, load_factory
from bikefactory.genetic import begin_evolution
from bikefactory.learning import begin
from bikefactory.orders import MINUTES_PER_DAY, Day, bikes_in_a_row
from bikefactory.rules import ALL_FACTS, LATELY_FACTS, Network, Weights, new_network
from bikefactory.runs import Run, Runs
from bikefactory.simulator import DeliveryEvent, Simulation

DATA = Path(__file__).parents[1] / "data"
WISHES = load_factory(DATA / "factory-with-slow-wishes.json")


def bikes_of_each_week(run: Run) -> list[Counter[str]]:
    """How many bikes of each model were ordered."""
    weeks = [Counter[str]() for _ in range(len(run.days) // 5)]
    for number, day in enumerate(run.days):
        for order in day.orders:
            weeks[number // 5][order.model] += order.quantity
    return weeks


def share(weeks: list[Counter[str]], models: tuple[str, ...]) -> float:
    """Of all bikes of these weeks, how many are of these models."""
    bikes = sum(week.total() for week in weeks)
    return sum(week[model] for week in weeks for model in models) / bikes


def how_far_off(factory: Factory) -> tuple[float, float]:
    """Each Monday somebody says which share of the bikes of the next four weeks will need each kind
    of part: the average of all weeks, or what the last four weeks needed. How far off each is."""
    assert factory.stock is not None
    kinds = [tuple(m.only_for or ()) for m in factory.stock.materials.values() if m.kind_of]
    runs = Runs(factory, "tuning")
    years = [bikes_of_each_week(runs.long_run(number, 52)) for number in range(1, 13)]
    average = [share([week for year in years for week in year], kind) for kind in kinds]
    by_the_average = by_the_last_weeks = 0.0
    for year in years:
        for now in range(4, 49):
            for kind, usual in zip(kinds, average, strict=True):
                to_come = share(year[now : now + 4], kind)
                by_the_average += abs(usual - to_come)
                by_the_last_weeks += abs(share(year[now - 4 : now], kind) - to_come)
    return by_the_average, by_the_last_weeks


def test_the_last_weeks_foresee_the_next_month_better_than_the_average_does() -> None:
    average, last_weeks = how_far_off(WISHES)
    assert last_weeks < 0.9 * average

    # Where each week draws anew, the last weeks only mislead.
    vary = WISHES.orders_vary
    assert vary is not None
    anew = WISHES.model_copy(update={"orders_vary": vary.model_copy(update={"slow_wishes": None})})
    average, last_weeks = how_far_off(anew)
    assert last_weeks > 1.2 * average


def test_kids_bikes_are_asked_for_most_before_christmas() -> None:
    """Without the other ups and downs: the busiest week of the year is week 20, so the quietest one
    is 26 weeks later, week 46, the week of the kids' bikes. Then they are asked for twice as often
    as any of the other 11 models: 2 of 13 bikes. In the busy weeks they are one model of 12."""
    vary = WISHES.orders_vary
    assert vary is not None
    only_the_year = vary.model_copy(update={"model_times": 1, "week_percent": 0})
    runs = Runs(WISHES.model_copy(update={"orders_vary": only_the_year}), "tuning")
    quiet, busy = [], []
    for number in range(1, 7):
        # A week brings as many bikes as its season says, so their number tells the time of year.
        weeks = sorted(bikes_of_each_week(runs.long_run(number, 52)), key=Counter.total)
        quiet += weeks[:3]
        busy += weeks[-3:]

    assert abs(share(quiet, ("Kids",)) - 2 / 13) < 0.02
    assert abs(share(busy, ("Kids",)) - 1 / 12) < 0.02


def test_a_longer_run_begins_like_a_shorter_one() -> None:
    runs = Runs(WISHES, "tuning")
    short, long = runs.long_run(3, 8), runs.long_run(3, 30)

    assert long.days[: len(short.days)] == short.days
    # A run of 3 weeks begins at the same time of the year, so in the same season.
    assert short.seasons_of_weeks
    assert runs.run(3).season == short.seasons_of_weeks[0]


def test_a_training_begins_with_every_fact_and_the_network_reads_what_came_lately() -> None:
    assert len(begin_evolution(WISHES, 1).now.candidates[0]) == len(ALL_FACTS)
    numbers = begin(WISHES, seed=1).now.numbers
    assert len(numbers) == len(new_network(1, with_lately=True).numbers)

    def bought(numbers: tuple[float, ...]) -> list[DeliveryEvent]:
        """In two days of 100 red bikes each, by the network that the training begins with."""
        order = {"quantity": 100, "colour": "red", "deadline": "24:00"}
        days = [Day.model_validate(a_day(order), context={"factory": WISHES}) for _ in range(2)]
        exactly = {bike.id: dict.fromkeys(WISHES.steps, 100) for bike in bikes_in_a_row(days)}
        run = Simulation(WISHES, days, exactly, [])
        run.play(Network(numbers))
        return [event for event in run.log() if isinstance(event, DeliveryEvent)]

    # The rows of the two facts are the last ones of the network, 16 numbers each.
    as_begun = bought(numbers)
    for row in (len(numbers) - 32, len(numbers) - 16):
        assert bought((*numbers[:row], *[5.0] * 16, *numbers[row + 16 :])) != as_begun


def test_whoever_weighs_what_came_lately_buys_for_what_was_ordered_and_not_for_what_will_be() -> (
    None
):
    """100 red bikes are ordered on the first morning, and 1,000 blue ones on the second. Somebody
    who only looks at what came in the last week buys red paint on the first morning, whatever comes
    on the second one."""
    # With room for all of it: else what is bought first would leave none for the paint.
    assert WISHES.stock is not None
    stock = WISHES.stock.model_copy(update={"warehouse_m3": 3_000})
    factory = WISHES.model_copy(update={"stock": stock})
    last_week = next(iter(LATELY_FACTS))
    weights = Weights(dict.fromkeys(ALL_FACTS, 0.0) | {last_week: 1.0})

    def bought_on_the_first_morning(colour_of_the_second: str) -> dict[str, int]:
        days = [
            Day.model_validate(a_day(*orders), context={"factory": factory})
            for orders in (
                [{"quantity": 100, "colour": "red", "deadline": "24:00"}],
                [{"quantity": 100, "colour": colour_of_the_second, "deadline": "24:00"}] * 10,
            )
        ]
        exactly = {bike.id: dict.fromkeys(factory.steps, 100) for bike in bikes_in_a_row(days)}
        run = Simulation(factory, days, exactly, [])
        run.play(weights)
        bought: Counter[str] = Counter()
        for event in run.log():
            if isinstance(event, DeliveryEvent) and event.what == "bought":
                if event.minute >= MINUTES_PER_DAY:
                    break
                bought[event.delivery.material] += event.delivery.amount
        return bought

    bought = bought_on_the_first_morning("blue")
    # Both colours are filled up alike before the first order: what is more is for the orders.
    assert bought["Paint red"] > 2 * bought["Paint blue"]
    assert bought_on_the_first_morning("black") == bought
