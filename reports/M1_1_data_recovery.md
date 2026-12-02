# M1.1 · Data recovery

Broader discovery recovered **72 primary-source tariff observations from seven providers**, 60 historical SageMaker experiment configurations, and 1,319 independent benchmark configurations with a dated reference rental price. Of those 1,319, **852** also have a regional API tariff for the same model family and nominal token mix. They span multiple performance settings and dates. They do not measure the commercial endpoint’s internal hardware cost. The original DeepSeek-V3 M1 result remains intact. [Identification and verdicts](M1_1_identification.md)

## 1. Historical commercial prices

The primary dataset runs from 13 June 2023 to 2 December 2026. A row is a dated observation of a particular service and billing tier. The 44 Bedrock rows represent two models, two tiers and eleven price-file periods. Repeated observations of an unchanged tariff do not count as changes. Blank cells mean unavailable or outside that tariff. All levels are nominal USD per million tokens. Combined-token quotes retain a separate column. [Tariffs and primary-source URLs](../data/processed/m1_1/api_tariffs.csv)

| Provider | Rows | Verified example and boundary |
|---|---:|---|
| OpenAI | 4 | June 2023 GPT-3.5 Turbo regular reduction to $1.50 input and $2 output. The October 2024 GPT-4o dated revision separately lists $2.50 uncached, $1.25 cached and $10 output. |
| Anthropic | 6 | Claude 3 family announcement, Sonnet 4.5 launch and May 2026 price sheet. Global Sonnet 4.5 ≤200K lists standard $3/$15 and batch $1.50/$7.50. Five-minute writes, one-hour writes and cache reads have separate rates. The Haiku announcement does not establish a transaction date. |
| Google | 3 | Gemini 1.5 Flash cut to $0.075/$0.30 below 128K, effective 12 August 2024. Flash-8B billing began 14 October and included a cache rate. June 2025 stable Gemini 2.5 Flash listed $0.30/$2.50. Preview endpoint terms differed. |
| DeepSeek | 7 | Original V3 launch promotion, expiry and off-peak discount remain distinct. The December 2026 V4 snapshot identifies the models behind aliases and the then-current peak/off-peak prices. |
| Together AI | 6 | Llama 2 size tiers in two 2023 announcements. The 70B rate fell from $3 to $0.90 per million billed tokens; the 7B rate stayed at $0.20. No weekly values inserted. |
| Fireworks | 2 | Archived 25 July 2024 sheet prices Llama 3.1 405B at $3 for input or output. A December 2026 GPT OSS 120B snapshot includes cached input. The rows concern different models. |
| Amazon Bedrock | 44 | Oregon regional lists have named models, effective periods and SKU-specific standard/batch input and output charges. The comparison uses standard service and uncached input. |

Regular reductions have no expiry stated in the notice. This distinguishes them from promotions without assuming a tariff lasts forever. Current captures enter only on retrieval dates. Hidden reasoning output, cache duration, geographic premiums and batch SLAs can change a bill. A blank dedicated reasoning rate is never a claim that reasoning is free.

A secondary API Price Index ledger contains **2,178 rows, 849 endpoint IDs and 63 provider labels**, beginning 5 August 2026. Repeated prices occur, and individual historical rows lack source URLs. Epoch AI’s two CSVs contain 119 frontier rows and 371 comparison rows. They relate model release and benchmark quality to price, with repeated models across thresholds. They do not provide serving throughput per GPU. [Secondary ledger](https://huggingface.co/datasets/apipriceindex/llm-api-prices) · [Epoch methods and data](https://epoch.ai/data-insights/llm-inference-price-trends)

## 2. Independent serving measurements

| Source | Recovered evidence and use |
|---|---|
| Hugging Face | Original September 2023 revision with 60 individual results, load driver, metric calculation and prompt-length metadata. Llama 2 7B/13B/70B, unquantized or 4-bit GPTQ, 1/5/10/20 virtual users, TGI 1.0.3. Raw JSON identifies the actual instance even where the article’s table has a typo. |
| SemiAnalysis InferenceX | Four public producer histories for 1,024 input and 1,024 output tokens. 6,192 Llama 3.3 70B rows, 10,045 GPT OSS 120B, 8,609 DeepSeek R1 and 984 DeepSeek V4. The comparison filters to single-node eight H100/H200 GPUs, explicit positive output throughput and no offloading. Use producer date and run URL, never dashboard interpolation. |
| MLPerf Inference | Valid closed v4.1 Llama 2 70B Server run on one DGX with eight H100 SXM 80GB GPUs. Measured 74.42 completed samples/s and 21,605.79 generated tokens/s, with latency constraints satisfied. Vendor submission. LoadGen’s workload, accuracy tier and latency contract differ from the InferenceX and commercial request definitions. |
| Artificial Analysis | Methodology separates output speed and time to first answer token. Endpoint speed is measured at the client. Undocumented GPU allocation and concurrent server load prevent GPU-hour normalization. |
| Epoch AI | Downloaded quality/price tables. Neither training compute nor release-date price supplies inference R. |
| vLLM and academic literature | The vLLM project benchmark and PagedAttention systems paper describe controlled serving under different memory and batching policies. Relative speedups alone lack absolute dated host cost and endpoint equivalence. |
| DataCrunch | Original M1 comparison remains available for the long-output V3 workload. Its exclusions still apply. |

The historical Hugging Face driver uses ShareGPT prompts. Its 1,000 candidate input lengths span 4–1,024 tokens (mean 233.094). Realized input mix by configuration is unavailable. Each test targets 90 seconds of constant virtual users and a 50-token output **cap**. The exporter estimates throughput from concurrency and mean logged request latency, then multiplies by 50. It does not sum generated tokens over wall time. The later repository head uses a different prompt. We used the execution-era snapshot. Per-run dynamic batch size, sampling behavior (driver/exporter disagree), realized output count, exact dtype of the unquantized runs and immutable weight revisions remain unknown. [Original code and results](https://github.com/philschmid/text-generation-inference-tests/tree/6c48cb1faab558fce6b32ef76ed702217a64f8d6) · [Run-level estimates](../data/processed/m1_1/sagemaker_experiment.csv)

## 3. Historical compute prices

The 1,347 quote rows preserve units and basis. September 2023 Oregon SageMaker on-demand node-hours were $1.515 (g5.2xlarge), $7.09 (g5.12xlarge), $20.36 (g5.48xlarge) and $37.688 (p4d.24xlarge). August and US-East lists were also retrieved. These are advertised managed-host prices. Actual paid rates and the physical location of individual experiments are unverified. [Quote catalog](../data/processed/m1_1/compute_quotes.csv)

| Source | Finding |
|---|---|
| Price of Compute | Downloaded H100 SXM, H200 SXM, B200, B300 and MI300X histories. Early H100 points are sparse; the September 2023 $2.59 figure agrees with the archived Lambda H100 SXM quote. Index constituents can overlap provider observations. Community, spot and on-demand are separate. |
| Ornn | The public page reported a 1 December 2026 H100 SXM transaction-based index of $2.87/GPU-hour. No individual transactions, contract terms or free matched venue-level history obtained. |
| Lambda | 9 September 2023 archive distinguishes 8×H100 SXM ($20.72/node-hour), 1×H100 PCIe ($1.99) and 8×A100 40GB ($8.80). Multi-year commitments appear separately. |
| RunPod | Live price page and September 2023 archive retrieved. The capture exposed storage charges without an auditable GPU tariff in the rendered table. |
| Vast.ai | Marketplace docs distinguish host-set offers, contract types and separate storage/network costs. No comparable dated transaction recovered from those pages. |
| Public cloud | Regional AWS bulk files supply effective intervals, machine/SKU, hourly units, region and service type. Managed hosting includes charges beyond a bare GPU. A live spot or reserved quote cannot replace the matched on-demand SKU. |

## Reproduction and classifications

From the repository root run `py scripts/analyze11.py`, `py scripts/catalog11.py`, `py scripts/reference11.py`, then `py -m unittest discover -s tests -v`. The frozen local checkout has the downloaded bodies. The [source manifest](../data/processed/m1_1/source_manifest.json) records public URL, retrieval time, HTTP outcome and byte hash. The collector accepts each config name, e.g. `py scripts/recover11.py m1_1_artifacts`, and writes a timestamped manifest. Mutable sources may no longer reproduce the same bytes. An exact rebuild requires the original digest. Data with unverified redistribution rights remain in the local private cache.

**OBSERVED** covers source-reported commercial rates, configurations, latency, throughput fields, producer dates, SKUs, token caps and hardware counts. **ESTIMATED** covers normalized workload bills, latency-derived rates, evaluated rental costs, ratios, reconstructed differences, ranges and baseline scores. **ASSUMED** covers full active utilization, reference-host transfer, equal billed input/output for the 1,024/1,024 request, quality filters, and scenario values. Missing operational parameters remain null. Per-row source IDs resolve to the manifest. Hardware location for InferenceX is unknown. Dates in the AWS files govern quote validity, not precise experiment execution or public availability of the file for forecasting. [Design](../config/m1_1_design.md) · [Decisions](../DECISIONS.md) · [Gaps](../DATA_GAPS.md)
