"""What the big training and the final comparison say to a reader. The report is Markdown, with
columns wide enough to be read in the terminal too."""

import statistics
import textwrap
from collections.abc import Mapping, Sequence

from bikefactory.aim import aim, in_words
from bikefactory.comparison import KINDS, Claim, Difference
from bikefactory.factory import Factory
from bikefactory.final import Choice, Final, Progress, bringing_weeks, choosing_weeks
from bikefactory.rules import Method
from bikefactory.runs import WEEKS
from bikefactory.text import count, markdown_table, table

_LEARNS = {
    "network": "neural network {} learns",
    "genetic": "genetic algorithm {} learns",
}


def progress_line(now: Progress, factory: Factory) -> str:
    where = (
        f"Part {now.place} of {now.places}, {_LEARNS[now.part].format(now.seed)}: generation "
        f"{now.generation} of {now.generations}, {in_words(now.profit, factory)} a week."
    )
    if now.seconds_left is None:
        return where
    hours, minutes = divmod(round(now.seconds_left / 60), 60)
    left = f"{hours} h {minutes:02d} min" if hours else f"{minutes} min"
    return f"{where} About {left} left in all."


def choice_table(factory: Factory, *choices: Choice) -> str:
    """The profits that chose the middle ones."""
    rows = [
        [
            method.name,
            in_words(profit, factory),
            "the middle one" if method is choice.middle else "",
        ]
        for choice in choices
        for method, profit in zip(choice.methods, choice.profits, strict=True)
    ]
    weeks = choices[0].weeks
    return (
        f"Average profit a week on {len(weeks)} normal tuning runs ({weeks[0]} to {weeks[-1]}):\n"
        + table(["", "Profit", ""], rows, right=(1,))
    )


_VERDICTS = {"better": "win", "worse": "loss", "tie": "tie"}
_NETWORK, _GENETIC, _EXPERT = "the neural network", "the genetic algorithm", "the expert rule"


def report(
    factory: Factory,
    final: Final,
    published: Sequence[Method],
    played: str,
    tried_with: int | None,
    brings: Mapping[str, Sequence[Difference]] | None = None,
) -> str:
    """`published`: the middle network and the middle genetic algorithm. `played`: with which
    version of the code. `brings`: what each choice brings to these two and to the expert rule."""
    comparison, players = final.comparison, final.players
    first, weeks = comparison.first_week, comparison.weeks
    many = len(players.networks)
    who_is_published = " and ".join(method.name for method in published)
    # In the order of the claims.
    pairs = (_NETWORK, _GENETIC), (_NETWORK, _EXPERT), (_GENETIC, _EXPERT)
    headlines = "\n".join(
        _headline(claim, factory, *pair)
        for claim, pair in zip(final.claims("normal"), pairs, strict=True)
    )
    parts = ["# The final comparison"]
    if comparison.pool == "tuning":
        parts.append("**A REHEARSAL on tuning runs: not a result to show.**")
    if tried_with:
        parts.append(
            f"**A TRY with {count(tried_with, 'generation')} for each training, so not the one of "
            "D-037.**"
        )
    parts += [
        f"**{headlines}**",
        _paragraph(
            f"{many} neural networks and {many} genetic algorithms learned from nothing, each with "
            "random numbers of its own. Then all of them played the same "
            f"{comparison.pool} runs, {first} to {first + weeks - 1}: {weeks} normal, {weeks} calm "
            f"and {weeks} hard ones. Each is {WEEKS} weeks of orders. What counts is the profit of "
            "a week (D-046); the bikes on time are shown beside it. Normal runs are the headline. "
            "How this is judged was fixed before the training, in D-037 of kb/04-decisions.md."
        ),
        "## Who wins",
        _claims(factory, final),
        _paragraph(
            "Profit a week: how much more the first one makes on average, ± the margin of error "
            f"(95%). It covers the luck of the runs and that of the {many} trainings. A win or a "
            "loss needs a difference larger than the margin; anything else is a tie. On time: the "
            "share of the bikes, of the first one and of the other. Runs won: in how many of them "
            "the first one earns more."
        ),
        "## All the profits",
        _profits(
            factory,
            [
                *_of_each(factory, final, players.networks, published),
                *_of_each(factory, final, players.genetics, published),
                *([x.name, *_cells(factory, final, x)] for x in (final.expert, *final.simple)),
            ],
        ),
        _paragraph(
            f"Spread: how far one training typically is from the average of the {many} (standard "
            f"deviation). Published: {who_is_published}, the middle ones on "
            f"{len(choosing_weeks(tried_with))} "
            "tuning runs, chosen before any of these played a test run."
        ),
        f"## The {many} neural networks before they learned",
        _profits(factory, _of_each(factory, final, players.beginners, published)),
    ]
    if brings:
        explained = _brought(factory, published, brings, bringing_weeks(tried_with))
        parts += ["## What each choice brings", explained]
    return "\n\n".join([*parts, played])


def _paragraph(text: str) -> str:
    return textwrap.fill(text, 100)


def _more(amount: float, factory: Factory) -> str:
    """ "+$1,234" or "-$1,234"."""
    return f"{'-' if amount < 0 else '+'}{in_words(abs(amount), factory)}"


def _gap(gap: Difference, factory: Factory) -> str:
    return f"{_more(gap.average, factory)} ± {in_words(gap.margin, factory)}"


def _headline(claim: Claim, factory: Factory, who: str, opponent: str) -> str:
    gap = claim.difference
    money = f"{_gap(gap, factory)} a week"
    name = who[0].upper() + who[1:]
    match gap.verdict:
        case "better":
            return f"{name} wins against {opponent}: {money}."
        case "worse":
            return f"{name} loses against {opponent}: {money}."
        case "tie":
            return f"{name} and {opponent} tie: {money}."


def _claims(factory: Factory, final: Final) -> str:
    rows = []
    # Who the three claims are against, in their order.
    opponents = final.players.genetics, (final.expert,), (final.expert,)
    for kind in KINDS:
        for claim, others in zip(final.claims(kind), opponents, strict=True):
            gap = claim.difference
            on_time = final.comparison.average(kind, *others).on_time
            rows.append(
                [
                    kind,
                    claim.method.removeprefix("average of "),
                    claim.against.removeprefix("average of "),
                    _gap(gap, factory),
                    f"{claim.average.on_time:.1%} : {on_time:.1%}",
                    f"{gap.won:.1%}",
                    f"**{_VERDICTS[gap.verdict]}**",
                ]
            )
    headers = ["Weeks", "Who", "Against", "Profit a week", "On time", "Runs won", "Verdict"]
    return markdown_table(headers, rows)


def _profits(factory: Factory, rows: Sequence[Sequence[str]]) -> str:
    return markdown_table(["", *(h for kind in KINDS for h in (kind, "on time"))], rows)


def _cells(factory: Factory, final: Final, *methods: Method) -> list[str]:
    means = [final.comparison.average(kind, *methods) for kind in KINDS]
    return [
        cell for mean in means for cell in (in_words(aim(mean), factory), f"{mean.on_time:.1%}")
    ]


def _of_each(
    factory: Factory, final: Final, methods: Sequence[Method], published: Sequence[Method]
) -> list[list[str]]:
    """A row for each training of one method, and then what they say together."""
    rows = [
        [
            method.name + (" (published)" if method in published else ""),
            *_cells(factory, final, method),
        ]
        for method in methods
    ]
    middle, spread = [], []
    for kind in KINDS:
        profits = [aim(final.comparison.average(kind, method)) for method in methods]
        middle += [in_words(statistics.median(profits), factory), ""]
        spread += [in_words(statistics.stdev(profits), factory), ""]
    average = [f"**average of the {len(methods)}**", *_cells(factory, final, *methods)]
    return [*rows, average, ["middle one of these profits", *middle], ["spread", *spread]]


def _brought(
    factory: Factory,
    published: Sequence[Method],
    brings: Mapping[str, Sequence[Difference]],
    weeks: range,
) -> str:
    headers = ["The choice to", *(method.name for method in published), "expert rule"]
    rows = [[choice, *(_gap(gap, factory) for gap in gaps)] for choice, gaps in brings.items()]
    explained = _paragraph(
        "Profit a week that the choice brings, ± the margin of error (95%): the same one plays "
        f"{len(weeks)} tuning runs ({weeks[0]} to {weeks[-1]}) with the "
        "choice, and in the same factory without it. Below 0: it would be better off without."
    )
    return f"{markdown_table(headers, rows)}\n\n{explained}"
