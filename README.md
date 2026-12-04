# Token Floor

The [M2.3 validation and sensitivity report](reports/M2_3_validation.md) covers the hardware accounting-life
sweep and the historical tests supported by the frozen subscription panel. To reproduce the two checks locally:

```powershell
py scripts/m2_3_life.py
py scripts/m2_3_validation.py
```

## Local research terminal

The seven-page English dashboard runs on localhost. From the directory containing this README:

~~~powershell
python -m pip install -r requirements-dashboard.txt
python -m streamlit run dashboard/app.py
~~~

Open http://localhost:8501. On Windows, double-click `run_dashboard.bat` after installing the dependencies. Stop the foreground server with Ctrl+C. The terminal reads committed datasets and calls the Python engine on each change. Select **Active scenario** to compare market regimes. Open **Inference cost laboratory** to vary the latency contract and accounting basis.

~~~powershell
python scripts/run_m2.py
python -m unittest discover -s tests -v
~~~

[Audit corrections](reports/M1_2_methodological_revision.md) · [Structural model and equations](reports/M2_structural_model.md) · [Deterministic scenario output](data/processed/m2/scenarios.csv) · [Dashboard overview](reports/screenshots/overview.png)

M2 supports conditional comparative statics. Demand, commercial service equivalence and private production costs remain unidentified. Prior empirical verdicts are preserved below.

M0 feasibility passed. The [M1 historical decomposition](reports/M1_decomposition.md) reached an **INCONCLUSIVE** gate. The evidence supports a change in the posted price of a fixed DeepSeek-V3 workload. It does not identify a change in serving cost, efficiency or scarcity.

## Reproduce the frozen analysis

Run from this directory using Python 3.11+ (evaluated with 3.14.6). No credentials or network needed for the numerical panel, forecasts, scenarios or tests.

```powershell
py scripts/analyze.py
py -m unittest discover -s tests -v
py -m pip install --target .plot-deps -r requirements-plot.txt
py scripts/plot.py
```

The optional plotting installation requires internet. Snapshot revisions, raw licensed cost maps and their attribution are in data/raw. Each panel row carries its source revision, observation date, checksum, provider evidence key and URL. Empty CSV fields and JSON null denote missing values.

## Evidence acquisition

Run `py scripts/collect.py`, `py scripts/supplement.py`, `py scripts/context_sources.py` and `py scripts/post_tariff.py` to make fresh public requests into separate timestamped manifests. Live pages may drift. Historical Git URLs pin the bytes used for pricing. For the frozen audit, resolve the exact URLs in the committed manifests and verify SHA-256. The ignored private cache contains license-unverified originals for this local checkout. The frozen index was distilled by `py scripts/index_sources.py` from the saved commit API responses. `py scripts/benchmark_evidence.py` regenerates the excluded benchmark table from the pinned README in the private cache. Neither script is required to reproduce the core numerical analysis.

See [M0](reports/M0_feasibility.md), [methodology](METHODOLOGY.md), [parameter register](config/parameters.md), [decisions](DECISIONS.md), [data gaps](DATA_GAPS.md) and [protocol](AGENTS.md). No remote or deployment is required.

## M1.1 data recovery

The [recovery report](reports/M1_1_data_recovery.md) documents the expanded public datasets and reproduction commands. The [identification report](reports/M1_1_identification.md) gives the five feasibility verdicts. The original M1 result remains the historical record for its fixed DeepSeek-V3 workload.
