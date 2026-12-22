# Progress

Now: E00 and E01 are done: the factory loads, validates and prints, CI guards main
(D-016), and a small test suite states what it promises. Next: the engine decisions with Leo, E02-S01, S02 and S03.

What is done or ready: `python3 plan/story.py ready`. What each story changed: its PR.

## Learned (newest first; keep only what changes how we work)
- 2026-12-21 · A generated instruction multiplies: "each with a test that fails first" gave
  174 tests. Ask for promises to protect, not for tests.
- 2026-12-21 · The lead read every E01 diff and still missed 6 problems; a reviewer told to
  break it with real inputs found them in a minute.
- 2026-12-21 · Decision entries written fast lacked the worked numbers their stories asked
  for. An example with numbers is what makes a decision checkable.
- 2026-12-21 · Small stories used 47k to 68k tokens against a 40k estimate.
- 2026-12-21 · PyO3 call overhead is tens of ns; what costs is crossing the boundary often,
  so a future Rust core must take a whole day per call.
- 2026-12-21 · At 8 orders a day a good rule (EDD/ATC) is likely near-optimal: CP-SAT's
  optimality gap is the honest yardstick, and RL is a study, not a promised win.
- 2026-12-20 · Context files only change results when they hold facts the model can't infer,
  like our decisions.

## Add when the trigger appears
- .claude/rules/demo.md with `paths:`: the Streamlit app gets its own conventions (Step 8).
- kb/references/<lib>-llms.txt: Claude keeps getting a library API wrong.
- kb/steps.json with a `passes` flag: Claude marks steps done too early.
- docs/how-it-works.md + optimizer card (purpose, assumptions, limits): Step 9.
- results/runs.tsv (one row per run, written by code): Step 5. Columns:
  date commit run_id policy seed train_days test_days population elite generations
  mutation scenario train_score test_score_mean test_score_std on_time_rate wall_s status note
