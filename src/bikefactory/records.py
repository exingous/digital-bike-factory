"""Every comparison, one after the other: results/runs.tsv keeps those on test weeks, for ever.
Those on tuning weeks are notes for whoever develops, in a file that git ignores."""

import csv
import io
import subprocess
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from bikefactory.comparison import KINDS, ComparedPool, Comparison
from bikefactory.factory import DataError

# Relative to the repository root.
RUNS_FILES: Mapping[ComparedPool, Path] = {
    "test": Path("results/runs.tsv"),
    "tuning": Path("results/tuning.tsv"),
}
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


def code_version(factory_file: str) -> tuple[str, str]:
    """The commit, and "yes" or "no": did anything change since that can change a result?"""

    def git(*arguments: str) -> str:
        done = subprocess.run(["git", *arguments], capture_output=True, text=True, check=True)
        return done.stdout.strip()

    try:
        commit = git("rev-parse", "HEAD")
        results = f":(top,exclude){RUNS_FILES['test']}"
        changed = git("status", "--porcelain", "--untracked-files=no", "--", ":(top)", results)
        # A new file elsewhere, like a folder made by `run --save`, is not read by anything.
        places = [":(top)src", ":(top)rust", ":(top)data"]
        new = git("ls-files", "--others", "--exclude-standard", "--", *places)
    except (OSError, subprocess.CalledProcessError):  # no git, or not a repository
        return "unknown", "unknown"
    try:
        git("ls-files", "--error-unmatch", "--", factory_file)
    except subprocess.CalledProcessError:  # --factory names a file that git doesn't keep
        new = factory_file
    return commit, "yes" if changed or new else "no"


def check_runs_file(path: Path) -> None:
    """Better before playing than after: a line under the wrong header would be misread."""
    if path.exists():
        with path.open(encoding="utf-8", newline="") as file:
            if file.readline() != "\t".join(COLUMNS) + "\n":
                raise DataError(f"{path} has other columns than this version writes")
    else:
        path.parent.mkdir(exist_ok=True)


def add_to_runs(comparison: Comparison, factory_file: str, version: tuple[str, str]) -> int:
    """For each kind of week, a line per method and then a line per pair. Says how many."""
    path = RUNS_FILES[comparison.pool]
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
    if not path.exists():
        writer.writerow(COLUMNS)
    writer.writerows(lines)
    with path.open("a", encoding="utf-8", newline="") as file:
        file.write(text.getvalue())
    return len(lines)
