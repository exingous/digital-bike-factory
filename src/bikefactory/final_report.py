"""What the big training and the final comparison say to a reader. The report is Markdown, with
columns wide enough to be read in the terminal too."""

import statistics
import textwrap
from collections.abc import Sequence

from bikefactory.comparison import KINDS, Claim, difference
from bikefactory.final import CHOOSING_WEEKS, SLIDERS, Choice, Final, Progress
from bikefactory.rules import Method
from bikefactory.text import markdown_table, on_time, table

_LEARNS = {
    "network": "neural network {} learns to win points",
    "paint": "neural network {} learns to save paint",
    "genetic": "genetic algorithm {} learns",
}


def progress_line(now: Progress) -> str:
    where = (
        f"Part {now.place} of {now.places}, {_LEARNS[now.part].format(now.seed)}: generation "
        f"{now.generation} of {now.generations}, score {now.score:.1f}."
    )
    if now.seconds_left is None:
        return where
    hours, minutes = divmod(round(now.seconds_left / 60), 60)
    left = f"{hours} h {minutes:02d} min" if hours else f"{minutes} min"
    return f"{where} About {left} left in all."


def choice_table(*choices: Choice) -> str:
    """The scores that chose the middle ones."""
    rows = [
        [method.name, f"{score:.2f}", "the middle one" if method is choice.middle else ""]
        for choice in choices
        for method, score in zip(choice.methods, choice.scores, strict=True)
    ]
    return (
        f"Average score on {len(CHOOSING_WEEKS)} normal tuning weeks ({CHOOSING_WEEKS[0]} to "
        f"{CHOOSING_WEEKS[-1]}):\n" + table(["", "Score", ""], rows)
    )


_VERDICTS = {"better": "win", "worse": "loss", "tie": "tie"}


def report(final: Final, published: Sequence[Method], played: str, tried_with: int | None) -> str:
    """`played`: with which version of the code."""
    comparison, players = final.comparison, final.players
    first, weeks = comparison.first_week, comparison.weeks
    who_is_published = " and ".join(method.name for method in published)
    opponents = ("the genetic algorithm", "the expert rule")  # in the order of the claims
    claims = zip(final.claims("normal"), opponents, strict=True)
    headlines = "\n".join(_headline(claim, opponent) for claim, opponent in claims)
    parts = ["# The final comparison"]
    if comparison.pool == "tuning":
        parts.append("**A REHEARSAL on tuning weeks: not a result to show.**")
    if tried_with:
        parts.append(
            f"**A TRY with {tried_with} generations for each training, so not the one of D-037.**"
        )
    parts += [
        f"**{headlines}**",
        _paragraph(
            "5 neural networks and 5 genetic algorithms learned from nothing, each with random "
            f"numbers of its own. Then all of them played the same {comparison.pool} weeks, "
            f"{first} to {first + weeks - 1}: {weeks} normal, {weeks} calm and {weeks} hard ones. "
            "The score is the share of the points that could be won, out of 100. Normal weeks are "
            "the headline. How this is judged was fixed before the training, in D-037 of "
            "kb/04-decisions.md."
        ),
        "## Who wins",
        _claims(final),
        _paragraph(
            "Points: how much higher the average score of the 5 networks is, ± the margin of error "
            "(95%). It covers the luck of the weeks and that of the 5 trainings. A win or a loss "
            "needs a difference larger than the margin; anything else is a tie."
        ),
        "## All the scores",
        _scores(
            [
                *_of_five(final, players.networks, published),
                *_of_five(final, players.genetics, published),
                *([each.name, *_cells(final, each)] for each in (final.expert, *final.simple)),
            ]
        ),
        _paragraph(
            "Spread: how far one training typically is from the average of the 5 (standard "
            f"deviation). Published, in data/: {who_is_published}, the middle ones on "
            f"{len(CHOOSING_WEEKS)} tuning weeks, chosen before any of these played a test week."
        ),
        "## The 5 neural networks before they learned",
        _scores(_of_five(final, players.beginners, published)),
        "## What the slider for saving paint brings and costs",
        _slider(final),
        _paragraph(
            "Averages of the normal weeks. At 0 only the points count, as in all the tables above. "
            "Here ± covers only the luck of the weeks. That of the training shows from row to row."
        ),
        played,
    ]
    return "\n\n".join(parts)


def _paragraph(text: str) -> str:
    return textwrap.fill(text, 100)


def _headline(claim: Claim, opponent: str) -> str:
    gap = claim.difference
    points = f"{gap.average:+.2f} ± {gap.margin:.2f} points"
    match gap.verdict:
        case "better":
            return f"The neural network wins against {opponent}: {points}."
        case "worse":
            return f"The neural network loses against {opponent}: {points}."
        case "tie":
            return f"The neural network and {opponent} tie: {points}."


def _claims(final: Final) -> str:
    rows = []
    for kind in KINDS:
        for claim in final.claims(kind):
            gap = claim.difference
            points = f"{gap.average:+.2f} ± {gap.margin:.2f}"
            verdict = f"**{_VERDICTS[gap.verdict]}**"
            rows.append([kind, claim.against, points, f"{gap.won:.1%}", verdict])
    headers = ["Weeks", "The 5 neural networks against", "Points", "Weeks won", "Verdict"]
    return markdown_table(headers, rows)


def _scores(rows: Sequence[Sequence[str]]) -> str:
    return markdown_table(["", *(h for kind in KINDS for h in (kind, "on time"))], rows)


def _cells(final: Final, *methods: Method) -> list[str]:
    means = [final.comparison.average(kind, *methods) for kind in KINDS]
    return [
        cell
        for mean in means
        for cell in (f"{mean.score:.2f}", on_time(mean.on_time, mean.refused))
    ]


def _of_five(
    final: Final, methods: Sequence[Method], published: Sequence[Method]
) -> list[list[str]]:
    """A row for each training of one method, and then what they say together."""
    rows = [
        [method.name + (" (published)" if method in published else ""), *_cells(final, method)]
        for method in methods
    ]
    middle, spread = [], []
    for kind in KINDS:
        scores = [final.comparison.average(kind, method).score for method in methods]
        middle += [f"{statistics.median(scores):.2f}", ""]
        spread += [f"{statistics.stdev(scores):.2f}", ""]
    average = [f"**average of the {len(methods)}**", *_cells(final, *methods)]
    return [*rows, average, ["middle one of these scores", *middle], ["spread", *spread]]


def _slider(final: Final) -> str:
    """A row for each network, and one for all 5."""
    comparison, players = final.comparison, final.players

    def changes(method: Method) -> list[float]:
        return [week.colour_changes for week in comparison.played("normal", method)]

    rows, numbers = [], []
    for place, network in enumerate(players.networks):
        painters = [players.painters[slider][place] for slider in SLIDERS]
        used = [statistics.fmean(changes(method)) for method in (network, *painters)]
        saved = [difference(changes(network), changes(painter)) for painter in painters]
        lost = [comparison.difference("normal", network, painter) for painter in painters]
        gaps = [*saved, *lost]
        numbers.append([*used, *(gap.average for gap in gaps)])
        shown = [f"{gap.average:.2f} ± {gap.margin:.2f}" for gap in gaps]
        rows.append([network.name, *(f"{number:.0f}" for number in used), *shown])
    means = [statistics.fmean(column) for column in zip(*numbers, strict=True)]
    first = len(SLIDERS) + 1  # of the columns that are differences
    shown = [f"{mean:.0f}" for mean in means[:first]] + [f"{mean:.2f}" for mean in means[first:]]
    rows.append([f"**average of the {len(numbers)}**", *shown])
    at = [f"at {slider:g}" for slider in SLIDERS]
    headers = ["", "Colour changes a week at 0", *at, *(f"saved {each}" for each in at)]
    return markdown_table([*headers, *(f"points lost {each}" for each in at)], rows)
