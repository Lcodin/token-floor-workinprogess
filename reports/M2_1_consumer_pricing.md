# M2.1 · Consumer subscription prices, allowances and feasibility

3 December 2026 · Status: **complete (scope-limited)** · Next: M2.2 (awaiting authorization)

Core question: will consumer AI subscription prices rise or fall through 2036, and when does AI become an
affordable mass-market utility? M2.1 builds the historical evidence base and a deterministic feasibility layer.
It does **not** forecast prices.

## 1. What was built

| Deliverable | Location |
|---|---|
| Raw evidence (37 source files, verbatim excerpts) | `data/raw/m2_1/*.json`; private captures in `data/raw/private/` (gitignored) |
| Normalized panel: sources, observations, prices, access, coverage | `data/processed/m2_1/*.csv` |
| Evidence verification (110 strings) | `data/processed/m2_1/evidence_check.csv`, `scripts/verify_consumer_evidence.py` |
| Data dictionary | `data/processed/m2_1/DATA_DICTIONARY.md` |
| Metrics | `data/processed/m2_1/metrics.json`, `src/token_floor/consumer_history.py` |
| Consumer economics layer (extended, not duplicated) | `src/token_floor/households.py` |
| M2.2 interface contract (defined, not implemented) | `src/token_floor/events.py` |
| Dashboard pages | `dashboard/consumer_views.py` (Consumer subscription history; Subscription feasibility laboratory) |
| Tests | `tests/test_consumers.py`, `tests/test_events.py`, `tests/test_dashboard.py` |

## 2. Data

**Sources.** Official pricing pages, announcements, help-centre changelogs and Wayback Machine copies of
official pricing pages. Third-party trackers were not used as evidence. Every row is `OBSERVED`; no row is
estimated or backfilled.

**Size.** 67 plan observations, 48 witnessed prices, 76 access statements, 37 sources, 2023-02-01 → 2026-12-03.

**Verification.** 108 of 110 excerpt/evidence strings were reproduced verbatim from stored captures. Exceptions:
Perplexity (live page HTTP 403, no capture) and Microsoft 365 Premium Spain (client-rendered page; the EUR 22.00
transcription is flagged `unverified`). Two inherited transcriptions were corrected after comparison with
the captures: the Oct 2026 Claude API credits apply to **Max** (USD 100) and **Ultra** (USD 200), not "Max
5x/20x"; and the xAI excerpt was made literal.

**Coverage** (`coverage.csv`):

| Provider | Market | Years with priced observations | Notes |
|---|---|---|---|
| OpenAI | US / USD reference | 2023, 2024, 2025, 2026 | Densest series; Plus, Pro 100/200/500, Go |
| Anthropic | US / USD reference | 2023, 2025, 2026 | Pro, Max 5x/20x, Max, Ultra; pages state tax excluded |
| Google | USD reference / US | 2024, 2025, 2026 | AI Premium → AI Pro (separate plan ids), Ultra |
| Google | ES (EUR) | 2025 | AI Pro EUR 21.99, Ultra EUR 274.99 |
| Microsoft | US / ES | 2024 / 2026 | Copilot Pro launch only; ES M365 unverified |
| xAI | USD reference | 2026 | The X Subscription tiers only |
| Perplexity | USD reference | 2026 | One live observation, no capture |

The EUR/Spain series is separate and is never converted.

## 3. Findings (descriptive, verified evidence only)

1. **No nominal list-price change inside any observed plan series.** There are 19 prior-only targets across 9
   plan/market series. In every one, the witnessed monthly price equalled the previous witnessed price:
   ChatGPT Plus USD 20 (2023→2026), Claude Pro USD 20, Google AI Pro USD 19.99, ChatGPT Pro USD 200, Google AI
   Ultra USD 249.99. Observations are sparse, so this does not prove prices never moved between dates.
2. **Adjustment happens through the tier ladder, not the sticker price.** New price points appear above and
   below the ~USD 20 anchor:
   - lower: ChatGPT Go USD 8 (US, Jan 2026); X Subscription Plus USD 8 (Oct 2026)
   - upper: ChatGPT Pro USD 200 (Dec 2024), Claude Max USD 100/200 (Apr 2025), Google AI Ultra USD 249.99
     (May 2025), ChatGPT Pro 100 (by Apr 2026) and Pro 500 (Sep 2026), Claude Ultra USD 200 (Dec 2026)
3. **The USD 20 tier improves in capability; quantity is observed only on help pages.** The headline model at
   fixed price moved GPT-4 → o1 (limited) → GPT-5 → GPT-5.2 Thinking, and Gemini Ultra 1.0 → 1.5 Pro → 2.5 Pro →
   3 Pro. The 18 flagship priced-page observations carry no numbers (allowance `missing`, `undisclosed`,
   `dynamic` or relative; statuses are "as stated on that page"). Help-centre snapshots do give dated numerical
   allowances for Claude Pro (at least 100 messages / 8 h in 2023-10; reset ambiguous 8 h vs 5 h in 2024-04;
   around 45 messages / 5 h in 2025-01 and 2025-07), ChatGPT Plus (o1 50/week 2024-12 and 2025-02; o3 100/week
   2025-09, a snapshot that may describe legacy-model access) and Google AI Pro (Pro prompts up to 100/day,
   2025-10 to 2026-05). They differ in model, reset and bound, so they are **not** like-for-like and are listed in
   `metrics.json` ("Dated numerical allowances by plan") without a trend.
4. **Allowances are restructured at constant price.** In Apr 2025, USD 200 bought "20x more usage than Pro"
   (Max 20x). In Dec 2026 the USD 200 Ultra plan states "10x Pro usage every week" with no 5-hour limit, plus
   USD 200/month API credits. Reset windows differ, so the two multiples are **not** directly comparable.
5. **Diffusion of identical features is fast where observed.** Deep research went from Pro 200 to Plus in
   23 days (Feb 2025). Astra Ultrafast had not reached Pro 100 after 65 days (censored at 2026-12-03). That
   is one uncensored case, which is not enough for a lag distribution.
6. **Capability-fixed access price** exists for one date only: on 2026-09-09, GPT-Live-1 voice at ≥10 h/day
   cost USD 100 at minimum, and ≥16 h/day cost USD 200. No time series of capability-fixed prices is
   defensible yet.

## 4. Metrics: computed vs not computed

| Metric | Status | Reason |
|---|---|---|
| Capability-fixed access price | One date (voice hours) | Only capability with numeric allowances on several priced tiers on one date |
| Price-fixed bundle (USD 20 tier) | Computed (timeline) | Capability listed; quantity mostly unobservable |
| Diffusion lag, identical feature | 2 cases (1 censored) | Monitoring evidence exists for only these |
| Diffusion lag, equivalent benchmark | Not computed | No licensed, dated benchmark mapping assembled; no invented equivalences |
| API-equivalent plan value | Not computed | No plan documents a token-denominated allowance; Claude API credits are reported at face value only |
| Epoch AI / Artificial Analysis joins | Not used | Coverage and licensing for plan-level joins were not established within M2.1 |

## 5. Historical evaluation

Prior-only forecasts of the next witnessed price within each series (`chronological_baselines`):

| Baseline | Targets scored | MAE (currency units) |
|---|---|---|
| Constant nominal price | 19 | 0.00 |
| Log-linear trend on earlier witnessed prices | 10 (≥2 earlier dates) | 0.00 |
| Constant diffusion lag | — | Not evaluable (one uncensored lag) |
| Declining capability-fixed price | — | Not evaluable (one priced date) |

Both baselines are trivially exact because no within-series change occurred. This is a description of
sticky sticker prices in a sparse sample. It is **not** a validated forecast, and it cannot discriminate
between the baselines. What remains unidentified:
- realized allowances
- per-subscriber usage
- provider costs and margins
- churn and elasticities
- realized usage against the stated limits
- comparability of allowances across resets, models and qualifiers (at least / around / up to)

## 6. Consumer economics layer (`households.py`)

These objects are kept separate:
- **Sustainable production cost** (M2 engine, EUR/basket via an ASSUMED FX rate)
- **Sustainable subscription economics** `P_sustainable = (C_inference + C_other) / (1 − target_margin)`. This
  is a feasibility identity, not a prediction.
- **Nominal commercial price** (regime output)
- **Capability-fixed access price** (empirical, section 4)
- **Allowances/rationing** (sessions and agent jobs served)

**Workloads.** There are two workload classes: human-paced sessions and reasoning/agentic jobs, each with an
assumed basket intensity. One basket is one million generated tokens plus the M2 profile's prompt burden.

**Commercial regimes** (named assumptions, not derived from the M2 equilibrium price):

| Regime | Assumed behaviour |
|---|---|
| Sticky pricing | Fee stays at the anchor |
| Competitive pass-through | Fee falls by a pass-through share of cost savings versus a reference cost |
| Scarcity/rationing | Surcharge when capacity binds; human sessions reserved before agent jobs |
| Premium differentiation | Frontier premium |

`thresholds()` reports, for illustrative EUR 5/10/20/100:
- cost per subscriber
- required fee
- break-even EUR/basket
- basket, session and job ceilings
- capacity sufficiency and feasibility

**Example.** Base M2 scenario; ASSUMED 100,000 subscribers sharing the fleet, 0.90 EUR/USD, EUR 2 other cost,
20% margin, 0.01 basket per session, 0.2 per job. The base scenario gives EUR 3.16/basket and 2.84 baskets
per subscriber.

| Workload | Required fee | Feasible at 5 / 10 / 20 / 100 |
|---|---|---|
| 100 human sessions | EUR 6.45 | no / yes / yes / yes |
| 100 sessions + 5 agent jobs | EUR 10.39 | no / no / yes / yes |
| 100 sessions + 50 agent jobs | EUR 45.91 | no at any fee: exceeds allocated capacity |

Every input in this example is an assumption. The example shows why a human-paced flat rate is not the
same as unlimited agentic compute. It is not an estimate of any provider's economics.

**Affordability test.** Configurable dimensions:
- price threshold
- minimum capability (legacy / frontier)
- minimum human and agent allowances
- service quality (the selected p99 latency contract)
- substitutability (number of equivalent providers; unknown by default)

Thresholds are illustrative; no Spotify price is used.

## 7. M2.2 interface (`events.py`, contract only)

The pipeline is `Event → M2 shock channels → structural.evaluate → Supply.from_m2 → commercial(regime) →
affordability → ConsumerOutcome`.

**Events** carry:
- start month
- ramp
- duration (None = permanent)
- recovery
- persistence
- per-channel severity in the M2 registry's units and bounds

Simultaneous events on one channel add and are then clipped to the registry bounds; clipping is reported.
There are no event probabilities.

**Double counting.** An `EfficiencyPath` is the single source of technological progress, either a
historical trend or a bottom-up path, never both. `speed_gain` events are rejected unless declared
deviations from that baseline. Time profiles are left for M2.2 (`NotImplementedError`).

**Efficiency baseline.** `EfficiencyPath` defines a cumulative multiplicative speed factor
`(1 + annual_speed_gain)^(month/12)` (`EfficiencyPath.factor(month)`), applied to the profile's measured
throughput (`output_tps_gpu`) before `evaluate`. It is never routed through `cfg` (which rejects unknown keys and
bounds `serving_efficiency` to [0.01, 1]) or through the `speed_gain` shock channel (clipped at 5). Event
`speed_gain` deviations apply on top. `annual_speed_gain` is validated only as finite and > -1; any plausibility
cap would be a separate ASSUMED choice.

## 8. Limitations

- Sparse dates: points, not continuous series; prices between observations are unknown.
- Wayback snapshot geography is undocumented, so those rows are "USD reference", not US. On unpriced help pages
  "USD reference" means only that geography is not stated. The Claude Pro 2023-09-07 row is "US" while later rows
  are "USD reference", so the Claude Pro series is split by region label.
- Access statuses describe what a given page states, not the plan. Allowance `bound` (lower/approx/upper/exact)
  and ambiguous resets (Claude Pro 2024-04) limit comparability.
- Plan renames (Google AI Premium → AI Pro) are kept as separate series rather than asserted continuations.
- Tax is stated only by Anthropic (excluded); elsewhere it is unstated.
- Perplexity and xAI are thin; Microsoft coverage is mostly outside the AI-only product.
- Consumer-layer outputs depend entirely on ASSUMED usage, overhead, margin, FX and fleet allocation.
- Passing tests verify arithmetic and data integrity, not empirical validity.
