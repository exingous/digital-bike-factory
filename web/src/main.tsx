// Where the page starts: it gets the files, the simulator and the 3D, and hands them to React.

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import startRust from "../../rust/web/pkg/bikefactory_core.js";
import { App } from "./App.tsx";
import { BRAINS } from "./brains.ts";
import { about, open, readFactory, type Size, STARTS } from "./factories.ts";
import methodsFile from "./files/methods.json?url";
import { addMine } from "./mine.ts";
import type { Method } from "./simulator.ts";
import { loadHall } from "./useHall.tsx";
import { read } from "./weeks.ts";
import "./shared.css";
import "./page.css";
import "./panel.css";
import "./thing.css";

// The address can ask for something: ?factory=mega, ?week=3 or ?run=expert. useHall.tsx knows ?view=flat
// and ?view=3d.
const asked = new URLSearchParams(window.location.search);
const size: Size = asked.get("factory") === "mega" ? "mega" : "small";

const root = document.getElementById("root");
if (root === null) throw new Error("index.html has no #root");
try {
  if (size === "mega") sayWhatStarts(root);
  const hall = loadHall();
  const [factory, all] = await Promise.all([
    readFactory(size),
    read<Method[]>(methodsFile),
    startRust(),
  ]);
  addMine(all);
  const choice = { week: Number(asked.get("week")), who: asked.get("run") };
  const first = await open(size, factory, all, choice);
  if (first === undefined) throw new Error("nobody said that it is not wanted");
  createRoot(root).render(
    <StrictMode>
      <App {...{ first, all, hall }} />
    </StrictMode>,
  );
} catch (error) {
  root.textContent = "The factory could not be loaded. Please try to reload the page.";
  throw error;
}

/** index.html is about the small factory. */
function sayWhatStarts(root: HTMLElement): void {
  const [title, text] = ["h1", "p"].map((name) => root.querySelector(name));
  const { inTitle, first } = about("mega");
  if (title) title.textContent = `This ${inTitle} is run by ${BRAINS[first].inTitle}`;
  if (text) text.textContent = STARTS;
}
