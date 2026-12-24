import { copyFileSync } from "node:fs";
import { defineConfig, type Plugin } from "vite";

/** Puts the code and the style into the page itself, so that sketch.html opens with a double click. */
const oneFile: Plugin = {
  name: "one-file",
  enforce: "post",
  generateBundle(_, bundle) {
    const page = bundle["index.html"];
    if (page?.type !== "asset") return;
    let html = String(page.source);
    for (const [name, file] of Object.entries(bundle)) {
      if (file.type === "chunk") {
        const code = file.code.replaceAll("</script", "<\\/script");
        html = html.replace(/<script type="module"[^>]*><\/script>/, "");
        html = html.replace("</body>", () => `<script type="module">${code}</script></body>`);
      } else if (name.endsWith(".css")) {
        html = html.replace(/<link rel="stylesheet"[^>]*>/, () => `<style>${file.source}</style>`);
      } else continue;
      delete bundle[name];
    }
    page.source = html;
  },
  closeBundle: () => copyFileSync("dist/index.html", "sketch.html"),
};

export default defineConfig({
  base: "./",
  plugins: [oneFile],
  server: { fs: { allow: ["../.."] } },
  build: { assetsInlineLimit: Number.POSITIVE_INFINITY, chunkSizeWarningLimit: 2000 },
});
