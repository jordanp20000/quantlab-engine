"""Test that the package can be built, installed in an isolated environment, and imported.

The test builds a wheel, creates a temporary virtual environment, installs the wheel,
then runs a short script that imports ``quantlab`` and invokes the ``quantlab`` console
script with ``--help``. Any failure results in a test failure.
"""
import subprocess
import sys
import os
import pathlib
import tempfile
import shutil

def run_cmd(args, **kwargs):
    """Utility to run a command and raise on non-zero exit."""
    result = subprocess.run(
        args,
        check=False,
        capture_output=True,
        text=True,
        **kwargs,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Command {' '.join(args)} failed with {result.returncode}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result.stdout

def test_clean_install():
    repo_root = pathlib.Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = pathlib.Path(tmpdir)
        source_dir = tmpdir_path / "source"
        source_dir.mkdir()
        for name in ("pyproject.toml", "README.md", "LICENSE", "requirements.txt"):
            source_file = repo_root / name
            if source_file.exists():
                shutil.copy2(source_file, source_dir / name)
        shutil.copytree(repo_root / "src", source_dir / "src")

        wheel_dir = tmpdir_path / "wheelhouse"
        wheel_dir.mkdir()
        run_cmd([
            sys.executable,
            "-m",
            "pip",
            "wheel",
            str(source_dir),
            "--no-deps",
            "--wheel-dir",
            str(wheel_dir),
        ], cwd=repo_root)
        wheels = list(wheel_dir.glob("*.whl"))
        assert wheels, "No wheel built"
        wheel_path = wheels[0]

        # Create temporary venv
        venv_dir = pathlib.Path(tmpdir) / "venv"
        run_cmd([sys.executable, "-m", "venv", str(venv_dir)])
        python_bin = venv_dir / ("Scripts" if os.name == "nt" else "bin") / "python"
        # Upgrade pip and install wheel
        run_cmd([str(python_bin), "-m", "pip", "install", "--upgrade", "pip"], cwd=repo_root)
        run_cmd([str(python_bin), "-m", "pip", "install", str(wheel_path)], cwd=repo_root)
        # Import quantlab
        import_code = "import quantlab; print('import ok')"
        run_cmd([str(python_bin), "-c", import_code])
        # Run console script with --help
        # console entry point installs as a script named 'quantlab'
        script_name = "quantlab.exe" if os.name == "nt" else "quantlab"
        script_path = venv_dir / ("Scripts" if os.name == "nt" else "bin") / script_name
        run_cmd([str(script_path), "--help"], cwd=repo_root)

        # Installed runs must use the caller's working directory, not site-packages.
        status = run_cmd([str(script_path), "status"], cwd=tmpdir_path)
        assert "Status: ready" in status
        assert (tmpdir_path / "quantlab_output").is_dir()

        csv_path = tmpdir_path / "consumer_prices.csv"
        csv_path.write_text(
            "timestamp,close\n"
            "2024-01-01,100\n"
            "2024-01-02,101\n"
            "2024-01-03,102\n"
            "2024-01-04,103\n",
            encoding="utf-8",
        )
        run_cmd(
            [str(script_path), "--csv", str(csv_path), "--dataset-name", "consumer"],
            cwd=tmpdir_path,
        )
        assert (tmpdir_path / "quantlab_output" / "consumer_metrics.csv").is_file()
        site_packages = venv_dir / ("Lib" if os.name == "nt" else "lib")
        if os.name != "nt":
            site_packages = site_packages / f"python{sys.version_info.major}.{sys.version_info.minor}"
        site_packages = site_packages / "site-packages"
        assert not (site_packages / "quantlab_output").exists()
        assert not (site_packages / "logs").exists()
