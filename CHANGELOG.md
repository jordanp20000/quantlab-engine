# Changelog

All notable changes to QuantLab will be documented in this file.

## [Unreleased]

### Added
- Evidence verdict rules for findings: two-condition and q-only rules, stored in findings JSON.
- Walk-forward predictive validation with random-walk and expanding-mean benchmarks.
- Expanded risk analytics: stress scenarios, Monte Carlo checks, and correlation and covariance for return series.
- Research Interpretation section in the offline HTML report.
- GitHub-ready project scaffolding, including CI, contributor documentation, issue templates, and security guidance.
- README badges and clearer project overview for public-facing repository presentation.

### Changed
- Added charts inside report sections: drawdown, return distribution, and Monte Carlo percentiles in Risk Analysis; out-of-sample growth in Predictive Validation; and the equity curve in Backtest.
- Improved README alignment with actual CLI behavior and dataset-agnostic workflow expectations.
- Rewrote README to cover capabilities, verdict rules, clone URL, tests, outputs, CLI, and project layout.

### Fixed
- Removed broken imports from package `__init__.py` files so all `src` modules import cleanly.
- Added `cspell.json` word list so the CI spellcheck job passes.
- Ensured default analysis mode stays lightweight while `--full-mode` triggers the deeper research stack.

## [0.1.0]

### Added
- Initial QuantLab release with CSV inspection, dataset classification, configurable analysis planning, metrics export, visualizations, and HTML reporting.
- Sample OHLCV dataset and repository CLI launcher for local execution.
