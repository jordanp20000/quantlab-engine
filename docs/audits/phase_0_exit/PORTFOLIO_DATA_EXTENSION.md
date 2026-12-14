# PORTFOLIO DATA EXTENSION

## Original Model

`PortfolioData` in `src/quantlab/data/models.py` has three fields:
- `df` (pd.DataFrame, required)
- `datetime_column` (Optional[str], default None)
- `price_column` (Optional[str], default Nine)

## Required Extension — Five New Fields

| Field | Type | Default |
|---|---|---|
| `currency` | Optional[str] | None |
| `frequency` | Optional[str] | None |
| `benchmark` | Optional[str] | None |
| `transformation_history` | Optional[List[Dict]] | None |
| `metadata` | Optional[Dict] | None |

## Changes to `src/quantlab/data/models.py`

Add five new optional fields after the existing three:

```python
currency: Optional[str] = None
frequency: Optional[str] = None
benchmark: Optional[str] = None
transformation_history: Optional[List[Dict]] = None
metadata: Optional[Dict] = None
```

## Key Design Decisions

1. **All new fields are Optional with None defaults** — ensures backward compatibility
2. **No shared mutable state** — `None` is an immutable singleton; each instance gets its own
3. **Positional constructor unchanged** — `PortfolioData(df, dc, pc)` still works
4. **Keyword metadata supported** — `PortfolioData(df, dc, pc, currency="USD")`
5. **Serialization auto-includes new fields** — `to_dict()` includes all fields

## Tests Verified

- `PortfolioData(df, None, None)` — three-arg construction works
- `PortfolioData(df, "date", "close")` — positional still works
- `PortfolioData(df, "date", "close", currency="USD")` — keyword works
- `pd.currency is None` when omitted — defaults valid
- `pd.metadata is None` when omitted — no sharing
- `load_portfolio()` functional with new fields
- `validate()` works with extended model
- `to_dict()` includes new fields consistently