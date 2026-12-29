// The eye of the visitor. It turns, comes nearer and moves with the mouse, with fingers and with the
// keyboard, and flies back to the first view.

import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

/** What something else covers at each side of the picture, in pixels. */
export type Covered = { left: number; right: number; top: number; bottom: number };
type View = { position: THREE.Vector3; target: THREE.Vector3 };

const FIRST = { turn: 0.3, high: 0.72 }; // angles: to the right, and above the floor
const [STEEPEST, FLATTEST] = [0.15, 1.2]; // so never from below, and machines don't hide each other

const TURNS: Record<string, [turn: number, tilt: number]> = {
  ArrowLeft: [-0.09, 0],
  ArrowRight: [0.09, 0],
  ArrowUp: [0, -0.06],
  ArrowDown: [0, 0.06],
};

export class Eye {
  readonly camera = new THREE.PerspectiveCamera(24, 1, 1, 120);
  isHome = true;
  private readonly controls: OrbitControls;
  private corners: THREE.Vector3[] = [new THREE.Vector3()];
  private farthest = 60;
  private aside = 8; // how far from the middle of the hall the eye can look
  private covered: Covered = { left: 0, right: 0, top: 0, bottom: 0 };
  private size: [width: number, height: number] = [1, 1];
  private hasMoved = true; // since the last picture
  private isTouched = false;
  private flight?: { from: View; to: View; done: number };

  constructor(canvas: HTMLCanvasElement) {
    this.controls = new OrbitControls(this.camera, canvas);
    Object.assign(this.controls, {
      enableDamping: true,
      dampingFactor: 0.08,
      minPolarAngle: STEEPEST,
      maxPolarAngle: FLATTEST,
      minDistance: 6,
      zoomToCursor: true,
      rotateSpeed: 0.55,
      zoomSpeed: 0.8,
      screenSpacePanning: false, // it moves along the floor
    });
    // Only somebody who moves it leaves the first view, not somebody who clicks on a machine.
    this.controls.addEventListener("start", () => {
      this.isTouched = true;
      if (this.flight) this.leave();
    });
    this.controls.addEventListener("change", () => {
      this.hasMoved = true;
      if (this.isTouched && !this.flight) this.isHome = false;
    });
  }

  get target(): THREE.Vector3 {
    return this.controls.target;
  }

  resize(width: number, height: number, covered: Covered): void {
    this.size = [width, height];
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.cover(covered, false);
  }

  /** `corners`: what has to be seen in the first view. Around `middle` it moves, but not away from the
   * hall. */
  lookAt(corners: THREE.Vector3[], middle: THREE.Vector3): void {
    this.corners = corners;
    this.controls.cursor.copy(middle);
    const large = Math.max(1, middle.length() / 8.7); // 1: the hall of today
    this.farthest = 60 * large;
    this.aside = 8 * large;
    this.reach(this.farthest, this.aside);
    if (this.isHome) this.goHome(this.size[0] > 1);
  }

  /** The first view stays in the middle of what is not covered. */
  cover(covered: Covered, slowly: boolean): void {
    this.covered = covered;
    if (this.isHome) this.goHome(slowly);
  }

  goHome(slowly: boolean): void {
    const to = this.firstView();
    this.isHome = true;
    this.isTouched = false;
    this.flight = undefined;
    // Where much is covered, like by a panel on a narrow screen, the first view is from farther than one
    // can go by hand. Without this it would be pulled back, and the hall would be cut off.
    const far = to.position.distanceTo(to.target);
    const beside = to.target.distanceTo(this.controls.cursor);
    this.reach(Math.max(this.farthest, far), Math.max(this.aside, beside));
    if (slowly) {
      const from = { position: this.camera.position.clone(), target: this.target.clone() };
      this.flight = { from, to, done: 0 };
    } else {
      this.camera.position.copy(to.position);
      this.target.copy(to.target);
    }
  }

  /** Below 1: nearer. */
  zoom(by: number): void {
    this.leave();
    const arm = this.camera.position.clone().sub(this.target);
    const long = Math.min(Math.max(arm.length() * by, 6), this.farthest);
    this.camera.position.copy(this.target).add(arm.setLength(long));
  }

  /** Says if the key was one for the camera. */
  press(key: string): boolean {
    if (key === "+" || key === "=") this.zoom(0.88);
    else if (key === "-") this.zoom(1.14);
    else if (key in TURNS) {
      this.leave();
      const [turn, tilt] = TURNS[key];
      const arm = new THREE.Spherical().setFromVector3(
        this.camera.position.clone().sub(this.target),
      );
      arm.theta += turn;
      arm.phi = Math.min(Math.max(arm.phi + tilt, STEEPEST), FLATTEST);
      this.camera.position.setFromSpherical(arm).add(this.target);
    } else return false;
    return true;
  }

  /** Before each picture. Says if the camera has moved since the last one. */
  move(seconds: number): boolean {
    const { flight } = this;
    if (flight) {
      flight.done = Math.min(flight.done + seconds / 0.9, 1);
      const soft = 1 - (1 - flight.done) ** 3; // it lands slowly
      this.camera.position.lerpVectors(flight.from.position, flight.to.position, soft);
      this.target.lerpVectors(flight.from.target, flight.to.target, soft);
      if (flight.done === 1) this.flight = undefined;
    }
    this.controls.update();
    const { hasMoved } = this;
    this.hasMoved = false;
    return hasMoved;
  }

  /** While somebody drags a machine, the camera stays where it is. */
  rest(isResting: boolean): void {
    this.controls.enabled = !isResting;
  }

  end(): void {
    this.controls.dispose();
  }

  private reach(distance: number, aside: number): void {
    this.controls.maxDistance = distance;
    this.controls.maxTargetRadius = aside;
    this.camera.far = 2 * distance;
    this.camera.updateProjectionMatrix();
  }

  private leave(): void {
    this.isHome = false;
    this.flight = undefined;
  }

  /** As near as the corners allow, in the middle of what nothing covers. */
  private firstView(): View {
    const [width, height] = this.size;
    const { left, right, top, bottom } = this.covered;
    const { turn, high } = FIRST;
    const way = new THREE.Vector3().setFromSphericalCoords(1, Math.PI / 2 - high, turn);
    // On the screen, x and y go from -1 to 1.
    const middle = [(left - right) / width, (bottom - top) / height];
    const room = [1 - (left + right) / width, 1 - (top + bottom) / height];
    const camera = this.camera.clone();
    const target = this.corners[0].clone();
    let distance = 30;
    // A corner that is nearer looks larger, so there is no short sum for it. Each round comes closer.
    for (let round = 0; round < 40; round++) {
      camera.position.copy(target).addScaledVector(way, distance);
      camera.lookAt(target);
      camera.updateMatrixWorld();
      const seen = new THREE.Box3().setFromPoints(
        this.corners.map((corner) => corner.clone().project(camera)),
      );
      const [size, centre] = [
        seen.getSize(new THREE.Vector3()),
        seen.getCenter(new THREE.Vector3()),
      ];
      distance *= Math.max(size.x / 2 / room[0], size.y / 2 / room[1]);
      const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * distance;
      const [across, up] = [new THREE.Vector3(), new THREE.Vector3()];
      camera.matrixWorld.extractBasis(across, up, new THREE.Vector3());
      target.addScaledVector(across, (centre.x - middle[0]) * half * camera.aspect);
      target.addScaledVector(up, (centre.y - middle[1]) * half);
    }
    target.addScaledVector(way, -target.y / way.y); // the camera turns around a point on the floor
    return { position: target.clone().addScaledVector(way, distance), target };
  }
}
