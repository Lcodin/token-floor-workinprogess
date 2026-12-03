# M1.2 · Comparable tariffs, latency and rental expenditure

**Verdict: PASS for reproducing the audit's rental scenarios. Commercial cost decomposition and empirical scarcity identification remain INCONCLUSIVE.** A self-hosted alternative evaluated against a retail hosting tariff is a different purchase from a managed model API. Comparing the two dollar amounts cannot identify what the API provider paid, its marginal costs, profits or scarcity rents.

## Audited workload and evidence

The 852 paired M1.1 rows comprise 651 GPT OSS 120B and 201 Llama 3.3 70B producer records, two unchanged tariff pairs, 32 settings tuples, 63 shared workflows, 62 distinct producer-date labels and 76 model/date cells. The grouping tuple contains hardware, framework, precision, speculation, tensor/expert parallelism and concurrency. The 852 distinct IDs supply zero within-family tariff changes. Repeated settings within a sweep share hardware, time and prices. No independent economic sample size or calibrated error distribution was inferred. The M1 price history remains a separate dataset.

A single targeted GET retrieved the full InferenceX GPT OSS history in December 2026. Its 12,008,258 bytes exactly match the audit SHA-256 `1360a1a89c31721c7ce85bbd475e8eca047d22711700d1472be0b9163ae862bd`. The ID, original workflow URL, output throughput and both P99 latency measurements are verified against the retained response. The public endpoint may change. The raw body stays in the private content-addressed cache; the derived public facts and checks are committed. [Full source](https://inferencex.semianalysis.com/api/v1/benchmarks/history?model=gpt-oss-120b&isl=1024&osl=1024) · [Retrieval manifest](../data/raw/m1_2-retrieval-2026-12-02T224918.816903_0000.json) · [Matched tails](../data/processed/m1_2/gpt_oss_tail.csv)

The workload has nominal 1,024 uncached input and 1,024 generated tokens per request. Each shareable experimental configuration used one node, eight H100/H200 GPUs across the shared serving engine, FP4 and its observed concurrency. Realized batch occupancy and semantic equivalence with the commercial backend remain unknown. Among 878 otherwise eligible eight-way records, 227 lack explicit output throughput and were excluded. Missingness is concentrated in September/October 2025. The upper endpoint, record 51035, survives in both producer views; its original GitHub workflow returned HTTP 404 in the audit. [Date-level exclusions](../data/processed/m1_2/exclusions_by_date.csv)

## Worked results

OBSERVED: Oregon standard Bedrock rates $0.15 per million uncached input and $0.60 per million output tokens. ESTIMATED: the fixed bill is $0.75 per million generated tokens alongside one million uncached inputs. The Oregon eight-GPU SageMaker host quote and independently measured benchmark rate price a hypothetical rented replica. Set C = hourly node quote × 1,000,000 / (3,600 × physical GPUs × end-to-end output tokens/s/GPU × active duty fraction). Prefill work is already in the benchmark wall time. Neither electricity nor a second copy of shared GPUs is added. No provider margin informs cost.

| ASSUMED service screen and duty fraction 1 | Eligible / 651 | Minimum C | Maximum C |
|---|---:|---:|---:|
| No tail screen | 651 | $2.0881 | $28.7378 |
| P99 first token ≤0.25 s and P99 completion ≤10 s | 335 | $5.4007 | $28.7378 |
| P99 first token ≤1 s and P99 completion ≤10 s | 599 | $2.0881 | $28.7378 |

The unrestricted minimum uses record 95297. At $63.296/node-hour and 1,052.533312 output tokens/s/GPU, the result is $2.088084 per million generated tokens. P99 TTFT 0.6183 s excludes it under the stricter screen. Record 88159 then sets the $5.400740 minimum. Limits are configurable. Each percentile is tested separately; there is no guarantee of a 99% joint success probability. An empty eligible set returns null cost. A range across settings represents alternative deployments, not a confidence interval.

## Replica and calendar sensitivity

For H100/H200 FP4 runs at the same nominal workload and the same two percentile limits (0.25 and 10 s), the best conditional expenditure for one, two, four and eight GPUs **per replica** is respectively $4.15, $3.55, $3.95 and $5.40 per million outputs. The shared rental is an eight-GPU node throughout. With no latency screen these minima are $0.81, $1.05, $1.13 and $2.09. Each sub-node case assumes 8/n replicas retain measured per-replica speed and latency when packed together, with sufficient demand. Only the single tested replica was measured. Quality equivalence is limited to the reported model and precision label; there are no matched answer-level accuracy tests. [Replica assumptions and row-level rates](../data/processed/m1_2/parallelism_sensitivity.csv)

The extraction tests historical AWS version intervals at the producer-date label and separately flags validity at the UTC workflow start. Nineteen GPT OSS rows cross into another price-file period. Retain the producer-date tariff basis and disclose those rows when rates or parameters vary. The earlier cohort for temporal diagnostics was selected retrospectively. Any new predictive study must freeze selection on earlier data and evaluate changes of price on held-out dates. No predictive study is fitted here.

## Reproduction and limits

Run `py -B scripts/revise12.py` with the audit-matching source cache to rebuild tables. `py -B scripts/recover12.py` performs only the targeted recovery and records a new retrieval attempt; it fails on hash drift. Run `py -m unittest discover -s tests -p test_revision12.py -v`. The offline comparison loader uses committed derived rows. Checks cover original producer metrics, currency normalization, physical versus disaggregated GPU counts, nonfinite limits, missing tails, exclusions and reference costs. Successful-task cost, actual GPU utilization, backend invoices and end-to-end billed time remain unobservable; benchmark labels never fill these gaps. All simulation parameters beyond measured conditions are conditional assumptions.
