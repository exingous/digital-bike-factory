// The colours of the 3D factory. The shapes only name what they are made of, like "steel".

export const COLOURS = {
  shell: "#f1efe8", // the body of a machine
  accent: "#2a6a6e", // its coloured parts
  soft: "#c3ccc9",
  dark: "#33444a",
  steel: "#aab6ba",
  wood: "#d3b083",
  belt: "#b4935f",
  rubber: "#23292c",
  leaf: "#6f957a",
  overalls: "#31435d",
  shirt: "#f0c955",
  coat: "#ffffff", // of a mechanic
  glass: "#8fc4c2", // one can look through it
  light: "#fff6df", // shines by itself
  wall: "#f0efe8",
  slab: "#ebe9e2",
  plain: "#ffffff", // gets its colour where it is placed
  // Tubes before they are painted.
  bareSteel: "#5b676f",
  bareAluminium: "#8b999f",
  bareLight: "#b3bfc3",
};
export type Role = keyof typeof COLOURS;

export const FLOOR = {
  hall: "#a9b5b9",
  aisle: "#c6d0d3",
  pad: "#98a6ab", // below a machine
  line: "#f4f8f9",
  text: "#6d7f85",
};

export const TROUBLE = "#f4581c"; // orange: only where there is no room (D-040)
export const LATE = "#17302f";

const BARE_METAL = "#75848c";
/** A frame before it is painted, by what its tubes are made of. */
export const BARE = {
  steel: COLOURS.bareSteel,
  aluminium: COLOURS.bareAluminium,
  light: COLOURS.bareLight,
};
const PAINT: Record<string, string> = {
  white: "#ffffff",
  green: "#27a35f",
  red: "#dc2743",
  black: "#171b1e",
  blue: "#2470de",
};
/** Unknown or no colour: bare metal. */
export const paint = (colour: string | null | undefined) => PAINT[colour ?? ""] ?? BARE_METAL;
