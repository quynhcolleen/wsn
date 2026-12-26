import io
import multiprocessing
import re
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from multiprocessing.pool import Pool
from time import sleep
from types import SimpleNamespace

import pytest

from src import progress as module
from src.progress import Progress, clock, describe, execute, is_live, observed


@dataclass
class Task:
    scenario: str
    seed: int


def square(value):
    sleep(0.05 if value == 0 else 0)
    return value * value


def fail_on_two(value):
    if value == 2:
        raise ValueError("job two failed")
    return value


def tracker(live=False, now=None):
    options = {"now": now} if now else {}
    return Progress("final", io.StringIO(), io.StringIO(), live, **options)


@pytest.mark.parametrize("method", ["imap", "map"])
def test_ordered_pool_calls_keep_their_order_and_count_every_job(method):
    progress = tracker()
    with observed(progress), multiprocessing.Pool(2) as pool:
        assert list(getattr(pool, method)(square, range(6))) == [0, 1, 4, 9, 16, 25]
    log = progress.log.getvalue()
    assert (progress.done, progress.total) == (6, 6)
    assert "final 1/4 main comparison: 6/6 (100%)" in log


def test_unordered_pool_calls_return_every_result():
    progress = tracker()
    with observed(progress), multiprocessing.Pool(2) as pool:
        assert sorted(pool.imap_unordered(square, range(5), chunksize=1)) == [0, 1, 4, 9, 16]
    assert progress.done == 5


def test_executor_submissions_are_counted():
    progress = tracker()
    with observed(progress), ProcessPoolExecutor(2) as pool:
        assert [future.result() for future in [pool.submit(square, n) for n in range(4)]] == [0, 1, 4, 9]
    assert (progress.done, progress.total) == (4, 4)


def test_empty_job_list_draws_nothing():
    progress = tracker()
    with observed(progress), multiprocessing.Pool(1) as pool:
        assert list(pool.imap(square, [])) == []
    assert progress.log.getvalue() == progress.terminal.getvalue() == ""


def test_job_error_reaches_the_caller_and_the_pool_is_restored():
    original = Pool.imap, Pool.imap_unordered, Pool.map, ProcessPoolExecutor.submit
    with pytest.raises(ValueError, match="job two failed"):
        with observed(tracker()), multiprocessing.Pool(2) as pool:
            list(pool.imap(fail_on_two, range(4)))
    assert (Pool.imap, Pool.imap_unordered, Pool.map, ProcessPoolExecutor.submit) == original


def test_remaining_time_follows_recent_jobs_after_cached_ones():
    now = [0.0]
    progress = tracker(now=lambda: now[0])
    progress.start(100)
    assert progress.remaining() is None
    for _ in range(50):
        progress.advance()
    for _ in range(20):
        now[0] += 10
        progress.advance()
    assert progress.remaining() == pytest.approx(300)


def test_live_bar_fits_the_terminal_and_hides_repeated_counters(monkeypatch):
    monkeypatch.setattr(module.shutil, "get_terminal_size", lambda: SimpleNamespace(columns=60))
    progress = tracker(live=True)
    progress.start(4)
    progress.advance("default 100")
    progress.write("main: 1/4 jobs, 3 s\nWrote the tables\n")
    progress.finish()
    shown = progress.terminal.getvalue()
    assert "Wrote the tables" in shown and "1/4 jobs" not in shown
    assert "1/4 jobs" in progress.log.getvalue() and "default 100" in progress.log.getvalue()
    visible = re.sub(r"\033\[[0-9;]*[mK]", "", shown)
    assert all(len(frame) < 60 for frame in visible.replace("\n", "\r").split("\r"))


@pytest.mark.parametrize("done, expected", [(0, "────"), (1, "━───"), (3, "━━━─"), (4, "━━━━")])
def test_track_shows_the_finished_share(done, expected):
    progress = tracker()
    progress.done, progress.total = done, 4
    assert progress.track(4) == expected


@pytest.mark.parametrize("columns", [20, 45, 80, 200])
def test_bar_never_wraps(columns):
    progress = tracker(now=lambda: 0.0)
    progress.start(210)
    progress.advance()
    assert len(progress.bar(columns)) < columns
    assert "0%" in progress.bar(columns)


def test_bar_uses_ascii_on_terminals_without_line_characters():
    terminal = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    progress = Progress("final", io.StringIO(), terminal, True)
    progress.start(2)
    progress.advance()
    progress.finish()
    assert progress.track(4).count("#") == 2


def test_no_color_setting_is_respected(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    progress = tracker(live=True)
    progress.start(2)
    progress.advance()
    progress.finish()
    assert "\033[1m" not in progress.terminal.getvalue()


@pytest.mark.parametrize("task, expected", [
    ((Task("outside", 104), {}, "engine"), "outside seed 104"),
    ((square, ("gear_lite", 100, 1.5), ({}, "x")), "gear_lite 100"),
    ((square, 117, ({},)), "117"),
    (({}, 0.25, 0.2, 100), "0.25 0.2 100"),
])
def test_log_names_the_finished_job(task, expected):
    assert describe(task) == expected


def test_parallel_make_uses_plain_lines():
    terminal = SimpleNamespace(isatty=lambda: True)
    assert is_live(terminal, "")
    assert not is_live(terminal, " -j2 --jobserver-auth=fifo:/tmp/x")
    assert not is_live(io.StringIO(), "")
    assert clock(3725) == "1:02:05"


def test_sprint6_run_writes_the_same_table_with_a_complete_log(tmp_path):
    from src import sprint6

    settings = (module.ROOT / "configs/base.yaml").read_text(encoding="utf-8").replace("e0_joule: 0.5", "e0_joule: 0.02")
    config = tmp_path / "small_battery.yaml"
    config.write_text(settings, encoding="utf-8")
    options = ["--config", str(config), "--stage", "final", "--seeds", "0", "--alpha", "0.25", "--hello", "5", "--output"]
    terminal = io.StringIO()
    before = sprint6.measure_network
    assert execute("sprint6", [*options, str(tmp_path / "seen.csv")], tmp_path / "logs", terminal, False) == 0
    assert sprint6.measure_network is before
    plain = sprint6.configurations(sprint6.load_config(config), "final", alpha=0.25, hello=5)
    sprint6.run_comparison(plain, [0], stage="final", output=tmp_path / "plain.csv")
    assert (tmp_path / "seen.csv").read_bytes() == (tmp_path / "plain.csv").read_bytes()
    log = next((tmp_path / "logs").glob("sprint6-*.log")).read_text(encoding="utf-8")
    jobs = 2 * len(plain)
    assert f"{jobs}/{jobs} (100%)" in log and "Finished after" in log and "Command: python -m src.sprint6" in log


@pytest.mark.parametrize("error, code, text", [
    (ValueError("bad input"), 1, "ValueError: bad input"),
    (KeyboardInterrupt(), 130, "Interrupted after"),
    (SystemExit(2), 2, "Stopped with exit code 2"),
])
def test_failed_run_returns_its_code_and_logs_the_reason(tmp_path, monkeypatch, error, code, text):
    def main():
        print("Starting")
        raise error

    monkeypatch.setattr(module.importlib, "import_module", lambda _: SimpleNamespace(main=main))
    assert execute("final", [], tmp_path, io.StringIO(), False) == code
    log = next(tmp_path.glob("*.log")).read_text(encoding="utf-8")
    assert "Starting" in log and text in log
