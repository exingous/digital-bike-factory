# The big training: the commands to copy

It runs once, for days (kb/04-decisions.md, D-032 and D-037). Nothing of the website changes. How it works is in
[data-format.md](data-format.md#the-big-training-and-the-final-comparison).

**It runs in a folder of its own**, `bike-factory-training`, fixed at one commit. Your project folder goes on as usual:
pull, merge and work on the pages there as much as you like. Nobody pulls or switches in the training folder.

## How long it takes

On the M3 with 8 cores, with nothing else running. Worked out from short runs, so a third more or less would not surprise.

| | small factory, 10 and 10 | mega factory, 3 and 3 |
|---|---|---|
| `train all`, `--cores 8` | about 1 day | about 5 days |
| `train all`, on 4 cores | about 1.5 days | about 7 days |
| `publish`, `--cores 8` | 20 minutes | 2 hours |
| `judge`, `--cores 8` | 2 hours | 11 hours |

The mega factory takes so long because one of its weeks costs about 18 times as much as one of the small factory: at
every choice the network looks at every job that could start, and there are many more.

## Before the start: the training folder

In the project folder, once:

```sh
git checkout main && git pull
git worktree add --detach ../bike-factory-training main     # the folder of its own, at today's commit
cd ../bike-factory-training
make setup                                                  # its own Python and Rust, some minutes
git status                                                  # it should end with: nothing to commit, working tree clean
```

**All that follows is typed in `bike-factory-training`.** Plug the Mac in and leave the lid open. 3 GB free on the disk
is plenty.

## Train: the small factory, then the mega factory

```sh
caffeinate -i uv run bikefactory train all --factory data/factory-with-everything.json --trainings 10 --cores 8
caffeinate -i uv run bikefactory train all --factory data/mega-factory-with-everything.json --trainings 3 --cores 8
```

`--cores 8` takes the whole Mac. Leave it out to take half and keep working, about half as long again. It can change
at any start: the results are the same. `caffeinate -i` keeps the Mac awake while it runs.

- **How far is it?** The last line in the terminal: which part of how many, the generation, and the time left for this
  factory.
- **Stop:** Ctrl+C. **Go on:** the same command. Only the generation that was being played is lost. The same after a
  switched-off Mac or a full disk. A closed lid only pauses it. In the mega factory the first line comes after some
  minutes.
- One at a time: a second `train all` in the same folder is refused.

## Publish and judge: after each factory

The mega factory can train before the small one is judged. Still in `bike-factory-training`, for the small factory:

```sh
git switch -c dbf-1105-big-training            # only the first time: a branch for the results
uv run bikefactory publish --factory data/factory-with-everything.json --cores 8
git add data/*-factory-with-everything.json
git commit -m "chore: Publish the middle ones of the small factory [DBF-1105]"
caffeinate -i uv run bikefactory judge --factory data/factory-with-everything.json --cores 8   # the test weeks, once
git add results
git commit -m "chore: Judge the small factory [DBF-1105]"
```

And the same for the mega factory:

```sh
caffeinate -i uv run bikefactory publish --factory data/mega-factory-with-everything.json --cores 8
git add data/*-mega-factory-with-everything.json
git commit -m "chore: Publish the middle ones of the mega factory [DBF-1105]"
caffeinate -i uv run bikefactory judge --factory data/mega-factory-with-everything.json --cores 8    # overnight
git add results
git commit -m "chore: Judge the mega factory [DBF-1105]"
```

`publish` and `judge` can't be stopped halfway: they would start again from the beginning. Nothing is written before
the end, so that costs only time.

## Bring the results home

```sh
git push -u origin dbf-1105-big-training       # still in bike-factory-training
gh pr create --base main --title "[DBF-1105] feat: The big training" --body "Results of the big training."
```

The branch is also in your project folder already: the two folders share one repository. It holds

- `data/network-…`, `data/network-training-…` and `data/genetic-algorithm-…`, each ending in the name of its factory:
  the published ones;
- `results/final-comparison-factory-with-everything.md` and `results/final-comparison-mega-factory-with-everything.md`:
  the two reports;
- `results/runs.tsv`: every score.

Once it is merged, `git pull` in the project folder brings them there. Showing the new networks on the website is the
next step, for an agent.

All the trainings themselves stay in `bike-factory-training/trainings/`, which git does not keep. To remove that folder,
save them first, in the project folder:

```sh
mkdir -p trainings && cp -R ../bike-factory-training/trainings/. trainings/
git worktree remove ../bike-factory-training   # deletes the folder, with everything that git does not keep
```

## A rehearsal first, if you like

In `bike-factory-training`, before the real one. A try has its own folder, writes nothing in `data/` or
`results/final-*`, judges on 20 runs instead of 900, and never plays a test week. It takes about 10 minutes in the small
factory, and about an hour and a half in the mega factory:

```sh
uv run bikefactory train all --factory data/factory-with-everything.json --generations 1 --trainings 2
uv run bikefactory publish   --factory data/factory-with-everything.json --generations 1
uv run bikefactory judge     --factory data/factory-with-everything.json --generations 1
rm -r trainings/try-1-factory-with-everything    # throw it away
```

The report is in that folder, `final-comparison.md`. With `mega-factory-with-everything` in all four lines, the mega
factory.
