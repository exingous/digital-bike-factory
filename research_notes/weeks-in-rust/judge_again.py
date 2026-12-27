"""Judge every generation of two finished trainings again, on the judging runs as they are made up
now, and publish the best one of each: the usual rule. Used once (E18-S01), because both learned the
night before the runs moved to Rust. Nothing is trained: the networks and weights stay as they are,
only how they played is measured again. Afterwards: `make website-files`.

    uv run python research_notes/weeks-in-rust/judge_again.py NETWORK_FILE GENETIC_FILE CORES

The files are those in trainings/, where every generation still has its numbers.
"""

import sys
import time
from pathlib import Path

from bikefactory.factory import DataError, _load, load_factory
from bikefactory.genetic import JUDGING_WEEKS, Evolution, _average_profits, _weights
from bikefactory.learning import Training, _judged, course
from bikefactory.rules import (
    COURSE_FILE,
    GENETIC_FILE,
    NETWORK_FILE,
    Network,
    learned_in,
    save_genetic,
    save_network,
)
from bikefactory.runs import Runs, runs_fingerprint
from bikefactory.training_file import save_training

FACTORY = Path("data/factory.json")
factory, cores = load_factory(FACTORY), int(sys.argv[3])
training = _load(Path(sys.argv[1]), Training, DataError)
evolution = _load(Path(sys.argv[2]), Evolution, DataError)
for about in training.about, evolution.about:
    assert learned_in(factory, about), "it learned in another factory"
runs = Runs(factory, "tuning").started(JUDGING_WEEKS)

networks = []
for number, was in enumerate(training.generations):
    judged = _judged(Network(was.numbers), runs, cores, time.perf_counter())
    networks.append(judged.model_copy(update={"seconds": was.seconds}))  # what the training took
    print(f"network {number}: {was.profit:,.0f} before, {judged.profit:,.0f} now", flush=True)
leaders = []
for number, leader in enumerate(evolution.generations, start=1):
    [profit] = _average_profits(runs, [_weights(leader.weights)], cores)
    leaders.append(leader.model_copy(update={"profit": profit}))
    print(f"genetic {number}: {leader.profit:,.0f} before, {profit:,.0f} now", flush=True)

about = {**training.about, "runs_fingerprint": runs_fingerprint(factory)}
training_now = training.model_copy(update={"about": about, "generations": tuple(networks)})
evolution_now = evolution.model_copy(update={"generations": tuple(leaders)})
print(f"best network: {training.best} before, {training_now.best} now")
print(f"best genetic: {evolution.best} before, {evolution_now.best} now")

named = {"factory": str(FACTORY)}
save_network(training_now.best_network, NETWORK_FILE, factory, named | training_now.note)
save_training(course(training_now), COURSE_FILE)
save_genetic(evolution_now.best_weights, GENETIC_FILE, factory, named | evolution_now.note)
