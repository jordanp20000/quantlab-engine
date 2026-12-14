# QuantLab Memo

### Local quantitative risk & decision-pack engine for portfolio professionals

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-ship%20hardened-brightgreen.svg)](#)
[![Safety](https://img.shields.io/badge/trading-paper%20first-orange.svg)](#)

**Not investment advice.** Paper trading is the default. See [DISCLAIMER.md](DISCLAIMER.md).

---

## Why this exists

Family offices, boutique asset managers, and RIAs still assemble investment-committee memos from spreadsheets. QuantLab Memo turns portfolio data into **risk-checked, assumption-logged, client-ready packs** — on your machine, with a full audit trail.

| Capability | What you get |
|------------|----------------|
| **Memo engine** | IC / family-office / RIA templates → HTML + PDF |
| **Risk stack** | Drawdown, vol, Sharpe/Sortino/Calmar, VaR/CVaR |
| **Audit trail** | Run manifests, experiment journal, certificates |
| **Pre-trade gates** | Concentration & profile limits before size changes |
| **Paper OMS** | Local broker sim with kill switch, limits, recovery |
| **Research tier** | Optimization, Monte Carlo, attribution, walk-forward |

---

## Quick start

```bash
git clone https://github.com/jordanp20000/quantlab-engine.git
cd quantlab-engine
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

PYTHONPATH=src python -m app memo \
  --template investment_committee \
  --household "Sample Family" \
  --profile balanced
```

Open `quantlab_output/memo/memo.html`.

```bash
PYTHONPATH=src python -m app import-holdings examples/sample_holdings.csv
PYTHONPATH=src python -m app demo
```

---

## Architecture

```
CSV / holdings ──► scorecard ──► RiskEngine ──► scenarios
                         │
                         ▼
              Memo templates + risk profiles
                         │
                         ▼
         HTML/PDF pack + manifest + journal
                         │
         optional paper OMS (pre-trade checks)
```

**Design principles:** local-first · paper-first · reproducible · product-shaped (Memo commercial surface; Research advanced)

---

## Project layout

```
src/
  app.py                 # CLI (memo, risk, demo, broker, …)
  quantlab/
    memo/                # Decision-pack pipeline & templates
    product/             # Tiers + offline license keys
    importers/           # Custodian CSV holdings
    execution/           # Paper OMS, Alpaca/IBKR adapters, recovery
    risk_ext/            # Pre-trade, regime risk, dashboards
    ops/                 # Journal, reconcile, secrets
  core/                  # Portfolio, scorecard, manifests
  math_engine/           # Risk, optimization, hypothesis tests
  research/              # Attribution, signals, PDF export
tests/                   # Unit + ship-readiness + integration
examples/                # Demo pipeline + sample holdings
docs/                    # Validation pack, install matrix
```

---

## Skill signals (for reviewers)

- **Quantitative finance** — risk metrics with oracle tests, optimization, scenarios
- **Product engineering** — CLI product surface, templates, licensing, disclaimers
- **Safety & systems** — kill switches, order limits, broker recovery, reconciliation
- **Software quality** — pytest suites, reproducibility, CI matrix
- **Domain packaging** — FO/RIA workflow, not a notebook dump

---

## CLI surface

| Command | Role |
|---------|------|
| `memo` | **Primary** — client/IC decision pack |
| `import-holdings` | Normalize custodian CSVs |
| `pretrade` | Weight / limit gate |
| `risk` / `scorecard` / `scenarios` | Analytics |
| `demo` | Full offline pipeline |
| `paper` / `broker` | Paper OMS |
| `license` | Trial / commercial key |
| `doctor` | Environment health |

Advanced: `optimize`, `simulate`, `journal`, `report`.

---

## Safety model

Live capital is blocked unless **both**:
1. `QUANTLAB_ALLOW_LIVE=1`
2. `confirm_live=True` / `--confirm-live`

Default endpoints are **paper** (Alpaca paper URL, IBKR port 7497).

---

## Docs

- [PRODUCT.md](PRODUCT.md) · [PRICING.md](PRICING.md) · [DISCLAIMER.md](DISCLAIMER.md)
- [SHIP_CHECKLIST.md](SHIP_CHECKLIST.md) · [docs/validation/RISK_FORMULA_VALIDATION.md](docs/validation/RISK_FORMULA_VALIDATION.md)

---

## Author

**Jordan Powell** — Economics + Data Science, Morehouse College.

Portfolio project: quantitative tooling with a clear commercial workflow.

## License

MIT — see [LICENSE](LICENSE).
