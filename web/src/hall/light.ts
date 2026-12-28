// The light of the day. From 17:00 it gets dark, and the lamps of the machines at work go on.

import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

type Mood = {
  sun: { colour: string; strength: number; from: [number, number, number] };
  air: { above: string; below: string; strength: number }; // light from everywhere
  shine: number; // how much the things mirror a room around them
  shadow: number; // on the ground around the factory
  exposure: number;
};

const DAY: Mood = {
  sun: { colour: "#ffe9c9", strength: 3.1, from: [-8, 10, 7] },
  air: { above: "#e6f1f8", below: "#b3ada2", strength: 0.95 },
  shine: 0.3,
  shadow: 0.2,
  exposure: 0.95,
};
const EVENING: Mood = {
  sun: { colour: "#a9c6e8", strength: 0.75, from: [-9, 11, 5] },
  air: { above: "#a9c3d6", below: "#5a4f45", strength: 0.62 },
  shine: 0.16,
  shadow: 0.35,
  exposure: 1,
};

const [DUSK, NIGHT] = [17 * 60, 18 * 60 + 30]; // minutes after midnight
/** At this share of the dusk the sky has this colour. It is blue for a moment, and never a grey on
 * which no text can be read. The first and the last are --sky in shared.css. */
const SKY: [share: number, colour: string][] = [
  [0, "#e2e8e8"],
  [0.35, "#c3d2da"],
  [0.55, "#3c5868"],
  [1, "#22343d"],
];

export class Light {
  /** Light around a machine at work, from 0 to 1. */
  lamps = 0;
  /** Behind the factory. The page has the same colour. */
  sky = SKY[0][1];
  isDark = false;

  private readonly sun = new THREE.DirectionalLight();
  private readonly air = new THREE.HemisphereLight();
  private readonly shadow = new THREE.ShadowMaterial();
  private readonly scene: THREE.Scene;
  private readonly renderer: THREE.WebGLRenderer;
  private readonly ground: THREE.Mesh;
  private far = 1; // how far away the sun is: farther from a larger hall

  constructor(scene: THREE.Scene, renderer: THREE.WebGLRenderer) {
    this.scene = scene;
    this.renderer = renderer;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.toneMapping = THREE.NeutralToneMapping;
    const room = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04);
    scene.environment = room.texture;

    const { sun } = this;
    sun.castShadow = true;
    sun.shadow.mapSize.set(4096, 4096);
    sun.shadow.radius = 3;
    sun.shadow.bias = -0.0004;
    sun.shadow.normalBias = 0.012;

    this.ground = new THREE.Mesh(
      new THREE.PlaneGeometry(90, 90).rotateX(-Math.PI / 2),
      this.shadow,
    );
    this.ground.receiveShadow = true;
    scene.add(sun, sun.target, this.air, this.ground);
  }

  /** On a hall of this size, in squares, around this middle. */
  shineOn(columns: number, rows: number, middle: THREE.Vector3): void {
    const { sun } = this;
    const [wide, high] = [columns / 2 + 2.3, rows / 2 + 3.5];
    this.far = Math.max(1, Math.hypot(wide, high) / 12.4);
    const seen = {
      left: -wide,
      right: wide,
      top: high,
      bottom: -high,
      near: 1,
      far: 34 * this.far,
    };
    Object.assign(sun.shadow.camera, seen);
    sun.shadow.camera.updateProjectionMatrix();
    sun.target.position.copy(middle);
    this.ground.position.set(middle.x, -0.1, middle.z);
  }

  /** At this minute after midnight. */
  at(minuteOfDay: number): void {
    const share = Math.min(Math.max((minuteOfDay - DUSK) / (NIGHT - DUSK), 0), 1);
    const late = share * share * (3 - 2 * share); // it begins and ends softly
    const mix = (day: number, evening: number) => day + (evening - day) * late;
    const colour = (into: THREE.Color, day: string, evening: string) =>
      into.set(day).lerp(new THREE.Color(evening), late);

    const { sun, air } = this;
    colour(sun.color, DAY.sun.colour, EVENING.sun.colour);
    sun.intensity = mix(DAY.sun.strength, EVENING.sun.strength);
    const from = DAY.sun.from.map((one, axis) => mix(one, EVENING.sun.from[axis]) * this.far);
    sun.position.fromArray(from).add(sun.target.position);
    colour(air.color, DAY.air.above, EVENING.air.above);
    colour(air.groundColor, DAY.air.below, EVENING.air.below);
    air.intensity = mix(DAY.air.strength, EVENING.air.strength);
    this.scene.environmentIntensity = mix(DAY.shine, EVENING.shine);
    this.renderer.toneMappingExposure = mix(DAY.exposure, EVENING.exposure);
    this.shadow.opacity = mix(DAY.shadow, EVENING.shadow);
    this.lamps = late;

    const next = Math.max(
      SKY.findIndex(([until]) => late <= until),
      1,
    );
    const [[start, one], [end, other]] = [SKY[next - 1], SKY[next]];
    const sky = new THREE.Color(one).lerp(new THREE.Color(other), (late - start) / (end - start));
    this.sky = `#${sky.getHexString()}`;
    this.isDark = 0.2126 * sky.r + 0.7152 * sky.g + 0.0722 * sky.b < 0.22; // as an eye sees it
  }
}
