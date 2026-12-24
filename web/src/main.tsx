// Where the page starts: it gets the recorded day and hands it to React.

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import dayFile from "./day.json?url";
import type { Day } from "./day.ts";
import { Page } from "./Page.tsx";
import "./page.css";

const root = document.getElementById("root");
if (root === null) throw new Error("index.html has no #root");

try {
  const answer = await fetch(dayFile);
  if (!answer.ok) throw new Error(`${dayFile}: ${answer.status}`);
  const day = (await answer.json()) as Day;
  createRoot(root).render(
    <StrictMode>
      <Page day={day} />
    </StrictMode>,
  );
} catch (error) {
  root.textContent = "The recorded day could not be loaded. Please try to reload the page.";
  throw error;
}
