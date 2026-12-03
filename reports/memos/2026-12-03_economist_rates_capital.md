# Memo 001 · Economist → QuantReviewer · Rates and macro channels (3 Dec 2026)

Status: **awaiting QuantReviewer refereeing**. These are opinions with cited sources, not accepted model
changes. Sources were not re-verified by the main session.

## 1. Bottom line
- **The Owned basis understates cost.** Hardware amortization `purchase/(life·8760)` has no cost of capital.
  At the current config (USD 36k per GPU, 4 years), an annuity at 6–12% raises the amortization line by
  +15–32%. Severity: MAJOR.
- **Rates enter M2.2 by cost basis and vintage.** They apply to the Owned basis and to new vintages only.
  Rental already embeds the lessor's financing cost, so a rate shock never touches Rental directly.
- **Rates are not a first-order driver of the USD 20 sticker price.** They act through the funding regime
  (how much subsidy a provider tolerates), through allowances and through the capex pipeline.

## 2. Mechanisms → code
| Mechanism | Where it enters the model |
|---|---|
| Cost of capital | `production.py`, Owned branch: `(P − S·(1+r)^−n)·CRF(r,n)`, with `CRF = r/(1−(1+r)^−n)` |
| Useful life | `life_years`. Accounting life is not economic obsolescence. |
| Credit conditions | `pipeline_nodes` and `delay_days`. These are quantity effects, not unit-cost effects. |
| Natural rate (r*) | Sign is ambiguous: it rises if AI capital complements labour and loosens policy if it substitutes (IMF). Do not hard-code a drift. |
| Inflation, energy, FX | `energy_usd_kwh`, the `energy_shock` channel, and the ASSUMED EUR/USD in `households.py` |

## 3. Evidence (dated, as cited by the Economist)
- **IMF WP/2025/224**, Melina & Villa (31 Oct 2025). The sign depends on ICT–labour substitution.
  https://www.imf.org/en/publications/wp/issues/2025/10/31/from-servers-to-rates-ai-ict-capital-and-the-natural-rate-571484
- **Minneapolis Fed** (3 Aug 2026). AI raises the short- and medium-run natural rate; the effect is offset by
  weaker construction, and there is no productivity boom so far.
  https://www.minneapolisfed.org/article/2026/how-is-ai-influencing-interest-rates-investment-productivity-prices-and-more
- **BIS Bulletin 120** (7 Jan 2026). AI capex is shifting toward debt and private credit.
  https://www.bis.org/publ/bisbull120.htm
  Also BIS Quarterly Review, March 2026: https://www.bis.org/publ/qtrpdf/r_qt2603u.htm
- **Meta/Blue Owl "Beignet".** USD 27.3bn of notes due 2049 at a 6.58% coupon, A+ rated, against roughly 5.5%
  on comparable Meta bonds. Source is press.
  https://fortune.com/2025/10/31/metas-27-billion-bet-turns-ai-compute-into-wall-streets-hottest-new-investment/
- **CoreWeave.**
  - 2030 notes at 9.25%; short-term weighted average rate 12.3% (30 Jun 2025) vs 9.6% (end-2024);
    weighted average cost of debt cut by more than 300 bp in FY2025.
    https://s205.q4cdn.com/133937190/files/doc_financials/2025/q4/CoreWeave-Inc-FY25-10-K-7.pdf
  - Equipment depreciated over 6 years, up from 5 in 2023.
    https://www.sec.gov/Archives/edgar/data/1769628/000114036125032095/R32.htm
- **Server lives at hyperscalers.**
  - Amazon: a subset of servers cut from 6 to 5 years (2025).
    https://www.sec.gov/Archives/edgar/data/1018724/000101872425000004/R24.htm
  - Meta: most servers extended to 5.5 years (2025).
    https://investor.atmeta.com/investor-news/press-release-details/2025/Meta-Reports-Fourth-Quarter-and-Full-Year-2024-Results/default.aspx
  - Microsoft: 2–6 years.
    https://sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm
- **Price stickiness.** Knotek (REStat 2011): convenient prices are among the stickiest.
  https://econpapers.repec.org/RePEc:tpr:restat:v:93:y:2011:i:3:p:1076-1086
- **Ads on low tiers.** OpenAI began testing ads on Free and Go on 9 Feb 2026; Plus and above stay ad-free.
  https://openai.com/index/our-approach-to-advertising-and-expanding-access/

## 4. Proposed changes
**P1 · `capital_rate`** (ASSUMED, nominal pre-tax hurdle rate, bounds [0, 0.30]; Owned basis only)
- Formula: `amort = (purchase·(1+gpu_tariff) + host − residual·(1+r)^−n)·CRF(r,n)/8760`.
- At r = 0 the formula reduces to 1/n, so current results are reproduced.
- Scenario values:
  - Hyperscaler: 0.06 / 0.08. Floor set by the debt cost above; the equity premium is ASSUMED.
  - Neocloud: 0.10 / 0.13. Based on CoreWeave's notes and short-term rate.
- Effect on amortization (current config, 4-year life):

  | Rate | USD per GPU-hour |
  |---|---|
  | 0% (current, straight line) | 1.027 |
  | 6% | 1.186 |
  | 8% | 1.241 |
  | 12% | 1.353 |

**P1 · `residual_fraction`** (ASSUMED)
- Values 0 / 0.1 / 0.2. There is no observed secondary-market GPU price series; log it in DATA_GAPS.

**P2 · `life_years` scenarios**
- Run at 3 / 4 / 5 / 6 years, bracketed by the filings above.
- Record in DECISIONS that accounting life is not economic life.
- Extremes: 12% over 3 years gives 1.711 USD/GPU-h; 6% over 6 years gives 0.836.

**P2 · M2.2 event channels** (no probabilities)
- `capital_rate_shift` (bp): Owned basis only, and only for vintages bought on or after the shock month.
- `rental_rate_pass` (fraction, ASSUMED): applies only when rental contracts reprice. It never combines with
  `capital_rate_shift` on the same basis.
- Credit tightening: cuts `pipeline_nodes` and raises `delay_days`.
- Capex bust: a negative rental deviation (needs a new registry bound) with installed supply unchanged.

**P2 · Nominal vs real**
- Keep the engine nominal.
- Report real values using US CPI for USD series and euro-area HICP for EUR series (OBSERVED history from FRED
  and the ECB), with ASSUMED forward paths. Do not blend the two.
- Model EUR consumer prices separately. Google AI Pro at EUR 21.99 vs USD 19.99 likely includes VAT.

**P3 · Rental list price**
- Label `rental_usd_gpu_hour` 7.912 as an on-demand list price.
- Its gap to Owned cost reflects utilisation risk and lessor margin, not the interest rate.

## 5. Disagreements and falsifiers
1. **The USD 20 tier stays nominally fixed across most rate paths**, so it falls in real terms. Adjustment
   happens through allowances, then tiers, then ads.
   - Falsifier: a nominal change in a flagship price within 6–12 months of credit tightening or a widening in
     hyperscaler spreads.
2. **Rates act through the funding regime** (choice of commercial regime), not through `P_sust`. The
   literature can inform r, asset lives and price rigidity. It cannot identify margins, subsidy tolerance or
   regime-switch timing, which stay ASSUMED.
3. **No baseline r\* trend.** The cited sources disagree on its sign over 10 years.
