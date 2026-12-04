# M2.3 · Accounting life and historical validation

The minimum sustainable fee with owned hardware ranges from EUR 3.70 to EUR 4.73 in the initial simulated month. All 40 owned paths can supply the assumed workload at EUR 5 throughout the horizon. Historical predictive validity remains **INCONCLUSIVE**. The panel supports a retrospective test of nominal list-price persistence in USD. It has no eligible observations for scoring the model's net EUR fees or provider costs.

## Accounting-life sensitivity

Minimum net monthly fee per subscriber in January 2026, Owned, by assumed nominal annual capital rate. Values are EUR.

| Accounting life | 0% | 6% | 8% | 10% | 13% |
|---|---:|---:|---:|---:|---:|
| 3 years | 4.37 | 4.53 | 4.58 | 4.64 | 4.73 |
| 4 years | 4.03 | 4.19 | 4.24 | 4.29 | 4.38 |
| 5 years | 3.83 | 3.98 | 4.03 | 4.09 | 4.17 |
| 6 years | 3.70 | 3.84 | 3.90 | 3.95 | 4.03 |

Decision #19 fixes no events, two baskets per subscriber-month, 100,000 subscribers, 75% planned load, EUR 2 overhead, a 20% target margin and zero resale value. Each life/rate pair is run at 0% and 30% annual speed gains for 132 months. Life changes capital recovery per hour. The simulation keeps the fleet in service and assumes that remaining planned capacity can earn its sustainable cost. January is an illustrative start using benchmark 95297 from February 2026.

The tightest case has three-year accounting life and 13% capital cost. Two baskets cost EUR 1.7811 and EUR 5 of revenue leaves EUR 4.00 after reserving the target margin. That leaves EUR 2.2189 for overhead, only EUR 0.2189 above the assumed EUR 2.00. Capacity is sufficient at 2.8364 baskets per subscriber. A change in overhead alone larger than that buffer would lose the initial EUR 5 crossing.

The 40 paired Rental controls start at EUR 10.3922 required per subscriber-month. Life and financing change only owned accounts. At flat speed, EUR 20 is feasible throughout while EUR 5 and EUR 10 remain outside reach. At 30% annual gains, Rental reaches EUR 10 in April 2026 and EUR 5 in August 2030. These comparisons isolate financing and accounting assumptions at fixed consumption. The [temporary rental stress](M2_2_event_simulator.md#extension--gpu-rental-decline-and-recovery) separately illustrates changes in use and rental quotes.

## Historical checks

The frozen panel contains 67 observations from February 2023 to December 2026. Of these, 19 have no price and three quote a starting price. The 45 exact list prices form 26 series defined by plan, region, currency and reported tax basis. Nine have repeat observations. Each target is compared with strictly earlier observations in the same series. Source selection was retrospective and the target dates were known.

| Historical rule | Scored targets | Mean absolute error |
|---|---:|---:|
| Previous witnessed price, USD | 19 | USD 0.00 |
| Log-linear trend with at least two prior dates, USD | 10 | USD 0.00 |
| Previous witnessed price on those same ten dates, USD | 10 | USD 0.00 |
| Either rule, EUR | 0 | Undefined |

Every quoted repeat price equalled its previous observation. Irregular snapshots leave intervening prices unknown. The ten shared targets give no basis for choosing between the rules or estimating their performance when a plan changes price.

Of the 45 list prices, 25 fall within the simulated months and one of those is in EUR (Microsoft 365 Premium in Spain). Its tax treatment is unstated. No price observation postdates the 3 December 2026 model freeze. The panel also lacks matched realized workload, provider unit costs and margins. Consequently the M2.2 commercial-fee error is undefined and the sustainable-fee and cost paths cannot be scored. Treating the assumed EUR 20 anchor as an observed target would make the comparison circular.

## Reproduction and next evidence

Run `python scripts/m2_3_life.py`, `python scripts/m2_3_validation.py` and `python -m unittest discover -s tests` from the repository root. The [life grid](../data/processed/m2_3/life.json) contains 80 paths, continuous fee summaries and 240 threshold histories summarized by first crossing and subsequent infeasible intervals. The [validation audit](../data/processed/m2_3/validation.json) identifies each target and its preceding observation, currency-specific scores and exclusions.

To evaluate a retail-price forecast, freeze a plan, bundle, tax basis, currency, prediction date and commercial rule before the next comparable quote. Cost validation separately needs matched workload, utilization and a dated cost account. M3 remains a separate decision and the current data do not identify scenario probabilities.
