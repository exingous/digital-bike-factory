---
paths:
  - "web/**"
  - "src/bikefactory/website_files.py"
  - "rust/src/browser.rs"
  - "rust/src/from_js.rs"
---

# The website (D-040, D-043)
- React for texts, menus and panels. The factory is drawn by plain TypeScript, without React: in 3D with Three.js (web/src/hall/), flat on a
  canvas for phones and screens without 3D. Both draw the same state (day.ts, walks.ts), so a new rule of the factory shows in both.
- Visitors watch weeks of the pool `website`, which nobody learns from, is tuned on or is judged on.
- Every number on the page comes from the simulator, and a test compares it with Python's.
- The visitor's browser makes up and plays the week with the same Rust code as Python. Python only writes the files:
  after a change of the network, the factory or the rules `make website-files`, and commit them.
- Orange is only for trouble with room. No meaning by colour alone.
- Nothing from other servers: no fonts, no scripts, no counters. Few packages, exact versions.
- Look at it at 1280 and 390 pixels wide before saying it is done: `make demo`. Headless Chrome draws the 3D with
  `--use-angle=metal --enable-gpu`.
- The training room (web/training.html, web/src/training/) is a second page; shared colours and buttons are in shared.css.
