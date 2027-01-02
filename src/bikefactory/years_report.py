"""What `run` and `money` print about a run that is too long to list: it is summed up by quarter,
and one week of it can be played again. rust/src/years.rs keeps no events of such a run."""

from collections import Counter
from typing import TYPE_CHECKING

from bikefactory.factory import Factory
from bikefactory.money import Reason, cents, money_of
from bikefactory.money_report import model_by_model, who_came, whole_run
from bikefactory.orders import MINUTES_PER_DAY, WORKING_DAYS
from bikefactory.report import how_the_score_counts, lateness, wages_go_on_until
from bikefactory.simulator import Years
from bikefactory.text import amount, count, duration, table

if TYPE_CHECKING:
    from bikefactory_core import _Accounts

# Longer runs than this are summed up. A quarter of a year.
LISTED_WEEKS = 13
WEEKS_OF_A_QUARTER = 13
# What is still there when the run ends. It is counted then, and no day or quarter has earned it.
_STILL_THERE: tuple[Reason, ...] = (
    "material left",
    "unfinished bikes",
    "worth of a bought machine",
    "worth of a sold machine",
)
_LEFT_ROW = "left on the last day"


def earned(factory: Factory, years: Years) -> str:
    """What `bikefactory money` prints."""
    money_of(factory)  # DataError without it
    days = years.weeks * WORKING_DAYS
    parts, sums, shown = whole_run(factory, years, years.weeks, days)
    parts.append(_quarter_by_quarter(factory, years))
    if sums.models:
        parts.append(model_by_model(factory, sums, shown))
    parts += [who_came(years.log_of_people()), _how_to_see_a_week(years)]
    return "\n\n".join(filter(None, parts))


def summary(factory: Factory, years: Years) -> str:
    """What `bikefactory run` prints."""
    numbers = years.summary()
    if numbers is None:
        return "No score: this run has no orders."
    on_time, late = years.on_time(), years.minutes_late()
    profit = ""
    if factory.money is not None and numbers.profit is not None:
        earned = amount(cents(numbers.profit), factory.money.currency, 0)
        profit = (
            f"Profit: {earned} a week, for {years.weeks} weeks of orders (`bikefactory money` says "
            f"where it comes from)\nWages and rent are paid {wages_go_on_until(factory, years)}\n"
        )
    headline = (
        f"{profit}Score: {numbers.score:.1f} of 100\n"
        f"On time: {sum(on_time.values()):,} of {count(len(on_time), 'bike')}, "
        f"{numbers.on_time:.1%}\n"
        f"Average lateness: {lateness(factory, round(sum(late.values()) / max(len(late), 1)))} "
        "(0 if on time; if not finished, until the run ended)\n"
        f"Time in the factory: {duration(round(numbers.hours_in_factory * 60))} per bike on "
        "average, from its order, nights left out\n"
        f"Colour changes: {numbers.colour_changes * years.weeks:.0f}\n\n"
        f"{how_the_score_counts(factory)}"
    )
    return "\n\n".join([headline, _quarter_by_quarter(factory, years), _how_to_see_a_week(years)])


def one_week(factory: Factory, years: Years, number: int) -> str:
    """What --show-week prints: the week, played again from its Monday."""
    played = years.week(number)
    happened = played.happened()
    counted = Counter((minute // MINUTES_PER_DAY, what) for minute, what in happened)
    sums = years.accounts()
    ordered, built, left = years.weeks_of_bikes()[number - 1]
    first = (number - 1) * WORKING_DAYS
    headers, rows = ["Day", "Jobs started", "Breakdowns"], []
    for day in range(first, first + WORKING_DAYS):
        rows.append([day + 1, f"{counted[day, 'start']:,}", counted[day, "breakdown"]])
    if sums is not None:
        headers += ["Bikes built", "Came in", "Went out", "Profit"]
        days = _earned_each_day(sums, years.weeks * WORKING_DAYS)
        for row, (bikes, comes_in, goes_out) in zip(
            rows, days[first : first + WORKING_DAYS], strict=True
        ):
            row.append(f"{bikes:,}")
            row += _money(factory, comes_in, goes_out)
        if number == years.weeks and (there := _still_there(sums)) != (0, 0):
            rows.append([_LEFT_ROW, "", "", "", *_money(factory, *there)])
    return (
        f"Week {number} of {years.weeks}, played again from its Monday: {len(happened):,} events.\n"
        f"Ordered {ordered:,} bikes, built {built:,}; {left:,} left to build at its end.\n\n"
        + table(headers, rows, right=range(1, len(headers)))
    )


def _quarter_by_quarter(factory: Factory, years: Years) -> str:
    sums, weeks, reputation = years.accounts(), years.weeks_of_bikes(), years.reputation()
    headers = ["Quarter", "Weeks", "Ordered", "Built", "Left"]
    headers += ["Came in", "Went out", "Profit"] if sums is not None else []
    headers += ["Reputation"] if reputation is not None else []
    rows = []
    each_day = [] if sums is None else _earned_each_day(sums, years.weeks * WORKING_DAYS)
    for first in range(0, years.weeks, WEEKS_OF_A_QUARTER):
        some = weeks[first : first + WEEKS_OF_A_QUARTER]
        row = [
            first // WEEKS_OF_A_QUARTER + 1,
            f"{first + 1} to {first + len(some)}",
            f"{sum(ordered for ordered, _, _ in some):,}",
            f"{sum(built for _, built, _ in some):,}",
            f"{some[-1][2]:,}",
        ]
        if sums is not None:
            days = each_day[first * WORKING_DAYS : (first + len(some)) * WORKING_DAYS]
            comes_in = sum(comes_in for _, comes_in, _ in days)
            row += _money(factory, comes_in, sum(goes_out for _, _, goes_out in days))
        if reputation is not None:
            mondays = reputation[first : first + len(some)]
            row.append(f"{sum(week.reputation for week in mondays) / len(mondays):.0f}")
        rows.append(row)
    left = (0, 0) if sums is None else _still_there(sums)
    if left != (0, 0):
        row = ["", _LEFT_ROW, "", "", "", *_money(factory, *left)]
        rows.append(row + [""] * (len(headers) - len(row)))
    text = "Quarter by quarter:\n" + table(headers, rows, right=range(2, len(headers)))
    text += "\nLeft: ordered by the end of the quarter, and not built yet."
    if reputation is not None:
        text += " Reputation: on its Mondays, on\naverage."
    if left != (0, 0):
        text += (
            f"\n{_LEFT_ROW.capitalize()}: what the material, the unfinished bikes and the\n"
            "machines that were bought are still worth at the end. It is in the profit of the\n"
            "run, not of a quarter."
        )
    return text


def _still_there(sums: "_Accounts") -> tuple[int, int]:
    """What is counted at the end for what is still there: what comes in, and what goes out."""
    amounts = [sums.totals[why] for why in _STILL_THERE]
    return sum(one for one in amounts if one > 0), sum(one for one in amounts if one < 0)


def _earned_each_day(sums: "_Accounts", days: int) -> list[tuple[int, int, int]]:
    """Of each of the `days` of the run: the bikes built, what came in and what went out, without
    what is only still there. Around the clock the accounts have the last midnight as a day of its
    own: it belongs to the last day."""
    each = [(day.bikes, day.comes_in, day.goes_out) for day in sums.days]
    last = [sum(values) for values in zip(*each[days - 1 :], strict=True)]
    comes_in, goes_out = _still_there(sums)
    return [*each[: days - 1], (last[0], last[1] - comes_in, last[2] - goes_out)]


def _money(factory: Factory, comes_in: int, goes_out: int) -> list[str]:
    """The cells "Came in", "Went out" and "Profit"."""
    currency = money_of(factory).currency
    return [amount(value, currency, 0) for value in (comes_in, goes_out, comes_in + goes_out)]


def _how_to_see_a_week(years: Years) -> str:
    number = min(40, years.weeks)
    return f"To see one week, add --show-week and its number, like --show-week {number}."
