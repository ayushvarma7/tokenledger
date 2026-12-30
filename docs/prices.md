# Price sources

Read in December 2026. USD per 1M tokens. The pages could change; the price book keeps the values used.

| Model version | Input | Output | Used from | Source |
|---|---|---|---|---|
| gpt-3.5-turbo-0613 | 1.50 | 2.00 | 2023-06-13 | [OpenAI, June 2023](https://openai.com/index/function-calling-and-other-api-updates/) |
| gpt-3.5-turbo-1106 | 1.00 | 2.00 | 2023-11-06 | [OpenAI, DevDay](https://openai.com/index/new-models-and-developer-products-announced-at-devday/) |
| gpt-3.5-turbo-0125 | 0.50 | 1.50 | 2024-02-01 (announced 2024-01-25) | [OpenAI, January 2024](https://openai.com/index/new-embedding-models-and-api-updates/), [changelog](https://developers.openai.com/api/docs/changelog) |
| gpt-4 (8K) | 30.00 | 60.00 | 2023-03-14 | [OpenAI, GPT-4](https://openai.com/index/gpt-4-research/) |

Not confirmed: that GPT-4 8K kept its price on every day in the trace. I found no change announced, and the model page still lists the launch price.

## Caching terms used in the simulation
A cached read at 0.10 of the input price and a cache write at 1.25 of it. Both appear in current published terms from more than one provider, but terms differ by model and provider, some charge no write fee, and these terms did not exist during the trace period. Batch discounts are published at 50%.
[OpenAI](https://developers.openai.com/api/docs/guides/prompt-caching), [Anthropic](https://platform.claude.com/docs/en/build-with-claude/prompt-caching), [Google](https://aistudio.google.com/docs/caching).
