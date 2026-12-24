// The directions for light and colour that were tried. All of a look is here: the shapes only name
// what they are made of, like "steel". Choose one with ?look=evening in the address.

export type Role =
  | "shell" // the body of a machine
  | "accent" // its coloured parts
  | "soft"
  | "dark"
  | "steel"
  | "wood"
  | "belt"
  | "rubber"
  | "leaf"
  | "overalls"
  | "shirt"
  | "coat" // of a mechanic
  | "cap"
  | "glass" // one can look through it
  | "light"; // shines by itself

/** The light at one time of the day. */
export type Mood = {
  sky: string; // behind everything
  sun: { colour: string; strength: number; from: [number, number, number] };
  air: { above: string; below: string; strength: number }; // light from everywhere
  shine: number; // how much the things mirror the room
  shadow: number; // on the ground around the factory
  lamps: number; // light around a machine at work, from 0 to 1
  exposure: number;
};

export type Look = {
  colours: Record<Role, string>;
  floor: { slab: string; hall: string; aisle: string; pad: string; line: string; text: string };
  wall: { inside: string; low: string };
  bare: string; // a bike before Paint
  paint: Record<string, string>;
  day: Mood;
  evening: Mood; // the same as `day`: it does not get dark
};

export const TROUBLE = "#f4581c"; // orange: only where there is no room

const lamplight: Mood = {
  sky: "#22343d",
  sun: { colour: "#a9c6e8", strength: 0.75, from: [-9, 11, 5] },
  air: { above: "#a9c3d6", below: "#5a4f45", strength: 0.62 },
  shine: 0.16,
  shadow: 0.35,
  lamps: 1,
  exposure: 1,
};

/** The winner: porcelain, petrol and birch in the light of an afternoon. In the evening it gets dark
 * and the lamps of the machines at work go on. */
const daylight: Look = {
  colours: {
    shell: "#f1efe8",
    accent: "#2a6a6e",
    soft: "#c3ccc9",
    dark: "#33444a",
    steel: "#aab6ba",
    wood: "#d3b083",
    belt: "#b4935f",
    rubber: "#23292c",
    leaf: "#6f957a",
    overalls: "#31435d",
    shirt: "#f0c955",
    coat: "#ffffff",
    cap: "#31435d",
    glass: "#8fc4c2",
    light: "#fff6df",
  },
  floor: {
    slab: "#ebe9e2",
    hall: "#a9b5b9",
    aisle: "#c6d0d3",
    pad: "#98a6ab",
    line: "#f4f8f9",
    text: "#6d7f85",
  },
  wall: { inside: "#f0efe8", low: "#2a6a6e" },
  bare: "#75848c",
  paint: { white: "#ffffff", green: "#27a35f", red: "#dc2743", black: "#171b1e", blue: "#2470de" },
  day: {
    sky: "#e2e8e8",
    sun: { colour: "#ffe9c9", strength: 3.1, from: [-8, 10, 7] },
    air: { above: "#e6f1f8", below: "#b3ada2", strength: 0.95 },
    shine: 0.3,
    shadow: 0.2,
    lamps: 0,
    exposure: 0.95,
  },
  evening: lamplight,
};

/** Always evening, in cooler colours. */
const evening: Look = {
  ...daylight,
  colours: {
    shell: "#c9d2d3",
    accent: "#3f8a8c",
    soft: "#7d8d93",
    dark: "#1e2b31",
    steel: "#8b9aa1",
    wood: "#b98f5e",
    belt: "#9c7f55",
    rubber: "#12181b",
    leaf: "#587a66",
    overalls: "#4a6a96",
    shirt: "#f3cf6b",
    coat: "#f4f6f6",
    cap: "#4a6a96",
    glass: "#6fb6b8",
    light: "#ffe2ad",
  },
  floor: {
    slab: "#33474f",
    hall: "#4b5f67",
    aisle: "#5c7078",
    pad: "#41545c",
    line: "#a9bcc2",
    text: "#90a5ac",
  },
  wall: { inside: "#6d828a", low: "#33474f" },
  paint: { white: "#ffffff", green: "#3fbf7c", red: "#ee4560", black: "#101416", blue: "#4a92f5" },
  day: {
    ...lamplight,
    sun: { ...lamplight.sun, strength: 1.1 },
    air: { ...lamplight.air, strength: 1.25 },
  },
  evening: {
    ...lamplight,
    sun: { ...lamplight.sun, strength: 1.1 },
    air: { ...lamplight.air, strength: 1.25 },
  },
};

const clear: Mood = {
  sky: "#cfe0f0",
  sun: { colour: "#ffffff", strength: 2.9, from: [-7, 13, 9] },
  air: { above: "#ffffff", below: "#9fc0e0", strength: 1.4 },
  shine: 0.3,
  shadow: 0.2,
  lamps: 0,
  exposure: 0.9,
};
/** Everything in one blue, like today's page: only the bikes have a colour. */
const blueprint: Look = {
  ...daylight,
  colours: {
    shell: "#e8f1fa",
    accent: "#2f6fae",
    soft: "#a9c5e0",
    dark: "#1d4777",
    steel: "#8fb2d2",
    wood: "#bcd4ea",
    belt: "#7fa6cb",
    rubber: "#173a62",
    leaf: "#7fa6cb",
    overalls: "#1d4777",
    shirt: "#f5d67a",
    coat: "#ffffff",
    cap: "#1d4777",
    glass: "#6fa8dc",
    light: "#ffffff",
  },
  floor: {
    slab: "#e3edf7",
    hall: "#8fb4d8",
    aisle: "#a8c7e4",
    pad: "#7ea7cf",
    line: "#ffffff",
    text: "#5f8fc0",
  },
  wall: { inside: "#dbe8f5", low: "#2f6fae" },
  day: clear,
  evening: clear,
};

export const LOOKS: Record<string, Look> = { daylight, evening, blueprint };

const DUSK = [17 * 60, 18 * 60 + 30]; // minutes after midnight: it starts and it is dark
/** Between day and evening the sky is blue for a moment, and never a grey on which no text can be read.
 * Each part ends at this share of the dusk. */
export const BLUE_HOUR: [until: number, sky: string][] = [
  [0.35, "#c3d2da"],
  [0.55, "#3c5868"],
];
/** From 0, day, to 1, evening. */
export function darkness(minuteOfDay: number): number {
  const share = Math.min(Math.max((minuteOfDay - DUSK[0]) / (DUSK[1] - DUSK[0]), 0), 1);
  return share * share * (3 - 2 * share);
}
