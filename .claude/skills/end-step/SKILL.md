---
name: end-step
description: Close the current build step - verify, update the kb, review decisions, prepare the commit.
disable-model-invocation: true
---

# End the current step

State right now:
- Changed files: !`git status --short`
- Recent commits: !`git log --oneline -5 2>/dev/null || echo "no commits yet"`

Do these in order, then show me a short summary and wait.

1. Verify: run the test command from CLAUDE.md and paste the result line. Check the
   step's "done when" in kb/01. If it is not met, say what is missing and stop here.
   If code changed this step, run the `reviewer` agent and show me its findings. Fix
   only the ones I accept; note rejected ones and why in the step's log entry.
2. Decisions made this step: list every choice I made that has no entry in
   kb/04-decisions.md and write them (format at the top of that file). If I never
   gave a Why, ask me for it instead of inventing one. Delete answered questions
   from kb/03-open-questions.md and add any new ones, tagged by step.
3. Decision review: for each entry in kb/04, check its Why and "Revisit if" against
   the code and kb as they are now.
   - Still holds: nothing to do.
   - Why no longer holds: ask me, with the options.
   - Outdated (replaced by a newer decision, or what it governs is gone): delete it,
     remove its rule line from CLAUDE.md, change what still follows it, and list it.
4. Progress: in kb/05-progress.md set the step's status and decisions on the board,
   write the log entry (Done / Check / Decisions / Open-next / Learned) and move the
   Now line to the next step and its first decision. Move any extra from "Add when
   the trigger appears" whose trigger fired into this step's Open-next.
5. CLAUDE.md: propose edits only for commands that now work, new binding rule lines
   (with D-number), and mistakes that happened twice. Propose deleting lines that no
   longer change what you do. Keep it under ~60 lines.
6. Give me the commit to run: `git add -A && git commit -m "Step N: <what>" && git tag step-N`.
   Don't run it unless I say so.
