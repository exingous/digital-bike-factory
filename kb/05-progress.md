# Progress

Now: new direction since 2026-12-22 (D-017 to D-019): a large factory and a neural network.
E00 and E01 are done and still useful: files load, are checked and print; CI guards main.
The rules are decided: Rust simulator (D-020), one brain that gives out all the work (D-021),
a breakdown pauses the job (D-022) and needs a mechanic, for 30 minutes to days (D-023). The large factory is described in data/factory.json and prints;
nothing runs in it yet. The Rust core is set up (D-024): one small rule gives the same answer
in Python and in a web page (`make rust-page`). Next to build: E02-S05 (simulate a day).

What is done or ready: `python3 plan/story.py ready`. What each story changed: its PR.

## Learned (newest first; keep only what changes how we work)
- 2026-12-22 · Replaying one choice has about 8 times more luck than real difference (3.1
  against 0.4 points). Small training runs look good or bad by chance: use many replays and
  several seeds before believing a gain.
- 2026-12-22 · A genetic algorithm with 18 weights matched the network. Always keep the simple
  method in the table; it was the strongest opponent, not the textbook rules.
- 2026-12-21 · A generated instruction multiplies: "each with a test that fails first" gave
  174 tests. Ask for promises to protect, not for tests.
- 2026-12-21 · The lead read every E01 diff and still missed 6 problems; a reviewer told to
  break it with real inputs found them in a minute.
- 2026-12-21 · Decision entries written fast lacked the worked numbers their stories asked
  for. An example with numbers is what makes a decision checkable.
- 2026-12-21 · Small stories used 47k to 68k tokens against a 40k estimate.
- 2026-12-21 · PyO3 call overhead is tens of ns; what costs is crossing the boundary often,
  so a future Rust core must take a whole day per call.
- 2026-12-20 · Context files only change results when they hold facts the model can't infer,
  like our decisions.

## Add when the trigger appears
- .claude/rules/web.md with `paths:`: the website gets its own conventions (E06-S03).
- kb/references/<lib>-llms.txt: Claude keeps getting a library API wrong.
