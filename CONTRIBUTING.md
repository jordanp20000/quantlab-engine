# Contributing

## Dev setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
PYTHONPATH=src python -m pytest tests -q
```

## Product surface

- Default UX is **Memo** (`python -m app memo`)
- Research engines stay available but are secondary in docs/marketing
- Never commit secrets or live API keys

## Safety

Live trading requires `QUANTLAB_ALLOW_LIVE=1` and `confirm_live=True`.
