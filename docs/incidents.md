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
