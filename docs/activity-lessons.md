# From coursework to working system

The idea came from system design audits I wrote in CS6180 (Generative AI). Each audit diagnosed a failing AI system on paper. This project builds the data side of those lessons and tests some of my claims on real data.

| Audit | Lesson | Where it is here |
|---|---|---|
| ZitZok, video screening | Shared prompt text should be cached; long outputs are what make calls slow | `analysis/cache_sim.py`, `analysis/latency.py` |
| Ostrell Bank, API bill | A budget needs cost by model and token type, and routing has a break-even point | `fct_charge`, `analysis/q12_routing_break_even.sql` |
| Halvard Bank, fraud agents | A maintenance delay was read as an attack | `spend_alert`: event time against arrival time |
| Vespera Air, ticket parser | Filling a missing field with a default hides the error | Hold with a reason; never default (`usage_event`) |
| Northbridge Mutual, claims | A system that hides its own mistakes needs an outside check | Gateway counters and invoice reconciliation |
| Spootify, music search | Filter before ranking, not after | Checks run before publishing, not on the dashboard |
| Corvane Pharma, document search | What works on a pilot can fail on the full set | The copied days sit in the second file only; a one-file pilot would miss them |
