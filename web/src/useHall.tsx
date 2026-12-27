// Gets the 3D factory (hall/), and says it when a computer has to stay with the flat one.

import { type ReactNode, useCallback, useEffect, useState, useSyncExternalStore } from "react";
import type { View } from "./hall/view.ts";

/** A phone: there the flat factory is easier to read, and loads faster. */
export const SMALL_SCREEN = window.matchMedia("(max-width: 760px), (max-height: 480px)");

const WHY_FLAT = {
  slow: "This browser can’t use the graphics chip, so the 3D may be slow.",
  impossible: "This browser can’t show the 3D right now.",
  "not loaded": "The 3D could not be loaded.",
  lost: "The 3D stopped several times on this computer.",
};
type WhyFlat = keyof typeof WHY_FLAT;
/** What draws the 3D, or why there is none. That can be known at once. */
export type Coming = WhyFlat | Promise<typeof View | WhyFlat>;

/** The 3D is the largest part of the page, so it comes by itself. Not on a phone, and not on a computer
 * without a graphics chip: that is too slow, but the button or ?view=3d in the address asks for it.
 * No answer: the page is flat on purpose. */
export function loadHall(isPressed = false): Coming | undefined {
  const view = new URLSearchParams(window.location.search).get("view");
  if (view === "flat" || SMALL_SCREEN.matches) return undefined;
  const mayBeSlow = isPressed || view === "3d";
  if (canDraw(mayBeSlow)) return getHall(isPressed);
  return !mayBeSlow && canDraw(true) ? "slow" : "impossible";
}

async function getHall(isPressed: boolean): Promise<typeof View | WhyFlat> {
  try {
    return (await import("./hall/view.ts")).View;
  } catch {
    // Each version of the website has its own 3D file, and an update takes the old one away. A page that
    // was just reloaded never reloads itself again, so this can't go in a circle.
    const [visit] = performance.getEntriesByType("navigation") as PerformanceNavigationTiming[];
    if ((isPressed || visit?.type !== "reload") && (await isOutdated())) {
      window.location.reload();
      return new Promise(() => {}); // nothing more to say here
    }
    return "not loaded";
  }
}

function canDraw(mayBeSlow: boolean): boolean {
  const options = { failIfMajorPerformanceCaveat: !mayBeSlow };
  const canvas = document.createElement("canvas");
  const test = canvas.getContext("webgl2", options) as WebGL2RenderingContext | null;
  test?.getExtension("WEBGL_lose_context")?.loseContext(); // a browser has only a few
  return test !== null;
}

/** Whether there is a newer version of this page: its program has another name. */
async function isOutdated(): Promise<boolean> {
  const program = document.querySelector("script[type=module]")?.getAttribute("src");
  try {
    const page = await fetch(window.location.href, { cache: "no-cache" });
    return page.ok && !(await page.text()).includes(program ?? "");
  } catch {
    return false; // no connection: a reload would lose the page
  }
}

/** What the page knows before the 3D is loaded. */
const untilThen = (coming?: Coming) => (typeof coming === "object" ? null : coming);

/** The 3D comes after the rest of the page. Until then `hall` is null. If it can't come, or while the
 * window is too small for it: undefined. `note` says why, except where the page is flat on purpose. */
export function useHall(
  coming?: Coming,
  tooSmall = SMALL_SCREEN,
): { hall?: typeof View | null; lose: () => void; note?: ReactNode } {
  const [hall, setHall] = useState<typeof View | ReturnType<typeof untilThen>>(untilThen(coming));
  const lose = useCallback(() => setHall("lost"), []);
  const waitFor = useCallback((coming?: Coming) => {
    setHall(untilThen(coming));
    if (typeof coming !== "object") return;
    // React calls a function that it is given, and a class is one: so a function that gives the class.
    coming.then((answer) => setHall(() => answer));
  }, []);
  useEffect(() => waitFor(coming), [coming, waitFor]);
  const whenItChanges = useCallback(
    (tell: () => void) => {
      tooSmall.addEventListener("change", tell);
      return () => tooSmall.removeEventListener("change", tell);
    },
    [tooSmall],
  );
  const isSmall = useSyncExternalStore(whenItChanges, () => tooSmall.matches);
  // The window was small at first, and has grown.
  useEffect(() => {
    if (!isSmall && hall === undefined) waitFor(loadHall());
  }, [isSmall, hall, waitFor]);

  if (isSmall) return { lose };
  if (typeof hall !== "string") return { hall, lose };
  const note = (
    <p className="why-flat" role="status">
      {WHY_FLAT[hall]}{" "}
      <button type="button" onClick={() => waitFor(loadHall(true))}>
        Try the 3D
      </button>
    </p>
  );
  return { lose, note };
}
