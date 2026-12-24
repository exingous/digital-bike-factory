// Where the page starts: it gets the files and the simulator, and hands them to React.

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import startRust from "../../rust/web/pkg/bikefactory_core.js";
import factoryFile from "./files/factory.json?url";
import methodsFile from "./files/methods.json?url";
import weekFile from "./files/week.json?url";
import { movesOf } from "./moves.ts";
import { type Opening, Page, type Play, type Played } from "./Page.tsx";
import { type Factory, type Method, openWeek, playWeek, type Week, waysOf } from "./simulator.ts";
import "./page.css";

const root = document.getElementById("root");
if (root === null) throw new Error("index.html has no #root");

async function read<Content>(file: string): Promise<Content> {
  const answer = await fetch(file);
  if (!answer.ok) throw new Error(`${file}: ${answer.status}`);
  return answer.json();
}

try {
  const [factory, week, methods] = await Promise.all([
    read<Factory>(factoryFile),
    read<Week>(weekFile),
    read<Method[]>(methodsFile),
    startRust(),
  ]);
  const start = openWeek(factory, week);
  const findWay = waysOf(start);
  const alreadyPlayed = new Map<string, Played>();
  const play: Play = async (method, savePaint, isWanted) => {
    const name = `${method.name} ${savePaint}`;
    const before = alreadyPlayed.get(name);
    if (before !== undefined) return before;
    const now = await playWeek(start, method, savePaint, isWanted);
    if (now === undefined) return undefined;
    const { score, colourChanges } = now;
    const played = { ...movesOf(factory, week, now.events, findWay), score, colourChanges };
    alreadyPlayed.set(name, played);
    return played;
  };
  const opening = async (name: string): Promise<Opening> => {
    const method = methods.find((method) => method.name === name);
    if (method === undefined) throw new Error(`no method called ${name}`);
    return { method, played: (await play(method, 0)) as Played }; // nobody says it is not wanted
  };
  const [first, second, expert] = await Promise.all(
    ["closest-deadline", "network", "expert"].map(opening),
  );
  createRoot(root).render(
    <StrictMode>
      <Page
        factory={factory}
        week={week}
        methods={methods}
        play={play}
        first={first}
        second={second}
        expert={expert.played}
      />
    </StrictMode>,
  );
} catch (error) {
  root.textContent = "The factory could not be loaded. Please try to reload the page.";
  throw error;
}
