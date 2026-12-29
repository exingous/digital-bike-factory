"""THROWAWAY: does one setting of the tuned expert rule, changed for the whole run, earn more? No looking
ahead: it shows how much of the morning player's gain is only tuning."""

import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bikefactory_core
from look import margin, variants

from bikefactory.factory import load_factory
from bikefactory.rules import expert_for
from bikefactory.runs import Runs

factory = load_factory("data/factory-with-everything.json")
rule = expert_for(factory).rule
labels, rules = [], []
for group in ("job", "converting", "waiting", "buying"):
    names, these, _ = variants(rule, group, len(factory.steps))
    skip = 1 if labels else 0
    labels += names[skip:]
    rules += these[skip:]
starts = [run._core for run in Runs(factory, "tuning").started(range(8201, 8241))]
games = [(start, r) for r in rules for start in starts]
played = bikefactory_core.play_games([g[0] for g in games], [g[1] for g in games], 2)
earned = [p[4] / 3 for p in played]
n = len(starts)
base = earned[:n]
rows = []
for i, label in enumerate(labels[1:], 1):
    more = [a - b for a, b in zip(earned[i * n : (i + 1) * n], base, strict=True)]
    rows.append((statistics.mean(more), margin(more), label))
print(f"fixed settings, {n} runs 8201-8240, expert ${statistics.mean(base):,.0f}")
for mean, error, label in sorted(rows, reverse=True):
    print(f"  {label}: {mean:+,.0f} +- {error:,.0f}")
