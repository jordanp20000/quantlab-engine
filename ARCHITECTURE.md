# QuantLab Application Architecture

## Application layer

`src/app.py` owns CLI startup, argument parsing, user workflow dispatch,
console output, and output-directory selection.

## Quantitative engine

`src/math_engine/`, `src/research/`, `src/time_series/`, and `src/quantlab/`
contain the internal calculation layer. These modules are shared by the
standalone CLI and remain modular for maintenance.

## Data layer

`src/upload.py`, `src/load_data.py`, `src/clean_data.py`, `src/core/`,
and `src/metrics.py` handle import, validation, cleaning, classification,
and local dataset management.

## Output layer

`src/research/research_report.py` and `src/visualizations.py` generate HTML,
CSS, tables, plots, and reports. Application workflows export CSV and JSON
artifacts locally.

## Launch model

The primary entry point is `app:main`, registered as `quantlab-app`.
`run_quantlab.py` remains a repository launcher.

There is no GUI dependency or cloud service. The CLI is the initial practical
standalone interface and preserves a migration path toward a desktop executable.
