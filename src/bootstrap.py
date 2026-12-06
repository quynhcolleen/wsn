"""Prepare and check the project environment using the system Python."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
DEMO_OUTPUT = ROOT / "results" / "sprint3_demo.csv"
MINIMUM_PYTHON = (3, 11)


def _run(*args: str | Path) -> None:
    subprocess.run([os.fspath(arg) for arg in args], cwd=ROOT, check=True)


def _prepare_environment() -> Path:
    if not VENV.exists() and not VENV.is_symlink():
        print("Creating .venv", flush=True)
        _run(sys.executable, "-m", "venv", VENV)

    python = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    unusable = f"Cannot use {python}. Move {VENV} aside and rerun the launcher."
    if not python.is_file():
        raise RuntimeError(unusable)
    try:
        _run(
            python, "-c",
            "import sys; from importlib.util import find_spec; "
            f"sys.exit(0 if sys.prefix != sys.base_prefix and sys.version_info >= {MINIMUM_PYTHON!r} "
            "and find_spec('pip') is not None else 1)",
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise RuntimeError(f"{unusable}\n{error}") from error

    digest = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()
    marker = VENV / ".requirements-installed"
    pending = VENV / ".requirements-installing"
    if pending.exists() or not marker.exists() or marker.read_text(encoding="ascii").strip() != digest:
        # A failed install may have changed packages even if the old digest still matches.
        pending.touch()
        print("Installing requirements", flush=True)
        _run(python, "-m", "pip", "install", "-r", REQUIREMENTS)
        marker.write_text(f"{digest}\n", encoding="ascii")
        pending.unlink()

    return python


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--setup-only", action="store_true", help="Prepare the environment")
    mode.add_argument("--check-only", action="store_true", help="Prepare the environment and run the checks")
    args = parser.parse_args()

    if sys.version_info < MINIMUM_PYTHON:
        print("WSN requires Python 3.11 or newer.", file=sys.stderr)
        return 1

    try:
        python = _prepare_environment()
        if args.setup_only:
            return 0

        _run(python, "-m", "pip", "check")
        _run(python, "-m", "pytest")
        if not args.check_only:
            _run(
                python, "-m", "src.run", "--config", ROOT / "configs" / "base.yaml",
                "--protocol", "shortest_hop", "--seed", "7", "--output", DEMO_OUTPUT,
            )
    except subprocess.CalledProcessError as error:
        print(error, file=sys.stderr)
        return error.returncode
    except (OSError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
