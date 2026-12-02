# M1 historical decomposition · Original DeepSeek-V3

## Executive summary

**Verdict: INCONCLUSIVE.** The standard posted price of one million fixed requests rose from **$179.20 to $417.28 (+132.86%)** when DeepSeek’s announced launch discount expired. Thirteen weekly snapshots capture one tariff change. **Zero weeks** have both a comparable historical GPU rental cost and independently measured throughput for the priced workload. The observed change therefore cannot be allocated among rental cost, serving efficiency and the residual price wedge.

## Data sources and coverage

The search target was 2023 through 2 December 2026. The original checkpoint launched on 26 December 2024. The provider changelog records an upgrade on 24 March 2025, announced on 25 March. The 13 Sunday observations run from 29 December 2024 through 23 March 2025. Extending the same alias beyond that boundary changes the model. [Launch notice](https://api-docs.deepseek.com/news/news1226/) · [Changelog](https://api-docs.deepseek.com/updates/) · [Successor release](https://api-docs.deepseek.com/news/news250325/)

The provider's archived USD table quotes both promotional and full rates and sets expiry at **8 February 2025, 16:00 UTC**. The first subsequent capture confirms the standard charges. A later one documents separate off-peak rates. Each weekly figure uses the direct-provider LiteLLM record available at the cutoff. The price-sheet capture dates are independent of the weekly sampling grid. [3 January sheet](https://web.archive.org/web/20250103234807id_/https://api-docs.deepseek.com/quick_start/pricing) · [9 February sheet](https://web.archive.org/web/20250209180613id_/https://api-docs.deepseek.com/quick_start/pricing) · [26 February sheet](https://web.archive.org/web/20250226111135id_/https://api-docs.deepseek.com/quick_start/pricing) · [Row-level sources](../data/processed/panel.csv)

| Required observation | Eligible weeks | What the sources establish |
|---|---:|---|
| Posted standard USD tariff P | 13/13 | Six promotional weeks and seven full-rate weeks |
| H, comparable all-in GPU rental | 0/13 | Live indices and an empty historical pricing-page archive query; no matched contract |
| R, independent successful tasks per GPU-hour | 0/13 | Independent original-model measurements at a different output length |
| Matched quantity or rationing, optional | 0/13 | One provider-reported, mixed-service 24-hour quantity window |

The independent SGLang tables cover eight settings on one 8×H200 node. At one offered request/s, the reported BF16 and FP8 settings delivered 639.99 and 773.15 output tokens/s respectively, or 0.2880 and 0.3479 million output tokens per GPU-hour. Both used 1,024-token outputs. Dividing those figures by 128 would ignore how generation length affects service time, batching and queueing. The raw per-request logs were unavailable. [Independent benchmark](https://github.com/sgl-project/sglang/pull/2738) · [Extracted comparison runs](../data/processed/excluded_benchmarks.csv)

DeepSeek reported 608 billion input and 168 billion output tokens across V3 and R1 over 27–28 February, with 226.75 eight-H800 nodes occupied on average. These totals include free web and app traffic. The disclosure explicitly **assumes** $2 per H800-hour. It supplies neither an H200 rental observation nor an independent, V3-only production comparison. [Provider infrastructure disclosure](https://github.com/deepseek-ai/open-infra-index/blob/main/202502OpenSourceWeek/day_6_one_more_thing_deepseekV3R1_inference_system_overview.md)

## Methodology

The fixed request has 1,024 uncached input tokens and 128 output tokens, on the original non-reasoning direct chat endpoint at standard rates. P is the posted bill for a million such requests, in nominal USD. P = 1,024 × input price + 128 × output price, with both rates per million tokens. Cached input is shown separately. No reasoning stream is billed in this workload. Actual users’ traffic mix, success rates and service times are unknown.

H is an all-in rental proxy in USD/GPU-hour. R is independent effective throughput in million comparable successful requests/GPU-hour. C = H/R and W = P/C. For two positive matched observations, Δln P = Δln H − Δln R + Δln W. Rental fees can include host costs, energy and vendor margin. Owned marginal cost and the competitive shadow price P* require additional evidence about costs, capacity and demand. Neither is measured here. [Frozen design](../METHODOLOGY.md) · [Parameter classifications, geography and uncertainty](../config/parameters.md)

## Historical decomposition and charts

| USD per stated unit | Launch promotion | Standard rate | Change |
|---|---:|---:|---:|
| Uncached input / million tokens | 0.14 | 0.27 | +0.13 |
| Output / million tokens | 0.28 | 1.10 | +0.82 |
| Cached input / million tokens | 0.014 | 0.070 | +0.056 |
| Fixed bill / million requests | 179.20 | 417.28 | **+238.08** |

The bill increase reconciles to **$133.12 from the input tariff** (1,024 × $0.13) and **$104.96 from the output tariff** (128 × $0.82). The sum is $238.08. This is a billing reconciliation. The economic decomposition has Δln P = **0.845255**, but Δln H, −Δln R and Δln W are all missing. There are zero eligible adjacent pairs. Maximum log reconciliation error is **null**, so the 1e−8 empirical tolerance cannot be tested. [Metrics](../data/processed/metrics.json)

![Two historical charts showing six Sunday prices under the launch tariff and seven under the standard tariff, with a dashed line at the promotional expiry.](weekly_tariffs.png)

Dots represent archived observations. The dashed line marks the announced promotion expiry. Sunday close selects the source snapshot; the chart prices standard daytime completions.

## Validation and sensitivity analysis

**Historical baselines.** Both forecasting rules used only earlier weeks, starting with four observations. Each predicted nine one-week holdouts, 26 January–23 March. Last-price persistence achieved **0.093917 log-MAE** and the expanding log-linear time trend **0.226336**. Persistence missed only the transition. The trend overshot after the level stabilized. Both use historical price alone and ignore the advance tariff announcement. With one transition there is little independent variation. No economic-model forecast or incremental predictive score is available. [Forecasts and training counts](../data/processed/baselines.csv)

**Circularity and identification.** Let m be an assumed gross margin on price. Substituting R_implied = H/[(1−m)P] into H/[R_implied(1−m)] returns the input P exactly at every admissible margin. The automated test reproduces this identity and rejects implied R from reconciliation. Even given H, multiplying independent unknowns R and W by the same positive factor preserves P = HW/R. Price alone cannot distinguish an efficiency change from an offsetting wedge. No fitted margin, scarcity premium or causal effect follows. [Tests](../tests/test_math.py)

| Assumed gross margin | Implied W | Promotional R_implied/H | Full-rate R_implied/H |
|---|---:|---:|---:|
| 0% | 1.00 | 0.005580 | 0.002396 |
| 20% | 1.25 | 0.006975 | 0.002996 |
| 50% | 2.00 | 0.011161 | 0.004793 |

These ratios are million requests per USD, not measurements of GPU efficiency. At fixed assumed margin, the apparent fall of 57.1% follows mechanically from the higher P. Changing m from 0% to 50% doubles implied throughput at a given H. No absolute historical R is assigned. [Scenario calculations](../data/processed/sensitivity.csv)

| Sensitivity | Quantitative implication |
|---|---|
| Workload mix | With output fixed at 128, shortening input to 128 changes the bill from $53.76 to $175.36. Lengthening input to 4,096 changes it from $609.28 to $1,246.72. |
| Rental basis | At fixed R, multiplying a hypothetical H by 0.8 or 1.2 changes C by −20% or +20%, and W by +25% or −16.67%. Missing H prevents a historical dollar estimate. |
| Throughput | At fixed H, the same multipliers on R change C by +25% or −16.67%, and W by −20% or +20%. These are deterministic stress bounds. |
| Quality and service level | Allowing both published precisions admits eight single-node benchmark settings for inspection; enforcing 128 output tokens leaves zero. Even waiving precision equivalence and SLO evidence yields zero matched triples. |
| Time-of-day tariff | The 26 February sheet lists half-price off-peak V3 rates. That window gives $208.64 per million fixed requests. Mixing it with daytime prices would change the comparison. |

## Limitations and unresolved problems

Public tariffs measure the cost of buying a specified request shape. Successful task completion, provider-specific margins, price concessions, actual region, production batching, latency and rejected demand remain unknown. The provider’s February production disclosure gives affirmative evidence of a hardware mismatch. Available sources cannot isolate physical scarcity from product policy or a commercial promotion. Archived quotes establish tariff history, not demand or market clearing. [Evidence gaps and failed requests](../DATA_GAPS.md)

## Gate decision

**INCONCLUSIVE.** M1 requires at least two comparable dated triples. The audit found zero. Price provenance, baseline backtesting and the circularity tests are reproducible. Historical cost reconciliation and independent temporal validation of an economic predictor remain unavailable. Revisiting the gate would require dated all-in costs and independently measured successful throughput on the same deployment basis, workload and quality level. Work stops at M1.
