// Where the training room starts: it asks the program behind it for news, again and again.

import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ask, type State } from "./room.ts";
import { TrainingRoom } from "./TrainingRoom.tsx";
import "../shared.css";
import "./room.css";

function Page() {
  const [state, setState] = useState<State | null>(null);
  const [isLost, setLost] = useState(false);
  const isBusy = state !== null && (state.running !== null || state.elsewhere.length > 0);

  const news = useCallback(async () => {
    try {
      setState(await ask());
      setLost(false);
    } catch {
      setLost(true);
    }
  }, []);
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

  if (state === null)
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
  return <TrainingRoom state={state} isLost={isLost} onNews={setState} />;
}

const root = document.getElementById("root");
if (root === null) throw new Error("training.html has no #root");
createRoot(root).render(
  <StrictMode>
    <Page />
  </StrictMode>,
);
