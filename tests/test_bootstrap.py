import os
import shutil
import subprocess
import sys

from src import bootstrap


def test_bootstrap_retries_failed_install_after_requirements_rollback(tmp_path):
    checkout = tmp_path / "checkout with spaces"
    source = checkout / "src"
    source.mkdir(parents=True)
    (source / "__init__.py").touch()
    shutil.copyfile(bootstrap.__file__, source / "bootstrap.py")
    requirements = checkout / "requirements.txt"
    original = "# The setup test needs no external packages.\n"
    requirements.write_text(original, encoding="utf-8")
    command = [sys.executable, "-m", "src.bootstrap", "--setup-only"]
    env = dict(os.environ, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1")

    def run_setup():
        return subprocess.run(command, cwd=checkout, env=env, capture_output=True, text=True)

    first = run_setup()
    assert first.returncode == 0, first.stderr
    marker = checkout / ".venv" / ".requirements-installed"
    original_digest = marker.read_bytes()

    requirements.write_text("wsn-deliberately-missing-package==0.0.0\n", encoding="utf-8")
    failed = run_setup()
    assert failed.returncode != 0
    assert marker.read_bytes() == original_digest

    requirements.write_text(original, encoding="utf-8")
    retry = run_setup()
    assert retry.returncode == 0, retry.stderr
    assert "Installing requirements" in retry.stdout

    warm = run_setup()
    assert warm.returncode == 0, warm.stderr
    assert "Installing requirements" not in warm.stdout
