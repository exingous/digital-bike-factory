// Where the training room starts: it gets the factory, and then asks the program behind it for news,
// again and again.

import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import startRust from "../../../rust/web/pkg/bikefactory_core.js";
import type { Factory } from "../simulator.ts";
import { loadHall } from "../useHall.tsx";
import { ask, askFactory, type State } from "./room.ts";
import { TrainingRoom } from "./TrainingRoom.tsx";
import "../shared.css";
import "../page.css";
import "../curve.css";
import "./room.css";

const hall = loadHall();

function Page() {
  const [factory, setFactory] = useState<Factory | null>(); // null: it can't be drawn
  const [state, setState] = useState<State | null>(null);
  const [isLost, setLost] = useState(false);
  const isBusy = state !== null && (state.running !== null || state.elsewhere.length > 0);

  const news = useCallback(async () => {
    try {
      const state = await ask();
      if (factory === undefined) {
        await startRust();
        setFactory(await askFactory());
      }
      setState(state);
      setLost(false);
    } catch {
      setLost(true);
    }
  }, [factory]);
  useEffect(() => {
    let timer = 0;
    let isOver = false;
    const again = async () => {
      await news();
      if (!isOver) timer = window.setTimeout(again, isBusy ? 1000 : 3000);
    };
    again();
    return () => {
      isOver = true;
      clearTimeout(timer);
    };
  }, [news, isBusy]);

  if (state === null || factory === undefined)
    return (
      <main className="alone">
        <h1>Training room</h1>
        {isLost && (
          <p>
            This page trains neural networks on your own computer, so it only works there. In the
            folder of the project: <code>uv run bikefactory studio</code>
          </p>
        )}
      </main>
    );
  return <TrainingRoom {...{ state, factory, hall, isLost }} onNews={setState} />;
}

const root = document.getElementById("root");
if (root === null) throw new Error("training.html has no #root");
createRoot(root).render(
  <StrictMode>
    <Page />
  </StrictMode>,
);
