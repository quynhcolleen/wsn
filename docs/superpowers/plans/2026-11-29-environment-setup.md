# WSN environment setup plan

Prepare a local Python environment for the simulator described in [the project plan](../../../plan.md).

## 1. Check prerequisites

Use Python 3.11 or newer on Linux, macOS, or Windows. Python needs the standard `venv` module and `ensurepip`. The initial install also needs access to a Python package index or a local wheel collection. The optional Make workflow uses Bash and GNU Make on Linux, macOS, or WSL.

## 2. Create the environment and verify it

Run the launcher from the checkout root.

```sh
python -m src.bootstrap
```

Use `py -3 -m src.bootstrap` in PowerShell if Python is available through `py`, or `python3 -m src.bootstrap` if Python is installed as `python3`.

The launcher creates or reuses `.venv`, installs [requirements.txt](../../../requirements.txt), runs `pip check` and `pytest`, and writes `results/sprint3_demo.csv`. The environment smoke test imports the scientific stack, advances a SimPy event, and renders a PNG in memory. The demo uses shortest-hop on the default 100-node scenario with seed 7.

The launcher runs every step through `.venv/Scripts/python.exe` on Windows or `.venv/bin/python` on Linux and macOS. To select a version for a fresh environment, invoke that Python directly with `python3.11 -m src.bootstrap` or `py -3.11 -m src.bootstrap`. An existing environment keeps its interpreter. To switch versions, move `.venv` aside first.

## 3. Use the environment during development

- Run `python -m src.bootstrap --setup-only` for environment setup or `python -m src.bootstrap --check-only` to include the checks. A changed `requirements.txt` triggers another install.
- In Bash on Linux, macOS, or WSL, run `make up` from the checkout root to install any pending requirements and open an interactive shell. Run `command -v python` to see the path ending in `.venv/bin/python`. Type `exit` to return to your original shell.
- To activate the environment in your current Bash session, run `make setup` followed by `source .venv/bin/activate`. Type `deactivate` when finished.
- `make setup` prepares the environment and `make check` prepares it and runs the checks. Both use the launcher. To create the environment with a specific Python, use `make setup PYTHON=python3.11`.

## Recover from setup failures

- **Missing virtual environment support.** On Ubuntu or Debian, install `python3-venv` or the matching package for your Python version, such as `python3.11-venv`. Move an unusable `.venv` aside and retry.
- **Package installation failed.** Read the first pip error for the affected package. Restore access to the configured index or supply wheels through `PIP_NO_INDEX` and `PIP_FIND_LINKS`. The next launcher run retries the dependency step, including after restoring the previous requirements file.

## Bootstrap verification

The GitHub Actions `Bootstrap` workflow runs the launcher from fresh checkouts on Linux, Windows PowerShell, and macOS with Python 3.11 and 3.13. Each job checks that the demo contains exactly one row for shortest-hop, 100 nodes, and seed 7.

On Ubuntu 25.10 x86-64 with GNU Make 4.4.1 and CPython 3.13.7, `make check` passed from a fresh environment and again with the same environment. Both runs used a headless session and reported `No broken requirements found.` and `1 passed`. An isolated setup check also verified retry after a failed install and reinstallation after a requirements edit.

For Python 3.11, compatibility was checked against the `Requires-Python` metadata on PyPI for all eight pinned releases. Runtime verification used Python 3.13.7.
