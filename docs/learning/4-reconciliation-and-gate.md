# 4. Reconciliation and gate

## What we built
Two outside checks (gateway counters, provider invoice), seven rules, and publishing only when all pass.

## What to remember
- Tests inside a pipeline share its blind spots. A total from another system does not.
- A variance is only useful once it is split into causes that add up. Ours leaves zero unexplained.
- Write, audit, publish: a failed run leaves yesterday's correct tables in place.

## Interview questions
1. *Invoice above metered cost. Who is right?* Split the difference: copied days, held usage, price. Whatever has no named cause is the real question, and it blocks publishing.
2. *Is a zero residual suspicious?* Yes, always check what could make it non-zero. My first version put any price difference under "price", so it could never fail. Now only a price that was really in the book counts, and the drill shows a made-up price is blocked. The invoice is generated, so zero shows the method works, not that real invoices are tidy.
3. *Why is 0.1% missing allowed?* Unreadable messages have no usage to count. The threshold sits above that known rate and far below a lost file.
4. *How do you test a check?* Break the data on purpose and see that the right rule fails. `scripts/gate_drill.py` does this on the real tables without changing them.
5. *You find out in March that a January charge was wrong. What now?* January stays as it was closed. March gets a credit that points to the same usage day.
