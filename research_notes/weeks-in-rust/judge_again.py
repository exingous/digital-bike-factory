"""Judge every generation of a finished training again, on the judging runs as they are made up now.
Used once (E18-S01): the network learned the night before the runs moved to Rust. Nothing is
trained. The networks stay as they are, only how they played is measured again, so that the genetic
algorithm and the expert rule can be drawn on the same curve.

    uv run python research_notes/weeks-in-rust/judge_again.py WHOLE BECOMES [CORES]

WHOLE is the file in trainings/, where every generation still has its numbers. BECOMES is
data/network-training.json.
"""

import sys
import time
from pathlib import Path

from bikefactory.factory import DataError, _load, load_factory
from bikefactory.genetic import JUDGING_WEEKS
from bikefactory.learning import Training, _judged, course
from bikefactory.rules import Network, learned_in, load_network
from bikefactory.runs import Runs, runs_fingerprint
from bikefactory.training_file import save_training

whole, becomes = Path(sys.argv[1]), Path(sys.argv[2])
cores = int(sys.argv[3]) if len(sys.argv) > 3 else 1
factory = load_factory(Path("data/factory.json"))
training = _load(whole, Training, DataError)
assert learned_in(factory, training.about), "it learned in another factory"
runs = Runs(factory, "tuning").started(JUDGING_WEEKS)

again = []
for number, was in enumerate(training.generations):
    judged = _judged(Network(was.numbers), runs, cores, time.perf_counter())
    again.append(judged.model_copy(update={"seconds": was.seconds}))  # what the training took
    print(f"generation {number}: {was.profit:,.0f} before, {judged.profit:,.0f} now", flush=True)

about = {**training.about, "runs_fingerprint": runs_fingerprint(factory)}
judged_again = training.model_copy(update={"about": about, "generations": tuple(again)})
save_training(course(judged_again), becomes)
print(f"the best was generation {training.best}, and is {judged_again.best} now")
if judged_again.best_network != load_network().rule:
    sys.exit("The network in data/ is not that one: the website would show two different networks")
