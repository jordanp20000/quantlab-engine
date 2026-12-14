"""Machine-readable reporting and reproducibility utilities."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd

from .exceptions import QuantLabDataError


def _json_value(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, pd.Series):
        return value.to_dict()
    if isinstance(value, pd.DataFrame):
        return value.to_dict(orient="tight")
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if hasattr(value, "to_dict"):
        return _json_value(value.to_dict())
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


@dataclass
class AnalysisReport:
    name: str
    input_metadata: dict[str, Any]
    assumptions: list[str]
    parameters: dict[str, Any]
    results: dict[str, Any]
    seed: int | None
    warnings: list[str]
    provenance: dict[str, Any]
    schema_version: str = "1.0"
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "name": self.name,
            "created_at": self.created_at,
            "input_metadata": _json_value(self.input_metadata),
            "assumptions": list(self.assumptions),
            "parameters": _json_value(self.parameters),
            "results": _json_value(self.results),
            "seed": self.seed,
            "warnings": list(self.warnings),
            "provenance": _json_value(self.provenance),
        }

    def to_json(self, *, indent: int | None = 2) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, indent=indent, allow_nan=False)


def build_report(
    name: str,
    *,
    input_metadata: dict[str, Any] | None = None,
    assumptions: list[str] | None = None,
    parameters: dict[str, Any] | None = None,
    results: dict[str, Any] | Any = None,
    seed: int | None = None,
    warnings: list[str] | None = None,
    provenance: dict[str, Any] | None = None,
) -> AnalysisReport:
    """Build a vendor-embeddable machine-readable analysis report."""
    if not isinstance(name, str) or not name.strip():
        raise QuantLabDataError("report name must be a non-empty string.")
    if hasattr(results, "to_dict"):
        result_value = results.to_dict()
    else:
        result_value = results if isinstance(results, dict) else {"value": results}
    return AnalysisReport(
        name=name,
        input_metadata=input_metadata or {},
        assumptions=assumptions or [],
        parameters=parameters or {},
        results=result_value,
        seed=seed,
        warnings=warnings or [],
        provenance=provenance or {},
    )


def repeatability_check(
    report_factory: Callable[[], AnalysisReport | dict[str, Any]],
    *,
    n_runs: int = 2,
    exclude_fields: tuple[str, ...] = ("created_at",),
) -> dict[str, Any]:
    """Run a report factory repeatedly and compare canonical machine representations."""
    if n_runs < 2:
        raise QuantLabDataError("n_runs must be at least 2.")
    reports = []
    canonical_reports = []
    for _ in range(n_runs):
        report = report_factory()
        data = report.to_dict() if hasattr(report, "to_dict") else dict(report)
        reports.append(data)
        canonical = _json_value(data)
        for field_name in exclude_fields:
            canonical.pop(field_name, None)
        canonical_reports.append(
            json.dumps(canonical, sort_keys=True, separators=(",", ":"), allow_nan=False)
        )
    repeatable = len(set(canonical_reports)) == 1
    return {
        "repeatable": repeatable,
        "n_runs": n_runs,
        "excluded_fields": list(exclude_fields),
        "reports": reports,
    }


def summarize_dataframe(frame: pd.DataFrame) -> dict[str, Any]:
    """Return a machine-readable data validation and provenance summary."""
    if not isinstance(frame, pd.DataFrame):
        raise QuantLabDataError("frame must be a pandas DataFrame.")
    missing = frame.isna().sum()
    duplicate_count = int(frame.duplicated().sum())
    infinite_count = 0
    numeric = frame.select_dtypes(include=[np.number])
    if not numeric.empty:
        infinite_count = int(np.isinf(numeric.to_numpy(dtype=float)).sum())
    return {
        "rows": len(frame),
        "columns": len(frame.columns),
        "column_names": [str(column) for column in frame.columns],
        "dtypes": {str(column): str(dtype) for column, dtype in frame.dtypes.items()},
        "missing_by_column": {str(column): int(count) for column, count in missing.items()},
        "duplicate_row_count": duplicate_count,
        "infinite_numeric_value_count": infinite_count,
    }


__all__ = [
    "AnalysisReport",
    "build_report",
    "repeatability_check",
    "summarize_dataframe",
]
