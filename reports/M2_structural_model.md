# M2 · Structural economics of inference

**Conditional engineering model.** The competitive benchmark asks when the capacity available to one specified workload is sufficient at its sustainable price. Its commercial counterpart prices a differentiated service separately. Neither equation identifies a proprietary API's production technology or predicts its tariff.

## Unit of account and evidence

A **basket** is one million generated tokens plus the input tokens required at the selected input/output length ratio. Dollars per basket pay for both phases. Capacity and quantity are baskets per configured period. For households only, divide USD/basket by (1 + input/output) to obtain USD per million total billed tokens.

OBSERVED: producer-reported hardware, precision, parallelism, concurrency, length and measured throughput/tail latency; advertised regional host and token SKUs. Default profile 95297 is an eight-H100 FP4 vLLM benchmark at 1,024/1,024 and concurrency 64. Dynamic batch occupancy is unknown. Its independent price comparison uses an Oregon retail rental. ESTIMATED: benchmark rental expenditures and all derived scenario quantities. ASSUMED: portability to the scenario, hardware allocation, cost recovery, utilization, shocks, demand, market conduct, equivalence and household inputs. Hyperscaler production cost is unobserved.

## Production and capacity

For mixed-workload throughput T in output tokens/s/GPU, R = 3,600 T × serving efficiency × (1 + speed shock) / 1,000,000 baskets per GPU-hour. The measured output rate already incorporates prompt processing. A custom jointly sustainable input ceiling limits T to input throughput × output/input length. No second prefill fleet is charged. Select another benchmark to change hardware, concurrency, precision or service profile. Custom settings require explicit rate and tail assumptions; labels alone do not predict performance. Both p99 TTFT and p99 end-to-end must pass. Speed shocks hold the assumed service contract constant.

Existing whole inference nodes = floor(installed GPUs × inference share / GPUs per node). Export and independent residual supply losses act sequentially on these nodes and on new pipeline nodes, rounded down separately. Grid delay applies only to pipeline nodes, with their contribution prorated over the remaining period. K = average commissioned GPUs × period hours × hardware availability × powered share × R. Power availability is conditional on hardware uptime. Construction, training GPUs, uncommissioned pipeline and an SLO-ineligible profile supply no service. The capacity parameter counts effective baskets, never installed chips alone.

At planned active duty d = planned load × availability × powered share, sustainable unit cost = committed USD/GPU-hour / (R d) + incremental cost/basket. Rental combines a single inclusive host quote with explicit incremental service expense; short-run marginal cost assumes an already committed rental. Owned cost uses straight-line GPU and host amortization over 8,760 × useful years, fixed facility expense and idle power. Incremental owned energy uses (active − idle) kW × PUE × electricity price / R. Idle costs accrue while commissioned. No depreciation or energy surcharge is added to an inclusive rental. Cost recovery assumes the specified load; realized average cost can differ when demand is low. Zero available duty or unmet SLO gives no eligible sustainable estimate. A feasible unit technology can still be priced where the scenario has zero installed nodes.

## Demand, equilibrium and commercial allocation

At reference price p₀, desired workload scale A is baseline demand × (1 + exogenous growth) × (1 + demand shock) × intensity × (1 + speed gain)^rebound. For positive prices D(p) = A(p/p₀)^−ε, ε > 0. Efficiency-driven price response already enters D; optional rebound represents additional applications and defaults to zero. A is per configured period and must be respecified if the horizon changes.

For K > 0, inverse demand at capacity is pK = p₀(A/K)^(1/ε). At zero demand pK is zero by convention. P* = max(C_sustainable, pK), q = min(D(P*), K), spare = K − q, utilization = q/K, scarcity premium = P* − C_sustainable. Zero capacity yields zero service and an unavailable finite clearing price. This is a long-run cost-recovery supply benchmark. Short-run committed-cost dispatch could yield a different equilibrium. The flat supply segment ends at K. Aggregate consumer surplus, forecasts and provider profit are outside scope.

The separate commercial anchor is uplifted by an assumed markup and discounted by an assumed subsidy. Differentiation shifts commercial demand. Posted-price service is min(commercial demand, K); excess is non-price rationing. Markup, subsidy and rationing are hypothetical mechanisms. An observed commercial bill below a rental alternative does not identify any of them.

## Geopolitical and household accounts

Import duties change GPU replacement capex on owned hardware; rental responds only through explicit pass-through. Export limits and supply disruption remove nodes. Grid delays postpone additions. Energy shocks change owned electricity prices; a separate availability shock can reduce serviceable hours and raise fixed cost per basket. Compliance adds a variable charge once. A common speed change modifies both R and K. The eight presets have no assigned probabilities.

For a monthly fee F, overhead O, target gross margin m and expected usage U million total tokens, the maximum sustainable inference cost is [F(1−m)−O]/U. U is the mean of two user tiers under an assumed heavy-user share. Zero usage leaves the per-token ceiling undefined. Compare the estimated monthly API bill to the budget, price proximity to a symmetric assumed cost band, service equivalence to SLO plus a quality assumption, and substitutability to at least two assumed equivalent providers. A positive affordability result alone cannot establish substitutability.

## Deterministic results

| Scenario | Sustainable USD/basket | Theoretical USD/basket | Capacity baskets/30 days | Regime |
|---|---:|---:|---:|---|
| Base | 3.51 | 3.51 | 283,642 | Abundance |
| Export restrictions | 3.51 | 4.38 | 159,549 | Scarcity |
| Grid delay | 3.51 | 3.51 | 212,731 | Abundance |
| Efficiency breakthrough | 2.22 | 2.22 | 453,827 | Abundance |
| Combined adverse | 4.99 | 6.21 | 108,729 | Scarcity |

These results use the versioned illustrative defaults. The base scenario includes $0.08 variable service cost and assumes 75% planned active load and 90% transfer efficiency. Its long-run price differs from the historical full-load rental calculation. The demand intercept and elasticity illustrate comparative statics; neither was fitted. [All scenarios](../data/processed/m2/scenarios.csv) · [Settings](../config/m2.json) · [Units and bounds](../config/m2_parameters.json) · [Shocks](../config/m2_scenarios.json)

**Gate:** deterministic conditional calculations are usable. Physical scarcity identification and commercial historical decomposition remain INCONCLUSIVE. M3 would need agreed scenario definitions, dependency assumptions, validation criteria and justified uncertainty inputs before sampling.
