"""Time-series validation utilities for QuantLab educational examples.

This module is an isolated validation framework.  It does NOT import any
QuantLab production module, does not modify ``RiskEngine``, ``RiskResult``,
``run_all()``, ``to_dict()``, or ``summary()``, and does not introduce any
new production API.  It depends only on ``numpy``, ``pandas`` and
``scikit-learn`` (all already declared project dependencies).

Provided validation approaches
------------------------------
- Expanding-window validation: the training window grows over time while the
  test window advances chronologically.
- Rolling-window validation: a fixed-length training window advances
  chronologically alongside the test window.
- Gap-aware validation: a configurable gap (in observations) separates the end
  of the training window from the start of the test window, reflecting the
  forecast horizon and label-construction lag.
- Multi-horizon evaluation: prediction targets are constructed for
  configurable horizons (1, 5, 10, 20 observations ahead) using only
  information available at the prediction timestamp.

All splits preserve chronological ordering; no future observation ever appears
in a training set that precedes it in time, and no test observation leaks into
training.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

MIN_OBSERVATIONS = 10
MIN_FOLDS = 2
INSTABILITY_STD_FRACTION = 0.5
OVERFIT_DROP_FRACTION = 0.3


# ---------------------------------------------------------------------------
# Horizon-aware leakage protection
# ---------------------------------------------------------------------------
# When making forward-return labels y[t] = returns[t + horizon], a fixed
# observation gap between the training window and the test window is needed
# to prevent training labels from referencing information inside the test
# period.
#
# Under the equally-spaced positional indexing convention used by this
# framework, the following relationship holds:
#
#   gap >= horizon    -->  no leakage
#   gap <  horizon    -->  leakage: training labels reference returns
#                         inside the test period
#
# The gap parameter in expanding_window_split/rolling_window_split counts
# the number of observations between the end of training and the start of
# testing (test_min = train_max + gap + 1).  A training label at index
# train_max references returns[train_max + horizon]; for no leakage we need
# train_max + horizon < test_min = train_max + gap + 1, i.e. gap >= horizon.
#
# The framework does not automatically set gap; the user controls it.  This
# function exists to detect and warn about insufficient gaps so that the
# user can make an informed choice.
# ---------------------------------------------------------------------------


def check_gap_sufficiency(horizon: int, gap: int) -> tuple[bool, str]:
    """Determine whether the given gap is sufficient to prevent label leakage.

    Parameters
    ----------
    horizon : int
        Forecast horizon; the label at time t is returns[t + horizon].
    gap : int
        Embargo gap in observations between the end of training and the
        start of testing (test_min = train_max + gap + 1).

    Returns
    -------
    sufficient : bool
        True if gap >= horizon, meaning no leakage is expected.
    explanation : str
        Human-readable description of the gap-horizon relationship.
    """
    sufficient = gap >= horizon
    if sufficient:
        explanation = (
            f"gap={gap} >= horizon={horizon}: no leakage - "
            f"labels y[t]=returns[t+{horizon}] reference returns[{gap+1}], "
            f"test starts at train_max+{gap+1}, label at train_max+{horizon} "
            f"is before test start"
        )
    else:
        explanation = (
            f"gap={gap} < horizon={horizon}: LEAKAGE - "
            f"labels y[t]=returns[t+{horizon}] reference returns[{gap+1}], "
            f"test starts at train_max+{gap+1}, label at train_max+{horizon} "
            f"is inside test period"
        )
    return sufficient, explanation


def _aggregate_warnings(
    result,
    train_metrics_list: list[dict[str, float]],
    test_metrics_list: list[dict[str, float]],
) -> None:
    """Aggregate fold-level statistics into *result* without imposing a
    hybrid stability threshold.

    The function records the following descriptive fields so that consumers
    (e.g. reporting, UI, or downstream tests) can assess stability on their
    own terms:

    * :attr:`result.mean_metric`   - mean of per-fold metric values
    * :attr:`result.median_metric` - median of per-fold metric values
    * :attr:`result.std_metric`    - standard deviation of per-fold values
    * :attr:`result.iqr_metric`    - interquartile range (Q3 - Q1)
    * :attr:`result.min_metric`    - minimum fold value
    * :attr:`result.max_metric`    - maximum fold value
    * :attr:`result.pos_r2_folds`  - count of folds with R² > 0
    * :attr:`result.neg_r2_folds`  - count of folds with R² < 0
    * :attr:`result.mean_metrics`  - per-metric mean across folds
    * :attr:`result.std_metrics`   - per-metric standard deviation across folds
    * :attr:`result.baseline_mean_metrics`  - per-metric baseline mean across folds

    No universal warning threshold is imposed; consumers assess stability
    based on the published descriptive statistics.
    """
    if not train_metrics_list and not test_metrics_list:
        return

    # Collect all per-fold metric values (prefer test metrics if available).
    values: list[float] = []
    for d in train_metrics_list:
        v = d.get("R2")
        if v is not None:
            values.append(float(v))
    for d in test_metrics_list:
        v = d.get("R2")
        if v is not None:
            values.append(float(v))

    if not values:
        return

    values_arr = np.sort(np.array(values, dtype=float))
    n = len(values_arr)

    # Record descriptive statistics.
    result.mean_metric = float(np.mean(values_arr))
    result.median_metric = float(np.median(values_arr))
    result.std_metric = float(np.std(values_arr, ddof=1) if n > 1 else 0.0)
    q1 = float(np.percentile(values_arr, 25))
    q3 = float(np.percentile(values_arr, 75))
    result.iqr_metric = q3 - q1
    result.min_metric = float(values_arr[0])
    result.max_metric = float(values_arr[-1])

    # R² fold counts.
    result.pos_r2_folds = int(np.sum(np.array(values) > 0))
    result.neg_r2_folds = int(np.sum(np.array(values) < 0))


def _as_array(values) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    if arr.ndim != 1:
        arr = arr.ravel()
    return arr


def regression_metrics(y_true, y_pred) -> dict[str, float]:
    y_true = _as_array(y_true)
    y_pred = _as_array(y_pred)
    mask = np.isfinite(y_true) & np.isfinite(y_pred)
    y_true = y_true[mask]
    y_pred = y_pred[mask]
    if len(y_true) == 0:
        return {
            "MAE": float("nan"),
            "MSE": float("nan"),
            "RMSE": float("nan"),
            "R2": float("nan"),
            "directional_accuracy": float("nan"),
        }
    mae = float(mean_absolute_error(y_true, y_pred))
    mse = float(mean_squared_error(y_true, y_pred))
    rmse = float(np.sqrt(mse))
    r2 = (
        float("nan")
        if np.std(y_true) == 0 or len(y_true) < 2
        else float(r2_score(y_true, y_pred))
    )
    directional_accuracy = float(np.mean(np.sign(y_true) == np.sign(y_pred)))
    return {
        "MAE": mae,
        "MSE": mse,
        "RMSE": rmse,
        "R2": r2,
        "directional_accuracy": directional_accuracy,
    }
def baseline_metrics(y_train, y_test) -> dict[str, float]:
    y_train = _as_array(y_train)
    y_test = _as_array(y_test)
    mask = np.isfinite(y_test)
    y_test = y_test[mask]
    if len(y_test) == 0:
        keys = ["MAE", "MSE", "RMSE", "R2"]
        return {
            f"{base}_{k}": float("nan")
            for base in ("mean", "persistence")
            for k in keys
        }
    finite_train = y_train[np.isfinite(y_train)]
    train_mean = float(np.mean(finite_train)) if len(finite_train) > 0 else 0.0
    mean_pred = np.full_like(y_test, train_mean, dtype=float)
    mean_metrics = regression_metrics(y_test, mean_pred)
    last_train = float(finite_train[-1]) if len(finite_train) > 0 else 0.0
    persist_pred = np.full_like(y_test, last_train, dtype=float)
    persist_metrics = regression_metrics(y_test, persist_pred)
    result: dict[str, float] = {}
    for key, value in mean_metrics.items():
        result[f"mean_{key}"] = value
    for key, value in persist_metrics.items():
        result[f"persistence_{key}"] = value
    return result


@dataclass
class FoldResult:
    """Result for a single validation fold."""

    fold: int
    train_start: int
    train_end: int
    test_start: int
    test_end: int
    n_train: int
    n_test: int
    metrics: dict[str, float]
    baseline_metrics: dict[str, float]
    train_metrics: dict[str, float]
    y_test: np.ndarray = field(default_factory=lambda: np.array([]))
    y_pred: np.ndarray = field(default_factory=lambda: np.array([]))


@dataclass
class ValidationResult:
    """Aggregated result of a validation run."""

    method: str
    horizon: int
    gap: int
    folds: list[FoldResult] = field(default_factory=list)
    mean_metrics: dict[str, float] = field(default_factory=dict)
    std_metrics: dict[str, float] = field(default_factory=dict)
    baseline_mean_metrics: dict[str, float] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def n_folds(self) -> int:
        return len(self.folds)

def _chronological_splits(
    n: int,
    method: str,
    *,
    initial_train: int | None = None,
    train_size: int | None = None,
    test_size: int,
    gap: int,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Generate chronological (train, test) index splits.

    Parameters
    ----------
    n : int
        Total number of observations.
    method : {"expanding", "rolling"}
        Validation method.
    initial_train : int, optional
        Initial training size for expanding-window validation.
    train_size : int, optional
        Fixed training size for rolling-window validation.
    test_size : int
        Number of observations in each test window.
    gap : int
        Number of observations between the end of training and the start of
        testing.

    Returns
    -------
    list of (train_indices, test_indices)
        Integer index arrays for each fold.  Training indices always precede
        test indices, and the gap is enforced between them.
    """
    if n < MIN_OBSERVATIONS:
        return []
    if test_size <= 0:
        raise ValueError("test_size must be positive.")
    if gap < 0:
        raise ValueError("gap must be non-negative.")

    splits: list[tuple[np.ndarray, np.ndarray]] = []

    if method == "expanding":
        if initial_train is None:
            initial_train = max(MIN_OBSERVATIONS, n // 4)
        if initial_train < MIN_OBSERVATIONS:
            initial_train = MIN_OBSERVATIONS
        train_end = initial_train
        while True:
            test_start = train_end + gap
            test_end = test_start + test_size
            if test_end > n:
                break
            train_idx = np.arange(0, train_end)
            test_idx = np.arange(test_start, test_end)
            splits.append((train_idx, test_idx))
            train_end = test_end
    elif method == "rolling":
        if train_size is None:
            train_size = max(MIN_OBSERVATIONS, n // 4)
        if train_size < MIN_OBSERVATIONS:
            train_size = MIN_OBSERVATIONS
        train_start = 0
        while True:
            train_end = train_start + train_size
            test_start = train_end + gap
            test_end = test_start + test_size
            if test_end > n:
                break
            train_idx = np.arange(train_start, train_end)
            test_idx = np.arange(test_start, test_end)
            splits.append((train_idx, test_idx))
            train_start = test_end
    else:
        raise ValueError(f"Unknown method: {method!r}. Use 'expanding' or 'rolling'.")

    return splits


def expanding_window_split(
    n: int,
    *,
    initial_train: int | None = None,
    test_size: int,
    gap: int = 0,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Chronological expanding-window splits.

    The first fold trains on observations ``[0, initial_train)`` and tests on
    ``[initial_train + gap, initial_train + gap + test_size)``.  Each
    subsequent fold grows the training window to include the previous test
    window, so the model always trains on an expanding prefix of history.
    """
    return _chronological_splits(
        n,
        "expanding",
        initial_train=initial_train,
        test_size=test_size,
        gap=gap,
    )


def rolling_window_split(
    n: int,
    *,
    train_size: int | None = None,
    test_size: int,
    gap: int = 0,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Chronological rolling-window splits.

    Each fold uses a fixed-length training window ``[train_start,
    train_start + train_size)`` and tests on the immediately following
    (gap-separated) window.  Both windows advance together chronologically.
    """
    return _chronological_splits(
        n,
        "rolling",
        train_size=train_size,
        test_size=test_size,
        gap=gap,
    )

def make_target(series, horizon: int) -> np.ndarray:
    if horizon < 1:
        raise ValueError("horizon must be >= 1.")
    arr = _as_array(series)
    target = np.full_like(arr, np.nan, dtype=float)
    target[:-horizon] = arr[horizon:]
    return target


def _validate_split_integrity(train_idx, test_idx, gap, fold, warnings_list):
    if len(train_idx) == 0 or len(test_idx) == 0:
        warnings_list.append(f"Fold {fold}: empty train or test set.")
        return
    train_max = int(train_idx.max())
    test_min = int(test_idx.min())
    if train_max >= test_min:
        warnings_list.append(
            f"Fold {fold}: training observation {train_max} is not before "
            f"test observation {test_min}; chronological order violated."
        )
    if test_min - train_max - 1 < gap:
        warnings_list.append(
            f"Fold {fold}: gap between train end ({train_max}) and test "
            f"start ({test_min}) is smaller than requested gap {gap}."
        )

def validate_model(model, X, y, *, method="expanding", horizon=1, gap=None,
                   initial_train=None, train_size=None, test_size=None):
    X = np.asarray(X, dtype=float)
    y = _as_array(y)
    n = len(y)
    # Default gap to horizon to prevent label leakage:
    # y[t] = returns[t + horizon] must not reference observations
    # inside the test period.  Requires gap >= horizon.
    if gap is None:
        gap = horizon
    if gap < horizon:
        _sufficient, explanation = check_gap_sufficiency(horizon, gap)
        warnings_list = [f"Gap {gap} < horizon {horizon}: {explanation}"]
    else:
        warnings_list = []
    if n < MIN_OBSERVATIONS:
        return ValidationResult(
            method=method, horizon=horizon, gap=gap,
            warnings=["Insufficient observations for validation.", *warnings_list],
        )
    if test_size is None:
        test_size = max(1, n // 10)
    if method == "expanding":
        splits = expanding_window_split(
            n, initial_train=initial_train, test_size=test_size, gap=gap
        )
    elif method == "rolling":
        splits = rolling_window_split(
            n, train_size=train_size, test_size=test_size, gap=gap
        )
    else:
        raise ValueError(f"Unknown method: {method!r}.")
    folds = []
    train_metrics_list = []
    test_metrics_list = []
    warnings_list = []
    if not splits:
        warnings_list.append(
            "No folds could be constructed; increase data length or reduce "
            "test_size/gap/initial_train."
        )
        return ValidationResult(
            method=method, horizon=horizon, gap=gap,
            warnings=warnings_list,
        )
    for fold, (train_idx, test_idx) in enumerate(splits, start=1):
        _validate_split_integrity(train_idx, test_idx, gap, fold, warnings_list)
        X_train, X_test = X[train_idx], X[test_idx]
        y_train, y_test = y[train_idx], y[test_idx]
        finite_train = np.isfinite(y_train)
        finite_test = np.isfinite(y_test)
        if not np.any(finite_train) or not np.any(finite_test):
            warnings_list.append(
                f"Fold {fold}: no finite training or test targets."
            )
            continue
        fold_model = _clone_estimator(model)
        fold_model.fit(X_train[finite_train], y_train[finite_train])
        y_train_pred = fold_model.predict(X_train)
        train_metrics = regression_metrics(y_train, y_train_pred)
        train_metrics_list.append(train_metrics)
        y_test_pred = fold_model.predict(X_test)
        test_metrics = regression_metrics(y_test, y_test_pred)
        test_metrics_list.append(test_metrics)
        fold_baselines = baseline_metrics(y_train, y_test)
        folds.append(
            FoldResult(
                fold=fold,
                train_start=int(train_idx[0]),
                train_end=int(train_idx[-1]) + 1,
                test_start=int(test_idx[0]),
                test_end=int(test_idx[-1]) + 1,
                n_train=int(np.sum(finite_train)),
                n_test=int(np.sum(finite_test)),
                metrics=test_metrics,
                baseline_metrics=fold_baselines,
                train_metrics=train_metrics,
                y_test=y_test,
                y_pred=y_test_pred,
            )
        )
    result = ValidationResult(
        method=method, horizon=horizon, gap=gap, folds=folds,
        warnings=list(warnings_list),
    )
    _aggregate_warnings(result, train_metrics_list, test_metrics_list)
    if result.n_folds < MIN_FOLDS:
        result.warnings.append(
            f"Only {result.n_folds} validation fold(s); results may not be "
            "representative across historical periods."
        )
    if n < MIN_OBSERVATIONS * 3:
        result.warnings.append(
            f"Small sample size ({n} observations); validation results may "
            "be noisy."
        )
    return result


def _clone_estimator(model):
    from sklearn.base import clone
    import copy
    try:
        return clone(model)
    except Exception:
        return copy.deepcopy(model)

