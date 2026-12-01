# WSN environment setup plan

Prepare one local Python environment for the simulator described in [the project plan](../../../plan.md). The bootstrap is complete when the dependency check and the headless smoke test pass.

## 1. Check prerequisites

Use a POSIX shell with GNU Make and Python 3.11 or newer. The interpreter needs the standard `venv` module and `ensurepip` to install pip in a virtual environment. The initial install also needs access to a Python package index or a local wheel collection.

```sh
make --version
python3 --version
make help
```

Run the Makefile targets from the checkout root. Plain `make` prints the same help.

## 2. Create the environment and verify it

```sh
make check
```

Make creates `.venv/` with `python3` and installs the direct dependencies in [requirements.txt](../../../requirements.txt). It then runs `pip check` and pytest through `.venv/bin/python`. Expect `No broken requirements found.` and a passing test summary. The bootstrap test imports the scientific stack, advances a SimPy event, and renders a PNG in memory using Matplotlib’s Agg backend.

To select a specific interpreter for a fresh checkout, use `make check PYTHON=python3.11`. An existing environment keeps its interpreter. To switch versions, move the existing `.venv/` aside and run the command again.

## 3. Use the environment during development

- Run `make up` from the checkout root to install any pending requirements and open an interactive Bash shell. Bash reads `.venv/bin/activate` as its startup file. Run `command -v python` to see the path ending in `.venv/bin/python`. Type `exit` to return to your original shell.
- To activate the environment in your current Bash session, run `make setup` followed by `source .venv/bin/activate`. Type `deactivate` when finished.
- Use `make setup` when you only need the dependencies. Use `.venv/bin/python` to run Python commands directly.
- Run `make check` after changes. Make reuses the environment and repeats the install step when `requirements.txt` changes. Keep compatible direct dependency pins in that file. Pip resolves transitive dependencies during installation.
- Start Sprint 1 once the bootstrap passes. Section 9 of the project plan gives the radio model and configuration checks for that sprint.

## Recover from setup failures

- **Missing virtual environment support.** On Ubuntu or Debian with the default system Python, install `python3-venv` with the system package manager. For a versioned interpreter, install its matching venv package, such as `python3.11-venv`. Retry `make check`.
- **Package installation failed.** Read the first pip error for the affected package. Restore access to the configured index or supply a wheel collection with `PIP_NO_INDEX=1 PIP_FIND_LINKS=/path/to/wheels make check`. A failed install leaves the dependency step pending, so the same command can resume setup.

## Bootstrap verification

On Ubuntu 25.10 x86-64 with GNU Make 4.4.1 and CPython 3.13.7, `make check` passed from a fresh environment and again with the same environment. Both runs used a headless session and reported `No broken requirements found.` and `1 passed`. An isolated setup check also verified retry after a failed install and reinstallation after a requirements edit.

For Python 3.11, compatibility was checked against the `Requires-Python` metadata on PyPI for all eight pinned releases. Runtime verification used Python 3.13.7.
