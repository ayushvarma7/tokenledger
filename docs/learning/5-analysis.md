# 5. Analysis

## What we built
Fourteen SQL questions on published tables, plus three studies in Python: caching, latency and rate limits.

## What to remember
- Share of tokens and share of cost tell opposite stories. Always ask which one a claim uses.
- Price, volume and mix must add up to the full change. Check it before presenting it.
- Requests on the same day are not independent. Resampling whole days gives honest intervals; resampling requests would make them far too narrow.
- A break-even value is honest when quality data is missing. "Routing saves X" is not.

## Interview questions
1. *Does caching always save money?* No. With a 1.25x write fee it needs about a 22% hit share to break even. A small cache missed that on the conversation trace.
2. *Prefill or decode?* For chat, output tokens explain most of the elapsed time. For ChatGPT API calls the fit is poor, so I make no claim there.
3. *Why judge alerts against hindsight?* It gives a definition of right that does not depend on either monitor.
4. *What would you ask for next?* Quality labels, so routing can be judged on cost per correct answer.
