# 1. Source and replay

## What we built
A profile of 10.6M published LLM requests, then a seeded builder that turns them into gateway events in arrival order, with known delivery faults and an answer key.

## What to remember
- **Profile before modelling.** Comparing each day with every other day exposed ten copied days. A row count or null check would have passed.
- Failed requests have zero input tokens as well as zero output tokens, so the cost of failures cannot be measured here. Say so instead of estimating it.
- Randomness comes from hashing the event id with a seed. Adding a row does not change the fate of the others.

## Interview questions
1. *How did you find the copied days?* I matched second of day, model, tokens and type between days. Ten pairs match completely; the next best pair shares 12%.
2. *Could it be real traffic?* A quarter of a million requests repeating to the second and the token, a week apart, is not plausible. I cannot say why the file has it, only that it does.
3. *Why inject faults at all?* The published file is clean of delivery problems. Known faults let me measure what the pipeline misses.
4. *What is the weakness?* I wrote both the faults and the rules. The scores prove the rules work on these faults, not on ones I did not think of.
