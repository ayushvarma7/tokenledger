# 4. Reconciliation and gate

## What we built
Two outside checks (gateway counters, provider invoice), six rules, and publishing only when all pass.

## What to remember
- Tests inside a pipeline share its blind spots. A total from another system does not.
- A variance is only useful once it is split into causes that add up. Ours leaves zero unexplained.
- Write, audit, publish: a failed run leaves yesterday's correct tables in place.

## Interview questions
1. *Invoice above metered cost. Who is right?* Split the difference: copied days, held usage, price. Whatever is left is the real question. Here nothing is left.
2. *Is a zero residual suspicious?* It would be with real invoices. Mine is generated from the same source with two known errors, so zero shows the method is complete, not that real life is tidy.
3. *Why is 0.1% missing allowed?* Unreadable messages have no usage to count. The threshold sits above that known rate and far below a lost file.
