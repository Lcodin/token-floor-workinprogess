# TOKEN-FLOOR data and documentation licence (CC BY 4.0)

Copyright (c) 2026 Lcodin and TOKEN-FLOOR contributors.

Unless a file or folder states otherwise, the **original** data, exports and written material in this repository are
licensed under the **Creative Commons Attribution 4.0 International licence (CC BY 4.0)**:
https://creativecommons.org/licenses/by/4.0/legalcode

## Scope: covered by CC BY 4.0

- `data/processed/`: derived datasets (panels, metrics, scenario paths, validation outputs)
- `exports/`: versioned engine exports
- `contracts/schemas/`: data-contract schemas
- `web/public/data/`: JSON served by the website
- `reports/`: milestone reports, memos and screenshots of this project's own dashboard and site (`reports/screenshots/`, `web/screenshots/`)
- `config/`: scenario configurations, the evidence registry and parameter registers, as compilations (see the carve-outs below for the facts and quotations they contain)
- Root documentation: `README.md`, `METHODOLOGY.md`, `DECISIONS.md`, `DATA_GAPS.md`, `BRAIN.md`, `AGENTS.md`,
  `HANDOFF.md`, `QUANT_DATA_CONTRACT.md`, `FRONTEND_DATA_CONTRACT.md`, `FRONTEND_DESIGN.md`, and `data/processed/m2_1/DATA_DICTIONARY.md`

Source code (`src/`, `scripts/`, `tests/`, `dashboard/`, and `web/` source, configuration and build scripts) is
licensed separately under the MIT licence in `LICENSE`.

### Attribution

Please credit: **"TOKEN-FLOOR (https://github.com/Lcodin/token-floor-workinprogess), commit <SHA>, licensed CC BY 4.0"**, and indicate if you made
changes. Outputs are conditional scenarios, not forecasts or probabilities. Please do not present them as forecasts or
probabilities when you reuse them.

## Not covered: third-party material keeps its own terms

CC BY 4.0 applies only to the contributions of TOKEN-FLOOR's authors. The following keep their original terms, and
nothing here relicenses them:

| Material | Location | Terms |
|---|---|---|
| SEC EDGAR XBRL company facts (capex) | `data/raw/m4a/` and values derived from them | US-government work, public domain; source: U.S. Securities and Exchange Commission |
| U.S. EIA electricity price series | `data/raw/m3/eia_oregon_industrial.json` | US-government work, public domain; source: U.S. Energy Information Administration |
| CPI-U (CPIAUCNS) via FRED | `data/raw/m3/fred_cpiaucns_annual.csv` | BLS data, public domain; retrieved from FRED, Federal Reserve Bank of St. Louis |
| LiteLLM model price maps | `data/raw/objects/` | MIT, see `data/raw/LITELLM-LICENSE` |
| world-atlas country topology | `web/public/geo/countries-50m.json` | ISC, see `web/public/geo/LICENSE-world-atlas.txt` (derived from Natural Earth, public domain) |
| Provider subscription prices, plan names and allowance statements (OpenAI, Anthropic, Google, xAI, Perplexity, Microsoft and others) | `data/raw/m2_1/`, `data/processed/m2_1/`, `config/` | Factual observations with short quotations, each with its source URL and Wayback snapshot. Trademarks and page text belong to their owners. |
| Benchmark results and artifacts (SemiAnalysis InferenceX, MLCommons inference results, `philschmid/text-generation-inference-tests`, public cloud tariffs) | `data/processed/m1_1/`, `data/processed/m1_2/`, `config/m1_1_*` | Subject to the licences and terms of the original publishers. Only the values used, with their source URLs and checksums, are included. |

License-unverified original documents are **not** distributed. They are referenced only by URL and SHA-256 in the
manifests.

## No warranty, not advice

The data are provided "as is", without warranty of any kind. They are conditional scenario outputs under named ASSUMED
inputs. They are not forecasts, not probabilities, and not financial, investment or purchasing advice.
