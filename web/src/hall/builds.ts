// What each model of bike looks like: the points of its frame seen from the side, and what is on it.
// Only drawing: the simulator knows none of this. parts.ts makes the shapes from it.
// Its front points to the right (x), its wheels stand on y = 0. 0.094 is the radius of a 28 inch wheel.

export type At = [x: number, y: number];
export type Tyre = "narrow" | "deep" | "city" | "gravel" | "knobby";
export type Wheel = { x: number; radius: number; tyre: Tyre };

export type Build = {
  tube: "steel" | "aluminium" | "light"; // what it is made of, seen before it is painted
  thick: number; // radius of its tubes
  rear: Wheel;
  front: Wheel;
  bb: At; // where the pedals turn
  seat: At; // top of the seat tube
  head: At; // top of the short tube that the fork turns in
  chin: At; // its lower end
  tubes: At[][]; // the other tubes of the frame; the first one gets the sticker
  stays: At; // where the upper tubes from the rear wheel end
  saddle: { at: At; kind: "comfort" | "sport" | "small" };
  bars: { kind: "flat" | "riser" | "upright" | "drop" | "flared" | "high"; at: At; wide: number };
  drive: "single" | "hub" | "road" | "mountain";
  battery?: [At, At]; // in this stretch of a tube; then it has a motor too
  suspension?: boolean; // of the fork
  guard?: boolean; // over the chain
  mudguards?: boolean;
  rack?: boolean;
  box?: { from: number; to: number; floor: number; high: number }; // for children or parcels
  pegs?: boolean; // to stand on, at the wheels
  hinge?: At; // where its long tube folds
  stem?: At; // where the post of the handlebar begins, if not at the head
  // A tandem: the pedals, seat tube and saddle of the one in front, and the bars of the other one.
  second?: { bb: At; seat: At; saddle: At; bars: At };
  fit?: number; // a long one is drawn smaller, so that it goes everywhere
};

const wheel = (x: number, tyre: Tyre, radius = 0.094): Wheel => ({ x, radius, tyre });

// biome-ignore format: a table of points, one line for each tube
/** For a model that somebody made up. */
export const USUAL: Build = {
  tube: "steel", thick: 0.0135,
  rear: wheel(-0.138, "city"),
  front: wheel(0.142, "city"),
  bb: [-0.024, 0.078], seat: [-0.064, 0.2], head: [0.088, 0.21], chin: [0.1, 0.168],
  tubes: [
    [[-0.024, 0.078], [0.098, 0.174]],
    [[-0.062, 0.195], [0.089, 0.206]],
  ],
  stays: [-0.06, 0.188],
  saddle: { at: [-0.078, 0.242], kind: "sport" },
  bars: { kind: "flat", at: [0.096, 0.248], wide: 0.075 },
  drive: "single",
};

// biome-ignore format: a table of points, one line for each tube
// A frame with a low way in: two bent tubes and none on top.
const city: Build = {
  tube: "steel", thick: 0.012,
  rear: wheel(-0.148, "city"),
  front: wheel(0.15, "city"),
  bb: [-0.022, 0.076], seat: [-0.06, 0.192], head: [0.088, 0.246], chin: [0.106, 0.18],
  tubes: [
    [[0.104, 0.188], [0.056, 0.104], [0.022, 0.078], [-0.022, 0.076]],
    [[0.095, 0.222], [0.048, 0.14], [0.014, 0.114], [-0.034, 0.113]],
  ],
  stays: [-0.052, 0.168],
  saddle: { at: [-0.072, 0.234], kind: "comfort" },
  bars: { kind: "upright", at: [0.076, 0.288], wide: 0.066 },
  drive: "hub", guard: true, mudguards: true, rack: true,
};

// biome-ignore format: a table of points, one line for each tube
const mountain: Build = {
  tube: "aluminium", thick: 0.0145,
  rear: wheel(-0.146, "knobby", 0.098),
  front: wheel(0.164, "knobby", 0.098),
  bb: [-0.022, 0.086], seat: [-0.05, 0.186], head: [0.08, 0.234], chin: [0.096, 0.19],
  tubes: [
    [[-0.022, 0.086], [0.094, 0.196]],
    [[-0.044, 0.164], [0.083, 0.226]],
  ],
  stays: [-0.043, 0.162],
  saddle: { at: [-0.07, 0.248], kind: "sport" },
  bars: { kind: "flat", at: [0.1, 0.25], wide: 0.096 },
  drive: "mountain", suspension: true,
};

// biome-ignore format: a table of points, one line for each tube
const road: Build = {
  tube: "light", thick: 0.0112,
  rear: wheel(-0.136, "narrow"),
  front: wheel(0.14, "narrow"),
  bb: [-0.022, 0.072], seat: [-0.06, 0.222], head: [0.084, 0.222], chin: [0.097, 0.18],
  tubes: [
    [[-0.022, 0.072], [0.095, 0.186]],
    [[-0.058, 0.217], [0.086, 0.216]],
  ],
  stays: [-0.056, 0.206],
  saddle: { at: [-0.076, 0.264], kind: "sport" },
  bars: { kind: "drop", at: [0.108, 0.23], wide: 0.044 },
  drive: "road",
};

// biome-ignore format: a table of points, one line for each tube
export const BUILDS: Record<string, Build> = {
  City: city,
  "E-City": {
    ...city,
    tube: "aluminium", thick: 0.0135,
    battery: [[0.099, 0.179], [0.058, 0.108]],
  },
  Kids: {
    tube: "steel", thick: 0.0122,
    rear: wheel(-0.098, "city", 0.069),
    front: wheel(0.108, "city", 0.069),
    bb: [-0.016, 0.064], seat: [-0.04, 0.142], head: [0.062, 0.176], chin: [0.074, 0.136],
    tubes: [
      [[-0.016, 0.064], [0.072, 0.142]],
      [[-0.032, 0.116], [0.066, 0.162]],
    ],
    stays: [-0.033, 0.12],
    saddle: { at: [-0.052, 0.18], kind: "small" },
    bars: { kind: "riser", at: [0.056, 0.214], wide: 0.056 },
    drive: "single", guard: true,
  },
  Road: road,
  Race: {
    ...road,
    rear: wheel(-0.136, "deep"),
    front: wheel(0.138, "deep"),
    seat: [-0.057, 0.208], head: [0.089, 0.198], chin: [0.098, 0.166],
    thick: 0.012,
    tubes: [
      [[-0.022, 0.072], [0.097, 0.17]],
      [[-0.055, 0.203], [0.09, 0.194]],
    ],
    stays: [-0.047, 0.172],
    saddle: { at: [-0.076, 0.272], kind: "sport" },
    bars: { kind: "drop", at: [0.118, 0.198], wide: 0.04 },
  },
  Gravel: {
    ...road,
    tube: "aluminium", thick: 0.0128,
    rear: wheel(-0.142, "gravel"),
    front: wheel(0.15, "gravel"),
    bb: [-0.022, 0.075], seat: [-0.058, 0.208], head: [0.084, 0.236], chin: [0.1, 0.183],
    tubes: [
      [[-0.022, 0.075], [0.098, 0.19]],
      [[-0.054, 0.194], [0.087, 0.228]],
    ],
    stays: [-0.051, 0.186],
    saddle: { at: [-0.074, 0.26], kind: "sport" },
    bars: { kind: "flared", at: [0.104, 0.256], wide: 0.052 },
  },
  Mountain: mountain,
  "E-Mountain": {
    ...mountain,
    battery: [[0.006, 0.112], [0.08, 0.183]],
  },
  // A long one: the load stands low between the rider and a small front wheel.
  Cargo: {
    tube: "steel", thick: 0.013,
    rear: wheel(-0.205, "city"),
    front: wheel(0.212, "city", 0.069),
    bb: [-0.094, 0.076], seat: [-0.128, 0.198], head: [0.162, 0.158], chin: [0.174, 0.092],
    tubes: [
      [[-0.12, 0.174], [-0.028, 0.14]],
      [[-0.094, 0.076], [-0.026, 0.066], [0.146, 0.066], [0.172, 0.096]],
      [[-0.016, 0.066], [-0.032, 0.236]],
    ],
    stays: [-0.122, 0.182],
    saddle: { at: [-0.14, 0.244], kind: "comfort" },
    bars: { kind: "upright", at: [-0.036, 0.262], wide: 0.064 },
    stem: [-0.032, 0.232], // behind the box
    drive: "hub", guard: true, mudguards: true,
    box: { from: -0.008, to: 0.138, floor: 0.078, high: 0.09 },
    fit: 0.87,
  },
  // Small wheels, one low tube, and a saddle and bars on long posts.
  Folding: {
    tube: "steel", thick: 0.012,
    rear: wheel(-0.112, "city", 0.064),
    front: wheel(0.12, "city", 0.064),
    bb: [-0.016, 0.064], seat: [-0.042, 0.158], head: [0.08, 0.172], chin: [0.09, 0.126],
    tubes: [
      [[-0.016, 0.066], [0.022, 0.104], [0.088, 0.142]],
    ],
    stays: [-0.033, 0.126],
    saddle: { at: [-0.074, 0.262], kind: "comfort" },
    bars: { kind: "flat", at: [0.066, 0.28], wide: 0.054 },
    drive: "single", mudguards: true,
    hinge: [0.022, 0.104],
  },
  Tandem: {
    tube: "steel", thick: 0.012,
    rear: wheel(-0.214, "city"),
    front: wheel(0.216, "city"),
    bb: [-0.104, 0.076], seat: [-0.138, 0.2], head: [0.152, 0.222], chin: [0.166, 0.178],
    tubes: [
      [[0.046, 0.076], [0.164, 0.184]],
      [[-0.104, 0.076], [0.046, 0.076]],
      [[-0.133, 0.19], [0.015, 0.19]],
      [[0.013, 0.206], [0.154, 0.214]],
      [[-0.104, 0.076], [0.013, 0.19]],
    ],
    stays: [-0.135, 0.19],
    saddle: { at: [-0.152, 0.246], kind: "comfort" },
    bars: { kind: "drop", at: [0.174, 0.244], wide: 0.044 },
    drive: "road",
    second: { bb: [0.046, 0.076], seat: [0.013, 0.2], saddle: [-0.006, 0.258], bars: [-0.032, 0.222] },
    fit: 0.86,
  },
  BMX: {
    tube: "steel", thick: 0.0138,
    rear: wheel(-0.096, "knobby", 0.068),
    front: wheel(0.11, "knobby", 0.068),
    bb: [-0.012, 0.066], seat: [-0.034, 0.126], head: [0.064, 0.17], chin: [0.076, 0.128],
    tubes: [
      [[-0.012, 0.066], [0.074, 0.134]],
      [[-0.032, 0.122], [0.066, 0.162]],
    ],
    stays: [-0.03, 0.114],
    saddle: { at: [-0.052, 0.162], kind: "small" },
    bars: { kind: "high", at: [0.064, 0.186], wide: 0.076 },
    drive: "single", pegs: true,
  },
};

/** A name that nobody here knows gets the usual bike, also one like "constructor". */
export const buildOf = (model: string): Build =>
  Object.hasOwn(BUILDS, model) ? BUILDS[model] : USUAL;
