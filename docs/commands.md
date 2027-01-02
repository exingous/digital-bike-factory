# Everything the terminal can do

Install first: see [README](../README.md#run-it-yourself). `uv run bikefactory --help` lists every command.

## Look at a factory

```sh
uv run bikefactory show factory
uv run bikefactory show floor                                 # the map: where every machine stands
uv run bikefactory show money                                 # what everything brings and costs
uv run bikefactory show machines                              # what more machines would cost: examples, or your own prices
uv run bikefactory show day data/days/sample-day.json --factory data/tiny-factory.json
```

## Run it

The newest factory, with stock, reputation and seasons, is `data/factory-with-everything.json`. Without `--factory` the
commands take `data/factory.json`, the simpler one from before.

```sh
uv run bikefactory run --week 3 --rule network --factory data/factory-with-everything.json   # 3 made-up weeks of orders
uv run bikefactory money --week 3 --rule expert --factory data/factory-with-everything.json  # what those weeks earned
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json            # a day from a file
uv run bikefactory run data/days/sample-day.json --factory data/tiny-factory.json --order O1 # one order
uv run bikefactory run --week 3 --days 20 --factory data/factory-with-machines-to-buy.json \
  --change "day 6: buy Gear bench for row 4, column 8"        # a month, with a machine more from day 16 on
uv run bikefactory run --factory my-factory.json --week 1 --rule expert    # one that you made on the website
uv run bikefactory run --weeks 52 --orders "day 1: 100, day 260: 150"      # a year, orders until the last day
uv run bikefactory money --weeks 156 --rule expert --factory data/factory-with-everything.json   # three years
uv run bikefactory money --weeks 156 --rule expert --factory data/factory-with-everything.json --show-week 40
```

A run of `--weeks` (up to 156) is over on its last day, whatever is left. `--orders` gives the bikes of a
usual day, with straight lines between the points; the seasons go through the year on top. Nobody who
chooses knows when it ends. What is left counts for the material in it.

A run of more than 13 weeks is summed up by quarter. Its events are not kept, three years have millions of them:
`--show-week N` plays week N again from its Monday, which gives the same, and says what happened day by day.
`--order` and `--save` are for runs of up to 13 weeks.

With `--factory data/factory-with-surprises.json` the world also changes without a word in a long run:
demand jumps for good, a part gets dearer or cheaper, wages rise, one customer orders days of work at
once. Nobody is told before; `run` and `money` list afterwards what happened and when. Material is paid at
the price of the day, and what is left at the end counts at the price of the last day.

## Open one in an empty hall

```sh
uv run bikefactory open --size 78x36 --money 900000 --orders 100                        # what it opens, and its first 3 weeks
uv run bikefactory open --size 78x36 --money 900000 --orders 100 --save my-factory.json # keep it, to play it or see it on the page
```

Give the size of the hall in metres, the money, and the bikes a day. The command reckons how many machines and people
they need, and places everything. A bike, its price and its breakdowns are those of `data/factory-with-machines-to-buy.json`
(`--factory` takes another one). How it goes:

- The hall is cut into squares of 6 m. Steps stand in the order of the work, to and fro between aisles, each one's waiting
  area before its machines. Carts reach all of them.
- The machines are paid at the price of the market and are there on the first day. What is left stays to invest. It
  must also pay 4 weeks of wages.
- A day costs rent by the size of the hall, wear of the machines, and insurance and office by the orders.
- Each person knows the step that they are taken for and 2 others, and works at the usual speed.
- A hall too small or money too short is refused, with how many machines fit or how much is missing.

## Let a director buy and hire

```sh
uv run bikefactory run --weeks 52 --director rule    # a sensible rule by hand
uv run bikefactory run --weeks 52 --director try     # every answer is tried in made-up futures first
uv run bikefactory run --weeks 12 --director rule --try --show-week 1   # the rule's ideas, tried: what each would earn
uv run bikefactory run --weeks 52 --director rule --size 96x54 --money 1500000 --orders 100  # from an empty hall
```

Before the opening and every Monday the director is asked, about each step and shift: one chunk more, one less, or
nothing, until it says nothing. A chunk is about 5% of what is there, so one machine or person in a small factory.
Without `--factory` the run takes `data/factory-with-director.json`, and the floor follows the expert rule. The command
says each week what was bought or hired, why and for how much, and what the same run earns a week without a director.
The director can't move machines yet.

Trying: the quick factory begins from this Monday (the bikes that wait or are late, the reputation, the people and
machines that are there or on their way) and plays 52 weeks ahead, with each idea and with nothing, in the same 8
made-up futures. An idea is taken only if it earns clearly more than nothing there. `--try` does this with the best few
(at most 5) ideas of another director. `--show-week N` lists the ideas of that Monday.

Nobody is hired and let go week after week in `data/factory-with-director.json`: whoever has let somebody go hires nobody
for 26 weeks, and the other way round; 10 or more let go within 8 weeks are each paid 8 weeks of wages; the director is
asked about people every 4 weeks. A boss's sentences that break this are refused, with the first day on which it works.

## Ask what would happen

```sh
uv run bikefactory advice                                     # which machine to buy first, and when it is paid back (2 minutes)
uv run bikefactory whatif --change "3 of 5 welding machines down for 4 hours"   # what a bad day costs
uv run bikefactory without Noah                               # if somebody is gone: what it costs, who takes over, whom to teach
```

## Compare and train

```sh
uv run bikefactory compare --weeks 50                         # six ways to choose, side by side
uv run bikefactory show genetic                               # what the genetic algorithm learned, in several minutes
uv run bikefactory tune                                       # tunes the expert rule again, in 10 minutes
uv run bikefactory train network                              # one network learns, from nothing
uv run bikefactory train genetic                              # evolves one genetic algorithm
uv run bikefactory train all                                  # the one big training, a day: big-training.md
```

Only `compare --pool test` and `judge` play the test weeks, and they add lines to `results/runs.tsv`.

`make studio` opens a training room on your own computer: start a network from nothing or train a saved one further, and
watch the newest one run the factory, badly at first, then better and better. Afterwards `uv run bikefactory studio` is enough.

## For developers

```sh
make check          # lint, types and tests
make website-files  # after a change of the network, the factory or the rules: writes the files of the website again
make bench          # how long a run takes to make up and to play
make rust-page      # the first piece of Rust in a browser; Ctrl+C stops it
```
