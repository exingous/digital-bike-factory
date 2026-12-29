// Where the page starts: it gets the files, the simulator and the 3D, and hands them to React.

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import startRust from "../../rust/web/pkg/bikefactory_core.js";
import { App } from "./App.tsx";
import factoryFile from "./files/factory.json?url";
import megaFile from "./files/mega-factory.json?url";
import methodsFile from "./files/methods.json?url";
import { addMine } from "./mine.ts";
import type { Factory, Method } from "./simulator.ts";
import { loadHall } from "./useHall.tsx";
import { read, Weeks } from "./weeks.ts";
import "./shared.css";
import "./page.css";
import "./panel.css";
import "./thing.css";

// The address can ask for something: ?factory=mega, ?week=3 or ?run=expert. useHall.tsx knows ?view=flat
// and ?view=3d.
const asked = new URLSearchParams(window.location.search);
const isMega = asked.get("factory") === "mega";

const root = document.getElementById("root");
if (root === null) throw new Error("index.html has no #root");
try {
  const hall = loadHall();
  const [factory, all] = await Promise.all([
    read<Factory>(isMega ? megaFile : factoryFile),
    read<Method[]>(methodsFile),
    startRust(),
  ]);
  addMine(all);
  // No network has learned in the mega factory yet (D-060).
  const methods = isMega ? all.filter(({ name }) => name === "expert") : all;
  const weeks = new Weeks(factory, methods);
  const who =
    methods.find(({ name }) => name === asked.get("run"))?.name ?? (isMega ? "expert" : "network");
  const first = await weeks.play({ week: weeks.first(Number(asked.get("week"))), who });
  if (first === undefined) throw new Error("nobody said that it is not wanted");
  createRoot(root).render(
    <StrictMode>
      <App {...{ factory, methods, weeks, first, hall }} />
    </StrictMode>,
  );
} catch (error) {
  root.textContent = "The factory could not be loaded. Please try to reload the page.";
  throw error;
}
