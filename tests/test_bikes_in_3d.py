"""How the 3D factory draws each model of bike (web/src/hall/builds.ts and parts.ts)."""

import json
import subprocess
from functools import cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[1]
MODELS = list(json.loads((ROOT / "data/factory.json").read_text("utf-8"))["models"])
MADE_UP = ["Unicycle", "constructor"]  # a visitor names the models of their factory

# Puts each bike together as the page does, and measures it.
MEASURE = """
import * as THREE from "three";
import { buildOf } from "./src/hall/builds.ts";
import { partShapes, partsOf } from "./src/hall/parts.ts";

const asked = JSON.parse((await import("node:fs")).readFileSync(0, "utf-8"));
const shapes = partShapes(false);
for (const name of asked) {
  const build = buildOf(name);
  const parts = partsOf(build);
  const [all, wheels] = [new THREE.Box3(), new THREE.Box3()];
  let lowest = 0;
  for (const { crowd, when, at, spin } of parts) {
    const place = new THREE.Matrix4().makeTranslation(spin?.x ?? 0, spin?.y ?? 0, 0).multiply(at);
    const box = new THREE.Box3();
    for (const geometry of Object.values(shapes[crowd])) {
      geometry.computeBoundingBox();
      box.union(geometry.boundingBox.clone().applyMatrix4(place));
    }
    lowest = Math.min(lowest, box.min.y);
    if (when === "Wheels") wheels.union(box);
    if (when !== "rush" && when !== "stand") all.union(box); // the flag waves behind the bike
  }
  console.log(JSON.stringify({
    shape: parts.map(({ crowd, when, at }) => [crowd, when, ...at.elements].join()).join(";"),
    steps: [...new Set(parts.map(({ when }) => when))].sort(),
    saddles: parts.filter(({ crowd }) => crowd === "saddle").length,
    radii: [build.rear.radius, build.front.radius],
    motor: build.battery !== undefined,
    lowest,
    tyres: wheels.min.y,
    long: (all.max.x - all.min.x) * (build.fit ?? 1),
  }));
}
"""


@cache
def bikes() -> dict[str, Any]:
    names = MODELS + MADE_UP
    node = subprocess.run(
        ["node", "--input-type=module", "--eval", MEASURE],
        cwd=ROOT / "web",
        input=json.dumps(names),
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    return dict(zip(names, map(json.loads, node.stdout.splitlines()), strict=True))


def test_each_model_has_a_bike_of_its_own_and_a_made_up_one_gets_the_usual_bike() -> None:
    assert len(MODELS) == 12
    assert len({bikes()[model]["shape"] for model in MODELS}) == 12
    usual, other = (bikes()[name]["shape"] for name in MADE_UP)
    assert usual == other
    assert usual not in {bikes()[model]["shape"] for model in MODELS}


def test_a_visitor_tells_the_models_apart_by_what_only_they_have() -> None:
    """From the story and D-080: which have a motor, which small wheels (20 inches, not 28), and
    that a tandem has two saddles."""
    small = {model: [radius < 0.075 for radius in bikes()[model]["radii"]] for model in MODELS}

    assert [model for model in MODELS if bikes()[model]["motor"]] == ["E-City", "E-Mountain"]
    assert [model for model in MODELS if all(small[model])] == ["Kids", "Folding", "BMX"]
    assert [model for model in MODELS if small[model] == [False, True]] == ["Cargo"]
    assert [model for model in MODELS if bikes()[model]["saddles"] == 2] == ["Tandem"]


def test_every_bike_grows_step_by_step_stands_on_the_floor_and_has_room_in_the_yard() -> None:
    """In the yard the bikes of one row stand 0.55 squares apart, so none may be that long."""
    steps = {"loose", "stand", "rush", "Weld", "Decals", "Wheels", "Drivetrain", "Assemble"}
    for name, bike in bikes().items():
        assert set(bike["steps"]) == steps, name
        assert bike["lowest"] > -0.001, name  # nothing goes into the floor
        assert abs(bike["tyres"]) < 0.004, name  # and its tyres touch it
        assert bike["long"] < 0.55, name
