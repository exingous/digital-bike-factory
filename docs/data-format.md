# Data format

Two kinds of JSON input files, UTF-8. Unknown fields and repeated keys are rejected.

**Names** (shifts, steps, machine ids, models, people, breakdown sizes, day and order ids, colours, and
`source`) must not be blank or hold a lone surrogate such as `"\ud800"`. They are normalised to Unicode NFC
on load, so the two ways of writing "é" are one name; two names that become equal this way
are duplicates.

| File | Schema | Loader |
|---|---|---|
| [`data/factory.json`](../data/factory.json), [`data/tiny-factory.json`](../data/tiny-factory.json) | [`schemas/factory.schema.json`](../schemas/factory.schema.json) | `load_factory` |
| [`data/days/*.json`](../data/days/sample-day.json) | [`schemas/day.schema.json`](../schemas/day.schema.json) | `load_day` (needs the factory) |

The schemas are generated from the pydantic models
([D-008](../kb/04-decisions.md)), and the limits in the one of the factory from the
[Rust code that refuses what is beyond them](#who-checks-a-factory). Do not edit them by hand:

```sh
uv run bikefactory schema          # write them
uv run bikefactory schema --check  # exit 1 and name the file if one is stale
```

Run both from the repository root: without a `schemas/` folder they exit 2.

## Factory file

`data/factory.json` is the large factory, used unless `--factory` says otherwise.
`data/tiny-factory.json` is small enough to check by hand; `sample-day.json` is a day of
that one. `data/factory-with-stock.json` is the large factory with [material that is used up](#material-and-the-warehouse),
`data/factory-with-kinds-of-parts.json` the one where [each model takes its own parts](#parts-that-come-in-kinds),
`data/factory-with-slow-wishes.json` the one where [what customers want moves slowly](#wishes-that-move-slowly),
`data/factory-with-reputation.json` the one where [late orders cost reputation](#reputation), and
`data/factory-with-waiting.json` the one where people may [wait on purpose](#waiting-on-purpose), and
`data/factory-with-learned-speeds.json` the one where [nobody knows how fast people are](#learned-speeds).
`data/factory-with-ill-people.json` is the one where [people are ill now and then](#ill-people), and in
`data/factory-with-lessons.json` they can also [teach each other](#lessons). In `data/factory-with-bikes-beside.json`
somebody says each morning whether [bikes may wait beside their machine](#bikes-beside-their-machine). `data/factory-with-seasons.json`
and `data/mega-factory-with-seasons.json` are the two where [orders go up and down](#orders-that-go-up-and-down), and machines are on offer. `data/factory-with-machines-to-buy.json` and
`data/mega-factory-with-machines-to-buy.json` say which [machines can be bought and sold](#machines-to-buy).
[`data/mega-factory.json`](#the-mega-factory) is another factory: 5 times the bikes, with large machines.

**All rules at once.** `data/factory-with-everything.json` and `data/mega-factory-with-everything.json` switch every
rule on: this is the one switch for the simulator, `train`, `tune`, `compare`, "My factory" on the website and
`bikefactory studio`. Their conversions have one family only: decals tables, gear benches and assembly benches.
Nothing published uses them yet.

```sh
uv run bikefactory money --week 1 --pool tuning --rule expert --factory data/factory-with-everything.json
```

`"same_as": "factory.json"` makes a file that only says what differs: everything else is taken from that other file, in the
same folder, and that one can name another. It can also be a list of files: they count in this order, each one once and after
the files that it builds on itself. So in `"same_as": ["factory-with-everything.json", "mega-factory-with-seasons.json"]`
the mega factory goes over the small one, and `factory.json` counts once, first. Each field that is written replaces the whole
field of the other file. The schema doesn't know `same_as`.

```sh
uv run bikefactory show factory
uv run bikefactory show factory --factory data/tiny-factory.json --minutes
uv run bikefactory show floor
uv run bikefactory show money
uv run bikefactory show day data/days/sample-day.json --factory data/tiny-factory.json
```

| Field | Type and unit | Example |
|---|---|---|
| `shifts.<shift>.start`, `.end` | `"HH:MM"`, 24-hour clock; midnight at closing is `"24:00"` | `"16:00"`, `"24:00"` |
| `bikes_per_day` | integer, > 0: a made-up week brings 5 times as many bikes, on average with `orders_vary` | `250` |
| `new_orders` | optional: what [made-up weeks](#made-up-weeks) look like; without it none can be made | see below |
| `new_orders.orders_by_size.<bikes>` | how many of 100 orders are for so many bikes; together 100 | `{"1": 30, "2": 18, ...}` |
| `new_orders.percent_on_monday_morning` | how many of 100 orders of a week wait when the factory opens on Monday; the others arrive at any minute of the 5 days, until `last_arrival` | `70` |
| `new_orders.last_arrival` | `"HH:MM"`; no order arrives later in the day | `"22:00"` |
| `new_orders.colours` | paint colours, each as likely | `["red", "blue", ...]` |
| `new_orders.rush_percent` | how many orders are rush orders, on average, 0 to 100 | `10` |
| `new_orders.due_after_working_days.calm`, `.normal`, `.hard`, `.rush` | an order is due so many working days after it came, from `shortest` to `longest`, each moment as likely | `{"shortest": 10, "longest": 15}` |
| `orders_vary` | optional: how much [the orders go up and down](#orders-that-go-up-and-down), see there | |
| `seasonal_people` | optional: who only works [in the weeks when they are asked for](#seasonal-people), see there | |
| `learned_speeds` | optional: nobody knows how fast people are, it is [learned from their finished jobs](#learned-speeds), see there | |
| `illness` | optional: everybody is [ill now and then](#ill-people), see there | |
| `lessons` | optional: people can [teach each other a step](#lessons), see there | |
| `conversions` | optional: which machines a mechanic can [turn into which](#converting-a-machine), see there | |
| `express_parts` | optional: when a van can [bring a part sooner](#an-express-part), see there | |
| `mechanic_stays` | optional: when a mechanic [stays to end a repair](#a-mechanic-who-stays), see there | |
| `mechanic_called_in` | optional: when the mechanic who is at home can be [called in for a repair](#a-mechanic-who-is-called-in), see there | |
| `people_may_wait` | `true`: whoever is free may [wait on purpose](#waiting-on-purpose), although a job or a repair could start. Left out: `false` | `false` |
| `bikes_may_wait_beside` | `true`: each morning somebody says whether a finished bike may [wait beside its machine](#bikes-beside-their-machine) when the next area is full. Needs `carts`. Left out: `false` | `false` |
| `step_time_variation_percent` | typical gap between a real step time and its average, 0 to 100 | `20` |
| `paint_change.step` | the step where changing colour takes time | `"Paint"` |
| `paint_change.minutes` | whole minutes, 0 or more | `8` |
| `steps` | step names in production order | `["Cut", "Bend", ...]` |
| `waiting_places_per_machine.<step>` | optional: how many bikes can wait before the step, for each of its machines, integer, > 0; a step left out has no limit ([below](#room-between-the-steps)) | `{"Weld": 2, ...}` |
| `machines[].id` | machine name, unique | `"cut-1"` |
| `machines[].step` | the step it performs; a step may have several machines | `"Cut"` |
| `machines[].also`, `.in_one_go`, `.bikes`, `.people`, `.minutes`, `.colour_change_minutes` | optional: a [large machine](#large-machines) | see there |
| `machines_to_buy[]`, `money_to_invest`, `planned_changes[]` | optional, and only with `money`: which [machines can be bought and sold](#machines-to-buy), see there | |
| `map` | optional: where everything stands ([below](#the-map)) | see below |
| `map.metres_per_square`, `map.metres_per_minute` | size of a square and pace of a cart, integers, 1 to 1000 | `6`, `60` |
| `map.signs.<letter>` | the step that the letter stands for in the drawing; each step has one, A to Z | `{"C": "Cut", ...}` |
| `map.squares` | the drawing, one text per row | see below |
| `carts.number` | optional, and only with a map: how many [carts](#the-carts) carry the bikes, integer, > 0 | `4` |
| `models.<model>.minutes.<step>` | base time for one bike, whole minutes, > 0; a step left out is skipped | `{"Cut": 5, "Weld": 8, ...}` |
| `workers.<worker>.shift` | the shift they work in | `"Morning"` |
| `workers.<worker>.speed.<step>` | speed factor, > 0 (1.2 = 20% faster); a step left out is one they cannot do | `{"Cut": 1.3, ...}` |
| `mechanics.<mechanic>.shift` | the shift they work in; mechanics are not counted as workers | `"Evening"` |
| `breakdowns.<size>.average_per_day` | for the whole factory, 0 or more; 0.2 = one every 5 days | `0.2` |
| `breakdowns.<size>.hands_on_minutes` | `shortest` and `longest` time the mechanic works on the machine, whole minutes | `{"shortest": 30, "longest": 60}` |
| `breakdowns.<size>.wait_for_part_hours` | optional: `shortest` and `longest` wait for a part, whole clock hours (nights included), on top of the hands-on time; the mechanic is free meanwhile | `{"shortest": 22, "longest": 70}` |
| `score.rush_order_counts` | points of a rush order, integer, > 0; any other order counts 1 | `3` |
| `score.late_order_wins` | the most a late order can win, as a share of its points, 0 to 1 | `0.5` |
| `score.hours_late_to_win_nothing` | integer, > 0; that share melts away evenly until then | `8` |
| `money` | optional: what everything [brings and costs](#the-money); without it the factory plays the same | see below |
| `stock` | optional, and only with `money`: [material that has to be bought](#material-and-the-warehouse); without it all material is always there | see there |
| `reputation` | optional, and only with `money`: [late orders bring fewer orders](#reputation); without it every order comes | see there |
| `where_from.<entry>` | optional, for the reader: where the numbers of an entry were found, or "invented". Changes nothing in a run, nor for whom a method was made | see [the mega factory](#the-mega-factory) |

A large breakdown lasts 1 to 3 days in total: 22 to 70 hours of waiting plus 2 hours of work.
The wait runs on the clock, also while the factory is closed: 70 hours from Monday 10:00 end on
Thursday at 08:00. Only the hands-on work stops for the night.
`"breakdowns": {}` means that machines never break; only then can `mechanics` be empty too.

[How a run is scored](#how-a-run-is-scored) says how the `score` numbers are used.

## The money

`bikefactory show money` prints it all ([D-045](../kb/04-decisions.md)). Every number is invented, and
`where_from` says so for each entry; a number that was found somewhere gets its source there. Amounts have at
most two decimals and stay below 1,000,000. Percents are whole numbers from 0 to 100. A missing entry is an
error, and so is a price for a model that the factory does not build.

| Field of `money` | Meaning | Example |
|---|---|---|
| `currency` | the sign before each amount | `"$"` |
| `bikes.<model>.price`, `.materials` | what a finished bike brings, and what is used as soon as work on it begins; each model needs both | `{"price": 600, "materials": 450}` |
| `rush_order_pays_percent_more` | on top of the price | `15` |
| `late_order_costs_percent.each_day`, `.at_most` | percent of what the customer pays, for each working day late; one that has begun counts whole; an order that is never finished costs the most | `{"each_day": 5, "at_most": 50}` |
| `paint_for_a_colour_change` | the paint that is thrown away; 0 if `paint_change.minutes` is 0 | `30` |
| `energy_for_a_machine_hour` | of a machine at work | `4.80` |
| `repair_parts.<size>` | for each size of breakdown; `{}` without breakdowns | `{"small": 100, ...}` |
| `conversion_of_a_machine` | paid when a mechanic begins to turn a machine into one for another step | `400` |
| `express_part` | on top of the repair parts, if [a van brings the part](#an-express-part) | `1500` |
| `hour_of_work_after_the_shift` | for a worker who ends a job after the shift, on top of the wages | `45` |
| `hour_of_a_mechanic_who_stays` | for a mechanic who [ends a repair after the shift](#a-mechanic-who-stays), on top of the wages | `54` |
| `hour_of_a_mechanic_called_in` | for a mechanic who [comes from home for a repair](#a-mechanic-who-is-called-in), on top of the wages | `54` |
| `wages_an_hour.worker`, `.mechanic` | paid for the hours of their shift, busy or not | `{"worker": 30, "mechanic": 36}` |
| `each_day.rent`, `.wear_of_the_machines`, `.insurance_and_office` | paid every day | `3000`, `3800`, `6000` |
| `where_from.<entry>` | text: "invented", or where the number was found; one for each entry above except `currency` | `"invented"` |

## Who takes which choice

Whoever runs the factory takes each of these choices ([D-052](../kb/04-decisions.md)). `bikefactory run --rule network`
lists them for a run: how often it was asked, how often there was nothing to choose, and who answered the rest.

| Choice | Asked | Times a run | A no means |
|---|---|---|---|
| Which bike, worker and machine next? | when a job can start | 31,600 | whoever is free [waits](#waiting-on-purpose), where that is switched on |
| Which broken machine to repair next? | when a mechanic is free and a part is there | 92 | the mechanics wait, where that is switched on |
| [Convert a machine, and which one?](#converting-a-machine) | when one can be converted | 330 | all machines stay as they are |
| [Pay for a van that brings the part?](#an-express-part) | when a van would be sooner | 105 | the machine waits for the usual part |
| [Call in the mechanic who is at home?](#a-mechanic-who-is-called-in) | when a mechanic at home may come | 73 | the machine waits for the mechanics on shift |
| [Pay the mechanic to stay and finish?](#a-mechanic-who-stays) | when a shift ends in the middle of a repair | 12 | the next mechanic does the rest |
| [Who else comes to a large machine?](#large-machines) | when a job needs more people, once for each | none in this factory | it can't say no: the job has begun |
| [Which bike goes in too, or start?](#large-machines) | while there is room in the machine and a bike that fits | none in this factory | the machine starts with room left |
| [How many seasonal people come?](#seasonal-people) | on Monday morning, for each shift and the week after | none in this factory | it is a number, from 0 to all of them |
| [Who learns along with this job?](#lessons) | right after a job was chosen, if somebody is free who could | none in this factory | nobody learns along |
| [May finished bikes wait beside their machine today?](#bikes-beside-their-machine) | every morning, before the first job | 15 | a bike without a place stays on its machine |

(The expert rule in 20 tuning runs, with everything allowed. In `data/factory.json` the last four are switched off, and the
game doesn't ask them. Nobody may wait there either. For 1 job in 11 and 9 repairs in 10 only one was possible, so there was nothing to choose.)

**No rule answers for a network or a genetic algorithm.** Where it never learned something it converts
nothing and pays for nothing. `run` and the website say so. Only the expert rule judges what is wise, with rules made
by people: see [the rules](#the-rules).

**What the game decides itself** is only what is possible and what it costs:

- What is possible: the shifts, who can work at which step, the waiting places, the families of machines, 4 hours at
  most for a mechanic who stays, and 11 hours of rest. What has begun goes on until it is done, the shift of its mechanic ends or
  the machine breaks.
- What it costs: [the prices](#the-money), also the 4 hours that a mechanic from home is paid at least.
- Of options that are the same for whoever chooses, only the first is offered: two free machines of one step with the
  same last colour, two free mechanics who go home at the same time, or two bikes that are the same (model,
  colour, arrival, deadline, rush) and wait for the same step, like those of one order. A bike whose job was stopped is only the same as another one
  with as many minutes left of the same worker's job. How long the jobs will really take can differ, and nobody is told. The network
  compares each job with the average of all of them, and there each of the equal bikes counts.
- When more than one mechanic could come from home, the one who is there first is offered. In this factory there is
  never more than one.
- **How long a no counts.** A mechanic who doesn't stay goes home. For vans, calls and
  conversions it counts until something changes for the mechanics (one comes, goes or is done, or a part arrives) or a
  machine breaks. Then the game asks again. It asks again earlier in two cases:
  - about vans and calls, in the same minute, as soon as a mechanic is sent to a repair or a conversion, or help is paid for: the
    other machines may have to wait longer now;
  - about conversions, when one is possible that was not offered before.

  A no to the jobs or the repairs only counts until [anything changes](#waiting-on-purpose).

Two things are still decided by a rule of the game:

- **The carts** choose which bike they fetch, and who gets a free place: see [room between the steps](#room-between-the-steps).
  Measured, a choice there was worth nothing ([D-075](../kb/04-decisions.md)).
- **The published network and genetic algorithm** only get to choose among a few conversions, because that is all they
  learned ([below](#converting-a-machine)). It ends when they learn again (E11-S05).

## Converting a machine

A mechanic can turn a machine into one for another step, for example a table for decals into a test bench while
a test bench waits two days for its part ([D-048](../kb/04-decisions.md)).

| Field of `conversions` | Meaning | Example |
|---|---|---|
| `allowed` | `false` switches it all off, and then a run is the same as without this entry | `true` |
| `families` | lists of steps whose machines can become each other. A step is in one family at most, and never the step where the colour changes | `[["Cut", "Bend", "Sand"], ...]` |
| `minutes` | of the mechanic, who does it in one go. The machine stands still, whole minutes, > 0 | `60` |
| `missed_after_hours` | says nothing about what is possible. The [expert rule](#the-rules) misses a broken machine that stays broken for so many opening hours or more, > 0 | `12` |

- **What is offered**: every conversion that is possible. Each free machine of a family can become one for each other step
  of it, also the last one that its step has, but not a [large machine](#large-machines). The mechanic must be free, and done before the shift ends. Two machines
  that are for the same step and were made for the same one are the same choice, so only the first is offered.
- **When**: before the repairs and the jobs, as soon as one is possible, also while a repair waits. After a yes the others are asked again at once. A no
  counts until something changes for the mechanics (one comes, goes, is done, or a part arrives) or a machine breaks. Until
  then only a conversion that was not offered before is a new question, for example because its machine is free now. A no
  is not in the log.
- **The published network and genetic algorithm** learned when a conversion was only offered to a step that misses a
  machine: one, of the step that is the least busy without it, and none while a repair waits. Among all the others they would choose
  badly: they have never met them. So [`rust/src/published.rs`](../rust/src/published.rs) still shows them only those. It
  recognises them by what they learned from: 10 facts about a conversion, not today's 12. Nothing trained from now on has 10. They also play without the fact about the
  colours on their way to Paint, which is newer than they are.
  The file goes when they learn again (E11-S05).
- **From the first minute** the machine counts for its new step, though it can work only at the end. It stays at its
  square, and the waiting places stay as they are: each step keeps its own. It stays converted, also after the broken
  machine works again, until somebody turns it back. That is a conversion like any other.
- **If it breaks** meanwhile, the conversion is lost: the machine is again one for its old step, broken like any
  other, and the money stays paid.

Who converts what: see [the rules](#the-rules). `bikefactory run` lists every conversion, with the machine, both
steps, when it began and how it ended. In its table of the steps, a converted machine counts for the step that it was
at, minute by minute, and for none while the mechanic worked on it.

## An express part

When a machine breaks for long, its usual part comes in one to three days. For more money a van brings one the same day or
in the night, so that a broken paint booth does not ruin a week ([D-051](../kb/04-decisions.md)).

| Field of `express_parts` | Meaning | Example |
|---|---|---|
| `allowed` | `false` switches it all off, and then a run is the same as without this entry | `true` |
| `there_after_hours` | from the order until the van is there, day and night, whole hours, > 0 | `6` |

- **When**: for each machine that waits for a part, if the van is there sooner. When the machine breaks, before any other
  choice of that minute, and after a no again each time that something changes for the mechanics or another machine
  breaks. Also in the same minute, as soon as a mechanic is sent to a repair or a conversion, or help is paid for: the others
  may have to wait longer now. Several machines are asked about one after the other, in the order of the factory file. Also where a yes would be a waste: that is
  not for the game to say.
- **Money**: `money.express_part`, paid when it is ordered, on top of the usual price of the part. It stays paid.
- **At night** the van comes all the same. The repair begins when a mechanic is there, as with the usual part.

Who pays: see [the rules](#the-rules). `bikefactory run` lists every van that was ordered, with the machine, and when the van and
the usual part are there.

## A mechanic who stays

The shift of a mechanic ends in the middle of a repair. For more money the mechanic stays until it is done. Else a machine
can wait all night for 20 minutes of work ([D-051](../kb/04-decisions.md)).

| Field of `mechanic_stays` | Meaning | Example |
|---|---|---|
| `allowed` | `false` switches it off, and then a run is the same as without this entry | `true` |
| `at_most_hours` | if more is missing, the mechanic has to go home, whole hours, > 0 | `4` |

- **When**: in the minute when the shift ends, before anything else that this minute brings, for each repair in hand. If not, the
  mechanic goes home, and the next one goes on with the minutes left.
- **Only this one repair**: then the mechanic goes home.
- **Never into the next shift**: the repair must be done when the mechanic's own next shift begins, and where mechanics can be
  [called in](#a-mechanic-who-is-called-in), the hours of rest must fit in between.
- **Not after the last closing** of a run: nobody would use the machine any more.
- **Money**: `money.hour_of_a_mechanic_who_stays` for each minute after the shift, on top of the wages. It is not
  `hour_of_work_after_the_shift`, which is for workers.

Who pays: see [the rules](#the-rules). `bikefactory run` lists who stayed, at which machine, for how long, when it was repaired and what that cost.

## A mechanic who is called in

A machine has broken, no part is missing, and the mechanic on shift has other repairs to do first. For more money the
other one comes from home, does this one repair and goes home again ([D-051](../kb/04-decisions.md)).

| Field of `mechanic_called_in` | Meaning | Example |
|---|---|---|
| `allowed` | `false` switches it all off, and then a run is the same as without this entry | `true` |
| `there_after_minutes` | from the call until the mechanic is there, whole minutes, > 0 | `60` |
| `paid_at_least_hours` | a shorter repair costs as much as one of so many hours, whole hours, > 0 | `4` |
| `hours_of_rest` | between two days of work of a mechanic, whole hours, 1 to 23 | `11` |

- **When**: for each machine that waits for a mechanic and not for a part, at the same moments as for an [express part](#an-express-part).
  So it is never both: one is for a part that is missing, the other for hands.
- **When our own one would come**: the simulator plays on what is known at that minute, by the rules of the floor. So it
  knows the repairs and conversions that go on, what waits, which part arrives when and who goes home. What breaks
  later nobody knows. And two things are **a guess about whoever runs the factory**, who chooses them: here the shortest repair
  goes first, as for the simple rules, and nobody stays after the shift or is called in later.
- **Who can come**: a mechanic who is not on shift, not at work and not called yet. Either after the own shift, or
  before it: then the mechanic comes when the hours of rest since the last work are over, and is done when the shift begins.
  In both cases the repair must be done when the factory closes, and the hours of rest must fit before the next day of work.
- **Once between two rests**: whoever has stayed or was called in does neither again before the next rest. So nobody
  works for more than 24 hours minus the rest, 13 in this factory. Where nobody can be called in, nothing is said about rest.
- **Then home**: the hours that are paid at least are a price, not a time to work.
- **Money**: `money.hour_of_a_mechanic_called_in` for each minute of the repair and at least for `paid_at_least_hours`, paid
  when somebody calls. In this factory that is $216 for a repair of up to 4 hours.

Who pays: see [the rules](#the-rules). `bikefactory run` lists every call, with who came, when, when our own one was expected, and
the price.

## Material and the warehouse

```sh
uv run bikefactory run --week 3 --factory data/factory-with-stock.json     # what ran out, and when
uv run bikefactory money --week 3 --factory data/factory-with-stock.json   # what it cost
uv run bikefactory show factory --factory data/factory-with-stock.json     # every material
```

With `stock`, tubes, paint, wheels and so on are bought, delivered and used up ([D-065](../kb/04-decisions.md)). Without it a
factory plays exactly as if this didn't exist. `data/factory.json` has none yet, because the published network never learned
to buy.

| Field of `stock` | Meaning | Example |
|---|---|---|
| `warehouse_m3` | so much fits in it | `240` |
| `express_costs_percent_more` | on top of the normal price | `30` |
| `materials.<material>.step` | a job at this step uses it up | `"Wheels"` |
| ... `.kind_of` | optional: the [part that it is one kind of](#parts-that-come-in-kinds) | `"Wheels"` |
| ... `.normal_days`, `.express_days` | working days until it is there, both > 0, and express is faster | `8`, `2` |
| ... `.m3_for_a_bike` | the place it takes, for the average bike that needs it | `0.07` |
| ... `.share_of_the_price` | how the `materials` price of a bike in `money` is shared out. With 25 and 5, the first one costs 5 times as much. Only what the bike needs counts, so its materials cost together what they cost without stock | `25` |
| ... `.buy_for_days` | the simple rule below buys up to so many usual days | `8` |
| ... `.only_for` | optional: the models that need it. Without it, all that have the step | `["E-City", "E-Mountain"]` |
| ... `.one_for_each_colour` | optional: each colour of `new_orders` is a material of its own, as paint is | `true` |
| `where_from.<entry>` | "invented", or where the number was found, as for `money` | |

- **A job starts only if its material is there**, and uses it up then. The rest of a job that a breakdown stopped needs nothing
  more. A bike without its material is not among the options, and the log says from when on it waits for what.
- **Buying** happens each morning when the factory opens. Bought on the morning of day 1 with 8 days, it is there on the
  morning of day 9, before anybody works. Every day of a run is a working day.
- **The warehouse** keeps the place free for what is on its way, so a delivery always fits. An amount that doesn't fit is cut
  to what does.
- **It is paid when it is bought.** What is left at the end of a run, there or on its way, counts with the normal price, also if
  it came by express. So a hurry always costs something. It belongs to no bike: the material of a bike costs the normal price.
- **Who buys**: whoever chooses the jobs. Each morning, when the deliveries are in, it is asked about one material after the
  other: how much by express, and how much at the normal price? The one that covers the smallest share of what is used until a
  normal delivery is there comes first, so that the last room goes to it: paint for 2 of 3 days comes before wheels for 7 of 9.
  All of them know only the orders that have arrived, and what is there and on its way.
  - **The simple rule** buys for whoever has no answer: the simple rules, and an AI that never learned it, like the published
    ones. It fills up every material, with what is on its way, to `buy_for_days` usual days (`bikes_per_day`, with each model
    and colour as likely), and to more in a [busy season](#orders-that-go-up-and-down). If what is there, or comes in time, wouldn't last until an express delivery is there, it buys
    that by express first. A run begins with a warehouse that was filled up the same way. In `data/factory-with-stock.json`
    these days are plain, and nobody tuned them: the normal delivery time and one day more where that fits in the warehouse,
    so for paint, drivetrains and motors, and only the delivery time for the others.
  - **The expert rule** wants enough for the days until a delivery is there, and some to spare: more for a material that few
    bikes need, because its use goes up and down more. If all that doesn't fit, there is less of everything, by the same
    share. The same way by express, with fewer days to spare. `bikefactory compare` says how much that wins.
  - **The genetic algorithm and the network** [answer with a number for each of the two](#buying-material).
- **An amount** of a material in the log is what it costs at the normal price, in cents. A dear bike needs more of it than a
  cheap one, and more place.

### Parts that come in kinds

```sh
uv run bikefactory show factory --factory data/factory-with-kinds-of-parts.json     # which model takes what
uv run bikefactory run --week 3 --factory data/factory-with-kinds-of-parts.json     # what ran out
```

A Mountain bike needs wide wheels, and City wheels are of no use to it ([D-080](../kb/04-decisions.md)). In
`data/factory-with-kinds-of-parts.json` tubes, wheels, groupsets and saddles come in 13 kinds, so with 5 colours of paint and
the motors there are 19 materials and not 10. Each kind is a material like any other: it has its own delivery times and place,
is bought on its own, and its `only_for` says which models take it. `kind_of` says that several materials are kinds of one
part, for the terminal and the page. Each model that has the step takes exactly one of them: none or two are an error.

The materials of a bike still cost what `money` says. The warehouse holds more than in `factory-with-stock.json`, because
safety stock has to lie there for 13 things and not for 4, and some kinds take longer to come.

Its whole `stock` goes over the one of another file. To have it with all the other rules, write a file in `data/` with
`{"same_as": ["factory-with-everything.json", "factory-with-kinds-of-parts.json"]}`, in this order. The published network
and genetic algorithm play it, but never learned it.

## Reputation

```sh
uv run bikefactory run --week 3 --kind hard --rule quickest-first --factory data/factory-with-reputation.json     # each week
uv run bikefactory money --week 3 --kind hard --rule quickest-first --factory data/factory-with-reputation.json   # what it cost
```

With `reputation`, a customer who waited too long goes somewhere else next time ([D-066](../kb/04-decisions.md)). Without it a
factory plays exactly as if this didn't exist. `data/factory.json` has none yet, because the published network never learned
what being late does. `rust/src/reputation.rs` has the whole rule.

| Field of `reputation` | Meaning, in points from 0 to 100 | Example |
|---|---|---|
| `starts_at` | on the first Monday | `100` |
| `falls_if_all_are_late` | after a week with as many late bikes as a usual week brings (`bikes_per_day` x 5, here 1,250). Each late bike takes off the same part of it, here 25 / 1,250 = 0.02 points | `25` |
| `rises_if_none_is_late` | after a week without a late bike, at least 1 | `2` |
| `where_from.<entry>` | "invented", or where the number was found, as for `money` | |

- **Which orders come**: each order has a number from 0.01 to 100, drawn before the run with luck of its own. It comes if the
  reputation is at least that high, with all its bikes or with none. So every method meets the same orders, and with the same
  reputation the same ones come. What decides is the reputation of the week in which the order arrives.
- **When it changes**: every Monday morning, before anybody orders. What counts are the bikes that were due in the week before:
  late are those that are finished late, or not finished yet. A bike that is due later doesn't count yet, not even
  if everybody can see that it will be late. A week in which nothing was due counts as one without a late bike. How many were due
  makes no difference, only how many were late. The reputation never falls below 0.
- **An order that never came** is not late and not refused, and costs nothing by itself. It is left out of the score, the
  profit and all averages. It is only missing.
- **At the end of the run**: orders are due 2 to 3 weeks after they come, so most of the harm shows when the 3 weeks with orders are
  over. The run pays for that on its last day. From week 4 on, until the reputation is back at 100%, each week costs what
  its missing customers would have left: with 95%, 5 of 100 bikes of a usual week (`bikes_per_day` x 5).
- **What a bike leaves**: price less materials, on average over all models, because each is ordered as often as the others.
  That is $152.08 in this factory. The 15% more that a rush order pays are left out.

An example with the numbers above: 250 of the bikes that are due in week 3 are late, so the reputation falls by 250 x 0.02 = 5 points
to 95%. Week 4 would lose 62.5 bikes, which is $9,505, week 5 at 97% $5,703, and week 6 at 99% $1,901. Together
the run pays $17,109.

## Day file

```json
{
  "id": "sample-day",
  "source": "hand-written",
  "orders": [{ "id": "O1", "model": "City", "quantity": 2, "deadline": "14:00" }]
}
```

| Field | Type and unit | Required |
|---|---|---|
| `id` | name | yes |
| `seed` | integer, for generated days | `seed` or `source` |
| `source` | text, for days from elsewhere | `seed` or `source` |
| `orders` | the orders, kept in file order; `[]` for a day without new ones | yes |
| `orders[].id` | name, unique in the day | yes |
| `orders[].model` | a model of the factory file | yes |
| `orders[].quantity` | how many bikes of this model and colour, 1 to 100. Each goes through the factory alone, and is late alone: `O3-1`, `O3-2` | yes |
| `orders[].deadline` | time (below) | yes |
| `orders[].release` | time (below), earliest start | no, default `0` |
| `orders[].colour` | name of the paint colour | no; without one, painting the order never costs a colour change and leaves the machine's colour as it was |
| `orders[].rush` | `true` for a rush order, which counts 3 times in the score ([D-027](../kb/04-decisions.md)) | no, default `false` |
| `orders[].needs_reputation` | from 0 to 100: the order only comes if the [reputation](#reputation) is at least this high. Only looked at in a factory with `reputation` | no, default `0`: it always comes |

A time is either whole minutes from the day start (`360`) or a clock text (`"14:00"`).
The day starts when the factory opens: with `"08:00"`, both examples mean the same moment. The loader stores
minutes. A deadline may be after the end of the day: the order is then simply late.

## Past orders

A table with the orders that a company really had, as every spreadsheet saves it (`.csv`): `bikefactory run orders.csv --rule expert`, or "Use my past
orders" on the page, which also gives an example. One line is one order:

```
Came in,Model,Colour,Bikes,Due,Rush
2026-03-02,City,red,6,2026-03-13,no
```

- The first line has the names of the columns, in any order. Other columns can stay, nobody reads them. Between two cells is a comma, a semicolon or a tab.
- **A date** is `2026-03-02` or `2.3.2026`. `3/2/2026` works too, if some date of the table shows whether the month comes first, like `3/13/2026`.
- **The factory is open from Monday to Friday.** What came in at a weekend is there on Monday morning, and what was due then is due on Friday at midnight.
  An order comes when the factory opens, and is due at the end of its day.
- **Not in the table**: how long the jobs take and what breaks. That is luck, another one with each `--seed`; the page begins with number 1 too.
- `bikes_per_day` of the factory becomes the average of these weeks, so whoever runs it knows what is usual.
- **At most the last 8 weeks and 12,000 bikes** are played, in whole weeks: a browser needs seconds for that. It says what was left out.
- If one line makes no sense, nothing is played, and each such line is named with its reason.

## Made-up weeks

```sh
uv run bikefactory run --week 3                          # training run 3, played
uv run bikefactory run --week 3 --kind hard --pool test  # or calm, or tuning
uv run bikefactory run --week 3 --days 1 --save my-days  # its first day, also as files
```

One number is one **run**: 3 weeks of orders in a row, then 11 working days without new orders and without new
breakdowns, to finish what is left ([D-061](../kb/04-decisions.md)). The factory begins empty. The same number is always
the same run. `calm`, `normal` and `hard` have the same orders, step times and breakdowns: only
the days when they are due differ, and those of the rush orders don't. Money is shown for each week of orders: that of the run, divided by 3.

An order is for 1 to 12 bikes of one model and one colour. Each week brings the same number of bikes, 1,250, unless
[orders go up and down](#orders-that-go-up-and-down), in about 340 orders; the last order is made smaller if it would be too many. Only working days exist, and only the hours when the
factory is open count: an order of Tuesday at 11:00 that is due after 10 working days is due on the Tuesday
two weeks later at 11:00.

Runs come from four pools that share nothing: `training`, `tuning` to compare settings, `test` for the results, and
`website` for the weeks that visitors watch. While something trains, asking for a test run is an error,
also in the processes that the training starts. Not covered: a test run made before the training
began, and a process that was already running by then.

`rust/src/made_up.rs` makes up all runs, so the website has exactly those of the terminal: `--week 3 --pool website` is its
week 3. In the browser there are no test runs at all. The random numbers come from xoshiro256++, a small published
generator, and are the same on every computer.

A saved day holds the orders only. Played from its file, the step times and breakdowns come from
`--seed`, so the result is not that of the run.

### Orders that go up and down

```sh
uv run bikefactory run --week 1 --pool tuning --rule expert --factory data/factory-with-seasons.json   # a quiet season
uv run bikefactory run --week 3 --pool tuning --rule expert --factory data/factory-with-seasons.json   # a busy one
```

With `orders_vary`, `bikes_per_day` is only the average ([D-072](../kb/04-decisions.md)). `data/factory.json` and `data/mega-factory.json` have none
yet, because the published network never learned with it, and play exactly as if this didn't exist. `data/factory-with-seasons.json` has it, with 200
bikes a day on average, and `data/mega-factory-with-seasons.json` with 1,000.

| Field of `orders_vary` | Meaning | Example |
|---|---|---|
| `season_percent` | each run is in a season of its own, which brings up to so many percent more or less than usual, 0 to 90. Each whole percent is as likely, but not with [`slow_wishes`](#wishes-that-move-slowly) | `40` |
| `week_percent` | each week brings up to so many percent more or less than its season, 0 to 90 | `15` |
| `model_times` | in a week, a model is asked for up to so many times as often as usual, or as seldom, 1 to 10. Each model has its own luck, and the week still brings as many bikes | `2` |
| `slow_wishes` | optional: [what customers want moves slowly](#wishes-that-move-slowly), see there | |
| `where_from.<entry>` | "invented", or where the number was found, as for `money`. `slow_wishes` has its own | |

- **All of it is drawn before the run**, from luck of its own. So every method meets the same orders, and the run has the same breakdowns as without all
  this. The number of orders, and so their step times, are others.
- **What a method knows**: what season it is, in percent of what is usual, and every order that has come. Not what next week brings, nor which models.
  It also knows which days can bring orders: in a made-up run the 15 days before those to finish, also if the last of them happen to bring none. In a run
  from day files every day can, so an empty file tells nobody that the orders are over.
- **Who buys** [material](#material-and-the-warehouse) reckons with a day of this season, so with 130% of a usual one if the season brings 130%. The simple rule and the
  expert rule never reckon with less than a usual day: in a quiet season the warehouse has room, and what is left at the end costs nothing. To buy for a smaller day only
  means to run out sooner. If the warehouse can't hold what a busy season needs, there is less of everything, by the same share.
- **The first morning** finds a warehouse that was filled up by the simple rule, for this season.
- **The genetic algorithm and the network** answer in days of this season too, and all facts in days about material mean such days. If they learn in a factory with
  `orders_vary`, they get two facts more, the same number twice: 0.3 with 130%, -0.3 with 70%. One is about [a conversion](#converting-a-machine) and one about
  [a purchase](#buying-material). Those that learned without them play on, and don't see it.
- **What stays average**: a usual week of the [reputation](#reputation), what a lost customer would have left, whether the factory file has a warehouse that is large enough, and which
  material is asked about first, because a season changes the shares of all of them alike.

The report says for every run of more than a week what each week brought, what was built, and what was left when it was over.

#### Wishes that move slowly

```sh
uv run bikefactory show factory --factory data/factory-with-slow-wishes.json     # what moves, and when
```

Without `slow_wishes` each week draws anew how often each model is asked for, so no past week says anything about the next one.
With it, what customers want moves slowly ([D-080](../kb/04-decisions.md)). Only `data/factory-with-slow-wishes.json` has it: the
[kinds of parts](#parts-that-come-in-kinds) with seasons, and 200 bikes a day on average.

| Field of `orders_vary.slow_wishes` | Meaning | Example |
|---|---|---|
| `like_last_week_percent` | so much of how far from usual a model was last week it still is this week, 0 to 99. The rest is drawn anew | `95` |
| `busiest_week_of_the_year` | the week of the calendar, 1 to 52, in which the season is highest. It says at what time of the year a run is | `20` |
| `weeks_before_and_after` | so many weeks before its own week a model begins to be asked for more, and so many after it that is over, 1 to 52 | `10` |
| `times_of_the_year.<model>.week` | the week of the year, 1 to 52, in which this model is asked for most. Models that are not named have none | `46` |
| `times_of_the_year.<model>.times` | so many times as often in that week, 1 to 10. It goes up and down evenly, and comes on top of `model_times` | `2` |
| `where_from.<entry>` | one for each of the four fields above: "invented", or where it was found | |

- **How it moves:** each model has a place between as seldom and as often as `model_times` allows. A week keeps a part of the place
  of the week before, and the rest is new; what would go further stops there. That limit keeps the wishes a little closer to usual
  than without `slow_wishes`: a typical distance from usual is 0.58 of the way to the limit in the first week, and about 0.50 from
  some months on.
- **The season** is the one of the run's place in the year. A run begins at a drawn moment of the year; a [long run](commands.md) goes
  through the year, and a run of some weeks keeps the season of its first week. So such a run is more often near the quietest or the
  busiest season: with 40%, almost half of the runs are within 10 points of 60% or 140%, and without `slow_wishes` a quarter.
- **A year is not the same for all models**, because some have their own time of it. Over many years Kids are about 8% more than one
  bike in 12, Road, Race and the two mountain bikes about 5% more, and the others about 4% less.
- **Who buys** sees two facts more if it [learns](#buying-material) in such a factory: how much more of the material the bikes of the last
  week needed than a usual bike, and those of the last four weeks. 0.5 is a quarter more. "Usual" means all models asked for equally,
  so a kind that models with their own time of the year take is a little above it on average. The simple rule and the expert rule
  don't look at this.

### Seasonal people

```sh
uv run bikefactory run --week 1 --pool tuning --rule expert --factory data/factory-with-seasons.json   # a quiet season: nobody of them comes
uv run bikefactory run --week 3 --pool tuning --rule expert --factory data/factory-with-seasons.json   # a busy one: all of them come
```

Some people only work in the weeks when they are asked for, so that a quiet season has fewer wages to pay
([D-073](../kb/04-decisions.md)). `data/factory.json` and `data/mega-factory.json` have none, and play exactly as if this didn't exist. In
`data/factory-with-seasons.json` 8 of the 40 workers are seasonal, 4 in each shift, and in `data/mega-factory-with-seasons.json` 24 of the 120.

| Field of `seasonal_people` | Meaning | Example |
|---|---|---|
| `people` | names of `workers`. Of each shift, the first ones in this list come first | `["Karim", "Nora", ...]` |
| `wage_an_hour` | what each of them costs for all the hours of the shift, in the weeks when they come | `33` |
| `where_from.<entry>` | "invented", or where it was found, as for `money` | |

- **Only a number**: whoever runs the factory says how many come, and never who.
- **A week ahead**: on Monday morning, when the orders of that minute are known, the game asks for each shift how many come in the week after this one. So nobody
  is called or sent home from one day to the next. The first week of a run has no Monday before it: that morning asks for this week too.
- **After the last week with orders** the game goes on asking until every bike is finished.
- **A promise is kept**: whoever was asked for a week is paid all of it, also if the last bike is finished on its Tuesday. Everybody else is paid [until the last bike](#what-a-run-earns).
- **Each shift gets the same share** of its seasonal people from the simple rules, because nothing that is known about a week is about one shift. The genetic algorithm and the network see
  nothing about the shift either, so for a week they answer the same for both.
- **Who doesn't come** gets no job and no wage, and is in no fact: not among the free workers, nor among those who will be there later. The report counts how busy the
  others were.
- **Without any of them** somebody of each shift must still know each step, and a large machine must have enough people. Else the file is refused.
- **The simple rules and the expert rule** ask for enough people for the work. For the week after this one that is
  - what this season usually brings, or nothing after the last week with orders,
  - and what this week should leave: all bikes that were ordered and are not finished, and those that this season should still bring this week, less what everybody can do in it.

  They reckon that everybody has something to do 90% of the time, at speed 1.0. What the others can't do in that week is for the seasonal people, rounded up
  in each shift. (On tuning runs 100% earned 2% more in the small factory, and 80% 3% more in the mega factory.)
- **The genetic algorithm and the network** learn to answer it, if they learn in a factory with seasonal people. They see nine things about the week in question: how much more
  work it has than those who always come can do, or how much less; how much of it even everybody couldn't do; the work of the orders that are known; the season; the share of the bikes that are
  too late already; whether it is next week or this one; whether no new orders come then; and one that is always 1. The work of a week is what the simple rules reckon with too.
- **Their answer is a share**, straight from the sum or the score: 0 or more is everybody, half of the way down is half of them. Nobody comes at -1 for the genetic algorithm and
  at -0.1 for the network, whose first changes are much smaller. So a small change sends one person home and not all of them, and learning can go step by step. To give each number of
  people a score of its own would need facts about each number, and a small change could jump from everybody to nobody.
- **The network counts only what these facts add** to its score. Its last layer is shared by all choices, and what it learns about jobs would send people home by accident. Without this,
  and without the numbers that melt (see [the neural network](#the-neural-network)), 4 of 6 small trainings ended at "nobody, ever", also where helpers earn more than they cost in a busy season.
- **A new one begins with everybody**, so nobody writes down for it when people can stay at home. Those that learned without these facts play on, everybody comes, and `run` says so.

The fixed costs of a day are lower in these two files than in the ones that they are the same as: those were set for 250 and 1,250 bikes a day, not for 200 and 1,000.

## How a run is scored

Everybody plays for [profit](#what-a-run-earns) ([D-046](../kb/04-decisions.md)). `bikefactory run` starts with it, and
shows the score beside it ([D-027](../kb/04-decisions.md)): points won / points possible x 100.

- An order on time wins 1 point. A late one wins half a point at most, and less the later it is:
  0.375 at 2 h late, 0 from 8 h on. An order that is not finished
  wins 0, even if it is not due yet. A rush order counts 3 times. Each bike counts as an order of its own.
- **Late** counts the minutes the factory is open, from the first shift to midnight. Due at 23:50
  and finished at 08:10 the next day is 20 minutes late. Due at 24:00 and finished at 00:07, by a
  worker who stayed to end the job, is on time. The report says it in working days: "1 day 55 min" is 16 opening
  hours and 55 minutes.
- **Average lateness** is over all bikes: 0 for one on time, and for one that is not finished
  the time until the last closing.
- **Time in the factory** goes from the arrival of an order until it is finished, counting only the
  minutes the factory is open. An order that is not finished counts until the last closing.
- **Colour changes** are the jobs that started with one, even if a breakdown stopped it.
- **Busy** is the share of the shift hours spent on jobs, colour changes included. For machines,
  the hours when any shift is there; for workers, their own shift. Work after the shift's end
  doesn't count. The days after the last new order don't count either: they only finish what
  is left, and would make every method look idle.
- **Broken** time runs on the clock, nights included, like the wait for a part.

## What a run earns

```sh
uv run bikefactory money --week 3 --rule network                       # a week: every reason, day and model
uv run bikefactory money --week 3 --rule network --order "day 2 O17"   # every amount of one order
```

`bikefactory money` plays the same as `bikefactory run` and says what came in and went out. The profit is what the
network and the genetic algorithm learn for, and what the expert rule is tuned for ([D-046](../kb/04-decisions.md)).
Each amount belongs to one event of the run and is rounded to whole cents (a half goes up), so the sums are exact and the same in Python, in Rust and in the browser.

| Amount | When it counts |
|---|---|
| Sales | when the order is finished: its price, and more for a rush order |
| Late orders | then too: a percent of what the customer pays, for each working day late, up to the highest ([D-071](../kb/04-decisions.md)). A working day of lateness is as many minutes as the factory is open in a day, here 16 hours, counted from the deadline. One that has begun counts whole. Due at 15:00, a bike costs the same at 15:01, at midnight, or at 15:00 on the next working day, and twice as much a minute later. **Late** is as in the score, so nights and weekends don't count. An order that is not finished at the last closing brings nothing and costs the highest penalty, even if it is not due yet |
| Materials | once for each bike, when its first job starts. In a factory with [stock](#material-and-the-warehouse): when they are bought |
| Express material | only with stock: when it is bought, what the hurry costs on top |
| Material left | only with stock: at the end of the run, the normal price of all that nobody used. It counts as money that comes in |
| Paint thrown away | when a job starts with a colour change |
| Energy | for each minute a machine works, colour changes included. Waiting and being blocked cost nothing |
| Repair parts | when the machine breaks |
| Express parts | when they are ordered, on top of the repair parts |
| Converted machines | when the mechanic begins, also if a breakdown then stops it |
| Seasonal people | only with [seasonal people](#seasonal-people): when they are asked for, their wages for that whole week |
| Work after the shift | for the minutes a worker needs to end a job after the shift, on top of the wages |
| Mechanics who stay | when their shift ends, for all the minutes they stay, on top of the wages |
| Mechanics called in | when somebody calls, for the whole repair, on top of the wages |
| Customers lost | only with [reputation](#reputation): at the end of the run, what the customers would have left who still stay away after the last week with orders |
| Wages, rent, wear of the machines, insurance and office | each day with new orders, and after them each minute that the factory is open, until the last bike is finished |

- **Wages and rent stop with the last bike** ([D-067](../kb/04-decisions.md)). The days until the last one with new
  orders count whole. In the 11 days after them only a part is paid: finished on day 20 at 12:00 means a quarter of day
  20, because 4 of its 16 opening hours are over. So being done earlier always saves money. If a bike is never finished,
  they are paid until the end of the run.
- **After a breakdown**, the rest of the job is a new stretch with its own minutes, so no energy counts twice.
  If the machine broke during the colour change, before the work began, it still has the old colour: the paint
  and the materials count when the job starts again. So `run` can show a few more colour changes than
  `money` has paid for; `money` says how many were stopped.
- **To stop losing money**: what a day costs anyway, divided by what a bike leaves on average if it is on time.
  Late orders are left out on purpose: more bikes than the factory can do only get later, so counting them would
  ask for ever more bikes, and lose more. If the run lost money although it finished enough of them, the
  report says what the late orders cost.
- **A job that ends after the last closing**, even the next morning, counts on the last day.
- **Each model** gets the amounts of its own orders. Wages, rent, repair parts and the rest belong to no order, so
  the models share them by the base minutes of their orders, finished or not.

## The rules

`bikefactory run --rule <name>` says who chooses, and [`bikefactory compare`](#comparing-methods)
plays the same weeks with the first five.

| Rule | Textbook name | Which job first |
|---|---|---|
| `oldest-first` | FIFO, first in first out | the bike that arrived first |
| `closest-deadline` | EDD, earliest due date | the bike due first |
| `quickest-first` | SPT, shortest processing time | the bike whose next step is the shortest |
| `expert` | ATCS, apparent tardiness cost with setups | the job with the most marks, see below |
| `genetic` | weighted sum, found by a genetic algorithm | the job with the highest sum of facts, see [below](#the-genetic-algorithm) |
| `network` | neural network that learned from nothing | the job with the highest score, see [below](#the-neural-network) |

The first three only pick the bike; of equal ones, the one that arrived first. All three then take
the worker and the machine that need the fewest minutes, change of colour included.

Those three send the mechanic to the repair with the fewest minutes of work left. The expert first
looks where it frees the most: the step before which the most machines are blocked, because
its area is full. Of equal ones, the shortest repair.

The expert rule gives marks to every possible worker, bike and machine together:

1. Rush bikes and short jobs earn more.
2. A bike that must move now to be on time comes first, one with time to spare can wait, and one
   that is already too late lets the others pass.
3. A fast worker earns more, and a change of colour costs.
4. A bike whose next area is full can wait, and one that frees a blocked machine goes first
   ([room between the steps](#room-between-the-steps)). Without a limit this changes nothing.

The textbook rule has the points, the length, the time to spare and the colour change. Added here:
the worker and the room, which it doesn't know, and "must go now" and "already too late", because a
late order costs more with each working day, up to a limit. "Already too late" is judged for a worker of
speed 1.0: a few faster ones could still make it.

**The time to spare** is what is left until the deadline after all the work and all the ways still to go. The
expert rule, the genetic algorithm and the network count the ways alike: per ride, the minutes
that a cart usually needs to fetch the bike and to bring it to the next area. They are worked out from the
map, as the average over the machines of the step and over all the areas that a cart may come from. In this factory
that is 1.4 to 2.0 minutes, depending on the steps; in played runs a ride takes 1.5 on average, the wait for a cart
included. Without carts it is 0.

**Where [machines can be converted](#converting-a-machine)**, the first three rules convert none. The expert rule
only thinks about a step that has fewer machines than usual, because one is missed or was converted, and not while a repair waits.
For each such step it looks at one machine: of the other steps of the family that keep a machine that works, the one of
the step that will be the least busy without it for the next week. Then it
compares how busy the two steps are: the work ahead of a step, divided by what its machines can do in the next day (16 hours),
or in the next week (80) if that is worse. It converts if the busier of the two steps is then more than 1.19 less busy than the
step that misses a machine is now. That is so much that it converts one in a run, or none: with weeks until the deadline, waiting for the
part is mostly cheaper. The genetic algorithm and the network get twelve facts about each possible
conversion, and choose the one with the highest sum or score, if that is above 0 (for a network that learns now: above 0.1). Those that learned without them convert nothing.

**Where a machine can work again sooner for money**, by [a van](#an-express-part), [a mechanic from home](#a-mechanic-who-is-called-in) or
[one who stays](#a-mechanic-who-stays), the first three rules never pay. The expert rule pays

- for a van or a mechanic from home only in the minute when the machine breaks, if that wins 1 opening hour or more and the
  other machines of the step can't do the usual work alone. Hours after the closing of the last day that can bring orders don't
  count: a factory knows on Friday that nothing new comes on Saturday. The usual work is that of a day with `bikes_per_day`
  bikes, each model as often as the others, or of this [season](#orders-that-go-up-and-down);
- for no van if the machine will be missed and another one can be converted to its step: that is cheaper and nearly as quick;
- for a mechanic who stays unless one of the others is free and has no other machine to repair: then that one goes on with it,
  at the usual wage.

To the genetic algorithm and the network the three are the same question: pay so much to have this machine back so many hours
sooner? They get seven facts: how much sooner it works again (the same opening hours, more than 16 count as 16), what
that costs, how busy its step is without it for a day, how busy a usual day keeps the other machines of the step,
whether another machine can be converted, how many other repairs wait for a mechanic, and one that is always 1. They pay if their
sum or score is above the same number. None of the seven says what the money is for. Those that learned without these facts pay for nothing.

**How long a machine is out** is worked out in the same way for everybody: the simulator plays on what is known, the queue
before the mechanic included. It is [a guess about whoever chooses](#a-mechanic-who-is-called-in).

`data/expert-rule.json` holds how much each thing counts. `bikefactory tune` writes it: it tries
many settings on tuning runs, keeps the best ones, tries others close to them, and so on. The
same seed gives the same file. Each round is kept in `trainings/`, so a tuning that was stopped goes on with the same
command.

The factories with everything have settings of their own, `data/expert-rule-with-everything.json` and
`data/expert-rule-mega-with-everything.json`. A command takes the file beside `data/expert-rule.json` that was tuned for
exactly its factory, and else that one, with a warning. So after a change of a number, tune again:

```sh
uv run bikefactory tune --factory data/factory-with-everything.json --save data/expert-rule-with-everything.json
uv run bikefactory tune --factory data/mega-factory-with-everything.json --save data/expert-rule-mega-with-everything.json
```

| Setting | In marks |
|---|---|
| (fixed) | a rush order wins ln(`score.rush_order_counts`): ln 3 = 1.1 |
| `long_job_costs` | x ln(base minutes of the step): twice as long costs 0.7 times this |
| `work_takes_times` | not marks: the work left is counted this many times, because bikes wait between steps. Time to spare = opening hours to the deadline, minus that, minus the ways |
| `hour_to_spare_costs` | lost per hour to spare |
| `must_go_now_wins` | won if there is none, but the bike can still be on time |
| `too_late_costs` | lost if a worker of speed 1.0 can't finish the bike on time any more, even if it only waits for carts; twice this if it would then win no point. A few faster workers can still make it: the rule does not look at that |
| `paint_change_minute_costs` | lost per minute of changing the colour |
| `speed_wins` | won per 0.1 of the worker's speed at the step |
| `next_area_full_costs` | lost if no place is free before the bike's next step |
| `blocked_machine_wins` | won per machine that is blocked because the area where this bike stands is full, 3 at most |
| `conversion_must_ease` | not marks: how much less busy the busier of the two steps must get for a [conversion](#converting-a-machine) |
| `help_must_win_hours` | not marks: opening hours that a van or a mechanic from home must win. Not tuned: 1 |
| `waits_times_the_colour_change` | not marks: where people may [wait on purpose](#waiting-on-purpose), so many times the minutes of a change of colour, for a machine in the right colour. `tune` leaves it at 2 |
| `days_to_spare` | not marks: of [a material](#material-and-the-warehouse) that 100 bikes a day need, it wants enough for so many days ([of this season](#orders-that-go-up-and-down)) more than a delivery takes. With a quarter of the bikes, twice as many. Without this setting the simple rule buys |
| `express_days_to_spare` | the same for what it buys by express |
| `leaves_room_for_each_material` | yes or no: it never fills the warehouse so far that one bike's worth of another material could not come in. Without it, a tight warehouse can fill up and a bike waits for ever |
| `bikes_may_wait_beside` | yes or no: what it says every morning where [bikes may wait beside their machine](#bikes-beside-their-machine) |
| `lends_only_if_two_stay` | yes or no: it only converts a machine away from a step that keeps two which work |
| `takes_lent_machines_back` | yes or no: what it converted goes back as soon as the step that it stands in does without it |

`tune` doesn't draw the last three: it tries each both ways on 96 runs of its own, early and again at the end.

In `data/factory.json` nobody buys, so the last two were tuned on their own, where somebody does. This keeps all the others as they
are and takes a few minutes:

```sh
uv run bikefactory tune --only-buying --factory data/factory-with-stock.json   # tuning runs 1 to 72
```

## The genetic algorithm

```sh
uv run bikefactory train genetic            # writes data/genetic-algorithm.json
uv run bikefactory show genetic             # what matters most, in words
```

It chooses by a sum. For every job that could start, 33 facts are worked out, like the time to
spare, the speed of the worker or how many of the bikes on their way to Paint have the same colour, and 8 for every repair ([D-029](../kb/04-decisions.md)). Each is multiplied by its
weight, and the highest sum wins. Of equal ones, the bike that arrived first. The one list of facts, with their
names, groups and scales, is in [`rust/src/facts.rs`](../rust/src/facts.rs).

Nobody writes the weights. Each of the 60 candidates is a set of weights, at first random. Only the weights for converting a
machine, for paying to have one back sooner, for seasonal people, for lessons and for bikes beside their machine begin at 0,
[as in a new network](#how-it-learns):

1. All candidates play the same 2 training runs, 6 weeks of orders. The 12 best become parents.
2. The 4 best stay. 56 children are made: each weight comes from one of two parents, plus a small
   random change. The changes get smaller from generation to generation.
3. The next generation plays 2 new runs. After 150 generations it stops: 54,000 weeks of orders, as many as the
   network plays in its training ([D-037](../kb/04-decisions.md)).

The best candidate of each generation also plays tuning runs 641 to 674, always the same, and the
one with the highest profit there goes in the file. The expert rule was tuned on runs 1 to 240, and
comparisons on tuning runs start at 1001, so neither side is judged on weeks it has met.

[`rust/src/genetic.rs`](../rust/src/genetic.rs) does this, for the terminal and for a web page. The same seed gives the same
weights in both, whatever the number of cores. Like all training here, it uses half of them unless `--cores` says otherwise,
and lets other programs go first.

`trainings/genetic-seed-1.json` holds the whole training and is written again after each generation. So it can
be stopped at any moment, and the same command goes on as if it had not been. How many generations it gets is fixed at
the start (`--generations`), because the random changes get smaller towards the last one.

Weights only mean something with the facts and the factory they were trained with, so
`data/genetic-algorithm.json` keeps a fingerprint of both, and `data/expert-rule.json` one of the factory:

- **Another list of facts, or another scale or limit**: the weights are refused, and must be trained again. One older
  list is still accepted, that of the [published files](#converting-a-machine).
- **Another factory, or a number in it that can change a choice** (not a comment, a person's name or a machine for sale): it plays, with a warning in the output of
  `run`, `compare`, `train genetic` and `show genetic`, because trying a changed factory with the
  same method is a fair question. `bikefactory tune` and `bikefactory train genetic` adapt them.

Not noticed: a change of the Rust code that gives a fact another meaning under the same name.

### Buying material

In a factory with [stock](#material-and-the-warehouse), the genetic algorithm and the network get 19 more facts, 5 about a job and 14
about a purchase.

**About a job**, from its first step on: how long the paint of its colour lasts, how long after the bikes that are on
their way to Paint, how long the scarcest of all the materials that it still needs lasts, whether too little of one is left for this
bike, and how many days until there is enough. An AI that doesn't see this begins bikes that then stand in the factory without paint.

**About a purchase**, for each material and each of the two ways, in usual days: what is there, what comes before such a
delivery and what later, what the bikes on the floor need, what the orders need that can't wait for this delivery, and what all
known orders need. With [seasons](#orders-that-go-up-and-down) a day is one of this season. Then how many days can still bring new orders, how long the delivery takes, whether it is by express and what that
costs, how many bikes a day need the material, how much of the warehouse is free, how much a usual day takes, and one that is
always 1.

**The answer** is a sum or score for each way. It says how many times to have what is used until such a delivery is there, today
included: 0 is once, 1 is twice, 2 is 4 times, -1 is half. What is missing up to there is bought, by express first.
This is a choice about the training and not a rule of the game. A new AI begins with random numbers near 0, and so it buys about
enough, a little more or less of this or that. If the score meant days, 9 of 12 new networks would buy nearly
nothing: every run would be the same disaster, and no small change would tell the network what is better.

## The neural network

```sh
uv run bikefactory run --week 3 --rule network   # plays data/network.json
uv run bikefactory train network                 # learns again, from nothing
```

It gives every possible job a score, and the highest wins; of equal ones, the bike that arrived first.
The same network chooses the repairs. It is small: 1,232 numbers ([D-031](../kb/04-decisions.md)), and
192 more for the facts about [machines to convert](#converting-a-machine).
The published one has 48 numbers fewer, because it learned from three facts fewer. One that learns where
[parts can come by van](#an-express-part) or mechanics can [come from home](#a-mechanic-who-is-called-in) or
[stay](#a-mechanic-who-stays) has 112 more after them, and one that learns to [buy material](#buying-material) has these and 304
more. One that learns with [large machines](#large-machines) has all of them and 192 more, and
one that learns to let people [wait](#waiting-on-purpose) these and 336 more. One that learns where [orders go up and down](#orders-that-go-up-and-down)
has all of them and 32 more, one that learns how many [seasonal people](#seasonal-people) to ask for these and 144 more,
one that learns who should [teach whom](#lessons) these and 160 more, and one that says each morning whether
[bikes may wait beside their machine](#bikes-beside-their-machine) these and 64 more:

1. A first layer of 16 units reads each job alone: the same facts as the genetic algorithm, and whether
   it is a repair.
2. The average of what the units gave for all the jobs is put beside each job.
3. A second layer of 16 units reads both, and one last sum gives the score.

[`rust/src/network.rs`](../rust/src/network.rs) runs it, in training, in this command and in the browser.

### How it learns

Nobody shows it a good choice. It starts from random numbers and only gets the results of the runs it
plays ([D-018](../kb/04-decisions.md)).

**It begins by saying no where money is spent.** The numbers for converting a machine and for paying to have one back sooner
are not random at first, they are 0. So the score of a yes is 0, and only more than 0.1 is a yes. This
is a choice about the training and not a rule of the game. With random numbers a new network turns machine after machine
into another one: put on top of the published network, that cost $128,934 a week (the middle one of 40, 24 tuning weeks, before the orders of D-061), and beginning
at 0 cost $2,286, as much as never converting. Nothing holds it at no: as soon as copies that convert
earn more, it learns to. Until E18-S09 more than 0 was enough. Then the smallest change decided between never and all the time, and with
seed 1 all 120 copies of the first generation converted machine after machine, so none of them showed what is better: from
-$149,530 a week it fell to -$622,404 and stayed there. With 0.1 enough copies leave the machines alone to learn from them. A higher
number would make the first generations better, but then a network may never find out that a yes can be worth it: with 0.5, 3 of 4
trainings in the small factory never bought a cheap van, and with 0.1 all 6 did. In a small factory where a van costs $1, 8 generations are enough to
learn to buy it (`tests/test_learning.py`). How much this start is worth in a full training is not measured yet.

**To let somebody [wait](#waiting-on-purpose) it needs more than 0.3.** That is asked 30,000 times a run, and a copy that says it by
habit builds nothing. Copies of new networks, changed as in the first generation: with 0.1, 14 of 24 did so. With 0.3 only 5 of
84 did, and 10 more let somebody wait now and then. Whether that is enough to learn it, only a training can tell.

In each generation:

1. 60 small random changes of its numbers are drawn. One copy of the network adds the change,
   another one subtracts it, and both play the same new training run, 3 weeks of orders.
2. If the copy that added the change earned more, the change helps, otherwise its opposite does. All
   60 together say in which direction to go. Each counts by its place: 1 for the one that made the smallest difference, 60
   for the one that made the largest. In dollars, 5 of the 60 often decided nearly alone, because a copy that converts all the time
   loses so much. The network takes one small step that way, at most about 0.02 per number.
3. Where it learns how many [seasonal people](#seasonal-people) to ask for or who should [teach whom](#lessons), 5% of the numbers about
   that melts away. Fewer than nobody can't come, so far below that all copies answer the same, and none shows what is better. This
   way it comes back to where a small change makes a difference.

[`rust/src/learning.rs`](../rust/src/learning.rs) does this, and [`rust/src/training.rs`](../rust/src/training.rs) says which
games a generation needs, for both ways of learning. [`rust/src/training_file.rs`](../rust/src/training_file.rs) says what stands in the
file, and why one can't go on in some factory, so the terminal and a browser go on with each other's files.
Any core can play any of the games, on a computer or in a browser: the numbers
at the end are the same.

After each generation the network plays tuning runs 641 to 674, and the generation
with the highest profit goes in the file. That profit flatters it a little, because the luckiest of many was
picked. So it is then compared on tuning runs 2601 to 2900, which nobody used.

### Stop, go on, watch

`trainings/network-seed-1.json` holds every generation and is written again after each one, in full or
not at all. So it can be read while the training runs, and the training can be stopped at any moment.

- **The same command goes on** where it stopped, and ends with the same network as without the stop.
- `--generations 300` goes on with a training that has ended.
- `--start-from data/network.json --training trainings/more.json` begins a new training with a trained
  network, for example with `--factory` for another factory. The same command goes on with this one
  too, also without `--start-from`. Both factories have
  [machines to convert](#converting-a-machine), or neither has: a network that never learned it can't begin with it, so
  in such a factory it starts from nothing. The same is true of [express parts](#an-express-part) and mechanics who
  [are called in](#a-mechanic-who-is-called-in) or [stay](#a-mechanic-who-stays), which are one question to it, and of
  [buying material](#buying-material) and [large machines](#large-machines). The published
  network can't begin a training at all, because it learned from [fewer conversions](#converting-a-machine).
- Every training, whatever its seed or start, puts its best network in `data/network.json` when it ends, and how it
  learned in `data/network-training.json`: after several, the last one is there. `--save FILE` keeps the network
  somewhere else, and leaves both as they are.
- `--cores 2` leaves more of the computer free. Without it, half of the cores are used. The number
  changes nothing in the result, and other programs always go first.

**The training room**, `uv run bikefactory studio`, does the same from a page (`make studio` builds that page first).
It uses the same files: `trainings/NAME.json` goes on in the terminal with `--training trainings/NAME.json` and the
`--seed` that is in the file, and the other way round.

![The training room during a training: generation 30 runs the factory](training-room-running.png)

![The same page for a finished training, with generation 5 next to generation 122](training-room.png)

- The newest generation runs the factory in the picture, and the next one takes over by itself: after 12 seconds or
  more, and never while the time stands still or the mouse holds something. Each gets a new made-up week, or with
  "Keep this week" the same one.
- The point on the curve chooses an earlier generation. It plays the same week from the same minute on, and the newest
  one is counted next to it. "Watch it learn" shows one generation after the other, also of a training that is over.
- The weeks in the picture are from the pool `website`, with numbers from 13 on: nobody learns from them or is judged
  on them. The browser plays them, not the program that trains.
- "Put generation 40 on the website" writes a file in `web/src/my-networks/`, which git ignores. The next `make demo`
  has this network in its menu. "Take it out", or deleting the file, takes it away again. One that was made by an older
  version of the program can't play any more, and the page says so.
- `data/network-training` in the list is how the network in `data/network.json` learned. It is in the repository, so it
  can be watched right after a clone.
- A new training gets the first seed that no training there has.
- With hours, it ends after the generation in which the time runs out. While the computer sleeps, nothing counts.
- Closing the page doesn't stop a training. Stopping `studio` does, however it ends. Finished generations are kept.
- A training in a folder inside `trainings/`, like those of `train all`, goes on in a copy.
- It writes nothing else outside `trainings/`: `data/network.json` stays as it is.
- One training at a time. An empty hidden file beside a training, like `.NAME.json.lock`, keeps two programs from
  writing the same one. It can stay, or be deleted when nothing trains.

The two lines on the curve are the genetic algorithm and the expert rule. They play the same 34 judging runs when the
page starts, for about 5 seconds on one core. If the training was made for another factory or other facts, or a number of the factory has changed since, the page
doesn't compare, and neither does it when the weeks are made up in another way now. A file from an earlier version of the program, when everybody played for points, is listed
with a sentence that says so. Not noticed, as above: a change of the Rust code.

A training that began before the random numbers were drawn in Rust (E18-S02) can't go on, because the rest of it would not be
what it would have been. The program says so. Such a training of a network can still be watched, and its networks still play.

| In the file | |
|---|---|
| `about` | what decides the result: seed, start, sizes of the steps, `luck` (which random numbers: it counts up when they change), fingerprints of the factory, of the facts and of a made-up run. A training that differs in one of them needs a file of its own |
| `generations` | one after the other. The first has learned nothing yet |
| ... `profit`, `score`, `on_time`, `hours_in_factory`, `colour_changes` | averages of the 34 judging runs, 102 weeks of orders. `profit` is that of a week |
| ... `seconds` | how long the generation took |
| ... `numbers` | the network itself, in the order of `rust/src/network.rs` |
| `now` | only needed to go on, with `about`: the numbers, and how they moved so far |

The file of a genetic algorithm has the same parts. Its `generations` have the `weights` of the best candidate where the network has
`numbers`, and `now` has the 60 `candidates` of the next generation. A file written before keeps only `profit` and `seconds` of the old
generations. It opens and goes on, and the large view of the page says what is missing.

The file grows by about 10 kB per generation, and git ignores its folder. `data/network-training.json` is the same
file made small, 150 kB: `numbers` is empty except for the best generation and for generations 0, 1, 2, 5, 10, 15, 20, 30, 50 and 100,
and so is `now`, so it can be watched but not continued. The best network is in
`data/network.json`, with the same two fingerprints as the genetic algorithm. Not that of the run: when the weeks are
made up in another way by the same rules, a trained network stays as good as it was, only its training can't go on. If that file is
missing, `--rule network` plays with a new network that has learned nothing, and says so.

## The big training and the final comparison

```sh
uv run bikefactory train all    # networks and genetic algorithms, one after the other: days
uv run bikefactory publish      # the middle one of each
uv run bikefactory judge        # all of them play the test weeks, once
```

The commands for the two factories, to copy, are in [big-training.md](big-training.md): there it runs
in a folder of its own, that nobody updates while it trains. How this is judged was fixed
before the training ([D-037](../kb/04-decisions.md)). Each command says what comes next.

**`train all`** does for the seeds 1 to N what `train network` and `train genetic` do, with the same result. N is
`--trainings`, 10 if it is not said, and 3 for the mega factory. It can be stopped at any moment, also by switching off
the computer, and the same command goes on. After each generation it says which part it is at, and roughly how long all
the rest takes. Each part has a file of its own in its folder: `network-1.json`, `genetic-1.json` and so on. The folder
is `trainings/final` for `data/factory.json`, and has the name of any other factory file after it, like
`trainings/final-factory-with-everything`. `data/` is not touched.

`what-is-trained.txt` in that folder keeps N, the number of generations of a try and a fingerprint of the Rust code, so
that nothing gets mixed up days later. Refused before anything is trained:

- another `--trainings` than the folder was begun with, so `publish` and `judge` don't need the option;
- going on after the Rust code has changed: two versions of the rules would end up in one comparison. The message says
  how to go back;
- a file that belongs to another training: another seed, factory or list of facts, or a longer one;
- a second `train all` in the same folder while one runs.

**`publish`** lets the N networks play tuning runs 4701 to 5000, which are used for nothing else, and takes the one with
the middle profit (of 10, the lower of the two in the middle). The same for the genetic algorithms. It writes
`data/network.json`, how that network learned to `data/network-training.json`, and `data/genetic-algorithm.json`; for
another factory file than `factory.json`, each name ends with the name of that file. It refuses as soon as
`results/runs.tsv` has a result of one of them on test weeks: these weeks must not have a say in who is published.

**`judge`** lets all of them, the expert rule of that factory and the simple rules play test runs 601 to 900: normal,
calm and hard ones, with the networks also as they were before learning. It reports profit, with bikes on time beside
it: the average of the networks against that of the genetic algorithms, and each of the two against the expert rule.
Then, on tuning runs 5001 to 5100, what each choice brings: the published ones and the expert rule play with the choice
and without it. No other command compares anybody on the test runs: `compare` stops at 300. It shows the report, writes
it to `results/final-comparison.md` (again with the name of the factory), and adds lines to `results/runs.tsv`. It
refuses, before it plays, if

- `data/` doesn't hold the middle ones, or not how that network learned: it chooses them again to know;
- something is not committed, because the results name a commit;
- these trainings have played the test weeks before. `--again` plays all the same.

A win or a loss needs a difference between the averages that is larger than its margin. The margin covers the luck of the
weeks and that of the trainings: √((1.96 × error of the weeks)² + (t × error of the trainings)²). t is Student's t for
N trainings: 2.26 for 10, 4.30 for 3. An error is spread / √how many, and the errors of two methods that were both
trained N times are added as squares.

**A try.** With `--generations N`, each training gets only N. A try has a folder of its own (`trainings/try-N`, and the
name of the factory), keeps the published files and the report inside it, and `judge` plays tuning runs, never test
runs. Give all three commands the same `--generations`.

## Comparing methods

```sh
uv run bikefactory compare               # 300 tuning runs of each kind: while developing, so that test runs stay unseen
uv run bikefactory compare --pool test   # 300 test runs of each kind: a result
```

Every method plays exactly the same normal, calm and hard runs. Normal ones are the headline
([D-028](../kb/04-decisions.md)). `--weeks 50` plays 50 runs of each kind (20 at least). More than 300 test runs are refused: the
next ones are kept for the final comparison.

- **Difference**: the two profits are subtracted run by run, then averaged. A run that is hard for
  one is mostly hard for the other, so this says much more than two separate averages.
- **Margin of error** (95%): the long-run difference lies within it 95 times out of 100, so about 1
  statement in 20 misses it. With many pairs, expect a few such accidents.
- **Better, worse or a tie** is about the profit. A tie: the margin includes zero. It means "these
  weeks can't tell", not "they are equal": more weeks give a smaller margin.
- **Won**: share of the runs with the higher profit. A run with equal profits is won by nobody.

After that come the average score and the share of the bikes that were on time.

The screen shows the last method of the list, the one on trial, against all others; `--all-pairs`
shows every pair. Which one that is does not depend on the results.

A comparison on test weeks adds lines to `results/runs.tsv`, which git keeps: these are the results of
the project. One on tuning weeks adds the same lines to `results/tuning.tsv`, which git ignores: it is
only for whoever develops. No one writes in them by hand. The lines of commits `794f948` and `b0003f3` were
played before the room between the steps was limited, and those of `104a5e6` before carts carried the
bikes, so they can't be compared with later ones.

Per kind of week there is one line per method, with `against` empty, then one per pair. `judge` writes only two pairs, the
average of the 5 networks against that of the 5 genetic algorithms and against the expert rule, with the wider margin
described above; `settings` says so.

| Column | Meaning |
|---|---|
| `date_utc` | when it was written; the same on all lines of one comparison |
| `pool`, `kind`, `first_week`, `weeks` | which runs: `test`, `hard`, `1`, `300` is hard test runs 1 to 300. Until December 26 a run was one week |
| `method`, `profit`, `score`, `on_time` | averages; `profit` is that of a week of orders, and the lines from before there was money have none; `on_time` is a share of the bikes, 0 to 1 |
| `against`, `difference`, `margin_95` | the other method, and by how much `method` is better (worse, if negative) |
| `difference_in` | what that is counted in: `profit` for `compare`, `points` of the score for `judge` and for all lines until December 24 |
| `weeks_won`, `weeks_lost` | shares, 0 to 1; what is missing are equal runs |
| `verdict` | `better`, `worse` or `tie`, for `method` |
| `seed`, `settings` | of `method`, if it has any. The fingerprint tells one training from another |
| `factory`, `commit` | what it was played with |
| `uncommitted_changes` | `yes`: something that can change a result was not in `commit`, so don't publish it. That is any changed file that git keeps, except `results/runs.tsv`; a new file in `src/`, `rust/` or `data/`; or a `--factory` file that git doesn't keep |

## How long a step takes

- **Rounding** ([D-009](../kb/04-decisions.md)): one bike takes `ceil(base / speed)`
  whole minutes, computed without float error. A speed of `0.8` means 80% of the
  base throughput, so the step takes 25% more time: City Assemble (35) takes
  35 / 0.8 = 43.75, so 44 minutes (tiny factory).
- **Orders of several bikes** ([D-061](../kb/04-decisions.md)): each bike moves through the steps alone, takes a place of its own and has
  step times of its own.
- **Variation** ([D-025](../kb/04-decisions.md)): that is the planned time. The real one is
  drawn from a seed before the day starts: a whole percentage of the planned time, 100 on
  average, rounded to the nearest minute (half a minute goes up). 17 planned at 110% is 18.7,
  so 19. A job takes at least 1 minute.
- **Paint** ([D-025](../kb/04-decisions.md)): when the last colour on the machine is another
  one, `paint_change.minutes` come on top. They don't vary. The first colour on each paint machine is free.
- **Pause** ([D-022](../kb/04-decisions.md)): when a machine breaks, its job stops and the
  minutes left are known. Another worker needs `ceil(minutes left x old speed / new speed)`:
  10 minutes left at speed 1.0 take 13 at 0.8. If the colour was still being changed, the work
  had not begun: the bike and the colour of the machine are as they were before.

## Learned speeds

```sh
uv run bikefactory run --week 1 --pool tuning --days 10 --rule expert --factory data/factory-with-learned-speeds.json
```

In a real factory nobody knows how fast each person is. In `data/factory-with-learned-speeds.json` nobody does here either: it is learned from the jobs that they
finished. `data/factory.json` doesn't have it yet, because the published network never learned with it, and plays exactly as if this didn't exist.

| Field of `learned_speeds` | Meaning | Example |
|---|---|---|
| `usual_jobs_at_the_start` | as if everybody had done so many jobs of each step before the first one, in the usual time | `3` |
| `jobs_that_count` | a new job counts at least one part in so many | `30` |
| `where_from.<entry>` | "invented", or where it was found, as for `money` | |

- **Which steps somebody can do is given**, and how fast is not: everybody starts as average, speed 1.0. `workers.<worker>.speed` is then the true speed. It only says when a
  job really ends, and no method, no plan and no fact ever sees it.
- **The number** is an average: how many times the usual minutes the jobs of this person at this step took. The first real job counts one part in 4, the next one in 5, and from
  the 27th on each counts one part in 30. So old jobs are forgotten, and the number follows somebody who gets faster or slower. The speed is 1 divided by it, with two decimals.
- **Rounding up**: a job that took 10 minutes on the clock counts as 9.5, because its minutes [were rounded up](#how-long-a-step-takes).
- **Several people** at a large machine: the job takes as long as the slowest needs, so it only counts for whoever everybody took for the slowest until then. For all of them if
  they were taken to be equal. The same for several steps in one go, also for one that the bike skips: whoever is slower at it is slower in the whole job.
- **A stopped job** says nothing about speeds. How much of the work is left can be seen, in minutes at speed 1.0, and not how long the person who began would still have needed.
- **To give out work, never to judge** ([D-064](../kb/04-decisions.md)): the report only says how far the learned speeds are from the true ones on average, and names nobody.

## Past jobs

A table with the jobs that people really finished, as every spreadsheet saves it (`.csv`). With it everybody starts with the speed that those jobs show, by the
rules above. **Nobody needs one**: without it everybody starts as average, and is known after some days. It is only for a factory with `learned_speeds`.

```sh
uv run bikefactory run --week 1 --pool tuning --days 10 --rule expert --factory data/factory-with-learned-speeds.json --past-jobs data/sample-jobs.csv
```

```
Person,Step,Model,Day,Minutes
Adam,Cut,City,2026-03-02,7
```

- One line is one person, one step and one bike. **Minutes** are whole ones, without the change of colour. Columns, dates and what is between two cells are as for
  [past orders](#past-orders).
- **The order of the days counts**, because old jobs are forgotten. The lines can be in any order; those of the same day count from the top down.
- **Refused**, with each line and its reason, and then nothing is played: a step or model that the factory doesn't have, a step that this model never has or that this person can't
  do by the factory file, and what is no date or no whole number.
- **Left out**, and it says how many: jobs of people who don't work here (they may have left), and minutes that can't be right, which is more than 5 times the usual ones or less
  than a fifth. Then the clock was not stopped, or somebody else had begun the job.
- **Also left out: every step that a [large machine](#large-machines) does.** The table doesn't say who worked together, and on how many bikes. So it is of little use to the mega
  factory, where only Decals has no large machine.

## Ill people

```sh
uv run bikefactory run --week 1 --pool tuning --rule expert --factory data/factory-with-ill-people.json
```

Every worker is ill now and then ([D-070](../kb/04-decisions.md)): with 40 people about one is missing each day. `data/factory.json` doesn't have it, because the
published network never learned with it, and plays exactly as if this didn't exist.

| Field of `illness` | Meaning | Example |
|---|---|---|
| `days_a_year` | working days that each worker is ill, on average; a year has 260 of them, because nobody goes on holiday here. At most 100 | `7` |
| `working_days` | how long each time, from `shortest` to `longest`, each as likely | `{"shortest": 1, "longest": 5}` |
| `where_from.<entry>` | "invented", or where it was found, as for `money` | |

- **Drawn before the run**, for each person with luck of their own. So every method meets the same ill people on the same days.
- **Known when the factory opens**, for all shifts of that day. Nobody is told how long it lasts, so no plan counts on somebody ill before that person is back.
- **Whoever is ill does nothing**: no job, no help at a large machine, no [waiting on purpose](#waiting-on-purpose). The wage is paid all the same, also to a
  [seasonal person](#seasonal-people) who was asked for.
- **The report says who was missing, and when.** It never adds up the days of a person ([D-064](../kb/04-decisions.md)). Not missing: a seasonal person who was not asked for, and
  anybody once all bikes are finished.
- **Mechanics are never ill here.** With one in each shift, a real factory makes sure that somebody takes over, from the other shift or from another firm.

## Lessons

```sh
uv run bikefactory show factory --factory data/factory-with-lessons.json
```

Somebody who knows a step can show it to somebody who doesn't ([D-069](../kb/04-decisions.md)). `data/factory.json` doesn't have it, and plays exactly as if this didn't
exist. In `data/factory-with-lessons.json` people are ill too: that is when somebody more who can do a step helps most.

| Field of `lessons` | Meaning | Example |
|---|---|---|
| `lessons_needed` | after so many the learner may do the step alone | `20` |
| `takes_percent_longer` | a job with a learner, compared with the same job without | `50` |
| `first_speed` | of the first job alone. Everybody else has a speed around 1.0 | `0.7` |
| `jobs_to_usual_speed` | after so many jobs alone the speed is 1.0. It rises a little with each | `100` |
| `where_from.<entry>` | "invented", or where it was found, as for `money` | |

- **A lesson is a real job**, done by somebody who knows the step, with somebody of the same shift who doesn't. Both are busy until it ends. A job of 9 minutes takes 13.5, so 14.
  A change of colour before it takes no longer than usual.
- **Who learns along is a choice.** It is asked right after a job was chosen, if somebody is free who could learn, and nobody is always an answer. The simple rules and the
  expert rule never teach anybody.
- **The genetic algorithm and the network** learn to answer it, if they learn in a factory with lessons. They see ten things about each person who could learn: how much
  busier than others those of the shift are who can do the step, and how many of them are ill today; how many lessons this person has had, and the furthest of the others; how many
  steps this person knows; how much longer the job takes; how much work waits at the step, and where else this person is needed; the days left with new orders; and one that is
  always 1. Nobody tells them which lesson is wise.
- **It takes a clear yes**: a sum above 1 for the genetic algorithm, a score above 0.1 for the network. It is asked about 21,000 times in a run, and whoever says yes by habit makes most jobs
  half as long again. Of 48 sets of small random weights, put on top of the expert rule, all gave lessons if more than 0 was enough, and lost $24,125 ± 4,057 a week. Above 1 it was 22 of 48.
- **A lesson can pay within 3 weeks.** On 300 tuning runs of `data/factory-with-lessons.json` the expert rule earned $1,650 ± 287 a week more, 7%, if one more person in each shift was shown how
  to sand from the first day on. Only two in each shift can do that. If nobody was ever ill it was $328 ± 218 (200 runs).
- **After the last lesson** that person does the step alone from the next choice on, also at a large machine, and can show it to others. The first job is done at speed 0.7, the
  second at 0.703, and the 101st at 1.0. A finished job counts, whoever began it.
- **Only a whole job is a lesson.** If the machine breaks in the middle it doesn't count, and what is left is done without the learner: 7 minutes left are 5. Nobody learns
  from such a rest either.
- **Not at large machines**, which already need several people who know what they do. And mechanics learn nothing.
- **At the end of a shift** a lesson goes on until the job is done, like every job. Both are paid for the time after the shift.
- **What somebody has learned stays** during the run, also after an illness, after weeks for which a [seasonal person](#seasonal-people) was not asked, and when the machine
  is converted or sold. The next run begins again with the factory file.
- **With [learned speeds](#learned-speeds)** nobody knows how fast a beginner is either. Everybody takes a beginner to be average, until the jobs alone show more. A lesson
  counts for nobody's speed.
- **The report** says who taught whom, in how many lessons, and who can do these steps at the end, in the order of the factory file. It ranks nobody
  ([D-064](../kb/04-decisions.md)).

## Hiring

In `data/factory-with-hiring.json` people can be hired and let go during a run, by number and never by name (D-064, D-078). The boss says it before the
run, or as a [what-if](#what-a-bad-day-costs):

```bash
uv run bikefactory money --factory data/factory-with-hiring.json --rule expert --week 1 --days 45 \
  --change "day 6: hire 3 for Weld in the morning" --change "day 30: 2 fewer in the evening"
```

| Field of `hiring` | Meaning | Example |
|---|---|---|
| `cost_to_hire` | for each person, paid on the day when they are asked for | 4700 |
| `weeks_until_start` | working weeks until they start, on a morning | 6 |
| `other_steps` | how many steps somebody new knows beside the one asked for. First those without which a [large machine](#large-machines) can't be worked at for that step, all of them; then those that the fewest of their shift know | 2 |
| `weeks_of_wages_to_leave` | paid to each one who is let go, on the day when they leave | 4 |

Somebody new is called "Worker 1", "Worker 2" and so on, is slow at first, like a learner after the last [lesson](#lessons), and gets faster with
each job: so the file needs `lessons`. They are ill as often as everybody else. Their wages are paid from their first day on, and the report says who came
when. No method asks for people yet, and in `data/factory.json` and on the website nobody can.

With "2 fewer in the evening" the last who came leaves first, on that morning. A job that somebody is at, they finish. Whoever is needed so that the
shift can still do a step stays: the only one who knows it, or one of the four whom a [large machine](#large-machines) needs. If fewer can leave than
asked, the report says so. Who is how fast plays no part. Seasonal people are not let go, and new ones who haven't started yet come all the same.

## Large machines

A machine does one step for one bike with one person. One that does more says so
([D-063](../kb/04-decisions.md)). `data/tiny-large-machines.json` has two of them:

```json
{ "id": "tube machine", "step": "Cut", "also": ["Weld"], "in_one_go": true, "minutes": 24 }
{ "id": "paint tunnel", "step": "Paint", "bikes": 3, "people": 2, "minutes": 32, "colour_change_minutes": 15 }
```

| Field | Meaning | Left out |
|---|---|---|
| `also` | the other steps that it does | only `step` |
| `in_one_go` | `true`: all its steps in one job for the same bike. They follow each other, and `step` is the first. `false`: one of them at a time | `false` |
| `bikes` | the most bikes in one job, integer, > 0 | 1 |
| `people` | how many workers a job needs, integer, > 0 | 1 |
| `minutes` | of a job at speed 1.0, whatever goes in, integer, > 0 | as long as on ordinary machines: the steps of a bike add up, and the bike that takes the longest counts |
| `colour_change_minutes` | of a change of colour, integer, > 0; only where bikes are painted | `paint_change.minutes` |

**What the game decides:**

- **Several bikes** wait for the same step, and start and end together. Nothing goes in or out in between. Where they are
  painted, all have the same colour. After the job they leave in the order in which they arrived, as far as there is
  [room](#room-between-the-steps). The machine is blocked until the last one is off.
- **Several people** all stay until the job ends, also after their shift. Each knows every step that the machine does in one go.
  The slowest one, at the slowest of the steps of this job, sets the speed. After the first step of the job that is also one that the bike skips.
- **A machine that does two steps in one go** also takes a bike that only needs one of them, for as many `minutes`. All the
  material for both steps must be there at the start.
- **If it breaks, each bike keeps its share of the job that is left** ([D-022](../kb/04-decisions.md)), and its material. Somebody goes
  on with it at any machine that does the same steps in one job. Half left is half of what that machine needs: half of a tunnel's
  400 minutes are half of a booth's 25. The bikes don't have to go in together again. In a job with several the one that
  needs the longest counts, so with one new bike the tunnel takes the full time. Where a job is about more steps, or
  fewer, it begins again: half of "cut and weld in one go" is no half of a cut.
- **Places before a step** are counted per machine and per bike that goes into it. With 2 per machine, a tunnel for 12
  bikes has 24.
- **A machine that does one of its steps at a time** is never blocked by a bike that goes to a step which it still does
  itself. If that area is full, the bike is put aside there. Else the machine could wait for ever for room that only it can make.
- **Carts**: one ride takes all the bikes beside a machine that go to the same step and have a place there.
- **Money**: an hour of the machine costs the same, however full it is. The bikes share it, to the cent.
- **Such a machine is never [converted](#converting-a-machine)**, and no other one becomes one like it. The ordinary machines for
  the same steps still can be. Where a rule or a fact asks whether a step keeps a machine that works, a large one counts.

**What the method decides**: which job starts, who else comes, then one bike after the other goes in, or the machine starts with
room left. It can also keep people for such a machine, or wait until more bikes are there, where people may
[wait on purpose](#waiting-on-purpose).

**What each method does.** The three simple rules add whoever is the quickest, and fill the machine up with the bikes that
they would start first. The expert rule does too, with its marks. A large machine gets more marks, the more bikes go in for each person, and
the shorter it takes. For whoever asks how busy a step is, it works like several ordinary machines: a tunnel that paints 12 bikes
in 40 minutes, where one bike takes 25 in a booth, like 7.5 booths.

The genetic algorithm and the network get 4 facts more about a job, and 8 about the next bike that could go in. It
goes in unless the sum or score is below 0 (for the network: below -0.1). So a new network fills every machine up, until it learns when not to. One that
learned without these facts always does, and `run` says so.

## The mega factory

```sh
uv run bikefactory show factory --factory data/mega-factory.json               # its machines, its people, and where each number is from
uv run bikefactory run --week 3 --pool tuning --factory data/mega-factory.json --rule expert
```

`data/mega-factory.json` builds 1,250 bikes a day, 5 times the small factory, with about as many machines: 32 instead of 30
([D-062](../kb/04-decisions.md)). All but the tables for decals are [large machines](#large-machines). The file only says what
differs from `data/factory.json`. `where_from` says for each of these entries whether its numbers were found somewhere, come from the small
factory, or are invented, and `money.where_from` does it for the prices. How many machines, places and carts it needs was found by
playing: [what that changed in the first plan](../research_notes/mega-factory/README.md#what-playing-changed).

- **With material that is used up**, the numbers of `data/factory-with-stock.json` don't do. Its 240 m³ are refused. With 1,200 m³, 5 times as
  many, material runs out and a week earns less than half. With 1,550 m³ and `buy_for_days` 2 days longer for each material, nothing is
  missing (3 tuning runs, expert rule). The reputation needs no other numbers.
- **The settings of the expert rule** and the published network and genetic algorithm were made for the small factory. They can run this one, and `run` says so.

## Machines to buy

```sh
uv run bikefactory show machines                                                         # the examples
uv run bikefactory show machines --factory data/mega-factory-with-machines-to-buy.json   # with large machines
```

Each entry of the list `machines_to_buy` is one machine that the factory can buy ([D-058](../kb/04-decisions.md)). **The prices in
`data/` are examples.** To see your own, copy the file inside `data/`, change them, and name it with `--factory`.
No method buys anything. You decide it before a run, one sentence for each machine:

```sh
uv run bikefactory run --week 3 --days 20 --factory data/factory-with-machines-to-buy.json \
  --change "day 6: buy Gear bench for row 4, column 8" \
  --change "day 8: move weld-2 to row 7, column 8" --change "day 9: sell cut-3"
```

- **Buy**: it is paid that morning. It is delivered `there_after_working_days` later, stands on the map from then on, and
  whoever knows its step uses it. It breaks down as often as the others.
- **Move**: the machine ends its job, then stands still for `moving_takes_hours`, while the factory is open: 2 for a
  bench, 40 for a paint booth. A machine that no offer is for can't be moved or sold.
- **Sell**: the machine ends its job and leaves as soon as another one works at its step. Then you get `sold_for`, and its
  square is free. If only one machine is left for a step, no method converts it to another step any more.
- `show floor` shows rows, columns and the names of the machines. Without a map, leave out the place.
- If one can't be done, nothing is played, and you read why: the square is taken, a machine or a door could not be reached
  any more, the money is not enough, or no machine would be left for a step that a bike needs.
- **The money**: a machine lasts much longer than a run. So the price goes out, and what the machine is still worth at the end
  comes in. All machines together lose `wear_of_the_machines` a day, and each has a share of that by its price. In the small
  factory with seasons they last about 8 years (D-076), so a new Gear bench for $5,000 loses about $2.50 a day. A sold machine takes its
  worth with it: what it costs new, less what it lost since the first day. So a sale brings less than it costs, however short the run is.

```json
{ "id": "Paint booth", "step": "Paint", "price": 35000, "sold_for": 10500, "there_after_working_days": 40,
  "moving_takes_hours": 40, "where_from": "our supplier" }
```

| Field | Meaning |
|---|---|
| `id` | what you call it; no two have the same name |
| `step`, and for a large one `also`, `in_one_go`, `bikes`, `people`, `minutes`, `colour_change_minutes` | what it does, as for the [machines of the factory](#large-machines) |
| `price` | in the currency of `money`, > 0, at most 100,000,000 |
| `sold_for` | what one gets for such a machine, 0 or more, never above `price` |
| `there_after_working_days` | from the order to the delivery, integer, 1 to 1000 |
| `moving_takes_hours` | how long such a machine stands still when it is moved, integer, 1 to 1000 |
| `where_from` | where these numbers were found, or "invented" |

Beside the list, both optional: `money_to_invest`, what you can spend on machines in a run (a sale adds to it; invented in
`data/`), and `planned_changes`, the same sentences as after `--change`. They happen in every run in this factory. "My factory"
on the website writes them into the file, so the website and `bikefactory run --pool website --week 1` play the same.

A method that learned in a factory is still made for it when these offers change, because no method buys a machine
([D-059](../kb/04-decisions.md)).

### Which one to buy first

```sh
uv run bikefactory advice                    # run by the expert rule, in data/factory-with-seasons.json: 2 minutes with 6 cores
uv run bikefactory advice --rule network     # by the network: 4 minutes. --runs 256 halves the margin of error, and takes 4 times as long
uv run bikefactory advice --runs 20 --factory data/mega-factory-with-seasons.json   # 11 minutes, and wide margins
```

Every purchase and every sale is tried ([D-059](../kb/04-decisions.md)): the same tuning runs are played with that machine and without
it. The best one stays if it clearly pays, and then all are tried again with it there, until the money is spent or the best one
doesn't clearly pay any more, 4 times at most. "Buy nothing" is an answer too. The rules are in `rust/src/advice.rs`.

- **Extra profit a week** of a purchase: what the machine brings, less what it wears off. It is there from the first day, so how long
  the delivery takes doesn't change it. More than nothing means: the price comes back before the machine is worn out.
- **Extra profit a week** of a sale: the money for it, spread over the weeks that the machine would still last, less what it no
  longer brings. The money alone, in a run of three weeks, would make every sale look good.
- **Paid back in**: weeks from the order on. For a purchase, those until the delivery and then the price divided by what the machine
  brings. For a sale, how long it takes until the wear that is saved, less what the machine no longer brings, makes up for what a new
  one would cost more. That is also when `run --change "day 1: sell …"` starts to show a profit.
- **Which runs**: some only choose the best one, and twice as many others judge if it clearly pays. Only what these say is shown.
  Whoever tries 20 things finds a lucky one: so if another machine seems to pay in the table, ask again with more runs. Among both a
  quiet season comes as often as a busy one.
- **Who runs the factory** matters: what one method can use, another one can't. So ask with the one that you want to work with.
- **What it doesn't see**: nobody is hired, so where people are missing a machine brings nothing. Nobody learns the new factory.
  A run has three weeks of orders: where a busy season lasts longer, bikes pile up, and a machine that they wait for is worth more.
- **The place**: the free square that is the closest to where the bikes wait for its step.

## What a bad day costs

```sh
uv run bikefactory whatif --change "3 of 5 welding machines down for 4 hours"
uv run bikefactory whatif --change "day 6: Noah is ill for 5 days" --change "day 8 at 14:00: 10 more rush orders"
```

The same tuning runs are played as they are and then with the change, by the expert rule and by the network
([D-041](../kb/04-decisions.md)). The difference is what it costs in a week, spread over the three weeks of a run. The rules are in
`rust/src/surprises.rs` and `rust/src/what_if.rs`.

| Sentence | What happens |
|---|---|
| `3 of 5 welding machines down for 4 hours`, `weld-1 down for 3 days` | they stand still for exactly so long, nights included. A job stops, and what is left of it can go on at another machine ([D-022](../kb/04-decisions.md)). `3 of 5` are the first three in the factory file. |
| `weld-1 has a large breakdown` | one more of the breakdowns that happen by themselves: `small`, `medium` or `large`, as long as the factory file says. Our mechanic has to repair it, and whoever runs the factory sends him ([D-023](../kb/04-decisions.md)). A machine that is broken already can't break again. |
| `Noah goes home` | a worker or a mechanic is gone from that minute until the next morning. A job in hand is still finished, as after a shift. A mechanic lets go of the repair in hand, and whoever comes next goes on with it. The wage goes on. |
| `Noah is ill for 5 days`, `Noah leaves` | a worker or a mechanic is missing from the opening on, for so many working days or for good. The wage of both goes on: whoever comes instead is paid too. |
| `10 more rush orders` | they come on top of the others, with sizes, models and deadlines drawn as for other rush orders. They come whatever the reputation is. |

- **When**: `day 8:` or `day 8 at 10:00:` before the sentence. That is also what counts if you leave it out. Day 1 to 15: on these
  days orders come. A machine can also break on the days after them, in which the last bikes are finished.
- **A surprise**: nobody knows it before. The machine and how long it will be down are known as soon as it stops. How long somebody will
  be ill, nobody knows.
- **The repair** of a machine that is down in a what-if is not done by the own mechanics, and what it costs is not in the money. If the
  machine was broken already, its repair goes on after that time.

### In the website

A visitor clicks a machine and breaks it: the week of the website is played again with that sentence, from the next minute on. Everything
before that minute stays as it was, event for event. A panel says for the network and for the expert rule what the whole run earned and
how many bikes were late, with and without the changes. It is one run, so luck is part of it. The terminal says the same:

```sh
uv run bikefactory whatif --week 4 --change "day 3 at 10:01: weld-1 has a large breakdown"
```

## If somebody is ill or leaves

```sh
uv run bikefactory without Noah             # gone for good: half a minute with 4 cores
uv run bikefactory without Noah --days 5    # ill for a week
```

On the website, a click on a person opens the same: what this person knows and does now, who can take over, and both questions
(`web/src/person/`). It plays the same 32 runs with half of the cores of the computer, so the numbers are those of
`without` with `--rule` set to whoever runs the factory there.

What it costs, who of the same shift can take over each step, which steps only one or two people of the shift know, and which lesson helps most
([D-064](../kb/04-decisions.md)). The rules are in `rust/src/absence.rs`.

- **What it costs**: the same tuning runs are played with and without this person. Whoever is ill is missing from the second Monday on, and the costs are all of it.
  Whoever is gone is missing from the first morning on, and the costs are those of a week.
  A factory that still has time until its orders are due may finish them all on time, but it pays more days of wages and rent for them. So it also says how many working days
  longer they take.
- **The wage still counts as paid**, also for whoever is gone, because whoever comes instead is paid too. So the number says what the work is worth, and `whatif` above counts the same
  way.
- **If it isn't clear that it costs anything**, only that is said, and how much it could be at most. Nothing here ranks people, or says that the factory would be better off
  without somebody.
- **Which lesson**: for each step that nobody or one other person of the shift knows then, somebody of the shift who doesn't know it learns it, 20 lessons at most. The
  same runs are played again without the missing person, and the learner knows the step from the first day on, always at the `first_speed` of [lessons](#lessons).
  A fourth as many other runs choose the best one, so few that another learner could be nearly as good. The lessons themselves are not played. Where the file has no `lessons`, those of `data/factory-with-lessons.json`
  count.
- **No lessons** at large machines, for repairs, or for seasonal people, who are not always there.

## Waiting on purpose

```sh
uv run bikefactory run --week 3 --rule network --factory data/factory-with-waiting.json
```

A tunnel that needs 4 people never gets them if everybody who comes free is sent to another job at once. With
`"people_may_wait": true` there is one more answer beside the jobs: **start nothing more now**. In `data/factory.json` it is
`false`, and then all play as if this didn't exist.

- **One job after the other**: a method starts what it wants to start, and then says so. Everybody who is still free and could
  do one of the jobs that are left waits on purpose. That is enough to keep people for a tunnel, or bikes: the
  jobs of the tunnel are in the same list.
- **The mechanics** are asked before the jobs, in the same way. When they wait, the jobs are still asked about.
- **It counts until something changes**: a job or a repair ends, a bike arrives, a cart fetches one, a machine breaks, a part is there,
  a shift begins, or somebody who waits goes home. Then the same question comes again, never twice in one minute.
- **A run always ends.** Whoever never starts anything reaches the last evening, and pays for every bike that is not finished.
- **Who waits.** A method that never learned it never does, and neither do the simple rules.
- **When the expert rule waits**: it doesn't change the colour of a machine if another one that has the right colour already should be free
  within 2 times the minutes that the change takes. That is 16 minutes in the small factory, and 30 before a tunnel of the mega factory. The
  bike waits for that machine, and whoever could paint it takes another job, or waits too. A machine is free when the plan says so: it can
  take longer. Its mechanics never wait.

What that brings the expert rule, in dollars a week, on normal tuning runs that chose nothing (small: 7001 to 7100, mega: 7001 to 7024):

| Orders | Small factory | Mega factory |
|---|---|---|
| few: 130 bikes a day, 650 in the mega factory | +3,935 ± 145 | +6,241 ± 311 |
| 200, 1,000 | +4,556 ± 332 | +2,642 ± 248 |
| as in the files: 250, 1,250 | +3,845 ± 450 | +2,791 ± 1,095 |
| many: 270, 1,350 | +4,014 ± 293 | +2,433 ± 1,417 |

**What an AI knows about it**: 15 facts more about a job and 6 about a repair. Only plans count, as anybody in the factory
could know them: how long a job really takes, what will break and which orders come is in none of them.

- **The job itself**: the time that its bike can spare, its length, how much work waits at the step.
- **A better machine or person**: the length of the colour change, when another machine in the right colour is free, when a bike
  comes in the colour that would be lost, and how much faster somebody is who is free within the hour.
- **Something more important**: how pressing the bikes are that come to this step within the hour.
- **This large machine**: how empty it would run, how much of that the bikes on their way could fill, and when the first of them comes.
- **Another large machine**, the one that this worker could start at the soonest: how many people it still lacks, when it could
  start, and how full.
- **The repair**: its length, how much of it is too long for the shift, how much work waits for the machine, when the part of another
  machine comes, and how much work waits for that one.

It answers for each job alone: is this one better started later? It goes down from the best job to the first one that is not. If there
is none, nothing starts now. For the genetic algorithm more than 0 is a yes, for the network [more than 0.3](#how-it-learns).

`run` says how often and how long people waited, all workers or all mechanics together. On the website, a machine that stands still
says when somebody who could work there waits on purpose.

## Room between the steps

`"waiting_places_per_machine": {"Weld": 2}` with 5 welding machines means that 10 bikes can wait
before Weld ([D-030](../kb/04-decisions.md)). A bike waits on paper until its first job starts, and takes no place before that. So a
limit on a step where every bike begins would change nothing, and is refused.

- **Blocked**: a job ends and the next area is full. The worker is free, but the bike stays on the
  machine, which can do nothing else.
- **Who gets a free place**: when a waiting bike is started, the bike that has been blocked the
  longest takes its place, in the same minute (where [bikes may wait beside their machine](#bikes-beside-their-machine),
  first one whose leaving frees a machine). Of those blocked since the same minute, the one that
  arrived first. When several jobs end in the same minute and there is one place, it goes to the bike
  that arrived first, too.
- **Put aside**: a bike whose machine breaks in the middle of a job goes back to the area before that
  step, even if it is full. It counts there, so nobody else gets in until there is a free place.
- **A blocked machine can break.** Its bike still leaves when it gets a place. If the repair ends
  first, the machine is blocked again.

Example: one place before Weld, one machine to cut (24 minutes) and one to weld (72). O1 is welded
from 08:24 to 09:36, O2 takes the place at 08:48, O3 is cut by 09:12 and blocks the machine. At 09:36
O2 is started, O3 gets the place, and O4 can be cut.

The factory can't stay stuck for ever: bikes only move forward, the last step always lets them out,
and every step has a worker who can do it. Carts change nothing about that: a ride only begins when a
place is kept at its end, so a cart never waits with a bike on it.

`bikefactory run` shows it in three ways. Two of them only appear if the factory has limits or carts:

- **The machines of each step**: busy, blocked, broken and idle are shares of the hours with a shift on
  and add up to 100%, give or take rounding. A machine that is blocked and broken counts as broken.
- **The worst jams**: a jam is a time when, without a break, at least one bike was blocked before the
  same step. **Lost** adds up what its blocked machines lost, in hours with a shift on. The machines
  are often those of earlier steps, up to several steps back. **Waited for** says what was missing: room at
  the next step, or a cart. With "a cart", the bike had its place, but the one before it still stood beside the
  machine, where only one can wait to be fetched ([the carts](#the-carts)).
- **The journey of an order** (`--order`) says until when it was blocked.

## The map

```sh
uv run bikefactory show floor             # the drawing, and what each sign means
uv run bikefactory show floor --from C1   # how far it is from machine C1 to everything else
```

`map.squares` is a drawing of the hall, seen from above ([D-036](../kb/04-decisions.md)). This is the
tiny factory:

```
#   #   #   #   #   #   #
IN  .   .   .   .   .   #
#   c   C1  w   W1  .   #
#   a   A1  p   P1  .   #
OUT .   .   .   .   .   #
#   #   #   #   #   #   #
```

| Sign | What is on the square |
|---|---|
| `#` | a wall; the edge of the drawing is walls and the two doors |
| `.` | an aisle: free floor where carts drive |
| `W1`, `W2` | the first and the second machine of that step in the list `machines` |
| `w` | the waiting area of that step. The first step has one too: a bike is put aside there when its machine breaks |
| `IN`, `OUT` | the doors where frames come in and finished bikes leave |

**To move a machine**, swap its sign with a `.` or with another sign. Nothing else has to change. Signs
have at least one space between them; more spaces only make it easier to read.

A cart drives up, down, left and right, on aisles only, and gets to a thing from an aisle beside it.
**The distance** is the number of squares of the shortest way, times 6 m. From C1 to A1, right behind it:
1 up to the aisle, 3 to the right, 3 down, 3 to the left, 1 up to A1. 11 squares, 66 m.

A map is refused if a square holds two things, if something is missing, there twice, outside the
walls, or if nobody can get to it from the door IN. The message says what and where; rows and
columns count from 1, walls included, as in `show floor`.

A file without `map` is valid. A map without carts is only a drawing: bikes jump to their next step.

## The carts

`"carts": {"number": 4, ...}`: 4 carts bring each bike to its next step, one bike or order of two at a time
([D-035](../kb/04-decisions.md)). Without `carts` a bike is there at once, as before there was a map.

1. **A place first.** A job ends, and a place in the next area is kept for the bike. If none is free, it
   stays on its machine and blocks it, [as always](#room-between-the-steps).
2. **Beside the machine.** With its place, the bike leaves the machine at once and waits on the exit
   spot beside it. The machine is free. There is one spot: if the bike before still stands there, the
   next one stays on the machine, blocks it, and keeps its place meanwhile. In some factories a bike
   [without a place](#bikes-beside-their-machine) may wait on that spot too.
3. **The nearest cart fetches it.** Of all idle carts and waiting bikes, the two that are the closest
   go together. Of equal ones, the bike that has stood there the longest, then the one that arrived in
   the factory first, then the first cart. Nobody chooses this, no rule and no network.
4. **On the way.** The cart drives there empty, then with the bike, then waits where it unloaded. The bike can be
   started when it arrives.

- **The minutes**: the metres of both ways, divided by `map.metres_per_minute`, then rounded up. 90 m to
  the bike and 90 m with it are 1.5 and 1.5 minutes: the cart takes the bike after 2 minutes and is there after 3.
- **In one minute** carts arrive first, then jobs end, then repairs, breakdowns and new orders. Idle
  carts set out last. Whoever chooses comes after that, and a bike that gets a place through a choice may
  get its cart at once.
- **No ride** for an order that starts, which is on paper until then, and none after its last step. A bike put
  aside by a breakdown needs none either.
- **In the evening** carts drive on until every bike with a place is there. The next job starts in the morning.
- **A machine that breaks** does not hold back the bike on its exit spot. A cart never breaks. In the morning of the first
  day all carts stand at the door IN.

The state of the factory holds the kept places, the bikes on their way and the carts, with the minute they
arrive. The three best methods use the kept places and the [usual minutes of the ways](#the-rules).

Example: the tiny factory with one cart and squares of 30 m, half a minute each. O1 is cut by 08:17. The cart
comes from IN, 3 squares, and is there at 08:19. It brings the bike to `w`, 3 squares more, at 08:20.

`bikefactory run` says how much of the shift hours the carts were driving, how far they and the bikes went,
and how long a bike waited until its cart came. `--order` shows each way of one bike.

## Bikes beside their machine

`"bikes_may_wait_beside": true`, as in `data/factory-with-bikes-beside.json` ([D-075](../kb/04-decisions.md)). Today's rule: a
finished bike for which there is no place before its next step stays on its machine, which can do nothing else. Each
morning, before the first job, somebody says for the whole factory whether such a bike **may wait beside its machine**
instead.

- **With a yes** the machine goes on. The bike stands on the exit spot, without a place anywhere. There is room for as
  many bikes as the machine works on at once, so one beside an ordinary machine. If that is taken, the next finished
  bike stays on the machine.
- **When a place gets free** before its next step, the bike has it, and a cart fetches it like any other. A free place
  goes first to a bike whose leaving frees a machine, then to the one that has waited the longest.
- **A bike on a machine whose spot holds a bike without a place** gets no place itself, for it could not leave.
- **With a no** nobody is put beside from then on. Those who stand there stay until they have a place.
- **A machine is not [converted](#converting-a-machine)** while a bike waits beside it for room: made for the step
  that the bike waits for, it could block its own way.

Who says it: the expert rule by a setting that is the same every day (`bikes_may_wait_beside` in
`data/expert-rule.json`, chosen for the small factory), the genetic algorithm and the network from four facts: the
season, the share of the waiting places that are taken, the share of the machines that are blocked, and one that is
always 1. It takes a clear yes: a sum above 0.5 for the genetic algorithm, a score above 0.1 for the network. The
simple rules say no, and so does an AI that never learned it. The published ones never did.

`bikefactory run` says on which days the bikes might wait there:

```sh
uv run bikefactory run --week 3 --factory data/factory-with-bikes-beside.json --rule expert
```

## Breakdowns and several days

The breakdowns of a run are drawn from a seed before it starts, from the numbers above: at any
minute between the first shift and midnight, on any machine. One that falls on a machine that is
still broken is ignored. ([D-023](../kb/04-decisions.md))

The wait for the part starts when the machine breaks. A mechanic can only be sent once the part
is there, then does all the hands-on work. A repair stops when the mechanic's shift ends, and is
offered again to the next one with its minutes left, unless the mechanic [stays](#a-mechanic-who-stays). One who was
[called in](#a-mechanic-who-is-called-in) ends it, and nobody else can take it meanwhile.

A run can be several day files in a row. Its times count from the first morning, so 08:00 on the
second day is minute 1440, and the ids become `day 1 O1`, `day 2 O1`. What is not finished at
midnight goes on the next morning; after the last day it stays unfinished.

## Who checks a factory

Only the Rust code knows what makes sense in a factory, so the terminal and a web page refuse the same ones with the same
words ([D-068](../kb/04-decisions.md)). It gets a factory as its file describes it, and answers with every mistake: the place,
and a sentence.

```python
bikefactory_core.factory_mistakes(factory)
# [("workers.Ana.shift", "unknown shift 'Night' (known: Day)")]
```
```js
factoryMistakes(factory)
// [{ place: "workers.Ana.shift", sentence: "unknown shift 'Night' (known: Day)" }]
```

- **A new rule** is a function in [`rust/src/check.rs`](../rust/src/check.rs), and its name in the list `RULES` there. That is
  all.
- **A new limit** goes beside its entry in [`rust/src/format.rs`](../rust/src/format.rs). Then `uv run bikefactory schema` writes
  it into the schema, so that an editor knows it too.
- **A new entry** needs its line in `format.rs`, and its name and type in `src/bikefactory/factory.py` for the Python code
  that uses it.

An entry that is missing, or a text where a number is needed, is said first, and the rules wait until the file can be read.
What stays in Python is about reading the file: that it is JSON, that no key is there twice, and `same_as`.

From the same file, [`rust/src/numbers.rs`](../rust/src/numbers.rs) makes the numbers that the simulator works with: "Ana" becomes
worker 0, and a dollar 100 cents. Python (`factory_numbers`) and a web page (`pageNumbers`) ask it, so a factory plays the same
in both. A new entry that the simulator needs gets its line there.

`make rust-page` opens a page that checks a file in the browser. It can't follow a `same_as`.

## What the schemas cannot check

A file can pass its schema and still be refused by the loader.

Factory file:

- in `machines_to_buy` no name is there twice, each step exists, enough people can work at a large machine, and none
  is sold for more than it costs
- names are not only whitespace, and stay unique after NFC normalisation
- a shift ends after it starts, and does not go past midnight
- every step named by a machine, model, worker, `paint_change` or `waiting_places_per_machine` is
  listed in `steps`
- a step in `waiting_places_per_machine` is one that some bike reaches from an earlier step
- a [large machine](#large-machines) makes sense: steps in one go follow each other, enough people who know them are there
  at the same time, and only one that paints has `colour_change_minutes`
- everything on the map can be reached ([the map](#the-map)), and there is a map if there are carts
- every shift named by a worker or a mechanic is listed in `shifts`
- `steps` and `machines[].id` have no duplicates
- every step that a bike needs has at least one machine and one worker
- there is a mechanic if machines can break down
- a worker and a mechanic do not have the same name
- `shortest` is not above `longest`
- `orders_by_size` has whole numbers of bikes, 1 to 100, and `last_arrival` is after the opening
- `new_orders.colours` has no duplicates
- what `stock` names exists, each bike that costs material needs some of it, and the warehouse holds all that is bought up
  to `buy_for_days`
- `stock`, `reputation` and `machines_to_buy` need `money`, and `where_from` says where their numbers are from

Day file:

- names are not only whitespace
- every `model` exists in the factory file
- order ids are unique (after NFC normalisation)
- `seed` or `source` is present and not `null`
- a clock text is not earlier than the day start
- the deadline is not before the release
- each order has one of the factory's colours, if paint is bought for each colour
- integers are written without a decimal point (`8`, not `8.0`). In a factory file both are the same number

Both files:

- no key appears twice in an object
