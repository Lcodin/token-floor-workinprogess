# TOKEN-FLOOR · Handoff

**Mission.** Open-source research and simulator: *What will intelligence cost in 2036?* Will consumer AI
subscription prices rise or fall through 2036, and when does AI become an affordable mass-market utility?
Inference economics (M1–M2) is an intermediate layer.

**Status (3 Dec 2026).** M2.1 complete within its stated limits. M2.2 simulator built (3 Dec 2026), awaiting QuantReviewer; see the M2.2 update at the end of this file.

## M2.1 checklist (state found → final)
| Deliverable | Codex left | Now |
|---|---|---|
| A. Subscription panel (raw, processed) | Partial: 15 sources, source-level excerpts, 2 transcription errors | Done: 27 sources, per-row evidence for archived rows, 80/82 strings verified, corrections logged |
| A. Data dictionary, source manifest, coverage report | Missing (sources.csv only) | Done: `DATA_DICTIONARY.md`, `sources.csv`, `coverage.csv`, `evidence_check.csv` |
| B. Metrics | Partial: 1 capability-fixed case, 2 diffusion cases | Done: + bundle timeline, price ladder, baselines, API-equivalent status, explicit not-computed reasons |
| C. Consumer economics layer | Mostly done (workloads, regimes, affordability) | Done: + `thresholds()` feasibility conditions at EUR 5/10/20/100 |
| D. M2.2 interface | Missing | Done (contract only): `src/token_floor/events.py` |
| E. Affordability test | Done | Unchanged |
| F. Historical evaluation | 1 persistence pair | Done as far as data allow: 19 prior-only targets; non-evaluable baselines documented |
| G. Dashboard | 2 pages, title | Done: history page extended (ladder, evidence, baselines, diffusion, coverage), lab uses backend thresholds |
| Report, docs, handoff | Missing | Done |

## Key paths
- Report: `reports/M2_1_consumer_pricing.md`
- Data: `data/raw/m2_1/`, `data/processed/m2_1/` (rebuild: `python scripts/build_consumer.py`; verify: `python scripts/verify_consumer_evidence.py`)
- Code: `src/token_floor/{consumer_history,households,events}.py`
- Dashboard: `python -m streamlit run dashboard/app.py` → http://localhost:8501 (also `run_dashboard.bat`)
- Screenshots: `reports/screenshots/{overview-landing,consumer-history,consumer-laboratory}.png`
- Logs: `DECISIONS.md`, `DATA_GAPS.md`, roadmap in `AGENTS.md`

## Tests
`python -m unittest discover -s tests` → **47 tests, OK** (3 Dec 2026).
This suite was always run with unittest, not pytest; pytest is not installed. Passing tests check arithmetic,
schema and traceability, not empirical validity.

## Commits (M2.1)
`b740ab3` Codex panel · `0df5055` Codex WIP preserved · `056ee33` Wayback evidence, corrections, verification,
baselines · `b194287` M2.2 contract, thresholds, dashboard · final docs commit (see `git log`).

## Blockers and open gaps
- Thin coverage: Perplexity, xAI and Microsoft
- Allowances: numbers exist only on help-page snapshots (3 plans); realized usage and like-for-like comparability unknown
- No within-series price change observed, so baselines cannot be discriminated
- Costs, margins and elasticities are unidentified

See `DATA_GAPS.md`.

## Next milestone (M2.2, on authorization)
Implement `Event.channel_value` time profiles and a monthly 2026–2036 loop over the existing chain, keeping one
efficiency baseline. Before that, it is worth extending the panel with dated numerical allowance evidence
(help-centre limit pages via Wayback), since that is the binding data gap.

## Update · numerical allowances (3 Dec 2026)
Added 10 dated numerical allowance observations from help-centre snapshots (each with a `bound` field). Dated values
with qualifiers; these are **not** one series per plan and are not like-for-like (DECISIONS.md #10):
- **Claude Pro** (messages, short conversations): at least 100 / 8 h (2023-10-11); at least 100 with reset
  ambiguous, 8 h vs 5 h (2024-04-02, excluded from comparison); around 45 / 5 h (2025-01-16, 2025-07-07)
- **ChatGPT Plus:** o1 50/week (2024-12-07, 2025-02-01), exact; o3 100/week (2025-09-01), exact, a snapshot that
  post-dates GPT-5 and may describe legacy-model access. Different models, so no pair is a trend.
- **Google AI Pro:** Pro-model prompts, up to 100/day (2025-10, 2026-02, 2026-05); the model name changes (2.5 Pro,
  Pro, Pro 3.1)

Evidence check: 108/110 strings verified. Agents: `.claude/agents/quant-builder.md` (QuantBuilder) and `.claude/agents/quant-reviewer.md` (QuantReviewer).

## Update · M2.2 event simulator (3 Dec 2026)
Built: `Event.channel_value`, `src/token_floor/simulator.py`, `config/m2_2_events.json` (ASSUMED presets), `scripts/run_m2_2.py`
-> `data/processed/m2_2/{paths.csv,summary.json}`, dashboard page "Event simulator 2026-2036", `tests/test_m2_2.py`,
`reports/M2_2_event_simulator.md`. Tests: `python -m unittest discover -s tests` -> **64 tests, OK**. Not committed; needs
QuantReviewer. Open: no cost of capital (Economist memo pending); M2.3 validation/sensitivity next, on authorization.

## Update · M2.2 review fixes (3 Dec 2026)
Applied QuantReviewer M2.2 findings 1-9 and Economist E1-E5 (not committed). Non-monotone threshold summaries; Owned and Rental run side by
side (`basis` column, `sensitivity.csv`, dashboard); ASSUMED `workload_rebound`, `capital_rate`, `residual_fraction`; `market_out_of_bounds`
flag; pass-through ineligible serves 0.0; "Credit tightening (ASSUMED mapping to grid_delay)" preset. Decisions #16-#17, gap logged in
DATA_GAPS. Tests: `python -m unittest discover -s tests` -> **75 tests, OK**. Rebuild: `python scripts/run_m2_2.py`. Open: second
QuantReviewer pass; M2.3 life sweep 3/4/5/6 and validation, on authorization.

## M2.2 closed and rental break-even check · 3 Dec 2026

The project owner confirmed both QuantReviewer passes and closure at `e39f76a`.
The earlier pending-review entries above describe intermediate states.

At January 2026, profile 95297 can supply 2.836 baskets per subscriber-month. The default
plan requires 2. At 20% target margin and EUR 2 overhead, the inference budget is EUR 2 for
a EUR 5 net fee and EUR 6 for a EUR 10 net fee. With the no-event Rental configuration,
unit cost in EUR/basket is 0.072 + 0.389899946234 × rental in USD/GPU-hour.

| Net monthly fee | Maximum rental (USD/GPU-hour) | Cut from 7.912 USD/GPU-hour |
|---|---:|---:|
| EUR 5 | 2.38010 | 69.92% |
| EUR 10 | 7.50962 | 5.09% |

Reproduce by varying only `rental_usd_gpu_hour` in the January no-event case and applying
`first_month_thresholds`. Checks at each unrounded crossing ±0.001 USD/GPU-hour
passed below and failed above. At list rental the sustainable monthly fee is EUR 10.39.
These conditional boundaries hold the planned load, workload, exchange rate, capacity and
other inputs fixed. QuantReviewer independently recovered both thresholds from the benchmark
and parameter files. The benchmark and list rental refer to February 2026. January is the
illustrative starting month. These calculations assign no date, probability or cause to a rental decline.

Next decision: authorize a dated rental-decline scenario. M2.3 validation and sensitivity
(including 3/4/5/6-year hardware lives), M3 and M4 remain separate milestones.

## M2.2 extension · temporary rental discounts

The owner authorized the rental scenario. The M2.2 simulator and dashboard now include two
ASSUMED discount paths. A 10% peak cut with flat technology supports EUR 10 from August 2027
through June 2029. A 75% peak cut also supports EUR 5 from January 2028 through January 2029.
See [the full comparison](reports/M2_2_event_simulator.md#extension--gpu-rental-decline-and-recovery)
for the efficiency and workload interactions, and decision #18 for the channel definition.
The next milestone is M2.3 validation and sensitivity, subject to separate authorization.

## M2.3 completed · 4 Dec 2026

The [M2.3 report](reports/M2_3_validation.md) documents the 80-path life/rate sweep, the prior-only
price replay and the structural eligibility audit. QuantReviewer separately reconciled the initial
costs and capacities, all 240 fee-threshold summaries, the 19 USD targets and ten trend forecasts.
At EUR 5 the tightest Owned case allows EUR 2.2189 overhead per subscriber-month. Predictive
validation remains INCONCLUSIVE. M3 requires authorization and a defensible source for any
sampling distribution. Reproduction commands and the two output files are linked in the report.

## M3 update (4 Dec 2026)

Codex started M3 on branch `quant-m3-codex` (worktree `.worktrees/quant-m3-codex`) and ran out of quota. Claude Code completed it.

| Deliverable | Codex left | Now |
|---|---|---|
| M3 engine (`src/token_floor/m3.py`) | Core paths, commercial mechanism, shocks, thresholds | Real (CPI-deflated) relative electricity replay from the engine baseline; frozen-source window verification; exact enumeration plus seeded sampler |
| Evidence registry (`config/m3_evidence.json`) | 141 parameters | + CPI deflator; window library 2001-2014 |
| Scenarios, tiers, shocks (`config/m3.json`) | Done | Unchanged |
| Geography (`config/m3_geography.json`) | 3 sourced nodes | Taiwan link resolved; Oregon level labelled ASSUMED |
| Exports `exports/v1` + `contracts/schemas` | Exporter only; schema module missing | 17 datasets, schemas, cost proximity, December snapshot labels |
| QUANT_DATA_CONTRACT.md, reports/M3_validation.md, DECISIONS, DATA_GAPS, BRAIN | Missing | Done |
| Tests | 13 written, 5 failing | 100 tests OK (1 pre-existing skip) |

Regenerate: `python scripts/build_m3_energy.py && python scripts/build_m3_registry.py && python scripts/export_m3.py --schema-out contracts/schemas`.
Next: owner review of M3 (AGENTS.md gate) → M4. The frontend (`frontend-claude`) can consume `exports/v1` via the mapping in QUANT_DATA_CONTRACT.md; not yet wired.

## M3 v2 update (4 Dec 2026)

The owner authorized the QuantReviewer second-review fixes (QR1-QR11) and the Economist v2 extension on 2026-12-04.
QuantBuilder implemented both in the worktree `.worktrees/quant-m3-codex` (branch `quant-m3-codex`, base 776d3f2).
**Not committed; awaiting QuantReviewer re-review.** M2 engine files are unchanged.

| Item | Now |
|---|---|
| Price level | Real 2026 EUR net of VAT (HICP 2% ASSUMED, 3% stress); nominal posted price exported; thresholds real |
| Anchor | `nominal_sticky` default; `real_constant`, `step_reset` (15%) options |
| Pricing | `sticky` (v1 mechanism, floor identity published), `contestable_low_tier` (m 0.2/0.5/1.0), `proportional` (sensitivity only) |
| Resale of spare capacity | discount d 0/0.1/0.5 or at the M2 clearing price; shortfall charged to subscribers |
| Overhead | grid ×0.5/1/2 (mainstream €1/2/4); Netflix USD 2.24/member-month ESTIMATED; Stripe 1.5% + €0.25 OBSERVED; `model_rd_eur` null |
| Capital and energy | real rates 4% / 6% / 11%; financing +3 pp (upper bound); electricity anchor 0.082 USD/kWh (Oregon 2025, OBSERVED) |
| Ensemble | 96 ASSUMED settings × 14 analogues per case, exhaustively enumerated (16,128 paths); shares of a declared grid, not probabilities (DECISIONS #36) |
| Exports | `exports/v2` (23 datasets, about 5.2 MB at the v2 close; 26 datasets and contract 2.1.0 after M3.1), contract 2.0.0 at the v2 close; `exports/v1` removed from the tree (kept at 776d3f2) |
| Docs | reports/M3_validation.md, QUANT_DATA_CONTRACT.md, DECISIONS #29-#38, DATA_GAPS, BRAIN §3-§4 |
| Tests | `python -m unittest discover -s tests` → 112 tests, OK (1 pre-existing skip), about 170 s |

Headline: under the sticky regime a posted €5 plan is excluded by construction (floor identity). Under a
contestable low tier, a posted €5 mainstream plan exists on owned hardware from 2026-01 with overhead ≤ €2 and a 20%
markup; on rented hardware not before 2030-01 (Abundance) or 2033-06 (Balanced), and never with a 50% resale
discount or at-market resale. Regenerate: `python scripts/build_m3_energy.py && python scripts/build_m3_registry.py
&& python scripts/export_m3.py --schema-out contracts/schemas`. Next: QuantReviewer re-review, commit by the main
session, then the owner's M3 gate before M4.

## M3 v2.1 review fixes (4 Dec 2026)

QuantReviewer re-review: PASS WITH FIXES. F1-F14 applied in the same worktree, **not committed**, M2 engine untouched
(DECISIONS #39-#43).

| Fix | Now |
|---|---|
| F1/F5 right-sized fleet | Resold spare ≤ 0.75 × one node's capacity per subscriber (Owned and Rental); `fleet_not_right_sized` is a sensitivity variant only; no credit above 0.75 × capacity |
| F2 market resale | d = max(0, 1 − min(c, P_inv(Q_spare))/c); right-sized d = 0 everywhere; not-right-sized Abundance Rental d > 0 from 2031-07, 0.230 in Dec 2036 |
| F3 contestable entrant | posted = (baskets × c + entrant overhead) × (1+m), margin 0, no resale shortfall; resale-invariant; no cost proximity |
| F4 | shortfall capped at avoidable cost c − marginal × FX |
| F6-F12, F14 | energy label, Hyperion press lead, CoreWeave 10-K, "Enumerated analogue layer", `hicp_for_nominal`, shares by regime, `spell_free`, c_ref control note, metadata MIXED |
| F13 | pinned values and dates (tests) |
| Exports | `exports/v2` regenerated, 5,570,191 bytes; registry 170 parameters |
| Tests | `python -m unittest discover -s tests` → 114 tests, OK (1 pre-existing skip) |

Headline: posted = (baskets × cost + entrant overhead) × (1+m). A posted €5 mainstream plan exists on owned hardware
from 2026-01 with entrant overhead ≤ €2 and m ≤ 0.5; on rented hardware from 2028-10 (Abundance) / 2031-03 (Balanced)
at m 0.2 and €1 overhead, with the H100 rent held flat in real terms; never with €4 overhead or in Rental Scarcity.
Default-setting sustainable fees, posted sticky prices and break-even overheads are unchanged. Next: QuantReviewer
second re-review, commit by the main session, then the owner's M3 gate before M4.

## M3.1 built (4 Dec 2026)

Owner-approved in DECISIONS #44; design #45-#47; **not committed**, awaiting QuantReviewer. Worktree
`.worktrees/quant-m3-codex`, parent `99b7397`. M2 engine files unchanged. Report: `reports/M3_1_validation.md`.

| Item | Now |
|---|---|
| Variance decomposition | `src/token_floor/{anova,grid_variance}.py` → `exports/v2/variance_decomposition.json` (216 rows; exact ANOVA; **read the `sticky` and `contestable` scopes first** (e.g. contestable posted price Dec 2036: overhead 0.69-0.81 Owned, markup rising with cost; sticky: anchor variant only); `pooled` weights regimes 5:3 by declared variant count, #42/#48; never kept as its own category; shares describe the grid design) |
| Sobol frontier | `src/token_floor/{sobol,frontier}.py` → `exports/v2/frontier_sweep.json` (72 rows; N = 1,024 unscrambled, six ASSUMED ranges, DECISIONS #45; boundary points re-evaluated by tests) |
| Whole-node spare | `m3.whole_node_spare`; d0/market unchanged, d10/d50 settings lower (384 of 1,152 ensemble settings; Rental mainstream EUR 5 dates up to 6 months earlier, conditional on the ASSUMED 100,000 subscribers: the spare is a sawtooth, #46) |
| Engine manifest | `src/token_floor/engine_manifest.py` → `exports/v2/engine_manifest.json` (11 modules; M3.1 commit null until committed) |
| Versions | model 3.2.0, contract 2.1.0, 26 datasets, registry 176 parameters |
| Tests | `python -m unittest discover -s tests` → 142 tests, OK (1 pre-existing skip), about 12 min on a loaded machine (114 at the v2.1 close + 28 in `tests/test_m3_1.py`) |

Regenerate: `python scripts/build_m3_registry.py && python scripts/export_m3.py --schema-out contracts/schemas`
(about 3 min). Next: QuantReviewer, commit by the main session, then the owner decides on M4a.

## M4a built (4 Dec 2026)

Owner-approved in DECISIONS #44; design #49-#53; **not committed**, awaiting QuantReviewer. Worktree
`.worktrees/quant-m3-codex`, parent `9800c4a`. M2 and M3 engine files unchanged. Report: `reports/M4a_validation.md`.

| Item | Now |
|---|---|
| Capex panel (OBSERVED) | `scripts/build_m4a_capex.py [--fetch]` -> `data/raw/m4a/*_capex_facts.json`, `data/processed/m4a/capex_quarterly.csv` (155 rows = 5 filers x 31 quarters, 2019Q1-2026Q3, none missing) |
| SD loop + regimes | `src/token_floor/{sd,sd_runs,sd_export}.py`, `config/m4a.json` -> `sd_paths.json`, `sd_regimes.json` (36 runs each; anchored supply line, 8 substeps, #54) |
| Pattern check | `python scripts/run_m4a.py` -> `data/processed/m4a/capex_validation.json`; cutoff 2024Q4 / filed 2025-03-31; official verdict FAIL (SD hold-out MAPE 43.4% vs 38.0% persistence, 39.0% trend); alternatives are post-hoc |
| Frontend request | `exports/v2/frontier_points.json` (Sobol replay data) |
| Versions | model 3.2.0 (M3 family), SD 4a.1.0 (family `m4a_sd`), contract 2.2.0, 30 datasets; QuantReviewer PASS WITH FIXES, F1-F11 applied |
| Manifest | `m4a_system_dynamics` PARTIAL, `threshold_regimes` IMPLEMENTED |

Next: QuantReviewer, commit by the main session, then the owner decides on M5 (ABM) and whether to collect cloud
revenue / capacity data to identify the investment response.

## Update · M5 pre-registration frozen (5 Dec 2026)
- Tag `m5-prereg-v1` → commit 2ab9bc2f4eb846a8c155132c4c1d2f606e91b0b0 (branch quant-m3-codex).
- Manifest sha256 (config/m5_prereg_manifest.json): aacf2be110d4bb63c6bd9f3b28e0887ddd6f9765655274bee056276a6b8ccce9.
- Full suite at the freeze: 214 tests OK (2 skipped before tagging; the tag-blob comparison now runs).
- Next: M5 phase 2 (build the ABM against the frozen criteria, then score with scripts/score_m5.py).
