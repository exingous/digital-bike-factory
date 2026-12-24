// The sketch: a real day of the simulator, in 3D, with a thin frame around it.

import startRust from "../../../rust/web/pkg/bikefactory_core.js";
import { clock, type Machine, numbersAt } from "../../../web/src/day.ts";
import factoryFile from "../../../web/src/files/factory.json";
import methodsFile from "../../../web/src/files/methods.json";
import weekFile from "../../../web/src/files/week.json";
import {
  MINUTES_PER_DAY,
  type Moves,
  movesOf,
  type Results,
  resultsOf,
} from "../../../web/src/moves.ts";
import {
  type Factory,
  type Method,
  openWeek,
  playWeek,
  type Week,
  waysOf,
} from "../../../web/src/simulator.ts";
import { LOOKS } from "./looks.ts";
import { View } from "./scene.ts";
import "./style.css";

const factory = factoryFile as unknown as Factory;
const week = weekFile as unknown as Week;
const methods = methodsFile as unknown as Method[];

// The address can choose the start: ?look=evening&run=closest-deadline&at=15:45&still
const wanted = new URLSearchParams(location.search);
const look = LOOKS[wanted.get("look") ?? ""] ?? LOOKS.daylight;
const SPEEDS = [0.25, 1, 4, 16]; // minutes of the factory in one second
const ABOUT: Record<string, [name: string, what: string]> = {
  network: ["a neural network", "It learned from nothing, only by playing."],
  genetic: ["a genetic algorithm", "It tried many ways to weigh a job, and kept the best."],
  expert: ["the expert rule", "A rule from research, tuned for this factory."],
  "closest-deadline": [
    "“closest deadline first”",
    "A simple rule: the bike that is due first goes first.",
  ],
  "oldest-first": ["“oldest first”", "A simple rule: the bike that came first goes first."],
  "quickest-first": ["“quickest first”", "A simple rule: the shortest job goes first."],
};

const find = <Kind extends HTMLElement>(id: string) => document.getElementById(id) as Kind;

await startRust();
const start = openWeek(factory, week);
const findWay = waysOf(start);
const played = new Map<string, Moves>();
async function play(name: string): Promise<Moves> {
  const known = played.get(name);
  if (known) return known;
  const method = methods.find((one) => one.name === name) ?? methods[methods.length - 1];
  const run = await playWeek(start, method, 0);
  const moves = movesOf(factory, week, run?.events ?? [], findWay);
  played.set(name, moves);
  return moves;
}

// ------------------------------------------------------------------ what is shown

const { open_minutes } = factory.numbers;
const [hour, minute] = (wanted.get("at") ?? "15:45").split(":").map(Number);
let now = week.morning + hour * 60 + minute - factory.opens;
let who = wanted.get("run") ?? "network";
let speed = Number(wanted.get("speed") ?? SPEEDS[0]);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
let playing = !calm && !wanted.has("still");
let moves = await play(who);
let results: Results = resultsOf(factory, moves, week.morning);
let jumped = true; // the time or the factory is another one: nothing glides there
let worked = 3; // seconds that the machines have moved

const page = document.documentElement;
const canvas = find<HTMLCanvasElement>("factory");
const view = new View(factory, look, canvas);

// ------------------------------------------------------------------ the frame

const chooser = find<HTMLSelectElement>("who");
for (const [name, [title]] of Object.entries(ABOUT)) chooser.add(new Option(title, name));
chooser.value = who;
chooser.onchange = async () => {
  who = chooser.value;
  moves = await play(who);
  results = resultsOf(factory, moves, week.morning);
  jumped = true;
  tellWho();
};
const expert = resultsOf(factory, await play("expert"), week.morning);
/** A simple rule is a weak opponent, so whoever chooses it also sees a strong one (D-043). */
const tellWho = () => {
  const isSimple = !["network", "genetic", "expert"].includes(who);
  const { late } = numbersAt(expert, Math.floor(now));
  const text = `${ABOUT[who][1]}${isSimple ? ` An easy opponent: with the strong expert rule, ${late} orders are late by now.` : ""}`;
  if (find("what").textContent !== text) find("what").textContent = text;
};
tellWho();

const ICONS = {
  play: '<svg viewBox="0 0 18 18"><path d="M4.5 2.6v12.8a.8.8 0 0 0 1.2.7l10.4-6.4a.8.8 0 0 0 0-1.4L5.7 1.9a.8.8 0 0 0-1.2.7z"/></svg>',
  pause:
    '<svg viewBox="0 0 18 18"><rect x="3" y="2" width="4.2" height="14" rx="1.2"/><rect x="10.8" y="2" width="4.2" height="14" rx="1.2"/></svg>',
};
const playButton = find("play");
function setPlaying(on: boolean) {
  // Play again after the end of the day: from its morning.
  if (on && now >= week.morning + open_minutes) {
    now = week.morning;
    jumped = true;
  }
  playing = on;
  playButton.innerHTML = playing ? ICONS.pause : ICONS.play;
  playButton.setAttribute("aria-label", playing ? "Pause" : "Play");
}
playButton.onclick = () => setPlaying(!playing);
setPlaying(playing);

const slider = find<HTMLInputElement>("time");
slider.max = String(open_minutes);
slider.oninput = () => {
  now = week.morning + slider.valueAsNumber;
  jumped = true;
};
for (let at = 0; at <= open_minutes; at += 240) {
  const mark = document.createElement("span");
  mark.textContent = clock(factory, at);
  find("hours").append(mark);
}
for (const one of SPEEDS) {
  const label = document.createElement("label");
  const input = Object.assign(document.createElement("input"), {
    type: "radio",
    name: "speed",
    checked: one === speed,
    onchange: () => {
      speed = one;
    },
  });
  label.append(input, `${one / SPEEDS[0]}×`);
  find("speeds").append(label);
}

const NUMBERS: [text: string, value: (numbers: ReturnType<typeof numbersAt>) => string][] = [
  ["bikes finished today", ({ finished }) => String(finished)],
  ["orders late", ({ late }) => String(late)],
  ["machine hours blocked", ({ blockedHours }) => blockedHours.toFixed(1)],
];
const shown = NUMBERS.map(([text]) => {
  const [group, term, number] = ["div", "dt", "dd"].map((tag) => document.createElement(tag));
  term.textContent = text;
  group.append(term, number);
  find("numbers").append(group);
  return number;
});

// ------------------------------------------------------------------ the camera

let flight:
  | { from: ReturnType<View["home"]>; to: ReturnType<View["home"]>; done: number; seconds: number }
  | undefined;
let isHome = true;
const { camera, controls } = view;
function goHome(slowly: boolean) {
  const to = view.home();
  isHome = true;
  if (!slowly || calm) {
    camera.position.copy(to.position);
    controls.target.copy(to.target);
    flight = undefined;
  } else {
    flight = {
      from: { position: camera.position.clone(), target: controls.target.clone() },
      to,
      done: 0,
      seconds: 0.9,
    };
  }
}
function zoom(by: number) {
  isHome = false;
  camera.position.lerpVectors(controls.target, camera.position, by);
}
controls.addEventListener("start", () => {
  isHome = false;
  flight = undefined;
});
find("home").onclick = () => goHome(true);
find("nearer").onclick = () => zoom(0.8);
find("farther").onclick = () => zoom(1.25);
document.addEventListener("keydown", (event) => {
  const inside = event.target as HTMLElement;
  if (event.key === " " && !inside.closest("button, select")) {
    event.preventDefault();
    setPlaying(!playing);
  }
  if (inside.closest("input, select")) return;
  if (event.key === "Home" || event.key === "0") goHome(true);
  if (event.key === "+" || event.key === "=") zoom(0.88);
  if (event.key === "-") zoom(1.14);
  const [turn, tilt] = {
    ArrowLeft: [-1, 0],
    ArrowRight: [1, 0],
    ArrowUp: [0, -1],
    ArrowDown: [0, 1],
  }[event.key] ?? [0, 0];
  if (turn === 0 && tilt === 0) return;
  event.preventDefault();
  isHome = false;
  const arm = camera.position.clone().sub(controls.target);
  const around = Math.atan2(arm.x, arm.z) + turn * 0.09;
  const long = arm.length();
  const down = Math.min(Math.max(Math.acos(arm.y / long) + tilt * 0.06, 0.15), 1.36);
  arm.set(Math.sin(around) * Math.sin(down), Math.cos(down), Math.cos(around) * Math.sin(down));
  camera.position.copy(controls.target).addScaledVector(arm, long);
});

function fit() {
  const small = innerWidth <= 760;
  const covered = small
    ? { left: -34, right: -34, top: 142, bottom: 138 }
    : { left: 0, right: 0, top: 34, bottom: 18 };
  view.resize(innerWidth, innerHeight, covered);
  if (isHome) goHome(false);
}
addEventListener("resize", fit);
fit();
if (playing) {
  // The camera comes in from a little higher and farther away.
  const [from, to] = [view.home(0.75, 0.95), view.home()];
  from.position.sub(from.target).multiplyScalar(1.25).add(from.target);
  flight = { from, to, done: 0, seconds: 2.4 };
}
if (wanted.has("camera")) {
  const [x, y, z, tx, tz] = (wanted.get("camera") as string).split(",").map(Number);
  camera.position.set(x, y, z);
  controls.target.set(tx, 0, tz);
  isHome = false;
}

// ------------------------------------------------------------------ the signs above the machines

const signs = find("signs");
const pool: HTMLElement[] = [];
let mouse: [number, number] | undefined;
canvas.addEventListener("pointermove", (event) => {
  mouse = event.pointerType === "mouse" ? [event.clientX, event.clientY] : undefined;
});
canvas.addEventListener("pointerleave", () => {
  mouse = undefined;
});

const hours = (minutes: number) =>
  minutes < 60 ? `${Math.max(Math.ceil(minutes), 1)} min` : `${(minutes / 60).toFixed(1)} h`;
const dot = (colour: string) => `<i style="background:${look.paint[colour]}"></i>`;

/** Only trouble and a change of colour have a sign. */
function signOf(
  { state, job, stuckFor, partArrives }: Machine,
  at: number,
): [string, string] | undefined {
  switch (state) {
    case "blocked":
      return ["blocked", `Blocked ${hours(stuckFor ?? 0)}`];
    case "waits for part":
      return ["broken", `Broken, part in ${hours((partArrives ?? at) - at)}`];
    case "waits for mechanic":
      return ["broken", "Broken, waits"];
    case "in repair":
      return ["broken", "In repair"];
    case "changes colour":
      return (
        job?.newColour && [
          "colour",
          `${dot(job.newColour.from)} → ${dot(job.newColour.to)} ${job.newColour.to}`,
        ]
      );
  }
}

function about(sign: string): string | undefined {
  const { floor } = view;
  if (floor === undefined) return undefined;
  const number = factory.machines.findIndex((machine) => machine.sign === sign);
  const area = factory.areas.findIndex((one) => one.sign === sign);
  const step = (place: number) => factory.areas[place].step;
  if (number >= 0) {
    const machine = floor.machines[number];
    const bike =
      machine.bike &&
      `bike ${machine.bike.number + 1}${machine.bike.rush ? ", a rush order" : ""}${machine.bike.late ? ", late" : ""}`;
    const next = factory.numbers.machine_steps[number] + 1;
    const left = machine.job && hours(machine.job.from + machine.job.minutes - floor.minute);
    const text = {
      idle: "Free.",
      works: `Works on ${bike}. ${left} left.`,
      "changes colour": `Cleans out ${machine.job?.newColour?.from} for ${machine.job?.newColour?.to}: 8 min without a bike painted.`,
      blocked: `Done with ${bike}, but it has no place to go${next < 10 ? `: the way to ${step(next)} is full` : ""}.`,
      "waits for part": "Broken. A new part is on its way.",
      "waits for mechanic": "Broken. The mechanic is busy.",
      "in repair": "Broken. The mechanic is at work.",
    }[machine.state];
    return `<strong>${factory.machines[number].name}</strong>${text}`;
  }
  if (area >= 0) {
    const { onPaper, slots, full } = floor.areas[area];
    const places = factory.numbers.places[area];
    if (places === null) return `<strong>New orders</strong>${onPaper} wait on paper.`;
    const taken = slots.filter((slot) => slot !== undefined).length;
    return `<strong>Waiting for ${step(area)}</strong>${taken} of ${places} places taken${full ? ": full" : ""}.`;
  }
}

function drawSigns() {
  let used = 0;
  const put = (kind: string, html: string, x: number, y: number, above: string) => {
    const element = pool[used] ?? document.createElement("div");
    if (pool[used] === undefined) {
      pool.push(element);
      signs.append(element);
    }
    used++;
    element.hidden = false;
    if (element.className !== `sign ${kind}`) element.className = `sign ${kind}`;
    if (element.dataset.html !== html) {
      element.dataset.html = html;
      element.innerHTML = html;
    }
    element.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) ${above}`;
  };
  view.floor?.machines.forEach((machine, number) => {
    const sign = signOf(machine, Math.floor(now));
    if (sign === undefined) return;
    const [x, z] = view.machineAt(number);
    const [left, top] = view.onScreen([x, 0.62, z - 0.1]);
    put(...sign, left, top - 12, "translate(-50%, -100%)");
  });
  const under = mouse && view.signAt(...mouse);
  const text = under && about(under);
  if (mouse && text) put("about", text, mouse[0] + 14, mouse[1] + 16, "");
  for (const element of pool.slice(used)) element.hidden = true;
}

// ------------------------------------------------------------------ time goes on

let before = performance.now();
function next(time: number) {
  const seconds = Math.min((time - before) / 1000, 0.1);
  before = time;
  if (playing) {
    now += seconds * speed;
    worked += seconds;
    if (now >= week.morning + open_minutes) {
      now = week.morning + open_minutes;
      setPlaying(false);
    }
  }
  if (flight) {
    flight.done = Math.min(flight.done + seconds / flight.seconds, 1);
    const soft = 1 - (1 - flight.done) ** 3;
    camera.position.lerpVectors(flight.from.position, flight.to.position, soft);
    controls.target.lerpVectors(flight.from.target, flight.to.target, soft);
    if (flight.done === 1) flight = undefined;
  }
  const { sky, isDark } = view.lightAt(factory.opens + (now % MINUTES_PER_DAY));
  if (page.style.getPropertyValue("--sky") !== sky) {
    page.style.setProperty("--sky", sky);
    page.dataset.ui = isDark ? "dark" : "light";
  }
  page.classList.toggle("away", !isHome);
  view.draw(moves, now, worked, seconds, speed, jumped);
  jumped = false;
  drawSigns();

  const at = now - week.morning;
  const text = clock(factory, Math.floor(at));
  const clockText = `<strong>${text}</strong>${week.weekdays[week.morning / MINUTES_PER_DAY]}`;
  const output = find("clock");
  if (output.dataset.text !== text) {
    output.dataset.text = text;
    output.innerHTML = clockText;
    slider.setAttribute("aria-valuetext", text);
    tellWho();
  }
  slider.value = String(Math.floor(at));
  slider.style.setProperty("--done", `${(at / open_minutes) * 100}%`);
  const numbers = numbersAt(results, Math.floor(now));
  NUMBERS.forEach(([, value], n) => {
    const digits = value(numbers);
    if (shown[n].textContent !== digits) shown[n].textContent = digits;
  });
  requestAnimationFrame(next);
}
requestAnimationFrame(next);
Object.assign(window, { sketch: view });

if (wanted.has("fps")) {
  const output = document.createElement("output");
  output.id = "fps";
  document.body.append(output);
  let [frames, since] = [0, performance.now()];
  requestAnimationFrame(function count(time) {
    frames++;
    if (time - since > 1000) {
      const { calls, triangles } = view.renderer.info.render;
      const rate = Math.round((frames * 1000) / (time - since));
      output.textContent = `${rate} frames a second, ${calls} draw calls, ${(triangles / 1e6).toFixed(1)} million triangles`;
      [frames, since] = [0, time];
    }
    requestAnimationFrame(count);
  });
}
