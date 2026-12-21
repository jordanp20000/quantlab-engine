import pathlib

def pytest_ignore_collect(collection_path, config):
    """Ignore all test files that are not under the core test directories.
    Core tests live in `tests/` and `src/quantlab/tests/`. Any other test file -
    including legacy root-level tests, external-repo suites, or integration
    demos - is excluded from collection.
    """
    project_root = pathlib.Path(__file__).parent
    allowed_dirs = [project_root / "tests", project_root / "src" / "quantlab" / "tests"]
    # If the path is inside one of the allowed directories, keep it.
    for allowed in allowed_dirs:
        if allowed in collection_path.parents or collection_path == allowed:
            return False
    # Otherwise ignore.
    return True
