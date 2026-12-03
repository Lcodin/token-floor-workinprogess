# M2.1 consumer subscription panel · data dictionary

Built by `python scripts/build_consumer.py` from `data/raw/m2_1/*.json` (one file per official page or archived
snapshot). Evidence re-check: `python scripts/verify_consumer_evidence.py` (needs the private captures in
`data/raw/private/`, which are gitignored because page licences are unverified). Nothing is forward-filled: a
row exists only for a date on which a source shows it.

## sources.csv — source manifest (one row per raw file)
| Column | Meaning |
|---|---|
| source | Raw file stem, primary key |
| provider, product | Vendor and consumer product |
| url | Official URL (live page or the page an archive snapshot copies) |
| type | announcement, live page, dated changelog, archived pricing page, … |
| region | `US` = page states US terms; `USD reference` = USD page with no stated checkout country (includes all Wayback snapshots); `ES` = Spain, EUR. On unpriced help pages `USD reference` means only that geography is not stated. Series split: the Claude Pro 2023-09-07 row is `US`, later Claude Pro rows are `USD reference`, so they are separate region series |
| retrieved | Date the evidence was read (UTC date) |
| archive_url | Wayback snapshot URL when the evidence is an archived copy; blank for live pages |
| capture_sha256 | SHA-256 of the private local capture the excerpts were checked against (Codex sources: see `data/raw/m2_1-capture-*.json`) |
| excerpt | Verbatim source-level quote |
| tax | Tax treatment stated by the page; `unstated` otherwise |
| sha256_lf | SHA-256 of the raw JSON with LF line endings |
| provenance | Always `OBSERVED` (first-party evidence) |
| confidence | `first-party transcription`, or a downgrade with the reason |
| correction | Dated description of any correction to an earlier transcription |

## observations.csv — one plan observed in one market on one date
| Column | Meaning |
|---|---|
| id | `provider/product/plan|region|date`, primary key |
| source | Foreign key to sources.csv |
| plan_id | `provider/product/plan` (plan names as printed; renamed plans are separate ids) |
| date | Observation date: announcement date, changelog entry date, or Wayback capture date |
| effective_date | Date the terms took effect when the source states it; blank = not stated |
| region | As in sources.csv |
| ads | Ad statement when documented |
| additional_credits | Documented credits (face value only) |
| notes | Transcriber's qualification (introductory offers excluded, starting prices, etc.) |
| evidence | Verbatim strings supporting this row, separated by ` | ` (newer sources; older rows rely on the source excerpt) |

## prices.csv — witnessed monthly list price (absent row = price not shown that date)
| Column | Meaning |
|---|---|
| id | Foreign key to observations.csv |
| amount | Nominal monthly price, monthly billing, introductory/annual discounts excluded |
| currency | USD, or EUR for ES rows; never converted |
| frequency | `monthly` |
| price_basis | `list`, or `from` when the page shows only a starting price for a plan family |
| tax | Copied from the source |

## access.csv — capability and allowance statements
| Column | Meaning |
|---|---|
| id | Foreign key to observations.csv |
| capability | Model, feature or usage pool as named by the source |
| allowance | Status **as stated on that page** for that capability, not a property of the plan: a priced page that says nothing about limits is `missing` even if a help page for the same plan gives numbers. `documented unlimited` (page says unlimited, possibly with abuse terms in `service`); `dynamic` (page says limits vary with conditions); `undisclosed` (limits apply but no number); `numerical` (explicit number); `relative` (multiple of another plan); `missing` (capability listed, nothing said about quantity). Missing is never unlimited. |
| amount, unit, reset | Number, unit and reset period for numerical/relative allowances. `reset` may read `ambiguous (...)` when the page states conflicting windows; such rows are excluded from comparisons |
| bound | Wording of the number: `lower` ("at least"), `approx` ("around"), `upper` ("Up to"), `exact` (plain number), `provisional` ("to start"), blank when not applicable |
| service | Service qualifiers (priority at peak, abuse guardrails, mode) |

## coverage.csv — observations by provider × market × calendar year
`observations`, `priced` and `numerical_allowances` count rows; `plans` and `sources` list ids.

## evidence_check.csv — verification of every excerpt/evidence string
`status` ∈ `verified` (string found in the normalized capture: tags stripped, entities unescaped, curly quotes
and non-breaking spaces normalized, whitespace collapsed), `not found in capture`, `no local capture`.

## metrics.json
| Key | Definition |
|---|---|
| US Plus chronological persistence | Prior-only constant-price check on the US-stated Plus series |
| USD reference GPT-Live-1 voice hours… | Capability-fixed access price: lowest witnessed fee on 2026-09-09 whose plan documents ≥ N voice hours/day (or unlimited) |
| Deep research / Astra Ultrafast | Diffusion lag of an identical named feature from a premium to a cheaper tier; `censored` = not seen on the cheaper tier by the last checked date |
| Flagship USD 19.99–20 priced-page observations | What each ~USD 20 tier documented on each observed priced page (help-page allowances are not included here) |
| Dated numerical allowances by plan | Per plan_id and capability: dated amount, unit, reset, bound, source, from any source including help pages; `reset_unambiguous` is a per-point flag; compare two points only when `like_for_like()` holds (same unit, reset and known non-provisional bound). Not a like-for-like series: models, resets and bounds differ (DECISIONS.md #10) |
| Witnessed price ladder | Distinct list prices per provider, market and year |
| Chronological list-price baselines | Constant nominal vs log-linear trend, prior-only, within each plan/market series; `from` prices excluded |
| API-equivalent plan value | Status only; not computed (no token-denominated allowance observed); API credit face values listed |
