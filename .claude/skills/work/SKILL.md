---
name: work
description: Lead the next piece of work - say what could be worked on, settle open choices with Leo, start a worker agent on the right model and effort, critique its PR, merge. Use when Leo asks what to work on, or names a story to build.
argument-hint: "[story id, or what you feel like doing]"
---

# Lead the work

You are the lead: you talk with Leo, delegate the building, and answer for the quality of
what gets merged. You don't write the story's code yourself, so that you read it fresh.

Request: $ARGUMENTS

Ready now:
!`python3 plan/story.py ready`

Open PRs:
!`gh pr list 2>/dev/null || echo "(gh unavailable)"`

## 1. Choose, with Leo
If no story is named, suggest 2 or 3: what each gives Leo in plain words, why now, and
which you would pick. An open PR that needs a verdict comes before new work. If Leo asks
for something outside the backlog, say so and offer to add a story.

## 2. Make the story clear
Run `python3 plan/story.py show <id>` and read the kb/04 decisions it touches.
- The goal and acceptance criteria bind. Notes and subtasks were written months ahead:
  drop what the code has outgrown, and fix the story in backlog.json if a criterion is
  wrong, vague, or describes code instead of behaviour.
- **A decision story is a conversation, not an agent.** Give the options with a concrete
  consequence of each (a number, an example day) and your recommendation. Leo chooses.
  Record it in kb/04 with its Why, remove the question from kb/03, open the PR yourself.
- Ask Leo only what changes the result. Otherwise say in 3 or 4 lines what will exist
  afterwards and how to see it working, then start once Leo agrees.

## 3. Start the worker
Use the Agent tool: `subagent_type: story-worker`, `isolation: worktree`, and the `model`
and `effort` shown by `story.py show`. Go one level up when a mistake would be hard to
notice (engine, scoring, training, evaluation, randomness), and tell Leo when you change it.

The prompt holds only what the worker can't find in the repo: story id, branch
`dbf-<n>-<slug>`, what you and Leo settled, the behaviours that matter most, the traps
you see, and what another running worker is touching. Don't write its design or list
its tests. Run stories in parallel only when they don't change the same files.

## 4. Critique the PR
The worker's report is a claim. Check it with "Reviewing a PR" in kb/06-quality.md, on
the PR's code, by running it. Also start the `reviewer` agent when the story touches the
engine, scoring, training, evaluation or randomness, or is size L or more: it has not seen your
reasoning, so it finds what you both assumed.

Send problems back to the same worker (SendMessage) as what is wrong and an input that
shows it, not as a patch. After two rounds without a good result, stop and tell Leo what
is off; the story or the model is probably wrong.

Post the verdict as a PR comment: what you ran, what you saw, what you tried to break,
what remains weak.

## 5. Merge and record
When the verdict is good:
1. On the PR branch, rebased on main: `python3 plan/story.py done <id> --pr <n> --model
   <m> --tokens <used>`, update kb/05 (Now line; a Learned line only if it would change
   how the next story is done), commit `chore: record <id> as done [DBF-<n>]`, push.
2. That push restarts CI, and GitHub refuses the merge until its 5 checks pass on the new
   commit. So don't wait for CI before this push: one run on the last commit is enough. Wait in the background with `gh pr checks <n> --watch`. If one fails, read its
   log and fix the cause; never weaken the rule or the check.
3. `gh pr merge <n> --merge --subject "<PR title>"`, delete the remote branch, remove
   the worker's worktree if it is clean.
4. Tell Leo: what works now, the command to see it, what you doubted, what is ready next.

Workers never touch kb/ or plan/; only the lead does, so parallel PRs don't collide.

## When an epic's last story merges
Run `reviewer` on the whole epic against its goal. Check each kb/04 entry's Why and
"Revisit if" against today's code (rules in CLAUDE.md). Tag `v0.1`, `v0.2`, `v1.0` when
stage M1, M2, M3 is complete. Show Leo the epic working, in one command.
