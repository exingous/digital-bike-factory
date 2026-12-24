// Where the page starts: it gets the files, the simulator and the 3D, and hands them to React.

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import startRust from "../../rust/web/pkg/bikefactory_core.js";
import factoryFile from "./files/factory.json?url";
import methodsFile from "./files/methods.json?url";
import { Page } from "./Page.tsx";
import { SMALL_SCREEN } from "./Stage.tsx";
import type { Factory, Method } from "./simulator.ts";
import { read, Weeks } from "./weeks.ts";
import "./shared.css";
import "./page.css";
import "./panel.css";

// The address can ask for something: ?week=3, ?run=expert, ?view=flat, or ?view=3d on a computer
// without a graphics chip.
const asked = new URLSearchParams(window.location.search);

/** Not on a phone, and not on a computer without a graphics chip: that is too slow. */
function canShow3D(): boolean {
  const view = asked.get("view");
  if (view === "flat" || SMALL_SCREEN.matches) return false;
  const options = { failIfMajorPerformanceCaveat: view !== "3d" };
  const canvas = document.createElement("canvas");
  const test = canvas.getContext("webgl2", options) as WebGL2RenderingContext | null;
  test?.getExtension("WEBGL_lose_context")?.loseContext(); // a browser has only a few
  return test !== null;
}

const root = document.getElementById("root");
if (root === null) throw new Error("index.html has no #root");
try {
  // The 3D is the largest part. It comes by itself, and nothing waits for it.
  const hall = canShow3D() ? import("./hall/view.ts").then(({ View }) => View) : undefined;
  const [factory, methods] = await Promise.all([
    read<Factory>(factoryFile),
    read<Method[]>(methodsFile),
    startRust(),
  ]);
  const weeks = new Weeks(factory, methods);
  const who = methods.find(({ name }) => name === asked.get("run"))?.name ?? "network";
  const first = await weeks.play({ week: weeks.first(Number(asked.get("week"))), who });
  if (first === undefined) throw new Error("nobody said that it is not wanted");
  createRoot(root).render(
    <StrictMode>
      <Page {...{ factory, methods, weeks, first, hall }} />
    </StrictMode>,
  );
} catch (error) {
  root.textContent = "The factory could not be loaded. Please try to reload the page.";
  throw error;
}
