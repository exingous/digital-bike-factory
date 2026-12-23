"""results/runs.tsv: every comparison ever made, one after the other. Only this code writes it."""

import csv
import io
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from bikefactory.comparison import KINDS, Comparison
from bikefactory.factory import DataError

RUNS_FILE = Path("results/runs.tsv")  # relative to the repository root
COLUMNS = (
    "date_utc",  # the same on all lines of one comparison
    "pool",
    "kind",
    "first_week",
    "weeks",
    "method",
    "score",
    "on_time",
    "against",  # empty: the line is about the method alone
    "difference",
    "margin_95",
    "weeks_won",
    "weeks_lost",
    "verdict",
    "seed",
    "settings",
    "factory",
    "commit",
    "uncommitted_changes",
)


def code_version() -> tuple[str, str]:
    """The commit, and "yes" or "no": was anything else than runs.tsv changed since?"""

    def git(*arguments: str) -> str:
        done = subprocess.run(["git", *arguments], capture_output=True, text=True, check=True)
        return done.stdout.strip()

    try:
        changes = git("status", "--porcelain", "--", ":(top)", f":(top,exclude){RUNS_FILE}")
        return git("rev-parse", "HEAD"), "yes" if changes else "no"
    except (OSError, subprocess.CalledProcessError):  # no git, or not a repository
        return "unknown", "unknown"


def check_runs_file() -> None:
    """Better before playing than after: a line under the wrong header would be misread."""
    if RUNS_FILE.exists():
        with RUNS_FILE.open(encoding="utf-8", newline="") as file:
            if file.readline() != "\t".join(COLUMNS) + "\n":
                raise DataError(f"{RUNS_FILE} has other columns than this version writes")
    else:
        RUNS_FILE.parent.mkdir(exist_ok=True)


def add_to_runs(comparison: Comparison, factory_file: str, version: tuple[str, str]) -> int:
    """For each kind of week, a line per method and then a line per pair. Says how many."""
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    lines: list[list[object]] = []
    for kind in KINDS:
        weeks = [now, comparison.pool, kind, comparison.first_week, comparison.weeks]
        alone, pairs = [], []
        for place, method in enumerate(comparison.methods):
            average = comparison.average(kind, method)
            about = [method.name, f"{average.score:.2f}", f"{average.on_time:.4f}"]
            how = [method.seed, method.settings, factory_file, *version]
            alone.append([*weeks, *about, "", "", "", "", "", "", *how])
            for other in comparison.methods[:place]:
                gap = comparison.difference(kind, method, other)
                numbers = [f"{gap.average:.2f}", f"{gap.margin:.2f}"]
                numbers += [f"{gap.won:.4f}", f"{gap.lost:.4f}", gap.verdict]
                pairs.append([*weeks, *about, other.name, *numbers, *how])
        lines += [*alone, *pairs]
    text = io.StringIO()
    writer = csv.writer(text, delimiter="\t", lineterminator="\n")
    if not RUNS_FILE.exists():
        writer.writerow(COLUMNS)
    writer.writerows(lines)
    with RUNS_FILE.open("a", encoding="utf-8", newline="") as file:
        file.write(text.getvalue())
    return len(lines)
