# The big training: the commands to copy

It runs once, for days (kb/04-decisions.md, D-032 and D-037). Type them in a terminal, in the folder of the project.
Nothing of the website changes. How it works is in [data-format.md](data-format.md#the-big-training-and-the-final-comparison).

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

## Before the start

```sh
git checkout main && git pull
make setup
git status                      # it should say: nothing to commit, working tree clean
```

Plug the Mac in and leave the lid open. 2 GB free on the disk is plenty. Until the results are committed, don't
`git pull`, switch branches or run `make setup` in this folder.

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

The mega factory can train before the small one is judged. Then, for the small factory:

```sh
git checkout -b dbf-1105-big-training          # only the first time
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

The reports are `results/final-comparison-factory-with-everything.md` and
`results/final-comparison-mega-factory-with-everything.md`. Then push the branch: showing the new networks on the
website is the next step, for an agent.

## A rehearsal first, if you like

A try has its own folder, writes nothing in `data/` or `results/final-*`, judges on 20 runs instead of 900, and never
plays a test week. It takes a few minutes in the small factory, and about an hour and a half in the mega factory:

```sh
uv run bikefactory train all --factory data/factory-with-everything.json --generations 1 --trainings 2
uv run bikefactory publish   --factory data/factory-with-everything.json --generations 1
uv run bikefactory judge     --factory data/factory-with-everything.json --generations 1
rm -r trainings/try-1-factory-with-everything    # throw it away
```

The report is in that folder, `final-comparison.md`. With `mega-factory-with-everything` in all four lines, the mega
factory.
