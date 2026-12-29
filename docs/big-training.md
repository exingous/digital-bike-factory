# The big training: the commands to copy

It runs once for each factory (kb/04-decisions.md, D-032 and D-037). Nothing of the website changes. How it works is in
[data-format.md](data-format.md#the-big-training-and-the-final-comparison).

**Each factory trains in a folder of its own, fixed at one commit.** Your project folder goes on as usual: pull, merge and
work there as much as you like. Never pull or switch in a training folder. Plug the Mac in and leave the lid open.

## 1. The small factory, now

Make its folder. In the project folder:

```sh
git checkout main && git pull
git worktree add --detach ../bike-factory-small main
cd ../bike-factory-small
make setup
git status          # it should end with: nothing to commit, working tree clean
```

Train, about 26 hours on 8 cores:

```sh
caffeinate -i uv run bikefactory train all --factory data/factory-with-everything.json --trainings 10 --cores 8
```

Then publish (20 minutes) and judge (2 hours, it plays the test weeks, once):

```sh
git switch -c dbf-1105-small-factory
uv run bikefactory publish --factory data/factory-with-everything.json --cores 8
git add data
git commit -m "chore: Publish the middle ones of the small factory [DBF-1105]"
caffeinate -i uv run bikefactory judge --factory data/factory-with-everything.json --cores 8
git add results
git commit -m "chore: Judge the small factory [DBF-1105]"
```

Bring the results home:

```sh
git push -u origin dbf-1105-small-factory
gh pr create --base main --title "[DBF-1105] feat: The big training of the small factory" --body "Its results."
```

Once it is merged, `git pull` in the project folder has them: the published files in `data/`, ending in
`-factory-with-everything.json`, the report `results/final-comparison-factory-with-everything.md` and `results/runs.tsv`.

## 2. The mega factory, later

Only after its facts are made faster, and after the small factory's results are merged. Its hours are measured again
before it starts. In the project folder:

```sh
git checkout main && git pull
git worktree add --detach ../bike-factory-mega main
cd ../bike-factory-mega
make setup
caffeinate -i uv run bikefactory train all --factory data/mega-factory-with-everything.json --trainings 3 --cores 8
git switch -c dbf-1105-mega-factory
caffeinate -i uv run bikefactory publish --factory data/mega-factory-with-everything.json --cores 8
git add data
git commit -m "chore: Publish the middle ones of the mega factory [DBF-1105]"
caffeinate -i uv run bikefactory judge --factory data/mega-factory-with-everything.json --cores 8
git add results
git commit -m "chore: Judge the mega factory [DBF-1105]"
git push -u origin dbf-1105-mega-factory
gh pr create --base main --title "[DBF-1105] feat: The big training of the mega factory" --body "Its results."
```

## While it runs

- **How far is it?** The last line in the terminal: which part of how many, the generation, and the time left.
- **Stop:** Ctrl+C. **Go on:** `cd` into its folder and give the same command. Only the generation that was being played
  is lost. The same after a switched-off Mac or a full disk. A closed lid only pauses it.
- `--cores 8` takes the whole Mac. Without it, half: you can keep working, and it takes about half as long again. It can
  change at any start: the results are the same.
- `publish` and `judge` can't be stopped halfway: they would start again from the beginning. Only time is lost.

## Removing a training folder

The trainings themselves stay in its `trainings/`, which git does not keep. Save them first, in the project folder (here
for the small factory):

```sh
mkdir -p trainings && cp -R ../bike-factory-small/trainings/. trainings/
git worktree remove ../bike-factory-small     # deletes the folder, with everything that git does not keep
```

## A rehearsal first, if you like

In a training folder, before the real one. A try writes nothing in `data/` or `results/final-*`, judges on 20 runs
instead of 900, and never plays a test week. About 10 minutes in the small factory (an hour and a half in the mega one):

```sh
uv run bikefactory train all --factory data/factory-with-everything.json --generations 1 --trainings 2
uv run bikefactory publish   --factory data/factory-with-everything.json --generations 1
uv run bikefactory judge     --factory data/factory-with-everything.json --generations 1
rm -r trainings/try-1-factory-with-everything     # throw it away
```

The report is in that folder, `final-comparison.md`.
