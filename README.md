# TOKEN-FLOOR (WORK IN PROGRESS)

**What will intelligence cost in 2036?**

TOKEN-FLOOR is an open research project and simulator. It asks whether consumer AI subscription prices will rise or
fall through 2036, and when AI could become an affordable, Spotify-like mass-market utility: a €20 plan falling to
€5–10, €100-level capability at €20, or practically unlimited use. Inference economics (the cost of serving tokens on
GPUs) is an intermediate layer, not the goal.

**Website:** https://lcodin.github.io/token-floor-workinprogess/

**Branches:** `quant-m3-codex` (default) holds the engine, data, reports and the frozen M5 pre-registration; `frontend-claude` holds the public website in `web/`; `gh-pages` holds the built site.

> **Disclaimer.** Everything here is a **conditional scenario**: an output that holds only under named, labelled
> assumptions. Nothing in this repository or on the website is a forecast, a prediction or a probability, and nothing
> is financial, investment or purchasing advice. Shares shown on the site are shares of a declared grid or of a
> deterministic sweep, never probabilities. Several validation checks are INCONCLUSIVE, and one official check
> (M4a) **failed**. Both are reported as such.

---

## Core ideas

- **Cost and price are different things.** Falling inference cost does not imply a falling subscription price. The
  observed ~USD 20 flagship tier has stayed flat. Providers adjust through better models, allowance changes and new
  tiers (USD 5–8 low, USD 100–500 high), not through the sticker price.
- **Scarcity is rationed through limits and model gating**, not price. Allowances are recorded exactly as stated on
  each dated page (documented unlimited / dynamic / undisclosed / numerical / relative / missing).
- **Unidentifiable parameters are named ASSUMED scenario inputs, never distributions.** These include proprietary
  costs, usage, margins, elasticities, FX and fleet allocation.
- **Two workload classes.** Human-paced use and reasoning/agentic use are kept apart. A flat rate for human use is not
  unlimited agentic compute.
- **Feasibility is not monotone.** Results report the first month a threshold is reached, the last infeasible month
  and the spells in between, never "feasible from".

The full rules are in [AGENTS.md](AGENTS.md), and the logic and status are in [BRAIN.md](BRAIN.md). Every material
judgment is logged in [DECISIONS.md](DECISIONS.md), and every missing source is logged in [DATA_GAPS.md](DATA_GAPS.md).

## Method in brief

| Stage | What it does | Status and verdict | Report |
|---|---|---|---|
| M0–M1.2 | Feasibility, historical decomposition of API prices, data recovery, audit | M1 gate **INCONCLUSIVE**. The evidence supports a change in the posted price of a fixed workload, not a change in serving cost, efficiency or scarcity. | [M0](reports/M0_feasibility.md), [M1](reports/M1_decomposition.md), [M1.1](reports/M1_1_identification.md), [M1.2](reports/M1_2_methodological_revision.md) |
| **M2 cost engine** | Deterministic cost and capacity engine: production cost per basket of tokens on measured throughput, effective capacity and a conditional market regime, `P = max(C_sustainable, P_market_clearing)`. Owned and Rental GPU bases are always shown side by side. | Supports conditional comparative statics only. Demand and private costs are unidentified. | [M2](reports/M2_structural_model.md) |
| M2.1 consumer layer | Dated subscription panel (official pages and Wayback snapshots), allowances, and the sustainable-fee feasibility condition `P_sust = (C_inf + C_other)/(1 − margin)` | Complete within stated limits | [M2.1](reports/M2_1_consumer_pricing.md) |
| **M2.2 events** | Deterministic monthly event simulator, 2026-01 → 2036-12. Twelve named ASSUMED event presets (for example export restrictions, GPU tariff, energy crisis, grid delays, demand surge, efficiency breakthrough, credit tightening) with start, ramp, duration, recovery and persistence, and **no event probabilities**. | Closed after two independent reviews | [M2.2](reports/M2_2_event_simulator.md) |
| M2.3 validation | Hardware accounting-life sweep and historical tests on the frozen panel | Predictive verdict **INCONCLUSIVE**: 19 repeated USD prices, no repeat EUR targets | [M2.3](reports/M2_3_validation.md) |
| **M3 scenario ensemble** | Real 2026 EUR net of VAT; sticky, contestable and proportional pricing regimes; resale of spare capacity; overhead grid; exact replay of 14 historical electricity analogues. The ensemble **exhaustively enumerates** 96 ASSUMED settings × 14 analogues per case (16,128 paths). Nothing is drawn at random. | Reviewed (PASS WITH FIXES, then PASS). Shares are of a declared grid, never probabilities. | [M3](reports/M3_validation.md) |
| **M3.1 decomposition and Sobol** | Exact factorial (ANOVA/Hoeffding) variance decomposition of the declared grid. Deterministic Sobol sweep (N = 1,024, six ASSUMED continuous inputs) mapping where €5/€10 plans become cost- or commercially feasible. Engine manifest. | Variance shares describe the grid design. Swept-space shares are "not a probability". | [M3.1](reports/M3_1_validation.md) |
| **M4a System Dynamics** | OBSERVED hyperscaler capex panel from SEC EDGAR XBRL (MSFT, GOOGL, AMZN, META, ORCL; 2019Q1–2026Q3, none imputed), an investment loop coupled to the cost engine, and deterministic threshold regimes (glut / balanced / shortage) | **Official pre-declared hold-out: FAIL** (SD MAPE 43.4% vs 38.0% persistence and 39.0% trend). The module is marked PARTIAL. Post-hoc alternatives are labelled "not a test". | [M4a](reports/M4a_validation.md) |
| **M5 agent-based model** | Oligopoly pricing ABM. Can firm and consumer rules, unforced, reproduce a flat ~USD 20 flagship, emerging low and high tiers, and scarcity rationed by allowances? | **Pre-registration frozen** at git tag `m5-prereg-v1` (2026-12-05), before any ABM code exists. No simulation results yet. Results are published only if the patterns are reproduced unforced; a FAIL is reported as a FAIL. | [design](reports/M5_design.md), [pre-registration](reports/M5_preregistration.md) |
| M4 public platform | Static website (`web/`), reading versioned JSON exports; it never runs the engine | This repository and its GitHub Pages site | [web/README.md](web/README.md) |

Rejected on purpose: Monte Carlo over arbitrary assumptions, composite commodity indices, event probabilities,
probabilistic Dynamic Bayesian Networks and estimated Markov switching. None of the inputs needed to identify them
has a defensible distribution.

## Data provenance rules

Every parameter carries a tag, a unit, a geography, a date and a source:

- **OBSERVED**: read directly from a dated public source (for example an official pricing page, a Wayback
  snapshot, an SEC filing or an EIA series). Raw responses are kept with SHA-256 checksums where redistribution is
  permitted.
- **ESTIMATED**: derived from observed data by a documented transformation, for example cost per basket from a
  measured benchmark and a dated GPU tariff.
- **ASSUMED**: a named scenario input that cannot be identified from data, for example margins, usage, elasticities,
  FX, capital rates and behavioural parameters. It is shown as a scenario setting, never as a distribution.

Missing values are `null`, never zero or "unlimited". History is never backfilled from current pages, and there is no
look-ahead or circular calibration. USD and EUR series are kept separate and never converted in the data. FX appears
only as an ASSUMED model input. Passing tests checks arithmetic, schemas and traceability. It is not empirical
validation.

License-unverified source bodies are not distributed. They stay in a local, gitignored cache (`data/raw/private/`) and
appear in manifests only by URL and SHA-256.

## Run it locally

Requirements: Python 3.11+ and Node.js 20+ (for the site).

### Quantitative engine and tests

```bash
python -m pip install -r requirements-dashboard.txt jsonschema
python -m unittest discover -s tests          # unittest, not pytest; the full suite takes several minutes
```

The tests need the git tag `m5-prereg-v1` (the M5 pre-registration check compares files with the tagged blobs). If
you cloned without tags, run `git fetch --tags`.

Rebuild outputs (offline, from committed raw data):

```bash
python scripts/build_consumer.py                                   # M2.1 consumer panel
python scripts/run_m2_2.py                                         # M2.2 event paths
python scripts/build_m3_registry.py && python scripts/export_m3.py --schema-out contracts/schemas   # M3 / M3.1 exports
python scripts/build_m4a_capex.py && python scripts/run_m4a.py     # M4a capex panel and SD loop
```

Local research dashboard (Streamlit):

```bash
python -m streamlit run dashboard/app.py      # http://localhost:8501
```

### Website (branch `frontend-claude`)

```bash
git checkout frontend-claude
cd web
npm install
npm run dev            # http://localhost:3100
npm run build          # static export to web/out/
npm run build:pages    # static export for a GitHub Pages project subpath (NEXT_PUBLIC_BASE_PATH, default /token-floor)
```

The site reads versioned JSON in `web/public/data/`, produced from the engine exports by `web/scripts/m3_bridge.py`
and `web/scripts/export_frontend_data.py`. The data contracts are [QUANT_DATA_CONTRACT.md](QUANT_DATA_CONTRACT.md) and
[FRONTEND_DATA_CONTRACT.md](FRONTEND_DATA_CONTRACT.md).

## Repository map

| Path | Contents |
|---|---|
| `src/token_floor/` | Engine: production, market, structural, consumer layer, events and simulator, M3, M3.1 (ANOVA, Sobol, frontier), M4a SD |
| `config/` | Versioned scenario configs and the evidence registry (`m3_evidence.json`) |
| `data/raw/`, `data/processed/` | Dated raw evidence (checksummed) and derived datasets |
| `exports/v2/`, `contracts/schemas/` | Versioned engine exports and their JSON schemas |
| `reports/` | Milestone reports, validation verdicts and memos |
| `tests/` | unittest suite |
| `dashboard/` | Local Streamlit research terminal |
| `web/` (branch `frontend-claude`) | Public Next.js static site |

## Licence

- **Code** (`src/`, `scripts/`, `tests/`, `dashboard/`, `web/` source and build scripts): [MIT](LICENSE).
- **Derived data, exports and reports** (`data/processed/`, `exports/`, `web/public/data/`, `reports/`, and
  `config/` scenario files): [CC BY 4.0](LICENSE-DATA.md). Please cite as "TOKEN-FLOOR, https://github.com/Lcodin/token-floor-workinprogess, commit <SHA>".
- **Third-party source data keeps its own terms.** SEC EDGAR filings and EIA and BLS series are US-government public
  domain. Provider prices and allowances are cited facts with short quotations and dated URLs. The LiteLLM price maps are
  MIT (`data/raw/LITELLM-LICENSE`), the world-atlas topology is ISC (`web/public/geo/LICENSE-world-atlas.txt`), and
  benchmark artifacts belong to their original authors. See [LICENSE-DATA.md](LICENSE-DATA.md).

## How this was built

The engine and the site were developed with AI coding agents (Codex and Claude Code) under the rules in
[AGENTS.md](AGENTS.md). Every milestone went through a build, then an independent adversarial review, then fixes,
then a second review. The review findings and verdicts are recorded in the reports and in DECISIONS.md.
