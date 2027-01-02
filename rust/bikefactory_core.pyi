"""What Python can call in the Rust code. Written by hand: keep it equal to src/python.rs.

The dicts are the structs of src/factory.rs, src/call_in.rs, src/carts.rs, src/conversion.rs,
src/express.rs, src/large.rs, src/made_up.rs, src/map.rs, src/money.rs, src/reputation.rs,
src/score.rs, src/seasonal.rs, src/seasons.rs, src/stays.rs and src/stock.rs, which explain each
key.
"""

from collections.abc import Mapping, Sequence
from typing import Any, Literal, NotRequired, TypedDict

class _Shift(TypedDict):
    start: int
    end: int

class _Worker(TypedDict):
    shift: _Shift
    speeds: Sequence[float | None]

class _ScoreRules(TypedDict):
    rush_order_counts: int
    late_order_wins: float
    hours_late_to_win_nothing: int

class _Drawing(TypedDict):
    rows: Sequence[str]
    metres_per_square: int
    steps: Sequence[tuple[str, str]]
    machines: Sequence[tuple[str, int]]

class _Carts(TypedDict):
    number: int
    metres_per_minute: int
    map: _Drawing

class _LatePenalty(TypedDict):
    each_day: int
    at_most: int

class _EachDay(TypedDict):
    wages: int
    rent: int
    wear_of_the_machines: int
    insurance_and_office: int

class _Money(TypedDict):
    """Amounts in cents."""

    prices: Sequence[int]
    materials: Sequence[int]
    rush_order_pays_percent_more: int
    late_order_costs_percent: _LatePenalty
    paint_for_a_colour_change: int
    energy_for_a_machine_hour: int
    repair_parts: Sequence[int]
    hour_of_work_after_the_shift: int
    conversion_of_a_machine: int
    each_day: _EachDay

class _Conversions(TypedDict):
    families: Sequence[Sequence[int]]
    minutes: int
    missed_after_minutes: int

class _ExpressParts(TypedDict):
    minutes: int
    price: int

class _MechanicStays(TypedDict):
    at_most_minutes: int
    price_of_an_hour: int

class _MechanicCalledIn(TypedDict):
    minutes: int
    paid_at_least_minutes: int
    price_of_an_hour: int
    rest_minutes: int

class _Material(TypedDict):
    step: int
    colour: int | None
    needs: Sequence[int]
    place: tuple[int, int]
    used_on_a_usual_day: int
    buy_for_days: int
    normal_days: int
    express_days: int

class _Stock(TypedDict):
    warehouse_cm3: int
    express_percent_more: int
    materials: Sequence[_Material]

class _Reputation(TypedDict):
    starts_at: float
    falls_if_all_are_late: float
    rises_if_none_is_late: float
    bikes_per_day: int

class _LargeMachine(TypedDict):
    machine: int
    also: Sequence[int]
    in_one_go: bool
    bikes: int
    people: int
    minutes: int | None
    paint_change_minutes: int | None

class _SeasonalShift(TypedDict):
    shift: _Shift
    people: Sequence[int]

class _Seasonal(TypedDict):
    price_of_an_hour: int
    bikes_per_day: int
    shifts: Sequence[_SeasonalShift]

class _LearnedSpeeds(TypedDict):
    usual_jobs_at_the_start: int
    jobs_that_count: int

class _Lessons(TypedDict):
    lessons_needed: int
    percent_longer: int
    first_speed: float
    jobs_to_usual_speed: int

class _Factory(TypedDict):
    machine_steps: Sequence[int]
    base_minutes: Sequence[Sequence[int | None]]
    workers: Sequence[_Worker]
    places: Sequence[int | None]
    carts: _Carts | None
    mechanics: Sequence[_Shift]
    open_minutes: int
    paint_step: int
    paint_change_minutes: int
    score: _ScoreRules
    usual_work: Sequence[float]
    conversions: _Conversions | None
    express_parts: NotRequired[_ExpressParts]
    mechanic_stays: NotRequired[_MechanicStays]
    mechanic_called_in: NotRequired[_MechanicCalledIn]
    stock: NotRequired[_Stock]
    reputation: NotRequired[_Reputation]
    large_machines: NotRequired[Sequence[_LargeMachine]]
    people_may_wait: NotRequired[bool]
    seasonal: NotRequired[_Seasonal]
    learned_speeds: NotRequired[_LearnedSpeeds]
    lessons: NotRequired[_Lessons]
    money: _Money | None

class _Order(TypedDict):
    model: int
    release: int
    deadline: int
    colour: int | None
    rush: bool

class _BreakdownToCome(TypedDict):
    minute: int
    machine: int
    size: int
    hands_on_minutes: int
    wait_for_part_minutes: int

class _Run(TypedDict):
    factory: _Factory
    orders: Sequence[_Order]
    percents: Sequence[Sequence[int]]
    breakdowns: Sequence[_BreakdownToCome]
    needs_reputation: Sequence[float]
    plan: _Plan

class _Illness(TypedDict):
    worker: int
    first_day: int
    days: int

class _Plan(TypedDict):
    days: int
    days_with_orders: int
    season: int
    illnesses: list[_Illness]
    seasons_of_weeks: NotRequired[list[int]]  # only a long run (src/long_run.rs)

class _BreakdownSize(TypedDict):
    average_per_day: float
    hands_on_minutes: tuple[int, int]
    wait_for_part_minutes: tuple[int, int]

class _DueAfter(TypedDict):
    calm: tuple[float, float]
    normal: tuple[float, float]
    hard: tuple[float, float]
    rush: tuple[float, float]

class _SlowWishes(TypedDict):
    like_last_week_percent: int
    busiest_week_of_the_year: int
    weeks_before_and_after: int
    times_of_the_year: list[tuple[int, tuple[int, float]]]  # (model, (week, times))

class _OrdersVary(TypedDict):
    season_percent: int
    week_percent: int
    model_times: float
    slow_wishes: NotRequired[_SlowWishes]

class _IllnessNumbers(TypedDict):
    people: int
    days_a_year: float
    working_days: tuple[int, int]

class _Luck(TypedDict):
    models: int
    colours: int
    steps: int
    machines: int
    open_minutes: int
    bikes_per_day: int
    orders_by_size: Sequence[tuple[int, int]]
    percent_on_monday_morning: float
    last_arrival: int
    rush_percent: float
    due_after_working_days: _DueAfter
    step_time_variation_percent: float
    breakdowns: Sequence[_BreakdownSize]
    orders_vary: NotRequired[_OrdersVary]
    illness: NotRequired[_IllnessNumbers]

# How many bikes, model, release, deadline, colour, rush.
_MadeUpOrder = tuple[int, int, int, int, int | None, bool]
# Order, worker, machine, step, planned minutes, paint change minutes.
_Trio = tuple[int, int, int, int, int, int]
# Machine, mechanic, size, broken since, minutes left.
_Repair = tuple[int, int, int, int, int]
# Machine, mechanic, old step, new step.
_Conversion = tuple[int, int, int, int]
# Machine, when the van is there, when the usual part is there.
_ExpressPart = tuple[int, int, int]
# Machine, mechanic, when he is there, when our own one would come, minutes of the repair.
_Call = tuple[int, int, int, int, int]
# Order, the machine it is on, the step it has to go to.
_Blocked = tuple[int, int, int]
# Order, cart, machine, next step, metres empty, metres loaded, fetches the bike, arrives.
_Ride = tuple[int, int, int, int, int, int, int, int]
# Reputation, due, late, ordered, stayed away, lost: see src/reputation.rs.
_Week = tuple[float, int, int, int | None, float, int]
# Material, amount, paid, by express, when it arrives.
_Delivery = tuple[int, int, int, bool, int]
# Order, material, amount.
_Used = tuple[int, int, int]
# Minute, machine, size, hands-on minutes, wait for part minutes.
_Breakdown = tuple[int, int, int, int, int]

# Minute, what happened, to what, and for a choice the number of options.
_JobEvent = tuple[
    int, Literal["choice", "helps", "goes in too", "start", "pause", "end"], _Trio, int | None
]
_BlockedEvent = tuple[int, Literal["blocked", "spot taken", "moved on"], _Blocked, None]
_RideEvent = tuple[int, Literal["cart sent"], _Ride, None]
_RepairEvent = tuple[
    int, Literal["sent", "stopped", "stays", "came in", "repaired"], _Repair, int | None
]
_BreakdownEvent = tuple[int, Literal["breakdown"], _Breakdown, None]
_ConversionEvent = tuple[
    int, Literal["converting", "converted", "not converted"], _Conversion, int | None
]
_ExpressEvent = tuple[int, Literal["express part"], _ExpressPart, None]
_CallEvent = tuple[int, Literal["called in"], _Call, None]
_DeliveryEvent = tuple[int, Literal["bought", "delivered"], _Delivery, None]
_UsedEvent = tuple[int, Literal["used"], _Used, None]
# The order that waits, or None if none does any more, and the material.
_MissingEvent = tuple[int, Literal["missing", "there again"], tuple[int | None, int], None]
# Is it a worker, or a mechanic? Then the place in the list of those.
_WaitEvent = tuple[int, Literal["waits", "waits no more"], tuple[bool, int], None]

# The week, the shift among those with seasonal people, and how many of them come.
_MachineEvent = tuple[
    int,
    Literal[
        "machine ordered",
        "machine delivered",
        "machine taken down",
        "machine moved",
        "machine on sale",
        "machine sold",
    ],
    tuple[int, tuple[int, int] | None, int | None, int | None],
    None,
]
_AskedForEvent = tuple[int, Literal["asked for"], tuple[int, int, int], None]
_IllEvent = tuple[int, Literal["ill"], int, None]
# How many, the step, the minutes after the opening when their shift starts, and when they start.
_HiredEvent = tuple[int, Literal["hired"], tuple[int, int, int, int], None]
_JoinsEvent = tuple[int, Literal["joins"], int, None]
_LeavesEvent = tuple[int, Literal["leaves"], int, None]
# How many were asked for, how many left, and the minutes after the opening when their shift starts.
_FewerLeftEvent = tuple[int, Literal["fewer left"], tuple[int, int, int], None]
# The morning, what was asked, the step and the shift if the question has one, how many,
# what it costs in cents (below 0: it brings money), and the facts behind it.
_Decision = tuple[int, str, int | None, int | None, int, int, list[float]]
_DecidedEvent = tuple[int, Literal["decided"], _Decision, None]
# The job, who learns along, and the number of this lesson.
_LessonEvent = tuple[int, Literal["lesson", "lesson over"], tuple[_Trio, int, int], int | None]

# What money can do now for a broken machine, named as in the log.
_Help = (
    tuple[Literal["express part"], _ExpressPart]
    | tuple[Literal["called in"], _Call]
    | tuple[Literal["stays"], _Repair]
)

# Score, share of the bikes on time, hours in the factory, colour changes, profit.
_Summary = tuple[float, float, float, int, float | None]

_Reason = Literal[
    "sale",
    "materials",
    "late",
    "paint",
    "energy",
    "repair parts",
    "express part",
    "work after the shift",
    "mechanic who stays",
    "mechanic called in",
    "conversion",
    "wages",
    "rent",
    "wear of the machines",
    "insurance and office",
    "express material",
    "material left",
    "lost customers",
    "seasonal people",
    "machine bought",
    "machine sold",
    "worth of a bought machine",
    "worth of a sold machine",
    "unfinished bikes",
    "hiring",
    "leaving",
]
# Minute, reason, cents, order, machine.
_Entry = tuple[int, _Reason, int, int | None, int | None]

# Profit, score, share of the bikes on time, hours in the factory, colour changes: of one week.
_Played = tuple[float, float, float, float, float]

class _TrainingFile(TypedDict):
    about: dict[str, Any]
    now: dict[str, Any]
    generations: NotRequired[Sequence[Any]]

class _Network(TypedDict):
    numbers: Sequence[float]  # in the order of src/network.rs

# A name, the settings of the expert rule (src/expert.rs), one weight for each fact of
# `facts_of(0)`, then maybe of `facts_of(1)` and so on, or a network.
_Rule = str | Mapping[str, float] | Sequence[float] | _Network

class _Tried(TypedDict):
    """A machine that was bought or sold, to see what it brings. Amounts a week, but the prices."""

    is_sale: bool
    name: str
    sentence: str  # as after `--change`
    price: float
    sold_for: float
    is_too_expensive: bool
    extra: float  # profit
    margin: float
    pays: bool  # clearly
    costs: bool  # clearly
    wears_off: float
    weeks_until_it_is_there: float
    weeks_until_paid_back: float | None  # None: never, or that isn't clear

class _Advice(TypedDict):
    found: Sequence[_Tried]  # what to do, one after the other
    there_may_be_more: bool
    only_looked_good: _Tried | None  # the runs that judge didn't confirm it
    money_left: float
    tried: Sequence[_Tried]  # each one alone in the factory of today
    chosen_on: int
    judged_on: int
    orders_vary: bool

_Weeks = Sequence[float]  # how one game went

class _Compared(TypedDict):
    before: float
    after: float
    difference: float  # after, less before
    margin: float

class _OneMethod(TypedDict):
    profit: _Compared  # of a week
    late_orders: _Compared  # in a week
    on_time: _Compared  # bikes of 100

class _Answer(TypedDict):
    changes: Sequence[str]  # each sentence again, with all that was left out
    methods: Sequence[_OneMethod]  # in the order of the rules
    runs: int

class _Cost(TypedDict):
    """Without somebody, less with. Over endless runs it would be within the margin of the average,
    95 times out of 100."""

    average: float | None  # None: it isn't clear that it costs anything
    margin: float
    at_most: float

class _Costs(TypedDict):
    money: _Cost
    late_orders: _Cost
    work_days: _Cost  # more working days until all orders are done

class _BestLesson(TypedDict):
    learner: str
    step: str
    saves: _Costs

class _Absence(TypedDict):
    days: int | None  # None: gone for good, and the costs are those of a week. Else all of it
    runs: int
    lessons_needed: int
    costs: _Costs
    lessons_tried: int
    best_lesson: NotRequired[_BestLesson]

class _KnownStep(TypedDict):
    step: str
    can_take_over: Sequence[str]

class _FewKnow(TypedDict):
    step: str
    people: Sequence[str]

class _Skills(TypedDict):
    name: str
    shift: str
    is_mechanic: bool
    steps: Sequence[_KnownStep]
    other_mechanics: Sequence[str]  # of the shift. Empty for anybody else
    few_know: Sequence[_FewKnow]  # the steps that only one or two of the shift know, or nobody

def facts_of(kind: int) -> list[tuple[str, str, float, float, float]]:
    """What the AI sees of this kind of choice (src/facts.rs): name, group, what the number is
    divided by, lowest and highest value. 0: of a job, then of a repair. The others only count where
    the factory has that kind of choice, or one after it (src/training_file.rs)."""

def factory_mistakes(factory: object) -> list[tuple[str, str]]:
    """All that can't work in this factory, as `json` has read its file: where, and a sentence
    (src/check.rs)."""

def factory_numbers(factory: object) -> _Factory:
    """What the simulator needs, of a factory without mistakes as `json` has read its file
    (src/numbers.rs)."""

def director_opens(
    director: str, data: object, size: tuple[int, int], money: float, curve: str
) -> tuple[Any, int, int, int, list[_Decision]]:
    """The director fills an empty hall: the factory file, what its machines and 4 weeks of wages
    cost and what is left, in cents, and what was decided."""

def director_facts(file: object, money: float) -> list[tuple[str, list[float]]]:
    """What a director would know of each question about a factory file before its first morning."""

def luck_numbers(factory: object) -> _Luck:
    """What it takes to make up runs for it. Without `new_orders` only its breakdowns make sense."""

def page_numbers(factory: object) -> dict[str, object]:
    """What a page draws, with both of them in it. ValueError without a map, new orders or money."""

def factory_limits() -> list[tuple[list[str], str, float]]:
    """Every limit of a number and of a length in the factory file: where, the word of JSON Schema
    for it, and the number (src/format.rs). `*` is each one of a list, or of the names in there."""

def materials(
    factory: object,
) -> list[tuple[int, int | None, list[int], tuple[int, int], int]]:
    """What bikes need of each material, in a factory without mistakes (src/needs.rs): its place in
    the file, its colour, what a bike of each model needs, the cm³ that hold such an amount, and
    what a usual day uses."""

def play_games(runs: Sequence[Simulation], rules: Sequence[_Rule], cores: int) -> list[_Summary]:
    """The first run played with the first rule, the second with the second, and so on. Plays copies
    of the runs, on several cores at once."""

def network_scores(
    numbers: Sequence[float],
    are_repairs: bool,
    facts: Sequence[float],
) -> list[float]:
    """The score the network gives each option of one choice. `facts`: all those of the first
    option, then of the second, and so on, already divided and limited."""

def new_network(seed: int, choices: int) -> list[float]:
    """Random numbers: it has learned nothing (src/learning.rs). `choices`: for how many of
    the kinds in `kinds_of_choices` (src/training_file.rs) it gets numbers, from the first on."""

def open_factory(
    data: object,
    size: tuple[int, int],
    money: float,
    bikes_per_day: int,
    machines: list[tuple[str, int]],
    people: list[tuple[str, str, int]],
) -> tuple[dict[str, Any], int, int, int]:
    """A whole factory file for an empty hall of `size` metres, what its machines cost, what 4
    weeks of wages cost, and what is left, in cents. `machines`: offer and number. `people`: shift,
    step, number. A ValueError says why it can't be (src/open.rs)."""

def reckon_factory(
    data: object, bikes_per_day: int
) -> tuple[list[tuple[str, int]], list[tuple[str, str, int]]]:
    """The machines and people that so many bikes a day need (src/open.rs)."""

FITTED: list[tuple[str, float, float, float]]  # name, lowest, highest and start (src/weeks.rs)

class InWeeks:
    """The quick factory that thinks in weeks (src/weeks.rs)."""

    def __init__(self, file: object, run: MadeUpRun) -> None: ...
    def play(
        self, plan: list[str], numbers: list[float] | None = None
    ) -> tuple[float, float, float]:
        """Profit a week, share of the finished bikes in time, and finished bikes.
        `numbers`: instead of those of the expert rule, in the order of `FITTED`.
        A ValueError says why a plan can't be."""

def factory_fingerprint(factory: object) -> str:
    """Another one as soon as anything in the factory is another that can change a choice
    (src/fingerprint.rs). `factory` as `json` has read its file, without mistakes."""

def facts_fingerprint(factory: object) -> str:
    """The same for the facts that whoever learns in this factory gets to see."""

def kinds_of_choices(factory: object) -> int:
    """The last kind of choice that there is in this factory, 0 to `KINDS_OF_CHOICES`."""

def can_choose(rule: _Rule, choice: str) -> bool:
    """Whether it has an answer of its own to the questions about these facts (src/who_can.rs)."""

def choices_left_out(factory: object, rule: _Rule) -> list[str]:
    """Of the choices that the factory asks for, those that the rule has no answer to."""

def learned_from_few(rule: _Rule) -> bool:
    """Whether it learned before D-052 (src/published.rs)."""

def are_all_the_facts(names: Sequence[str]) -> bool:
    """Whether a file of weights names all the facts that somebody can have learned."""

def is_large(machine: object) -> bool:
    """Whether this machine of a factory file does more than an ordinary one (src/check.rs)."""

def steps_of_a_job(
    steps: Sequence[str],
    of_machine: Sequence[str],
    in_one_go: bool,
    of_model: Sequence[str],
    first: str,
) -> list[str]:
    """The steps that a job does which begins with `first` (src/large.rs)."""

def are_todays_facts(fingerprint: str) -> bool:
    """Whether the program still shows them, in this factory or in another."""

def runs_fingerprint(luck: _Luck, has_reputation: bool) -> str:
    """The same for what is drawn for one made-up run."""

def differences(was: dict[str, Any], wanted: dict[str, Any]) -> list[str]:
    """Why a training is not the wanted one, a sentence for each reason (src/training_file.rs). Of
    both: what they are `about`."""

def middle_training(profits: Sequence[float]) -> int | None:
    """The place of the training that is published: the middle one by its profit (D-037)."""

def margin_of(gaps: Sequence[float]) -> float:
    """The 95% margin of the average of these gaps, one for each run (src/margin.rs)."""

def margin_of_trainings(
    gaps: Sequence[float], mine: Sequence[float], theirs: Sequence[float]
) -> float:
    """The same for the average of several trainings (D-037). `mine`, `theirs`: the average of each
    training, or a single one."""

def verdict(average: float, margin: float) -> Literal["better", "worse", "tie"]:
    """A gap within the margin is a tie."""

def best_generation(profits: Sequence[float]) -> int | None:
    """The place of the one whose leader is kept."""

def begin_network(
    factory: object, seed: int, start: tuple[str, Sequence[float]] | None
) -> _TrainingFile:
    """The file of a new training. `start`: what to call the network that it goes on with, and its
    numbers. `None`: from nothing. Raises ValueError if no weeks can be made up for the factory."""

def begin_genetic(factory: object, seed: int, generations: int, weeks: int) -> _TrainingFile:
    """The same of the genetic algorithm. Each candidate gets so many `weeks` of orders in each
    generation."""

GENERATIONS: int  # of a training, if nobody says otherwise
WEEKS_A_CANDIDATE: int  # of orders in each generation, the same
JUDGING_RUNS: tuple[int, int]  # the first tuning run that judges, and the one after the last
UNSEEN_RUNS: tuple[int, int]  # the same, of those that nobody has used before
MINUTES_PER_DAY: int
TRAININGS_WITH_A_MARGIN: tuple[int, int]  # the fewest and the most
WORKING_DAYS: int  # in a week
MOST_BIKES_IN_AN_ORDER: int  # also of one in a day file
WEEKS: int  # with new orders, one after the other, in each made-up run
DAYS_TO_FINISH: int  # after them, without new orders
MOST_WEEKS: int  # that a long run can have
USUAL_SEASON: int  # what it brings, in percent: 100
KINDS_OF_CHOICES: int  # beside the next job and the next repair
AIM: str  # what everybody plays for, by its name
NO_AIM: str  # the sentence for a factory in which nobody can
OPEN_TRAININGS: str  # the environment variable that says how many trainings are open

class PoolError(RuntimeError):
    """A test run asked for during training, or a training run outside of it."""

# What happens in the world of a long run (src/world.rs). Python only hands it back.
_World = dict[str, object]

class MadeUpRun:
    """One that nobody has played yet (src/made_up.rs). Raises PoolError. `days`: with orders."""

    def __init__(self, numbers: _Luck, pool: str, number: int, kind: str, days: int) -> None: ...
    @staticmethod
    def long(
        numbers: _Luck, pool: str, number: int, kind: str, weeks: int, curve: str | None
    ) -> MadeUpRun:
        """So many weeks of orders, over on the last day (src/long_run.rs). Raises PoolError, or
        ValueError for a curve that makes no sense."""
    def orders(self) -> list[_MadeUpOrder]:
        """By time, with minutes from the first morning."""
    def in_their_days(self) -> list[tuple[int, str, int, int]]:
        """Where each of these orders stands as a day file has it: its day from 0, its name there,
        and when it arrives and is due, from the opening of that day."""
    def needs_reputation(self) -> list[float]:
        """Of each of these orders."""
    def season(self) -> int:
        """What it brings, in percent of what is usual (src/seasons.rs)."""
    def seasons_of_weeks(self) -> list[int] | None: ...
    def world(self) -> _World | None:
        """What happens in the world of a long run (src/world.rs), for `Simulation`."""
    def surprises(self) -> list[tuple[int, str, int]]:
        """Of each thing that happens: the week from 1, "demand", "price", "wages" or "large order",
        and how large, in percent or days of orders. For whoever judges a run afterwards."""
    def percents(self) -> list[list[int]]: ...
    def breakdowns(self) -> list[_Breakdown]: ...
    def illnesses(self) -> list[tuple[int, int, int]]:
        """Worker, first day from 0, how many days."""
    def start(
        self,
        factory: _Factory,
        changes: Changes | None = None,
        past_jobs: PastJobs | None = None,
    ) -> Simulation: ...

class PastOrders:
    """The orders of a table, as text (src/past_orders.rs). Raises ValueError, with one line for
    each thing in it that makes no sense."""

    def __init__(self, text: str, factory: object) -> None: ...
    def in_words(self) -> str:
        """How many orders, and from when to when."""
    def left_out(self) -> str | None:
        """What can't be played, and why."""
    def bikes_per_day(self) -> int:
        """On average."""
    def weeks(self) -> int: ...
    def run(self, numbers: _Luck, seed: str) -> MadeUpRun: ...

def step_times(bikes: int, steps: int, typical_gap: float, seed: str) -> list[list[int]]:
    """For days that were not made up: the percents of each step of each bike."""

def breakdowns(
    sizes: Sequence[_BreakdownSize], machines: int, open_minutes: int, days: int, seed: str
) -> list[_Breakdown]:
    """For days that were not made up."""

def illnesses(numbers: _Luck, days: int, seed: str) -> list[tuple[int, int, int]]:
    """For days that were not made up, as in `MadeUpRun`."""

# The times and the orders of a day (src/orders.rs).
def minute_of_day(clock: str) -> int:
    """ "08:30" from midnight. ValueError if it is no time of a day."""

def opens(starts: Sequence[str]) -> str:
    """When the factory opens: the start of its first shift."""

def open_minutes(opens: str) -> int:
    """How long it is open each day."""

def since_opening(clock: str, opens: str) -> int:
    """A time of a day file, in minutes since the factory opened. ValueError if it is before."""

def unknown_model(model: str, known: Sequence[str]) -> str | None:
    """What is wrong with the model of an order, or None."""

def no_paint(colour: str | None, bought: Sequence[str], by_colour: bool) -> str | None:
    """What is wrong with the colour of an order where paint is bought by colour, or None."""

def due_too_early(order: str, release: int, deadline: int) -> str | None:
    """What is wrong with an order that is due before it has arrived, or None."""

def bike_names(order: str, quantity: int) -> list[str]:
    """ "O3-1", "O3-2" and so on, or that of the order if it is only one."""

def day_mistakes(bikes: Sequence[str], says_where_from: bool) -> list[str]:
    """What is wrong with a day as a whole: the names of its bikes, its seed or source."""

def in_a_run(order: str, day: int, days: int) -> tuple[str, int]:
    """Its name in a run of so many days, and the minutes before its day, from 1, begins."""

def weeks_of_orders(brings_orders: Sequence[bool]) -> int:
    """How many working weeks bring new orders, at least 1."""

def minutes_for_job(base_minutes: float, speed: float) -> int:
    """Whole minutes for a job: base minutes / worker speed, rounded up (D-009).

    Raises ValueError if the minutes are not a whole number from 1 up, or if the speed is
    not above 0.
    """

class FloorMap:
    """The map of the factory (src/map.rs). Raises ValueError with one line per mistake."""

    def __init__(self, factory: object) -> None: ...
    def signs(self) -> list[str]:
        """Of the machines as in the factory file, then of the area of each step, then IN and OUT.
        Only Rust works them out."""
    def metres(self, from_: str, to: str, /) -> int:
        """Along the aisles, between two signs of the map, like "C1" and "w"."""

class Training:
    """One that goes on (src/training.rs). Raises ValueError if it can't in this factory, and says
    why. `factory`: as `json` has read its file. `generations`: so many are over. A lesson is
    played, then the judging runs, then the next lesson, and so on."""

    def __init__(
        self,
        factory: object,
        judging_runs: Sequence[int],
        file: _TrainingFile,
        generations: int,
    ) -> None: ...
    def play(self, cores: int) -> list[_Played]:
        """All the games that it needs now. Raises PoolError outside of a training."""
    def go_on(self, played: Sequence[_Played]) -> dict[str, Any] | None:
        """Learns from these games. If the generation is over now, gives it as it stands in the
        file, but for the `seconds`."""
    def now(self) -> dict[str, Any]: ...

class Advice:
    """The search for the machine to buy or to sell first (src/advice.rs). Raises ValueError if
    there is nothing to try. `file`: the factory as `json` has read it. `judging`: how many runs
    judge."""

    def __init__(
        self, file: object, factory: _Factory, luck: _Luck, rule: _Rule, judging: int
    ) -> None: ...
    def games(self) -> int:
        """How many it needs now."""
    def play(self, first: int, how_many: int, cores: int) -> list[float]:
        """What each of these games earns in a week."""
    def go_on(self, earned: Sequence[float]) -> _Advice | None:
        """Learns from all its games. Gives the advice when it is over."""

class WhatIf:
    """The same runs with and without what the boss imagines (src/what_if.rs). Raises ValueError if
    one of the changes can't be done. `file`: the factory as `json` has read it."""

    def __init__(
        self,
        file: object,
        factory: _Factory,
        luck: _Luck,
        rules: Sequence[_Rule],
        changes: Sequence[str],
        runs: int,
    ) -> None: ...
    def games(self) -> int:
        """How many it needs."""
    def play(self, first: int, how_many: int, cores: int) -> list[_Weeks]:
        """How each of these games went."""
    def answer(self, played: Sequence[_Weeks]) -> _Answer:
        """Needs all its games."""

def week_of_the_website(
    file: object,
    factory: _Factory,
    luck: _Luck,
    number: int,
    changes: Sequence[str],
    rule: _Rule,
) -> tuple[float, int, list[str]]:
    """One week of the website with these changes: profit, late bikes, the changes in words."""

def skills(file: object, name: str) -> _Skills | None:
    """What one can say of a person without playing. None: nobody has this name."""

class Absence:
    """The same runs with and without one person (src/absence.rs). Raises ValueError if nobody has
    this name. `file`: the factory as `json` has read it. `days`: None for good."""

    def __init__(
        self,
        file: object,
        rule: _Rule,
        usual_lessons: object,
        name: str,
        days: int | None,
        runs: int,
    ) -> None: ...
    def games(self) -> int:
        """How many it needs now. 0: it is over."""
    def play(self, first: int, how_many: int, cores: int) -> list[_Weeks]:
        """How each of these games went."""
    def go_on(self, played: Sequence[_Weeks]) -> _Absence:
        """Learns from all its games. Gives all that is known by then."""

class Changes:
    """What the boss buys, moves and sells during a run, in sentences. rust/src/changes.rs reads
    them. `days`: all of them, and those that can bring orders."""

    def __init__(
        self,
        factory: Mapping[str, Any],
        sentences: Sequence[str],
        days: tuple[int, int],
        whose_luck: str,
        director: tuple[str, str | None] | None = None,
    ) -> None:
        """`director`: who decides on Mondays, "rule", "try" or "untrained", and the bikes of
        a usual day as typed (see `MadeUpRun.long`)."""
    def bought(self) -> list[tuple[str, str]]:
        """The name of each machine, and that of the offer."""
    def newcomers(self, factory: Mapping[str, Any]) -> list[tuple[str, str]]:
        """Of those whom it plans to hire, in the order in which they come: name and shift."""

class PastJobs:
    """The finished jobs of a table, as text (src/past_jobs.rs). Raises ValueError, with one line
    for each thing in it that makes no sense."""

    def __init__(self, text: str, factory: object) -> None: ...
    def in_words(self) -> str:
        """How many jobs, and from when to when."""
    def left_out(self) -> str | None:
        """What says nothing about the people here, and why."""

class _DayAccounts:
    bikes: int
    comes_in: int
    goes_out: int

class _ModelAccounts:
    bikes: int
    sales: int
    own_costs: int
    share: int
    profit: int

class _Accounts:
    """A run in cents, added up (src/accounts.rs). `totals` and `times` have every reason."""

    totals: dict[_Reason, int]
    times: dict[_Reason, int]
    days: list[_DayAccounts]
    models: list[tuple[int, _ModelAccounts]]
    paid_days: tuple[int, int]
    bikes: int
    profit: int
    every_day: int
    left: int
    lateness_cost: int
    left_if_on_time: int
    bikes_needed: int | None

class Years:
    """A long run that is over and has kept no events (src/years.rs). `run`: a long run at its first
    choice, which stays as it is."""

    def __init__(self, run: Simulation, rule: _Rule) -> None: ...
    def weeks(self) -> int: ...
    def decisions(self) -> list[_Decision]:
        """All that the director decided, in all weeks."""
    def week(self, week: int) -> Simulation:
        """This week played again, from 0: its log holds only the events of the week."""

    def people(self) -> Simulation:
        """A run whose log has only who was hired, came and left, in all weeks."""

    def accounts(self) -> _Accounts | None: ...
    def summary(self) -> _Summary | None: ...
    def came(self) -> list[bool]: ...
    def finish_minutes(self) -> list[int | None]: ...
    def minutes_late(self) -> list[int]: ...
    def on_time(self) -> list[bool]: ...
    def reputation(self) -> list[_Week] | None: ...
    def weeks_of_bikes(self) -> list[list[int]]:
        """Each week: the bikes ordered, those built, and those left at its end."""

class Simulation:
    """A run being played, in numbers. `bikefactory.simulator` is the same with names."""

    def __init__(
        self,
        factory: _Factory,
        orders: Sequence[_Order],
        percents: Sequence[Sequence[int]],
        breakdowns: Sequence[_BreakdownToCome],
        needs_reputation: Sequence[float],
        plan: _Plan,
        changes: Changes | None,
        past_jobs: PastJobs | None,
        world: _World | None = None,
    ) -> None: ...
    def what_happened(self) -> list[tuple[int, str]]:
        """What has happened in the world by now: the week, from 1, and what."""
    def decisions(self) -> list[_Decision]:
        """What the director decided until now."""
    def ideas(
        self, week: int
    ) -> list[tuple[str, int | None, int | None, int, float, float, bool]]:
        """What the director tried on the Monday of this week, from 0, the best first: what is asked,
        step, shift, how many, the gain of a week and its standard error in cents, and whether it is
        clear. Only of the last two Mondays with ideas."""
    def added(self) -> tuple[list[tuple[str, str]], list[int]]:
        """The name and the offer of each machine that the director has bought, and when the shift
        of each worker starts, the new ones at the end."""
    def copy(self) -> Simulation: ...
    def now(self) -> int: ...
    def season(self) -> int:
        """What it brings, in percent of what is usual."""
    def all_that_is_known(self) -> str: ...
    def how_near(self) -> list[float] | None: ...
    def ends_by_the_clock(self) -> bool: ...
    def repairs(self) -> list[_Repair]: ...
    def to_plan(self) -> tuple[int, int] | None:
        """A week, from 0, and a shift among those with seasonal people."""
    def ask_for(self, people: int) -> None: ...
    def to_buy(self) -> int | None:
        """The material that can be bought now, by its place in the factory file."""
    def buy(self, by_express: int, normally: int) -> None: ...
    def help(self) -> _Help | None: ...
    def asks_about_carts(self) -> bool: ...
    def say_for_carts(self, may_wait_beside: bool) -> None: ...
    def choices_made(self) -> list[int]: ...
    def conversions_unseen(self) -> int: ...
    def pay_for_help(self, yes: bool) -> None: ...
    def conversions(self) -> list[_Conversion]: ...
    def convert(self, place: int | None) -> None: ...
    def could_learn(self) -> tuple[_Trio, list[int]] | None: ...
    def teach(self, place: int | None) -> None: ...
    def who_taught_whom(self) -> list[tuple[int, int, int, int]]:
        """Learner, step, teacher, how many lessons."""
    def speeds(self) -> list[list[float | None]]:
        """Of each worker at each step now, as far as anybody knows."""
    def trios(self) -> list[_Trio]: ...
    def may_start(self) -> bool: ...
    def choose(self, place: int | None) -> None: ...
    def may_wait(self) -> bool: ...
    def send_mechanic(self, place: int | None) -> None: ...
    def play(self, rule: _Rule, stop_at: int | None) -> None: ...
    def stock(self) -> list[tuple[int, list[_Delivery]]]:
        """Each material, in the order of the factory file: what is there and what is on its way."""
    def came(self) -> list[bool]:
        """Of each order: it did not need a better reputation than the factory had."""
    def reputation(self) -> list[_Week] | None: ...
    def a_bike_leaves(self) -> float | None: ...
    def finish_minutes(self) -> list[int | None]: ...
    def minutes_late(self) -> list[int]: ...
    def on_time(self) -> list[bool]: ...
    def score(self) -> float | None: ...
    def summary(self) -> _Summary | None: ...
    def entries(self) -> list[_Entry] | None: ...
    def accounts(self) -> _Accounts | None: ...
    def counted(self) -> dict[str, Any]:
        """All that is counted of a run that is over (src/counted.rs)."""
    def wages_go_on(self) -> tuple[int, int]: ...
    def log(
        self,
        since: int = 0,
    ) -> list[
        _JobEvent
        | _BlockedEvent
        | _RideEvent
        | _RepairEvent
        | _BreakdownEvent
        | _ConversionEvent
        | _ExpressEvent
        | _CallEvent
        | _DeliveryEvent
        | _UsedEvent
        | _MissingEvent
        | _WaitEvent
        | _AskedForEvent
        | _IllEvent
        | _LessonEvent
        | _MachineEvent
        | _HiredEvent
        | _JoinsEvent
        | _LeavesEvent
        | _FewerLeftEvent
        | _DecidedEvent
    ]: ...
