"""How times and tables are written for a reader of the terminal."""

import unicodedata
from collections.abc import Collection, Sequence

from bikefactory.orders import MINUTES_PER_DAY, format_time, parse_time


def clock(minutes: int, day_start: str, several_days: bool = False) -> str:
    """HH:MM for a time counted from the first day start.

    Midnight at closing is 24:00. For a run of one day, a later time is "+1d 00:20". For a run
    of several days, every time says its day: "day 2 00:20".
    """
    after_midnight = parse_time(day_start, "00:00") + minutes
    days = max(after_midnight - 1, 0) // MINUTES_PER_DAY
    text = format_time(after_midnight - days * MINUTES_PER_DAY, "00:00")
    if several_days:
        return f"day {days + 1} {text}"
    return f"+{days}d {text}" if days else text


def duration(minutes: int) -> str:
    """ "45 min", or "30h05" from an hour up."""
    hours, rest = divmod(minutes, 60)
    return f"{hours}h{rest:02d}" if hours else f"{rest} min"


def count(number: int, what: str) -> str:
    """ "1 bike", or "1,000 bikes"."""
    return f"{number:,} {what}" if number == 1 else f"{number:,} {what}s"


def amount(cents: float, currency: str, decimals: int | None = None) -> str:
    """ "$1,234", or "-$4.80". Without `decimals`: 2 when there are cents, and else none."""
    if decimals is None:
        decimals = 2 if cents % 100 else 0
    number = f"{abs(cents) / 100:,.{decimals}f}"
    is_below_0 = cents < 0 and number.strip("0.,") != ""
    return f"{'-' if is_below_0 else ''}{currency}{number}"


def on_time(share: float, refused: float) -> str:
    """ "91.3%", or "93.5%, 34.8 refused". The share is of the accepted orders only, so nobody may
    read it without knowing how many were refused."""
    return f"{share:.1%}" + (f", {refused:,.1f} refused" if refused else "")


def table(
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    gap: int = 2,
    right: Collection[int] = (),
) -> str:
    """Columns `gap` spaces apart, each padded to its widest cell. Left-aligned, except those with
    these places."""
    lines = [(" " * gap).join(cells) for cells in _padded([headers, *rows], right)]
    return "\n".join(line.rstrip() for line in lines)


def markdown_table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    """The same for a Markdown file, which can also be read as it is."""
    first, *others = [f"| {' | '.join(cells)} |" for cells in _padded([headers, *rows])]
    line = "".join("|" if sign == "|" else "-" for sign in first)
    return "\n".join([first, line, *others])


def _padded(rows: Sequence[Sequence[object]], right: Collection[int] = ()) -> list[list[str]]:
    """Text is put in Unicode NFC first, so "Chloé" counts as 5 characters even if the file
    stores the accent as a separate combining character."""
    cells = [[unicodedata.normalize("NFC", str(value)) for value in row] for row in rows]
    widths = [max(len(row[column]) for row in cells) for column in range(len(cells[0]))]
    return [
        [
            cell.rjust(width) if column in right else cell.ljust(width)
            for column, (cell, width) in enumerate(zip(row, widths, strict=True))
        ]
        for row in cells
    ]
