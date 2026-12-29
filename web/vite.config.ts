import { defineConfig } from "vite";

export default defineConfig({
  // Every address in the built page is relative, so it works at
  // .../digital-bike-factory/ on GitHub Pages and at / on this computer.
  base: "./",
  // The workers of a training (src/train/worker.ts) import the simulator like the page does.
  worker: { format: "es" },
  build: {
    // Two pages: the public one, and the training room, which only works with `bikefactory studio`.
    rolldownOptions: { input: ["index.html", "training.html"] },
    // Three.js is more than Vite likes, but it comes after the text, and phones don't load it.
    chunkSizeWarningLimit: 700,
  },
});
