# Data format

Two JSON input files, UTF-8. Unknown fields and repeated keys are rejected.

**Names** (steps, machine ids, models, workers, day and order ids, and `source`) must not
be blank or hold a lone surrogate such as `"\ud800"`. They are normalised to Unicode NFC
on load, so the two ways of writing "é" are one name; two names that become equal this way
are duplicates.

| File | Schema | Loader |
|---|---|---|
| [`data/factory.json`](../data/factory.json) | [`schemas/factory.schema.json`](../schemas/factory.schema.json) | `load_factory` |
| [`data/days/*.json`](../data/days/sample-day.json) | [`schemas/day.schema.json`](../schemas/day.schema.json) | `load_day` (needs the factory) |

The schemas are generated from the pydantic models
([D-008](../kb/04-decisions.md)). Do not edit them by hand:

```sh
uv run bikefactory schema          # write them
uv run bikefactory schema --check  # exit 1 and name the file if one is stale
```

Run both from the repository root: without a `schemas/` folder they exit 2.

## Factory file

| Field | Type and unit | Example |
|---|---|---|
| `day.start` | `"HH:MM"`, 24-hour clock | `"08:00"` |
| `day.length_minutes` | whole minutes, > 0 | `480` |
| `orders_per_day` | integer, > 0 | `8` |
| `steps` | step names in production order | `["Cut", "Weld", "Paint", "Assemble"]` |
| `machines[].id` | machine name, unique | `"cut"` |
| `machines[].step` | the step it performs | `"Cut"` |
| `models.<model>.<step>` | base time for one bike, whole minutes, > 0 | `"City": {"Cut": 20, ...}` |
| `workers.<worker>.<step>` | speed factor, > 0, no unit; a missing step means the worker cannot do it | `"Ana": {"Cut": 1.2, ...}` |
| `score_example.on_time_bonus` | integer, points | `100` |
| `score_example.late_penalty_per_minute` | integer, points per minute late | `-1` |

How the score is applied is not decided yet.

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
| `orders` | at least one order, kept in file order | yes |
| `orders[].id` | name, unique in the day | yes |
| `orders[].model` | a model of the factory file | yes |
| `orders[].quantity` | 1 or 2 bikes | yes |
| `orders[].deadline` | time (below) | yes |
| `orders[].release` | time (below), earliest start | no, default `0` |

A time is either whole minutes from the day start (`360`) or a clock text (`"14:00"`).
With a day starting at `"08:00"` both examples mean the same moment. The loader stores
minutes. A deadline may be after the end of the day: the order is then simply late.

## How long a step takes

- **Rounding** ([D-009](../kb/04-decisions.md)): one bike takes `ceil(base / speed)`
  whole minutes, computed without float error. A speed of `0.8` means 80% of the
  base throughput, so the step takes 25% more time: City Assemble (35) takes
  35 / 0.8 = 43.75, so 44 minutes.
- **Batches** ([D-010](../kb/04-decisions.md)): a quantity of 2 moves through the steps
  as one batch and takes `quantity x ceil(base / speed)` (round first, then multiply).

## What the schemas cannot check

A file can pass its schema and still be refused by the loader.

Factory file:

- names are not only whitespace, and stay unique after NFC normalisation
- every step named by a machine, model or worker is listed in `steps`
- `steps` and `machines[].id` have no duplicates
- every step has at least one machine and one worker
- every model has a duration for every step

Day file:

- names are not only whitespace
- every `model` exists in the factory file
- order ids are unique (after NFC normalisation)
- `seed` or `source` is present and not `null`
- a clock text is not earlier than the day start
- the deadline is not before the release

Both files:

- no key appears twice in an object
- integers are written without a decimal point (`8`, not `8.0`)
