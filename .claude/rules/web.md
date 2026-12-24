---
paths:
  - "web/**"
  - "src/bikefactory/recorded_day.py"
---

# The website (D-038 to D-040)
- React for texts, menus and panels. The factories are drawn on a canvas by plain TypeScript, without React.
- Every number on the page comes from the simulator, and a test compares it with Python's.
- After a change of the network, the factory or the rules: `make recorded-day`, and commit the file.
- Orange is only for trouble with room. No meaning by colour alone.
- Nothing from other servers: no fonts, no scripts, no counters. Few packages, exact versions.
- Look at it at 1280 and 390 pixels wide before saying it is done: `make demo`.
