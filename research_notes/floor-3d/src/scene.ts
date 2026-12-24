// The factory at one moment, in 3D. day.ts, moves.ts and carts.ts of the website say where
// everything is; here it gets a shape.

import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { cartsAt, exitSpot } from "../../../web/src/carts.ts";
import { type Floor, floorAt } from "../../../web/src/day.ts";
import { latest, MINUTES_PER_DAY, type Moves, type Order } from "../../../web/src/moves.ts";
import type { Factory } from "../../../web/src/simulator.ts";
import { Bikes } from "./bikes.ts";
import { boundsOf, Hall, squareOf, WALL } from "./hall.ts";
import { BLUE_HOUR, darkness, type Look, TROUBLE } from "./looks.ts";
import { type MachineModel, machineModels } from "./machines.ts";
import { People } from "./people.ts";
import { Crowd, type Kind, Model, placed, type Shape, type Spot } from "./shapes.ts";

/** Where a thing is and how it is turned. */
type Pose = { at: Spot; turn: number; size?: number };
type Standing = { order: Order; pose: Pose; stage: number; painted: number; machine?: number };

const YARD_ROWS = 27;
// A bike is drawn a little larger where there is room for it.
const [IN_MACHINE, ON_CART, BESIDE, IN_AREA] = [1.17, 1.1, 1.08, 0.97];

export class View {
  readonly camera = new THREE.PerspectiveCamera(24, 1, 1, 120);
  readonly controls: OrbitControls;
  readonly renderer: THREE.WebGLRenderer;
  floor: Floor | undefined; // as drawn last
  private readonly scene = new THREE.Scene();
  private readonly hall: Hall;
  private readonly bikes: Bikes;
  private readonly people: People;
  private readonly crowds: Record<string, Crowd> = {};
  private readonly models: MachineModel[]; // of each step
  private readonly centres: [number, number][]; // of each machine
  private readonly areas: [number, number][];
  private readonly glows: THREE.InstancedMesh;
  private readonly before = new Map<
    string,
    { key: string; pose: Pose; since: number; from?: Pose }
  >();
  private clock = 0; // seconds that were really drawn
  private moment = 0.45; // seconds that a bike needs to get to its next place: less when time runs fast
  private standing: Order[] = []; // the bikes on the floor in this minute
  private finished: Order[] = []; // today, in the order they were finished
  private paints: { from: number; order: Order }[][] = []; // of each machine
  private known: Moves | undefined;

  private readonly factory: Factory;
  private readonly look: Look;

  constructor(factory: Factory, look: Look, canvas: HTMLCanvasElement) {
    this.factory = factory;
    this.look = look;
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer = renderer;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.toneMapping = THREE.NeutralToneMapping;

    const room = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04);
    this.scene.environment = room.texture;
    const surface = (roughness: number, more = {}) =>
      new THREE.MeshStandardMaterial({ vertexColors: true, roughness, ...more });
    const materials: Record<Kind, THREE.Material> = {
      solid: surface(0.62),
      glass: surface(0.15, { transparent: true, opacity: 0.3, depthWrite: false }),
      light: new THREE.MeshBasicMaterial({ vertexColors: true }),
    };
    const glossy = { ...materials, solid: surface(0.32) };

    this.lights();
    this.hall = new Hall(factory, look, materials);
    this.scene.add(this.hall.group);

    const models = machineModels(look);
    this.models = factory.areas.map(({ step }) => models[step]);
    this.centres = factory.machines.map(({ sign }) => squareOf(factory, sign));
    this.areas = factory.areas.map(({ sign }) => squareOf(factory, sign));
    const crowd = (name: string, shape: Shape, most: number, shadows = true) => {
      this.crowds[name] = new Crowd(shape, materials, most, shadows);
      this.scene.add(this.crowds[name].group);
    };
    this.models.forEach((model, step) => {
      crowd(`machine ${step}`, model.shape, 12);
      if (model.colour) {
        crowd("paint wall", model.colour.wall, 24);
        crowd("paint drum", model.colour.drum, 12);
      }
      model.movers.forEach((mover, n) => {
        crowd(`mover ${step} ${n}`, mover.shape, 60);
      });
    });
    const make = () => new Model(look);
    crowd("pad", make().box("plain", [0.94, 0.012, 0.94], [0, 0, 0]).done(), 60);
    crowd("strip", make().box("plain", [1, 0.01, 0.022], [0.5, 0, 0]).done(), 120, false);
    crowd("slot", make().box("plain", [0.3, 0.003, 0.02], [0, 0.006, 0]).done(), 200, false);
    crowd("edge", make().box("plain", [0.96, 0.004, 0.022], [0, 0.005, 0]).done(), 60, false);
    crowd("thick edge", make().box("plain", [1.0, 0.035, 0.05], [0, 0.0, 0]).done(), 60);
    crowd("sheets", make().box("plain", [0.15, 0.016, 0.2], [0, 0, 0]).done(), 80);
    crowd(
      "desk",
      make()
        .box("wood", [0.84, 0.026, 0.4], [0, 0.17, 0])
        .box("shell", [0.2, 0.17, 0.34], [-0.28, 0, 0])
        .box("shell", [0.2, 0.17, 0.34], [0.28, 0, 0])
        .done(),
      4,
    );
    crowd(
      "cart",
      make()
        .box("accent", [0.5, 0.05, 0.21], [0, 0.022, 0])
        .box("shell", [0.46, 0.014, 0.17], [0, 0.07, 0])
        .box("light", [0.008, 0.02, 0.13], [0.251, 0.036, 0])
        .rod("rubber", [0.15, 0.028, -0.095], [0.15, 0.028, 0.095], 0.028, 14)
        .rod("rubber", [-0.15, 0.028, -0.095], [-0.15, 0.028, 0.095], 0.028, 14)
        .done(),
      8,
    );
    const post = (model: Model, x: number, z: number) =>
      model
        .disc("dark", 0.045, 0.02, [x, 0.012, z], "y", 14)
        .rod("dark", [x, 0, z], [x, 0.2, z], 0.011);
    const barrier = make();
    for (const [x, z] of [
      [-0.46, 0.46],
      [0.46, 0.46],
      [0.46, -0.1],
      [0, 0.46],
    ])
      post(barrier, x, z);
    for (let piece = 0; piece < 12; piece++) {
      const role = piece % 2 ? "dark" : "shell";
      barrier.box(role, [0.0767, 0.035, 0.006], [-0.422 + piece * 0.0767, 0.15, 0.46]);
      if (piece < 7) barrier.box(role, [0.006, 0.035, 0.08], [0.46, 0.15, 0.42 - piece * 0.08]);
    }
    crowd("barrier", barrier.done(), 12);
    crowd("spark", make().box("light", [0.018, 0.007, 0.007], [0, 0, 0]).done(), 300, false);
    crowd(
      "mist",
      { glass: make().ball("plain", 0.05, [0, 0, 0], [1, 1, 1], 10).done().solid },
      80,
      false,
    );

    const growth = Object.fromEntries(factory.areas.map(({ step }, number) => [step, number + 1]));
    const { Weld: welded, Decals: decals, Wheels: wheels, Drivetrain: drivetrain } = growth;
    this.bikes = new Bikes(
      look,
      { welded, decals, wheels, drivetrain, top: growth.Assemble },
      glossy,
      surface(0.34, { metalness: 0.55 }),
      420,
    );
    this.people = new People(look, materials, 60);
    this.scene.add(this.bikes.group, this.people.group);
    this.glows = this.makeGlows();
    this.benches(materials);

    this.controls = new OrbitControls(this.camera, canvas);
    Object.assign(this.controls, {
      enableDamping: true,
      dampingFactor: 0.08,
      minPolarAngle: 0.15,
      maxPolarAngle: 1.36,
      minDistance: 6,
      maxDistance: 70,
      zoomToCursor: true,
      rotateSpeed: 0.55,
      zoomSpeed: 0.8,
      screenSpacePanning: false, // it moves along the floor
      maxTargetRadius: 8, // and not away from the hall
    });
    this.controls.cursor.set(factory.squares[0].length / 2, 0, factory.squares.length / 2);
  }

  private readonly sun = new THREE.DirectionalLight();
  private readonly air = new THREE.HemisphereLight();
  private readonly ground = new THREE.ShadowMaterial();
  private readonly sky = new THREE.Color();
  private lamps = 0;

  private lights(): void {
    const { squares } = this.factory;
    const middle = new THREE.Vector3(squares[0].length / 2 - 0.7, 0, squares.length / 2);
    const { sun } = this;
    sun.target.position.copy(middle);
    sun.castShadow = true;
    sun.shadow.mapSize.set(4096, 4096);
    sun.shadow.radius = 3;
    sun.shadow.bias = -0.0004;
    sun.shadow.normalBias = 0.012;
    const reach = 9.8;
    Object.assign(sun.shadow.camera, {
      left: -reach,
      right: reach,
      top: 7.5,
      bottom: -7.5,
      near: 1,
      far: 34,
    });
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(90, 90).rotateX(-Math.PI / 2),
      this.ground,
    );
    ground.position.set(middle.x, -0.1, middle.z);
    ground.receiveShadow = true;
    this.scene.add(sun, sun.target, this.air, ground);
    this.lightAt(0);
  }

  /** The light at this minute after midnight. Gives the colour of the sky, and if it is dark. */
  lightAt(minuteOfDay: number): { sky: string; isDark: boolean } {
    const { day, evening } = this.look;
    const late = darkness(minuteOfDay);
    const between = (one: number, other: number) => one + (other - one) * late;
    const mix = (into: THREE.Color, one: string, other: string) =>
      into.set(one).lerp(new THREE.Color(other), late);
    const { sun, air } = this;
    mix(sun.color, day.sun.colour, evening.sun.colour);
    sun.intensity = between(day.sun.strength, evening.sun.strength);
    const [start, end] = [day.sun.from, evening.sun.from];
    sun.position.copy(sun.target.position);
    sun.position.x += between(start[0], end[0]);
    sun.position.y += between(start[1], end[1]);
    sun.position.z += between(start[2], end[2]);
    mix(air.color, day.air.above, evening.air.above);
    mix(air.groundColor, day.air.below, evening.air.below);
    air.intensity = between(day.air.strength, evening.air.strength);
    this.scene.environmentIntensity = between(day.shine, evening.shine);
    this.ground.opacity = between(day.shadow, evening.shadow);
    this.renderer.toneMappingExposure = between(day.exposure, evening.exposure);
    this.lamps = between(day.lamps, evening.lamps);
    if (day.sky === evening.sky) this.sky.set(day.sky);
    else {
      const steps: [number, string][] = [[0, day.sky], ...BLUE_HOUR, [1, evening.sky]];
      const n = Math.max(
        steps.findIndex(([until]) => late <= until),
        1,
      );
      const [[from, one], [until, other]] = [steps[n - 1], steps[n]];
      this.sky.set(one).lerp(new THREE.Color(other), (late - from) / (until - from));
    }
    const { r, g, b } = this.sky; // linear: how bright it is to the eye
    return {
      sky: `#${this.sky.getHexString()}`,
      isDark: 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.22,
    };
  }

  /** Round spots of light: around a machine at work in the evening, and where somebody welds. */
  private makeGlows(): THREE.InstancedMesh {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 128;
    const pen = canvas.getContext("2d") as CanvasRenderingContext2D;
    const light = pen.createRadialGradient(64, 64, 0, 64, 64, 64);
    for (const [at, strength] of [
      [0, 1],
      [0.35, 0.5],
      [0.7, 0.12],
      [1, 0],
    ]) {
      light.addColorStop(at, `rgba(255,255,255,${strength})`);
    }
    pen.fillStyle = light;
    pen.fillRect(0, 0, 128, 128);
    const mesh = new THREE.InstancedMesh(
      new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({
        map: new THREE.CanvasTexture(canvas),
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        toneMapped: false,
      }),
      80,
    );
    mesh.setColorAt(0, new THREE.Color());
    mesh.frustumCulled = false;
    mesh.renderOrder = 2;
    this.scene.add(mesh);
    return mesh;
  }

  /** In front, where the free workers are: benches and plants. */
  private benches(materials: Record<Kind, THREE.Material>): void {
    const { front, left, right } = boundsOf(this.factory);
    const model = new Model(this.look);
    for (let x = left + 1.2; x < right - 0.8; x += 2.4) {
      model
        .box("wood", [0.8, 0.025, 0.15], [x, 0.11, front - 0.15])
        .box("dark", [0.03, 0.11, 0.12], [x - 0.32, 0, front - 0.15])
        .box("dark", [0.03, 0.11, 0.12], [x + 0.32, 0, front - 0.15]);
      const pot = x + 1.2;
      if (pot > right - 0.5) continue;
      model.rod("shell", [pot, 0, front - 0.16], [pot, 0.13, front - 0.16], 0.065, 16, 0.085);
      for (const [dx, dy, dz, r] of [
        [0, 0.24, 0, 0.1],
        [0.05, 0.33, 0.02, 0.07],
        [-0.05, 0.31, -0.02, 0.065],
      ]) {
        model.ball("leaf", r, [pot + dx, dy, front - 0.16 + dz], [1, 1.1, 1], 12);
      }
    }
    for (const [kind, shape] of Object.entries(model.done())) {
      const mesh = new THREE.Mesh(shape, materials[kind as Kind]);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      this.scene.add(mesh);
    }
  }

  // ---------------------------------------------------------------- the camera

  private free = { left: 0, top: 0, right: 0, bottom: 0 }; // of the screen, in pixels: not covered

  resize(
    width: number,
    height: number,
    covered: { left: number; top: number; right: number; bottom: number },
  ): void {
    this.free = covered;
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
  }

  /** The first view: from an angle, as near as the whole hall allows. */
  home(turn?: number, tilt?: number): { position: THREE.Vector3; target: THREE.Vector3 } {
    const { left, right, back, front } = boundsOf(this.factory);
    const canvas = this.renderer.domElement;
    const [width, high] = [canvas.clientWidth, canvas.clientHeight];
    const angle = turn ?? (width > high ? 0.46 : 1.32);
    const height = tilt ?? (width > high ? 0.72 : 0.9);
    const way = new THREE.Vector3(
      Math.sin(angle) * Math.cos(height),
      Math.sin(height),
      Math.cos(angle) * Math.cos(height),
    );
    const corners = [left, right].flatMap((x) =>
      [back, front].flatMap((z) =>
        [0, z === back ? WALL : 0.3].map((y) => new THREE.Vector3(x, y, z)),
      ),
    );
    const camera = this.camera.clone();
    const target = new THREE.Vector3((left + right) / 2, 0, (back + front) / 2);
    const free = {
      left: (this.free.left / width) * 2 - 1,
      right: 1 - (this.free.right / width) * 2,
      top: 1 - (this.free.top / high) * 2,
      bottom: (this.free.bottom / high) * 2 - 1,
    };
    let distance = 30;
    // Moves nearer and to the middle, until the hall just fills the free part of the screen.
    for (let round = 0; round < 40; round++) {
      camera.position.copy(target).addScaledVector(way, distance);
      camera.lookAt(target);
      camera.updateMatrixWorld();
      const seen = corners.map((corner) => corner.clone().project(camera));
      const [x, y] = [seen.map((point) => point.x), seen.map((point) => point.y)];
      const [x0, x1, y0, y1] = [Math.min(...x), Math.max(...x), Math.min(...y), Math.max(...y)];
      const fit = Math.max(
        (x1 - x0) / (free.right - free.left),
        (y1 - y0) / (free.top - free.bottom),
      );
      distance *= fit;
      const half = Math.tan(((camera.fov / 2) * Math.PI) / 180) * distance;
      const across = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
      const up = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);
      target.addScaledVector(
        across,
        ((x0 + x1) / 2 - (free.left + free.right) / 2) * half * camera.aspect,
      );
      target.addScaledVector(up, ((y0 + y1) / 2 - (free.top + free.bottom) / 2) * half);
    }
    // The controls turn around a point on the floor.
    target.addScaledVector(way, -target.y / way.y);
    return { position: target.clone().addScaledVector(way, distance), target };
  }

  // ---------------------------------------------------------------- one moment

  /** `worked`: the seconds that machines have moved; it stands still in a pause. */
  draw(
    moves: Moves,
    now: number,
    worked: number,
    seconds: number,
    speed: number,
    jumped: boolean,
  ): void {
    this.moment = Math.min(0.45, 0.6 / speed);
    const { factory } = this;
    const minute = Math.floor(now);
    this.clock += seconds;
    if (this.known !== moves) this.meet(moves);
    if (
      this.floor === undefined ||
      this.floor.minute !== minute ||
      jumped ||
      this.known !== moves
    ) {
      this.floor = floorAt(factory, moves, minute);
      this.standing = moves.orders.filter(
        ({ moves: steps, gone }) => steps.length > 0 && steps[0].minute <= minute && minute < gone,
      );
      const morning = minute - (minute % MINUTES_PER_DAY);
      this.finished = moves.orders
        .filter(({ gone }) => morning <= gone && gone <= minute)
        .sort((one, other) => one.gone - other.gone || one.number - other.number);
    }
    this.known = moves;
    if (jumped) this.before.clear();
    for (const crowd of Object.values(this.crowds)) crowd.empty();
    this.bikes.empty();
    this.people.empty();
    this.glowCount = 0;

    this.drawMachines(this.floor, now, worked);
    this.drawAreas(this.floor);
    this.drawBikes(this.floor, moves, now, worked, seconds, jumped);
    this.drawPeople(this.floor, worked);
    this.hall.tell(now % MINUTES_PER_DAY, factory.opens);

    for (const crowd of Object.values(this.crowds)) crowd.show();
    this.bikes.show();
    this.people.show();
    this.glows.count = this.glowCount;
    this.glows.instanceMatrix.needsUpdate = true;
    if (this.glows.instanceColor) this.glows.instanceColor.needsUpdate = true;
    this.controls.update();
    this.hall.look(this.camera.position, this.controls.target, jumped ? 1 : seconds);
    this.renderer.render(this.scene, this.camera);
  }

  private meet(moves: Moves): void {
    this.paints = this.factory.machines.map(() => []);
    for (const order of moves.orders) {
      for (const move of order.moves) {
        if (move.what === "works") this.paints[move.machine].push({ from: move.minute, order });
      }
    }
    for (const list of this.paints) list.sort((one, other) => one.from - other.from);
  }

  private drawMachines(floor: Floor, now: number, worked: number): void {
    const { look } = this;
    const colour = new THREE.Color();
    floor.machines.forEach((machine, number) => {
      const step = this.factory.numbers.machine_steps[number];
      const model = this.models[step];
      const [x, z] = this.centres[number];
      const place = placed([x, 0, z]);
      const { state, job } = machine;
      const isBroken =
        state === "waits for part" || state === "waits for mechanic" || state === "in repair";
      const works = state === "works";
      const tint = isBroken ? colour.setRGB(0.42, 0.45, 0.48) : colour.setRGB(1, 1, 1);
      this.crowds[`machine ${step}`].add(place, tint);
      const turned = works ? worked + number * 1.7 : number * 1.7;
      model.movers.forEach((mover, n) => {
        for (const local of mover.places(turned)) {
          this.crowds[`mover ${step} ${n}`].add(local.premultiply(place), tint);
        }
      });
      if (model.colour) {
        const last = latest(this.paints[number], now, ({ from }) => from);
        const change = state === "changes colour" ? job?.newColour : undefined;
        const [wx, wy, wz] = model.colour.at;
        const wall = placed([x + wx, wy, z + wz]);
        const old = change ? change.from : last?.order.colour;
        colour.set(old ? look.paint[old] : look.colours.soft);
        this.crowds["paint wall"].add(wall, colour);
        this.crowds["paint drum"].add(place, colour);
        if (change && job) {
          // The new colour rises from below.
          const done = Math.max((now - job.from) / (change.until - job.from), 0.02);
          wall.setPosition(x + wx, wy, z + wz + 0.004).scale(new THREE.Vector3(1.0, done, 1));
          this.crowds["paint wall"].add(wall, colour.set(look.paint[change.to]));
        }
      }
      this.crowds.pad.add(place, colour.set(state === "blocked" ? TROUBLE : look.floor.pad));
      if (isBroken) this.crowds.barrier.add(place);
      const share = job ? (now - job.from) / job.minutes : machine.repaired;
      if (share !== undefined) this.bar(x, z, Math.min(share, 1));

      if (works && this.lamps > 0)
        this.glow([x, 0.02, z + 0.12], 1.65, "#ffdf9f", 0.36 * this.lamps);
      if (works && model.sparks) this.weld(place, model.sparks, worked + number * 3.3);
      if (works && model.spray && machine.bike)
        this.spray(place, model.spray, worked + number, number, now);
    });
  }

  /** How far a job is: a line on the floor in front of the machine. */
  private bar(x: number, z: number, share: number): void {
    const colour = new THREE.Color(this.look.floor.line);
    const long = placed([x - 0.42, 0.01, z + 0.435]);
    this.crowds.strip.add(long.clone().scale(new THREE.Vector3(0.84, 1, 1)), colour);
    colour.set(this.look.colours.accent);
    this.crowds.strip.add(
      long.scale(new THREE.Vector3(Math.max(0.84 * share, 0.001), 1.5, 1.05)),
      colour,
    );
  }

  private glowCount = 0;
  private glow(at: Spot, size: number, colour: string, strength: number): void {
    this.glows.setMatrixAt(this.glowCount, placed(at, 0, size));
    this.glows.setColorAt(this.glowCount++, new THREE.Color(colour).multiplyScalar(strength));
  }

  private weld(place: THREE.Matrix4, at: Spot, time: number): void {
    const pause = Math.sin(time * 0.9) > 0.75; // now and then the torch is lifted
    if (pause) return;
    const flicker = 0.8 + 0.2 * Math.sin(time * 47) * Math.sin(time * 31);
    const middle = new THREE.Vector3(...at).applyMatrix4(place);
    this.glow([middle.x, 0.022, middle.z], 1.1, "#bfe0ff", (0.2 + 0.4 * this.lamps) * flicker);
    this.glow([middle.x, middle.y + 0.03, middle.z + 0.03], 0.24, "#ffffff", 1.5 * flicker);
    for (let spark = 0; spark < 16; spark++) {
      const life = (time * 1.9 + spark * 0.381) % 1;
      const round = Math.floor(time * 1.9 + spark * 0.381);
      const angle = Math.sin(spark * 91.7 + round * 13.1) * Math.PI;
      const far = (0.1 + 0.16 * Math.abs(Math.sin(spark * 37.7 + round * 7.3))) * life;
      const y = middle.y + 0.24 * life - 0.42 * life * life;
      if (y < 0.012) continue;
      const spot: Spot = [middle.x + Math.cos(angle) * far, y, middle.z + Math.sin(angle) * far];
      this.crowds.spark.add(placed(spot, -angle, 1.3 - life, 0, 0.8 - 2 * life));
    }
  }

  private spray(place: THREE.Matrix4, at: Spot, time: number, number: number, now: number): void {
    const last = latest(this.paints[number], now, ({ from }) => from);
    if (last === undefined) return;
    const colour = new THREE.Color(this.look.paint[last.order.colour]);
    for (let drop = 0; drop < 14; drop++) {
      const life = (time * 1.6 + drop / 14) % 1;
      const wide = Math.sin(drop * 47.3) * 0.075 * life;
      const spot = new THREE.Vector3(at[0] + 0.2 * life, at[1] - 0.02 + wide, at[2] - 0.13 * life);
      spot.applyMatrix4(place);
      this.crowds.mist.add(placed([spot.x, spot.y, spot.z], drop, 0.14 + 0.55 * life), colour);
    }
  }

  private drawAreas(floor: Floor): void {
    const { look, factory } = this;
    const colour = new THREE.Color();
    floor.areas.forEach((area, number) => {
      const [x, z] = this.areas[number];
      const edge = area.full ? "thick edge" : "edge";
      colour.set(area.full ? TROUBLE : look.floor.line);
      for (const [dx, dz, turn] of [
        [0, 0.47, 0],
        [0, -0.47, 0],
        [0.47, 0, Math.PI / 2],
        [-0.47, 0, Math.PI / 2],
      ]) {
        this.crowds[edge].add(placed([x + dx, 0, z + dz], turn), colour);
      }
      const places = factory.numbers.places[number];
      if (places === null) {
        // Orders on paper: a pile on a desk.
        this.crowds.desk.add(placed([x, 0, z]));
        const sheets = Math.min(Math.ceil(area.onPaper / 2), 40);
        for (let sheet = 0; sheet < sheets; sheet++) {
          const [pile, high] = [sheet % 4, Math.floor(sheet / 4)];
          const turn = Math.sin(sheet * 7.7) * 0.12;
          this.crowds.sheets.add(
            placed([x - 0.29 + pile * 0.19, 0.198 + high * 0.017, z], turn),
            colour.set("#ffffff"),
          );
        }
        return;
      }
      const count = Math.max(places, area.slots.length);
      for (let slot = 0; slot < count; slot++) {
        const { at } = this.slot(number, slot, count);
        const kept = area.slots[slot] === "kept";
        this.crowds.slot.add(placed(at), colour.set(kept ? look.colours.accent : look.floor.line));
      }
    });
  }

  private slot(area: number, slot: number, count: number): Pose {
    const [x, z] = this.areas[area];
    const rows = Math.ceil(count / 2);
    const pitch = 0.86 / rows;
    return {
      at: [x + (slot % 2 ? 0.225 : -0.235), 0.004, z - 0.43 + (Math.floor(slot / 2) + 0.5) * pitch],
      turn: 0,
      size: IN_AREA,
    };
  }

  private drawBikes(
    floor: Floor,
    moves: Moves,
    now: number,
    worked: number,
    seconds: number,
    jumped: boolean,
  ): void {
    const { factory } = this;
    const carts = cartsAt(factory, moves.rides, now);
    const headings = this.headings(moves, now, seconds, jumped);
    const carried = new Map<number, Pose>();
    carts.forEach(({ at: [x, z], carries }, cart) => {
      const pose: Pose = { at: [x, 0, z], turn: headings[cart] };
      this.crowds.cart.add(placed(pose.at, pose.turn));
      if (carries !== undefined)
        carried.set(carries, { at: [x, 0.08, z], turn: pose.turn, size: ON_CART });
    });
    const steps = factory.numbers.machine_steps;
    for (const order of this.standing) {
      const move = latest(order.moves, floor.minute, ({ minute }) => minute);
      if (move === undefined || move.what === "gone") continue;
      const place = latest(order.places, floor.minute, ({ from }) => from);
      let standing: Omit<Standing, "order"> | undefined;
      const onCart = carried.get(order.number);
      if (onCart) {
        standing = { pose: onCart, stage: place?.area ?? 0, painted: 1 };
      } else if (move.what === "works" || move.what === "stuck") {
        const step = steps[move.machine];
        const { job } = floor.machines[move.machine];
        const share =
          job && move.what === "works" ? Math.min((now - job.from) / job.minutes, 1) : 1;
        const [x, z] = this.centres[move.machine];
        const { at, turn } = this.models[step].bike;
        const done = move.what === "stuck" || share > 0.55;
        const isPaint = step === factory.numbers.paint_step;
        const change = job?.newColour;
        const began = change && job ? (change.until - job.from) / job.minutes : 0;
        standing = {
          pose: { at: [x + at[0], at[1] + 0.012, z + at[2]], turn: turn ?? 0, size: IN_MACHINE },
          stage: step + (done ? 1 : 0),
          painted:
            isPaint && move.what === "works" ? Math.max((share - began) / (1 - began), 0) : 1,
          machine: move.machine,
        };
      } else if (move.what === "beside") {
        const [x, z] = exitSpot(factory, factory.machines[move.machine].sign);
        standing = {
          pose: { at: [x, 0.006, z], turn: 0, size: BESIDE },
          stage: steps[move.machine] + 1,
          painted: 1,
        };
      } else if (place) {
        const { slots } = floor.areas[place.area];
        const count = Math.max(factory.numbers.places[place.area] ?? 4, slots.length);
        standing = {
          pose: this.slot(place.area, place.slot, count),
          stage: place.area,
          painted: 1,
        };
      }
      if (standing === undefined) continue;
      const { pose, stage, painted, machine } = standing;
      const model = machine === undefined ? undefined : this.models[steps[machine]];
      const isPainted =
        order.painted <= now ||
        (machine !== undefined && steps[machine] === factory.numbers.paint_step);
      const drawn = onCart
        ? pose
        : this.glide(`bike ${order.number}`, `${move.minute}`, pose, jumped);
      this.bikes.add(
        placed(drawn.at, drawn.turn, drawn.size),
        {
          colour: isPainted ? order.colour : null,
          painted: order.painted <= now ? 1 : painted,
          stage,
          rush: order.rush,
          late: order.deadline < floor.minute ? (this.lamps > 0.5 ? "#ffffff" : "#17302f") : null,
          rolling:
            model?.rolls && floor.machines[machine as number].state === "works" ? worked * 11 : 0,
        },
        model?.bike.held,
      );
      if (onCart) this.before.set(`bike ${order.number}`, { key: "cart", pose, since: 0 });
    }
    this.drawYard();
  }

  /** The finished bikes of today, in rows in front of the door. */
  private drawYard(): void {
    const { left } = boundsOf(this.factory);
    const [, door] = squareOf(this.factory, "OUT");
    const stage = this.factory.areas.length;
    this.finished.forEach(({ colour }, n) => {
      const [row, column] = [n % YARD_ROWS, Math.floor(n / YARD_ROWS)];
      const at: Spot = [left - 0.68 - column * 0.55, -0.094, door + 2.38 - row * 0.18];
      this.bikes.add(placed(at, Math.PI, IN_AREA), {
        colour,
        painted: 1,
        stage,
        rush: false,
        late: null,
        rolling: 0,
      });
    });
  }

  private readonly turns: number[] = [];
  /** Which way each cart looks. It turns within a moment. Waiting carts stand side by side, across the
   * aisle, because there is not enough room between them to stand along it. */
  private headings(moves: Moves, now: number, seconds: number, jumped: boolean): number[] {
    moves.rides.forEach((own, cart) => {
      const ride = latest(own, now, ({ sent }) => sent);
      const old = this.turns[cart] ?? 0;
      let wanted = Math.sin(old) < 0 ? -Math.PI / 2 : Math.PI / 2;
      if (ride && ride.sent + 0.02 < now && now < ride.arrives) {
        const [from, to] = [now, Math.min(now + 0.02, ride.arrives)].map(
          (moment) => cartsAt(this.factory, moves.rides, moment)[cart].at,
        );
        const [dx, dz] = [to[0] - from[0], to[1] - from[1]];
        wanted = Math.abs(dx) + Math.abs(dz) < 1e-6 ? old : Math.atan2(-dz, dx);
      }
      const way = Math.atan2(Math.sin(wanted - old), Math.cos(wanted - old)); // the short way round
      this.turns[cart] = jumped ? wanted : old + way * Math.min(seconds * 12, 1);
    });
    return this.turns;
  }

  /** The simulator counts whole minutes, so a bike changes its place at once. The picture shows how
   * it gets there, in a part of a second. */
  private glide(name: string, key: string, pose: Pose, jumped: boolean): Pose {
    const last = this.before.get(name);
    if (last === undefined || jumped) {
      this.before.set(name, { key, pose, since: -9 });
      return pose;
    }
    if (last.key !== key) this.before.set(name, { key, pose, since: this.clock, from: last.pose });
    const { since, from } = this.before.get(name) as { since: number; from?: Pose };
    const share = Math.min((this.clock - since) / this.moment, 1);
    if (from === undefined || share >= 1) {
      this.before.set(name, { key, pose, since: -9 });
      return pose;
    }
    const soft = share * share * (3 - 2 * share);
    const at = from.at.map((value, axis) => value + (pose.at[axis] - value) * soft) as Spot;
    at[1] += Math.sin(soft * Math.PI) * 0.16;
    const mix = (one = 1, other = 1) => one + (other - one) * soft;
    return { at, turn: mix(from.turn, pose.turn), size: mix(from.size, pose.size) };
  }

  private drawPeople(floor: Floor, worked: number): void {
    const { front, left } = boundsOf(this.factory);
    const perShift = floor.workers.length / 2;
    const stand = (
      name: string,
      key: string,
      figure: Omit<Parameters<People["add"]>[0], "size">,
    ) => {
      const last = this.before.get(name);
      if (last?.key !== key) {
        const pose = { at: figure.at, turn: figure.turn };
        this.before.set(name, { key, pose, since: last ? this.clock : -9 });
      }
      const age = this.clock - (this.before.get(name)?.since ?? -9);
      const size = Math.min(age / (this.moment * 0.6), 1);
      this.people.add({ ...figure, size: size * (2 - size) });
    };
    floor.workers.forEach((worker, number) => {
      if (worker.machine === undefined) {
        if (!worker.onShift) {
          this.before.set(`worker ${number}`, {
            key: "home",
            pose: { at: [0, 0, 0], turn: 0 },
            since: 0,
          });
          return;
        }
        const x = left + 0.5 + (number % perShift) * 0.62;
        const at: Spot = [x, 0.002, front - 0.42 + 0.05 * Math.sin(number * 5)];
        stand(`worker ${number}`, "free", {
          at,
          turn: Math.sin(number * 9.1) * 1.1,
          number,
          mechanic: false,
          busy: 0,
          masked: false,
        });
        return;
      }
      const step = this.factory.numbers.machine_steps[worker.machine];
      const { at, turn } = this.models[step].worker;
      const [x, z] = this.centres[worker.machine];
      stand(`worker ${number}`, `${worker.machine}`, {
        at: [x + at[0], at[1] + 0.012, z + at[2]],
        turn,
        number,
        mechanic: false,
        busy: worked + number,
        masked: this.models[step].sparks !== undefined,
      });
    });
    floor.mechanics.forEach((mechanic, number) => {
      if (!mechanic.onShift && mechanic.machine === undefined) return;
      const spot = mechanic.machine === undefined ? undefined : this.centres[mechanic.machine];
      const { right } = boundsOf(this.factory);
      stand(`mechanic ${number}`, `${mechanic.machine}`, {
        at: spot ? [spot[0] - 0.12, 0.012, spot[1] + 0.24] : [right - 0.7, 0.002, front - 0.4],
        turn: spot ? 2.6 : -0.3,
        number: number + 41,
        mechanic: true,
        busy: spot ? worked : 0,
        masked: false,
      });
    });
  }

  // ---------------------------------------------------------------- for the texts above the picture

  /** Where a point of the factory is on the screen, in pixels. */
  onScreen([x, y, z]: Spot): [x: number, y: number] {
    const point = new THREE.Vector3(x, y, z).project(this.camera);
    const { clientWidth, clientHeight } = this.renderer.domElement;
    return [((point.x + 1) / 2) * clientWidth, ((1 - point.y) / 2) * clientHeight];
  }

  machineAt = (number: number) => this.centres[number];

  /** The sign of the square under the mouse. */
  signAt(x: number, y: number): string | undefined {
    const { clientWidth, clientHeight } = this.renderer.domElement;
    const ray = new THREE.Raycaster();
    ray.setFromCamera(
      new THREE.Vector2((x / clientWidth) * 2 - 1, 1 - (y / clientHeight) * 2),
      this.camera,
    );
    const hit = ray.ray.intersectPlane(
      new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.16),
      new THREE.Vector3(),
    );
    return hit ? this.factory.squares[Math.floor(hit.z)]?.[Math.floor(hit.x)] : undefined;
  }
}
