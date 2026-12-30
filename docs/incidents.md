# Incidents during the build

Real problems, in the order they happened. Each one led to a permanent check.

## 1. Charges were $0.0019 lower than events
**Caught by:** the publish gate on the first cloud run (`charges_equal_events`: 8071.844290 against 8071.846212). Nothing was published.
**Cause:** `sum(tokens) * price / 1000000`. Spark limits decimals to 38 digits, and to fit the division it cut the result to six decimal places on every charge row.
**Fix:** one `usd()` macro that multiplies by 0.000001 with sized decimals. Charges and events have been exactly equal since.
**Lesson:** a tolerance of one cent would have hidden it.

## 2. A half-uploaded delivery looked complete
**Caught by:** first by the offset check (`expected offset 242040, found 442040`). The platform then retried the task by itself. By that time the uploaded files happened to be contiguous, so the check passed with only part of the data.
**Second catch:** the gateway counters: 2,179,536 of 5,288,173 requests missing. Nothing was published.
**Fix:** a `ready.json` marker uploaded last, and automatic retries switched off for the two checking tasks.
**Lesson:** no gaps is not the same as complete.

## 3. Publishing failed because candidates were views
**Caught by:** Delta refused to clone a view. dbt builds views unless told otherwise.
**Fix:** gold models are tables.

## 4. A separate review found controls that could not fail
Before release I had the code checked by an automated reviewer that had not seen how it was built. The numbers were right, but some controls would have missed real errors. Each fix has a test or drill that fails without it.

| Weakness | What would have slipped through | Fix |
|---|---|---|
| Any price difference counted as "explained" | An invoice at ten times the price | A price difference is explained only when it equals a real earlier price in the price book for the first N days after a change |
| Missing usage limited only by count over all months | A renamed model leaving a day of GPT-4 (about $1,100) unbilled | A second limit in dollars for every closed day and model |
| Invoice lines were inner joined | A bill for a model nobody used | Left join; the whole line is unexplained |
| A partition with no messages was not noticed | One sixth of the stream | The number of partitions is checked |
| Closed months were inner joined to the last publish | A closed month disappearing | Full join |
| Files landed just before a crash were never listed for upload | Lost usage, caught later as a gap | Each run lists every file not listed before |
| Copies proven late changed a closed month | January moving in February | The closed month keeps its charge and an open month gets a credit |

**Second catch:** after the credit rule was added, the gate refused to publish because January moved by $0.21. The rule had changed, not the data. The published tables were reset once, before release.
**Lesson:** a check that has never failed is not yet a check. `scripts/gate_drill.py` now damages real data once for each kind of error.
