# Open questions found while analysing the plan

Each needs a decision before or during the step noted. Once decided, delete the question here; its entry in kb/04-decisions.md records it (`Resolves: Q#`). Numbers are never reused.

1. **Speed semantics (Step 1/2/3).** "1.2 = 20% faster" implies duration = base / speed. Ana's Assemble 0.8 is then 25% slower (35 → 43.75 min). Confirm. Also the Step 3 test "one bike alone takes exactly its step times" is only true if workers' speeds are applied, so the test must use the speed-adjusted times.
2. **Two decisions, one policy (Step 4/5).** The AI picks the order *and* the worker, but only 3 weights score orders. Paint (Ben/Chloé) and Assemble (Ana/Chloé) have two eligible workers. Need a worker rule (e.g. fastest, least loaded) or a 4th/5th learned weight.
3. **What is being scheduled: order or operation?** An order passes 4 steps; the queue at each machine holds different orders. "Quick jobs" and "urgency" should be computed on remaining work / slack, not the whole order.
4. **Quantity 2: batch or two bikes?** Does the pair move together, or can bike 1 move on to Weld while bike 2 is still being cut? Pipelining changes completion times a lot.
5. **Release times.** If all 8 orders exist at 08:00, "waiting time" is the same for everyone and "oldest first" is meaningless. Give orders arrival times (random over the morning) so that feature and baseline have content.
6. **Policy expressiveness vs baselines (Step 6).** "Closest deadline first" is a special case of the AI (urgency weight only). The AI can match it but may barely beat it. Be ready to report a tie honestly; consider extra features (remaining work, slack = deadline − now − remaining work) to give it room.
7. **Feature scaling (Step 5).** Urgency, duration and waiting are in different units; normalise them or the weights are not comparable.
8. **Feasibility of random days (Step 6).** Rough load (6 City + 6 Kids bikes) ≈ 975 worker-minutes of 1440 available; 12 City bikes ≈ 1220, near saturation. Day generator must give a mix where deadlines are tight but not impossible, otherwise scores are flat (all late) or trivial (all on time).
9. **Fitness noise (Step 5).** Fitness should be averaged over the same fixed training days for every individual in a generation; a single day overfits.
10. **Scoring (Step 3).** Pick +100/on-time and −1/min late (or similar); cap the penalty or the late term dominates.
11. **Breakdown semantics (Step 7).** Is a job in progress when Weld stops lost, paused, or finished? When does the 2h outage start?
12. **Rush order timing (Step 7).** "Due in 3 hours" relative to when it arrives; the arrival time must be specified. A single City bike needs ~110 min of raw work, so two in 180 min is only feasible on a light day.
13. **Scenarios: retrain or reuse?** Reuse the trained AI (answers "what happens to our current plan") vs retrain (answers "best we can do"). Show before/after over several days, not one.
14. **Time model (Step 2).** Event-to-event is barely harder than minute-by-minute here and faster for 5000 evals × 10 days per run, but both work.
16. **Roadmap vs kb/01 (Step 0).** plan/backlog.json extends kb/01 (M1 = Steps 0-9, plus M2-M5). Which is the spec, and does the kb/05 Now line track steps or story ids? Options are in story E22-S02.
17. **Keep a Rust port possible (Step 2).** D-005 keeps a Rust/WASM core open for E19-S05. A port is cheap only if the engine is pure: one call simulates a whole day (no per-event Python callbacks across the boundary), all randomness stays outside it (days generated from a seed beforehand), and the policy is plain data (the weights). Decide in Step 2 whether to design for this.
