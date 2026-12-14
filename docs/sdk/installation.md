# SDK Installation Guide

## Installing QuantLab

QuantLab can be installed via `pip` from the Python Package Index (PyPI) or from the local wheel/source distribution.

### Using pip (recommended)

```bash
pip install quantlab
```

This installs the latest released version from PyPI.

### Installing from the local distribution

If you have the QuantLab wheel or source distribution built locally:

```bash
# From the wheel
pip install dist/quantlab-0.1.0-py3-none-any.whl

# From the source distribution
pip install dist/quantlab-0.1.0.tar.gz
```

### Supported Python version

- `>=3.10` (tested on Python 3.11.9 and 3.12)

### Dependencies

QuantLab relies on the following runtime dependencies:

| Dependency | Minimum Version | Purpose |
|---|---|---|
| `pandas` | `>=2.0.0` | Data structures and analysis |
| `numpy` | `>=1.24.0` | Numerical computing |
| `matplotlib` | `>=3.7.0` | Plotting and visualization |
| `scipy` | `>=1.10.0` | Scientific algorithms |
| `scikit-learn` | `>=1.2.0` | Machine learning utilities |
| `pandera[pandas]` | `>=0.24.0` | Data validation |

All dependencies are automatically installed via `pip`.

### Installation verification

After installation, verify that QuantLab is correctly installed:

```bash
pip show quantlab
```

### Import verification

```python
import quantlab
print(f"QuantLab version: {quantlab.__version__ if hasattr(quantlab, '__version__') else '0.1.0'}")
print(f"Import path: {quantlab.__file__}")
```

### CLI verification

```bash
quantlab --help
```

This should display the CLI help text, confirming the entry point `quantlab = app:main` is correctly configured.

### Verifying import isolation

To ensure imports resolve to the installed distribution and not the repository source tree:

```python
import quantlab
print(quantlab.__file__)
# Should print: site-packages/quantlab/__init__.py (not .../Quantlab-main/src/quantlab/)
```

### Uninstallation

```bash
pip uninstall quantlab
```