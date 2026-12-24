"""How times and tables are written for a reader of the terminal."""

import unicodedata
from collections.abc import Sequence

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


def amount(cents: int, currency: str) -> str:
    """ "$1,234", or "-$4.80" when there are cents."""
    whole, rest = divmod(abs(cents), 100)
    return f"{'-' if cents < 0 else ''}{currency}{whole:,}{f'.{rest:02d}' if rest else ''}"


def table(headers: Sequence[str], rows: Sequence[Sequence[object]], gap: int = 2) -> str:
    """Left-aligned columns, each padded to its widest cell, `gap` spaces apart."""
    lines = [(" " * gap).join(cells) for cells in _padded([headers, *rows])]
    return "\n".join(line.rstrip() for line in lines)


def markdown_table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    """The same for a Markdown file, which can also be read as it is."""
    first, *others = [f"| {' | '.join(cells)} |" for cells in _padded([headers, *rows])]
    line = "".join("|" if sign == "|" else "-" for sign in first)
    return "\n".join([first, line, *others])


def _padded(rows: Sequence[Sequence[object]]) -> list[list[str]]:
    """Text is put in Unicode NFC first, so "Chloé" counts as 5 characters even if the file
    stores the accent as a separate combining character."""
    cells = [[unicodedata.normalize("NFC", str(value)) for value in row] for row in rows]
    widths = [max(len(row[column]) for row in cells) for column in range(len(cells[0]))]
    return [[cell.ljust(width) for cell, width in zip(row, widths, strict=True)] for row in cells]
