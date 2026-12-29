"""What a visitor sees of a lesson (D-069): who is at the machine, what one reads, and the hall."""

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import pytest
from test_lessons import EXPERT, FILE, weighing
from test_web_page import ask_node, for_page, shorter

from bikefactory.factory import load_factory
from bikefactory.orders import MINUTES_PER_DAY
from bikefactory.rules import Rule
from bikefactory.runs import Run, Runs
from bikefactory.simulator import Event, Ill, JobEvent, LessonEvent
from bikefactory.website_files import factory_for_page, rule_for_rust

ROOT = Path(__file__).parents[1]
# Teaches whenever somebody could learn: the published methods never do.
TEACHES: Rule = weighing(**{"always 1": 2.0})

# Who learns at which machine, every minute, written down when it changes. And of each free machine
# that waits for somebody who knows its step: how many of those are here.
ASK_WHO_LEARNS = """
import { floorAt } from "./src/day.ts";
import { movesOf } from "./src/moves.ts";
import { reasonOf } from "./src/why.ts";
import { sentence } from "./src/words.ts";

const { week, factory, rule, reads } = asked;
const start = openWeek(factory, week);
const moves = movesOf(factory, week, await playWeek(start, { rule }), waysOf(start));
const lessons = [], know = [];
for (let minute = 0, before; minute < week.days * 24 * 60; minute++) {
  const floor = floorAt(factory, moves, minute);
  const busy = new Set();
  const now = [];
  floor.machines.forEach(({ job }, machine) => {
    for (const worker of job?.workers ?? []) {
      if (busy.has(worker)) throw new Error(`worker ${worker} is twice at work at ${minute}`);
      busy.add(worker);
    }
    if (job?.lesson === undefined) return;
    const [teacher, learner] = job.workers;
    const { machine: at, place } = floor.workers[learner];
    if (at !== machine || place !== 1) throw new Error(`the learner is not there at ${minute}`);
    now.push([machine, teacher, learner]);
  });
  if (JSON.stringify(now) !== before) lessons.push([minute, now]);
  before = JSON.stringify(now);
  if (minute % 7) continue;
  floor.machines.forEach((_, machine) => {
    const reason = reasonOf(factory, moves, floor, machine);
    if (reason.why === "nobody") know.push([minute, machine, reason.know]);
  });
}
console.log(JSON.stringify({ lessons, know }));
for (const [minute, machine] of reads) {
  const floor = floorAt(factory, moves, minute);
  const sign = factory.machines[machine].sign;
  console.log(JSON.stringify(sentence({ factory, moves, floor }, sign)));
}
"""


def clock(minute: int) -> str:
    """Minute 0 is 08:00."""
    return f"{8 + minute // 60:02}:{minute % 60:02}"


def lessons_in(log: list[Event], minutes: int, machines: list[str]) -> list[list[Any]]:
    """From the log alone: who learns where, each minute in which that changes."""
    changes: defaultdict[int, list[tuple[str, tuple[str, str] | None]]] = defaultdict(list)
    for event in log:
        match event:
            case LessonEvent(what="lesson", trio=job, learner=learner):
                changes[event.minute].append((job.machine, (job.worker, learner)))
            case JobEvent(what="end" | "pause", trio=job):  # also when the machine breaks
                changes[event.minute].append((job.machine, None))
    here: dict[str, tuple[str, str]] = {}
    said: list[list[Any]] = []
    for minute in sorted({0} | changes.keys()):
        for machine, who in changes[minute]:
            if who is None:
                here.pop(machine, None)
            else:
                here[machine] = who
        now = sorted([machines.index(machine), *who] for machine, who in here.items())
        if minute < minutes and (not said or now != said[-1][1]):
            said.append([minute, now])
    return said


@pytest.mark.usefixtures("browser_version")
def test_the_learner_is_at_the_machine_for_the_lesson_and_one_reads_who_teaches_whom() -> None:
    factory = load_factory(FILE)
    run: Run = shorter(Runs(factory, "tuning").run(1))
    ill = Ill("Nora", 1, 2)  # so that somebody is missing too
    simulation = run.start()
    simulation.play(TEACHES)
    log = simulation.log()
    names = list(factory.workers)
    machines = [machine.id for machine in factory.machines]
    steps = {machine.id: machine.step for machine in factory.machines}

    given = [event for event in log if isinstance(event, LessonEvent) and event.what == "lesson"]
    whole = [e for e in log if isinstance(e, LessonEvent) and e.what == "lesson over"]
    stopped = {e.trio.machine for e in log if isinstance(e, JobEvent) and e.what == "pause"}
    assert stopped & {e.trio.machine for e in given}, "no lesson was stopped by a breakdown"
    third = next(e for e in given if e.lesson == 3 and e.trio.step == "Sand")
    needed = factory.lessons.lessons_needed if factory.lessons else 0
    starts = [e for e in log if isinstance(e, JobEvent) and e.what == "start"]
    # One whose learner doesn't go on there at once: then the machine still says it.
    on = {(e.trio.machine, e.trio.worker, e.minute) for e in starts}
    last = next(
        e
        for e in whole
        if e.lesson == needed
        and e.trio.step not in ("Decals", "Wheels", "Drivetrain")  # said with more words
        and (e.trio.machine, e.learner, e.minute) not in on
    )
    # The first job that the learner does alone.
    with_learner = {(e.trio.machine, e.minute) for e in given}
    alone = next(
        e
        for e in starts
        if (e.trio.worker, e.trio.step) == (last.learner, last.trio.step)
        and e.minute >= last.minute
        and (e.trio.machine, e.minute) not in with_learner
    )
    reads = [(e.minute, machines.index(e.trio.machine)) for e in (third, last, alone)]

    week = for_page(run)
    asked = {
        "week": week["week"],
        "factory": factory_for_page(factory) | {"numbers": week["numbers"]},
        "rule": rule_for_rust(TEACHES),
        "reads": reads,
    }
    seen, *says = map(json.loads, ask_node(ASK_WHO_LEARNS, asked))

    expected = lessons_in(log, len(run.days) * MINUTES_PER_DAY, machines)
    in_numbers = [
        [minute, [[machine, names.index(one), names.index(other)] for machine, one, other in now]]
        for minute, now in expected
    ]
    assert seen["lessons"] == in_numbers

    assert f"{third.trio.worker} shows {third.learner} how to sand, lesson 3 of 20." in says[0]
    how = last.trio.step.lower()
    assert f"{last.learner} can {how} now, after 20 lessons: first slowly." in says[1]
    assert f"{last.learner} can {how} now, but still slowly." in says[2]

    # Who has learned a step counts among those who know it.
    learned = {(e.learner, e.trio.step): e.minute for e in whole if e.lesson == needed}
    away = {(e.worker, e.minute // MINUTES_PER_DAY) for e in log if e.what == "ill"}
    more_than_before = 0
    for minute, machine, know in seen["know"]:
        step = steps[machines[machine]]
        day, time = divmod(minute, MINUTES_PER_DAY)
        here = [
            name
            for name, worker in factory.workers.items()
            if factory.shifts[worker.shift].start <= clock(time) < factory.shifts[worker.shift].end
            and (name, day) not in away
        ]
        had = [name for name in here if step in factory.workers[name].speed]
        now = [name for name in here if learned.get((name, step), minute + 1) <= minute]
        assert know == len(set(had) | set(now)), (minute, machines[machine])
        more_than_before += len(set(now) - set(had)) > 0
    assert more_than_before


# The people of the page, drawn at each kind of ordinary machine, in the small hall and in a large one:
# how many points of the learner's body are inside a machine, a bike or the teacher, and whether the
# other way round.
ASK_FOR_THE_HALL = """
import * as THREE from "three";
import { Models } from "./src/hall/models.ts";
import { IN_LARGE_HALL, LARGE } from "./src/hall/large.ts";
import { People } from "./src/hall/people.ts";
import { walksOf } from "./src/walks.ts";

const material = new THREE.MeshBasicMaterial();
const materials = { solid: material, back: material, glass: material, light: material };

/** Points all over the triangles. */
function points(geometry, matrix) {
  const position = geometry.getAttribute("position");
  const count = geometry.index?.count ?? position.count;
  const out = [];
  for (let first = 0; first < count; first += 3) {
    const [a, b, c] = [0, 1, 2].map((n) => {
      const at = geometry.index?.getX(first + n) ?? first + n;
      return new THREE.Vector3().fromBufferAttribute(position, at).applyMatrix4(matrix);
    });
    const long = Math.max(a.distanceTo(b), b.distanceTo(c), c.distanceTo(a));
    const parts = Math.ceil(long / 0.015) || 1;
    for (let i = 0; i <= parts; i++)
      for (let j = 0; j <= parts - i; j++)
        out.push(a.clone().multiplyScalar(i / parts).addScaledVector(b, j / parts)
          .addScaledVector(c, 1 - (i + j) / parts));
  }
  return out;
}

/** The boxes around the parts of the people that are drawn now, and points on them. */
function drawn(people) {
  const boxes = [], all = [];
  let notebooks = 0;
  people.group.children.forEach((crowd, number) => {
    for (const mesh of crowd.children) {
      mesh.geometry.computeBoundingBox();
      for (let n = 0; n < mesh.count; n++) {
        const matrix = new THREE.Matrix4();
        mesh.getMatrixAt(n, matrix);
        boxes.push({ box: mesh.geometry.boundingBox, back: matrix.clone().invert() });
        for (const point of points(mesh.geometry, matrix)) all.push(point);
      }
    }
  });
  return { boxes, all };
}

const inside = ({ boxes }, cloud) =>
  cloud.filter((point) =>
    boxes.some(({ box, back }) => {
      const own = point.clone().applyMatrix4(back);
      return box.clone().expandByScalar(-0.006).containsPoint(own);
    })).length;

const file = JSON.parse(readFileSync("src/files/factory.json", "utf8"));
for (const metres of [6, 10]) {
  const map = { ...file.numbers.carts.map, metres_per_square: metres };
  const carts = { ...file.numbers.carts, map };
  const factory = { ...file, numbers: { ...file.numbers, carts } };
  const models = new Models(factory, new Map(), { LARGE, IN_LARGE_HALL });
  const steps = factory.numbers.machine_steps;
  for (const step of new Set(steps)) {
    const machine = steps.indexOf(step);
    const machines = steps.map((own) => ({ step: own, job: { lesson: 1 }, bikes: [] }));
    const away = { onShift: false, waits: false };
    const at = (place) => ({ onShift: true, waits: false, machine, place });
    const see = (workers) => {
      const floor = { minute: 0, machines, workers, mechanics: [] };
      const people = new People(factory, models, materials);
      const walks = walksOf(factory, floor, floor);
      people.draw({ now: 0.99, seconds: 1, worked: 0, floor, walks });
      return drawn(people);
    };
    const teacher = see([away, away, at(0)]); // the third worker is as tall as they get
    const learner = see([away, away, at(1)]);

    const { model, size } = models.of(machine, machines[machine]);
    const whole = new THREE.Matrix4().makeScale(size, size, size);
    const [row, column] = factory.squares
      .flatMap((signs, row) => signs.map((sign, column) => [row, column, sign]))
      .find(([, , sign]) => sign === factory.machines[machine].sign);
    whole.setPosition(column + 0.5, 0, row + 0.5);
    const things = [];
    const add = (shape, place) => {
      for (const geometry of Object.values(shape)) {
        const matrix = whole.clone().multiply(place);
        for (const point of points(geometry, matrix)) if (point.y > 0.04) things.push(point);
      }
    };
    add(model.shape, new THREE.Matrix4());
    for (const mover of model.movers) {
      for (let turned = 0; turned < 8; turned += 0.5) {
        for (const place of mover.places(turned, turned / 8)) add(mover.shape, place);
      }
    }
    // The bike: up to the saddle from wheel to wheel, and higher only towards the handlebars.
    const is = model.bikes?.(0, 0.5, 0) ?? { at: model.bike.at, size: 1.35 };
    for (let x = -0.23; x <= 0.235; x += 0.015) {
      for (let y = 0; y <= (x > -0.09 ? 0.25 : 0.19); y += 0.015) {
        for (let z = -0.03; z <= 0.03; z += 0.015) {
          const point = new THREE.Vector3(x, y, z).multiplyScalar(is.size ?? 1.35);
          things.push(point.add(new THREE.Vector3(...is.at)).applyMatrix4(whole));
        }
      }
    }
    console.log(JSON.stringify({
      step: factory.areas[step].step,
      metres,
      inThings: inside(learner, things),
      inTeacher: inside(learner, teacher.all) + inside(teacher, learner.all),
      books: [teacher, learner].map(({ boxes }) => boxes.length),
    }));
  }
}
"""


@pytest.mark.usefixtures("browser_version")
def test_at_every_kind_of_machine_the_learner_stands_free_and_holds_a_notebook() -> None:
    seen = [json.loads(line) for line in ask_node(ASK_FOR_THE_HALL, {})]
    assert len(seen) == 2 * len(load_factory(ROOT / "data/factory.json").steps)
    for one in seen:
        where = f"{one['step']}, squares of {one['metres']} m"
        assert (one["inThings"], one["inTeacher"]) == (0, 0), where
        teacher, learner = one["books"]
        assert learner == teacher + 1, where  # the notebook
