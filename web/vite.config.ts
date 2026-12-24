import { defineConfig } from "vite";

export default defineConfig({
  // Every address in the built page is relative, so it works at
  // .../digital-bike-factory/ on GitHub Pages and at / on this computer.
  base: "./",
});
