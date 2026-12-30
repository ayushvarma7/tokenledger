# Memo: what our LLM usage costs, and what to do about it

**To:** Head of AI Platform, Finance. **Data:** 10.6M real requests, November 2023 to September 2024, no data from March to 12 June. Valued at published list prices, so treat dollars as relative sizes, not a bill that was paid. Teams and the provider invoice are generated for this exercise.

## Decisions needed
1. **Dispute $1,580.25 of the provider invoice.** $1,577.90 is ten days of January billed twice. $2.35 is an old price used after a cut. Accept the other $34.84: it is real usage that reached us damaged.
2. **Alert on cost and tokens per call by model, not on call count.** In September GPT-4 API calls rose 28% and their cost rose 250%, mostly because input per call doubled and output per call went from 38 to 345 tokens. The call count for that model would have shown a small part of it.
3. **Trial a cheaper model on small and medium GPT-4 API calls.** They are 77% of those calls. The most it could save is $14,607. That is worth it only if one extra mistake per hundred calls costs less than about $1 (small calls) or $3 (medium calls). The logs hold no answer quality, so the trial must measure it.
4. **Add a slow-burn failure alert.** 61% of all failures came from one stretch, 1 to 12 July, at 18%. An alert at 20% for one hour would have caught 31% of all failures; 10% would have caught 93%. The price is more noise: 341 alerting hours on 72 days instead of 63 hours on 27 days. The rule was tested on the same data that suggested it, so treat 10% as a starting point.

## What the data shows
- **GPT-4 is 27% of tokens and 94% of cost.** GPT-3.5 is 73% of tokens and 6% of cost. Work on GPT-4 first.
- **API calls, not chat, drive spend:** 83% of cost.
- **Chat prompts grow for five turns, then stop.** Up to turn 5, about 98% or more of prompts contain the whole previous exchange. From turn 6 it is 11 to 17%, which suggests old turns are dropped. That caps cost, but it also changes the start of the prompt each time, which would stop prompt caching from working.
- **Chat cost is concentrated.** 1% of sessions make 27% of chat cost, 10% make 78%.
- **Caching is not free.** With reads at 0.10x and writes at 1.25x, it needs a 22% hit share to break even. On a separate public trace (Mooncake) a cache of 1,000 blocks raised conversation input cost by 20%, while 50,000 blocks cut it by 17%.
- **Writing the answer looks like the slow part of chat.** In a simple linear model, output tokens carry about 89% (GPT-3.5) and 96% (GPT-4) of average chat time. The model leaves much of the variation unexplained (R² 0.44 and 0.29), so this is direction, not a measurement. For GPT-3.5 API calls it fits too poorly (0.10) to say anything.
- **Next week's cost cannot be forecast well.** Over 147 test forecasts the best of five simple methods was off by 48% of cost, and a range meant to hold 80% of the time (it held 89%) is ten times as high at the top as at the bottom. Use spending caps and alerts, not a plan built on a forecast.
- **A GPT-4 rate limit at 45% of peak is enough.** 1.6% of tokens would wait, three minutes at most.

## How sure am I?
| Statement | Confidence | Why |
|---|---|---|
| Ten days are copies | Very high | Every request on the smaller day matches to the second and token |
| GPT-4 dominates cost | High | Still 85% of cost if every GPT-4 call used the cheaper Turbo price |
| Dollar totals | Low | 8,002 GPT-4 calls are too long for the 8K model assumed. At Turbo prices GPT-4 cost is $17,078, not $44,564 |
| Routing saving | Upper limit only | No quality data, and it shrinks with the GPT-4 price |
| Caching results | Moderate | Another company's traffic, one hour per trace |

**What would change my mind:** the exact model version on each call, quality labels, and a reply from the dataset authors about January.
