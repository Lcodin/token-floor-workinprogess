# Data gaps · 2 December 2026

Keys below resolve to exact URLs, retrieval times, HTTP statuses, license dispositions and hashes in data/raw/{manifest,supplement,context,post}-*.json. License-unverified originals remain private to this local checkout. Raw URLs and errors are retained even where a later request succeeded.

| Milestone / source keys | Expected and observed | Impact and resolution |
|---|---|---|
| M0 / initial Python connectivity probe | Sandbox DNS failed (Windows 11001), no HTTP status for the first DeepSeek revision request. The authorized public GET returned 200. Early web-reader opens of the slashless launch URL and benchmark repository also failed. | Resolved for price evidence via canonical URLs and raw Python downloads. |
| M0 / ercot, lbl | HTTP 403 for both discovery pages; no grid history downloaded. | Optional. No grid series enters the rental proxy. |
| M0 / epoch, openrouter, openai, anthropic, gemini, inferencemax, vidur | Discovery pages returned 200. Other API catalogs, cluster data, simulators or benchmark code alone provide no original DeepSeek deployment match. Historical data coverage at these landing pages was not established. | Optional alternatives, omitted. A live page was never copied backward. |
| M1 / priceofcompute, ornn, verda-deploy, archive, rental-archive | Live market indices or an H200 deployment announcement are available. Both historical CDX searches of the DataCrunch pricing route (exact and prefix) returned HTTP 200 and empty arrays for the evaluation period. No dated all-in 8×H200 contract at the benchmark site verified. | **Blocks H** for all 13 weeks. Archive absence is specific to these queries. A dated invoice or full on-demand node price schedule with site, topology and inclusions would resolve the proxy gap. |
| M1 / benchmark, bench-tree, bench-logs, bench-files | Public PR and pinned file copies returned 200. The linked standalone logs repository tree returned 404 both for main and for the published revision. Underlying runs, actual concurrency, failures and repeatability unverified. | The pinned table supplies eight single-node settings; neither the PR open date nor table publication proves execution on panel dates. |
| M1 / benchmark-file-README.md, verda | Original model, one-node runs target 1,024 random input and 1,024 output, BF16 or FP8. Fixed panel output is 128. No dated commercial SLO or production equivalence. The two-node topology and provisional post4 instructions also differ. | **Blocks R**. A matched measurement requires successful short-output tasks, GPU-hours, an identified checkpoint, execution dates, deployment details and service quality evidence. |
| M1 / production | DeepSeek reports V3 and R1 combined on H800s. Mixed workloads, web/app/API, cached inputs, phases and discounts. The provider explicitly assumes the rental rate. | Cannot establish independent H or R, API-only quantity, latent demand or rationing. Direct evidence of hardware mismatch for this reporting window. |
| M1 / launch, tariff-capture, post captures, weekly cost maps | Provider promotion schedule, two price levels, one change. No invoices or private discounts. Weekly map file dates may reflect edits to unrelated models. First promotional output rate is corroborated by the 3 Jan capture after the 29 Dec sample. | Historical reconstruction only. Each week has dated map evidence; the later capture is never a forecasting feature. Serial dependence prevents generalization. |
| M1 / revision, changelog | Original model launched 26 Dec 2024 and the March 24 upgrade changed quality behind the same alias. No defensible same-checkpoint continuation through 2026. | Exclude earlier/later releases and other tokenizers. No ground-truth task-level quality scores, accepted-request counts, physical scarcity events, capacity or demand curve. |
| M1 / model identification | Zero complete P,H,R rows. No empirical decomposition, reconciliation error, margin estimate or model-vs-baseline score exists. | **Blocks M1 PASS**. A repeatable cost proxy and independent effective throughput on at least two comparable dates are the minimum missing evidence. |

## M1.1 · 2 December 2026

[Recovery manifest](data/processed/m1_1/source_manifest.json) records URLs, UTC times, HTTP outcomes, available local originals and SHA-256. [Recovery report](reports/M1_1_data_recovery.md) gives source-by-source coverage. [Identification report](reports/M1_1_identification.md) gives the binding gaps.

| Source or variable | Attempt, gap and consequence |
|---|---|
| mlperf, ml_summary, ml_system | Guessed v4.1 summary CSV returned 404. The official results directory led to an actual valid closed-division run and matching system JSON. It uses a different workload; no pooled throughput estimate. |
| repo_license, hf_2023 | Historical standalone LICENSE URL returned 404. Preserve archive privately and provide pinned retrieval URL/hash. Latest repository code uses a different prompt. Historical JSONs are run summaries, not request-level elapsed-time/token counters. Output cap, sampling flag, success rate, batch size, dates, hardware location, model digest and precise production-equivalent quality remain limitations. |
| epoch, aa, vllm, paper | Quality scores, per-client output speeds and software-relative speedups lack either the node denominator, dated hosting match or comparable task. Epoch’s frontier regression outputs cannot be treated as price observations. |
| price_compute, ornn, run_capture, vast_docs, lambda_capture | Median series change venue mix; historical observations can overlap archived Lambda offers. Ornn individual trades or subscription history unavailable. Available RunPod archive lacked auditable GPU quote; Vast marketplace offers are not settled transactions. Alternate clouds, host types and tariffs were not silently substituted. |
| together_capture_idx, fire_llama23 | September 2023 archive queries for the specified pricing paths returned 200 with no rows. August/November Together schedules are retained at their own dates. |
| ledger, google_pro, ds26, ds_flash | Ledger lacks historical per-row provider URLs and may repeat unchanged prices. Some announcements give only percentage changes, chart images or relative discounts. Do not infer missing absolute levels from those fields. Free and preview tiers, paid invoices and complete provider histories are unavailable in this sample. |
| ix_history, ix_gptoss, ix_r1, ix_v4 | Exact backend geography, quality tests, dynamic batch size and commercial SLO are not supplied for these joins. All 852 paired rows lack recipe fingerprints; many also lack image IDs. Results use offered loads and configurations rather than random production traffic. Sparse run days, hidden reasoning, engine changes and tokenizer differences constrain interpretation. |
| sm_*, br_* | Fully specified list prices identify a reproducible Oregon rental alternative. No provider procurement contract, active duty cycle, paid bill or confirmed benchmark-to-commercial deployment mapping. No verified revision-specific commercial joins for the two DeepSeek benchmark identifiers in this extraction. |
| Scarcity | Matched binding capacity, demand including unserved requests and causal rejection evidence remain missing. Price/cost ratios, service limits, discounts and mixed occupancy alone cannot determine a regime or causal premium. Forward event probabilities and unconditional forecasts remain unidentified. |

## 2026-12-03 · M1.2 and M2 limitations

- Of 878 candidate eight-GPU GPT OSS records, 227 lack output throughput. Nineteen matched producer-date records cross a rental catalogue version boundary on the workflow UTC clock. Sub-node packing assumes replicas can coexist at unchanged performance. The tail screen evaluates separate percentiles. Actual managed-service joint latency, utilization, hardware and quality equivalence are unknown.
- The eight presets lack empirically identified probabilities, demand intercepts, elasticities, rebound effects, tariff pass-through and realized outages. Installed fleet and grid assumptions describe a hypothetical workload. Rental prices include provider-specific costs and margins. Private cost, realized profit, physically unserved demand and causal historical scarcity remain unidentified.
- Fixed-load cost recovery can overstate or understate realized costs. Tail measurements do not identify how queueing, dynamic batching or service quality would change under altered load or future hardware. Subscription conclusions depend on assumed usage, overhead, margin and willingness to pay. Scenario ranges and regime switches cannot validate proprietary API price predictions.

## 2026-12-03 · M2.1 consumer subscription panel

Details: [coverage.csv](data/processed/m2_1/coverage.csv), [evidence_check.csv](data/processed/m2_1/evidence_check.csv), [report](reports/M2_1_consumer_pricing.md).

| Source or variable | Gap and consequence |
|---|---|
| Perplexity | Live hub page HTTP 403 to the capture; Wayback copies of perplexity.ai/pro (2024-01, 2026-01) rendered no price; 2025-01 snapshot connection refused. One unverified-by-capture observation only. |
| xAI / SuperGrok | Wayback copies of x.ai/grok and grok.com/plans rendered no prices. Only the Oct 2026 X Subscription announcement is in the panel; SuperGrok history is missing. |
| Microsoft | Only the Jan 2024 Copilot Pro launch. Spanish M365 Premium (EUR 22) is client-rendered and not reproducible from the capture. No Copilot Pro US history after launch. |
| ChatGPT pricing 2026 | Jan 2026 snapshot of chatgpt.com/pricing is geo-rendered without prices; es-ES snapshots show no EUR prices. |
| Anthropic Max 2025–mid 2026 | Pricing page shows only "From $100"; the 20x tier price is witnessed only in the Apr 2025 announcement. |
| Allowances | No flagship USD 20 priced page documents a numerical allowance; help-centre snapshots give dated ones for Claude Pro, ChatGPT Plus and Google AI Pro (not like-for-like across model, reset and bound). Unknown: realized usage and per-subscriber consumption, and comparability across resets, models and qualifiers. |
| Geography and tax | Wayback crawl geography undocumented; tax stated only by Anthropic. |
| Benchmarks | No licensed, dated plan-model benchmark mapping; equivalent-capability diffusion and cross-provider capability-fixed prices not computed. |
| Validation | No within-series nominal price change observed, so baselines cannot be discriminated; one uncensored diffusion lag; one priced date for capability-fixed access. |
| Costs and behaviour | Provider costs, margins, elasticities, churn and willingness to pay remain unidentified; consumer-layer parameters are assumptions. |
| Cost of capital and resale (M2.2) | No observed series for GPU owners' cost of capital (only 9.00-9.25% coupons verified) and no secondary-market GPU price series. | `capital_rate` and `residual_fraction` are ASSUMED scenario inputs with default 0; residual value is not estimated. Rental list price embeds an unknown financing cost. |
| Rental discount (M2.2 extension) | The project has no matched evidence linking a capacity surplus to a discount on the reference rental and its subsequent recovery. Duration, depth, timing and any usage response to rent alone are unidentified. |
| M2.3 predictive validation | No repeat EUR target. Of 25 exact prices in simulated months one is in EUR with unstated tax, and none postdates the model freeze. No matched provider cost and workload account. Details in [M2.3](reports/M2_3_validation.md). |
