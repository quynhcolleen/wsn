from __future__ import annotations

import argparse
import importlib
import os
import platform
import re
import shlex
import shutil
import sys
import threading
import traceback
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from multiprocessing.pool import Pool
from pathlib import Path
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
RUNNERS = ("sprint6", "sprint7", "extended", "final", "gear_checks", "arpees_message_size",
           "aodv_tuning", "arpees_tuning", "report_data", "web_traces")
PARTS = {"final": ("main comparison", "after FND", "residual energy", "alpha sweep")}
COUNTER = re.compile(r"\b\d+/\d+ (jobs|groups)\b")
WINDOW = 20
PLAIN_INTERVAL_S = 30
BAR_WIDTH = 32
SHADES = {"title": "1", "running": "38;5;38", "finished": "38;5;35", "rest": "38;5;240", "quiet": "38;5;245"}


def clock(seconds: float) -> str:
    minutes, second = divmod(int(seconds), 60)
    hour, minute = divmod(minutes, 60)
    return f"{hour}:{minute:02d}:{second:02d}"


def describe(task) -> str:
    items = task if isinstance(task, tuple) else (task,)
    for item in items:
        if hasattr(item, "seed"):
            name = getattr(item, "setting", None) or getattr(item, "scenario", "")
            return f"{name} seed {item.seed}".strip()
    for item in items:
        if isinstance(item, tuple):
            words = [str(part) for part in item if isinstance(part, (str, int))]
            if words:
                return " ".join(words)
    return " ".join(str(item) for item in items if isinstance(item, (str, int, float)))


def supports(stream, text: str) -> bool:
    try:
        text.encode(getattr(stream, "encoding", None) or "utf-8")
    except UnicodeEncodeError:
        return False
    return True


class Indexed:
    def __init__(self, function):
        self.function = function

    def __call__(self, item):
        index, task = item
        return index, self.function(task)


class Progress:
    def __init__(self, name: str, log, terminal, live: bool, now=monotonic):
        self.name, self.log, self.terminal, self.live, self.now = name, log, terminal, live, now
        self.color = live and "NO_COLOR" not in os.environ
        self.solid = supports(terminal, "━╸─✓")
        self.lock = threading.RLock()
        self.part = self.done = self.total = 0
        self.title = name
        self.active = False
        self.partial = ""
        self.started = self.printed = 0.0
        self.recent: deque[float] = deque(maxlen=WINDOW + 1)
        self.stopping: threading.Event | None = None

    def isatty(self) -> bool:
        return self.live

    def flush(self) -> None:
        self.terminal.flush()

    def write(self, text: str) -> int:
        with self.lock:
            *lines, self.partial = (self.partial + text).split("\n")
            for line in lines:
                self.record(line)
                if not (self.active and COUNTER.search(line)):
                    self.show(line)
        return len(text)

    def record(self, line: str) -> None:
        self.log.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {line}\n")
        self.log.flush()

    def show(self, line: str) -> None:
        clear = "\r\033[K" if self.live and self.active else ""
        self.terminal.write(f"{clear}{line}\n")
        self.draw()
        self.terminal.flush()

    def start(self, total: int) -> None:
        with self.lock:
            titles = PARTS.get(self.name, ())
            self.title = self.name
            if self.part < len(titles):
                self.title = f"{self.name} {self.part + 1}/{len(titles)} {titles[self.part]}"
            self.part += 1
            self.done, self.total, self.active = 0, total, True
            self.started = self.printed = self.now()
            self.recent.clear()
            self.recent.append(self.started)
            self.record(f"{self.title}: {total} jobs")
            self.draw()
        if self.live:
            self.stopping = threading.Event()
            threading.Thread(target=self.tick, args=(self.stopping,), daemon=True).start()

    def tick(self, stopping: threading.Event) -> None:
        while not stopping.wait(1):
            with self.lock:
                if not stopping.is_set():
                    self.draw()

    def grow(self) -> None:
        with self.lock:
            if self.active:
                self.total += 1
            else:
                self.start(1)

    def advance(self, label: str = "") -> None:
        with self.lock:
            self.done += 1
            self.recent.append(self.now())
            self.record(f"{self.status()}{'  ' + label if label else ''}")
            if self.live:
                self.draw()
            elif self.done == self.total or self.now() - self.printed >= PLAIN_INTERVAL_S:
                self.printed = self.now()
                self.terminal.write(f"{self.bar()}\n")
                self.terminal.flush()

    def finish(self) -> None:
        with self.lock:
            if not self.active:
                return
            if self.stopping:
                self.stopping.set()
            self.draw()
            self.active = False
            if self.live:
                self.terminal.write("\n")
                self.terminal.flush()

    def remaining(self) -> float | None:
        if not self.done:
            return None
        finished = len(self.recent) - 1
        return (self.now() - self.recent[0]) / finished * (self.total - self.done)

    def timing(self) -> str:
        left = self.remaining()
        return f"elapsed {clock(self.now() - self.started)}, left " + ("?" if left is None else f"~{clock(left)}")

    def status(self) -> str:
        return f"{self.title}: {self.done}/{self.total} ({self.done / self.total:.0%}), {self.timing()}"

    def paint(self, text: str, shade: str) -> str:
        return f"\033[{SHADES[shade]}m{text}\033[0m" if self.color and text else text

    def track(self, width: int) -> str:
        shade = "finished" if self.done == self.total else "running"
        halves = int(2 * width * self.done / self.total)
        if not self.solid:
            filled = "#" * (halves // 2)
            return self.paint(filled, shade) + self.paint("-" * (width - len(filled)), "rest")
        filled = "━" * (halves // 2) + "╸" * (halves % 2)
        return self.paint(filled, shade) + self.paint("─" * (width - len(filled)), "rest")

    def bar(self, columns: int = 110) -> str:
        finished, left = self.done == self.total, self.remaining()
        mark = "✓ " if finished and self.solid else "  "
        percent, count = f"{self.done / self.total:4.0%}", f"{self.done}/{self.total}"
        notes = [count, clock(self.now() - self.started)]
        if not finished:
            notes.append("left ?" if left is None else f"left ~{clock(left)}")
        room = columns - 1
        while notes and len(mark) + len(self.title) + 14 + len(percent) + sum(len(note) + 2 for note in notes) > room:
            notes.pop(1 if len(notes) > 2 else -1)
        title = self.title[:max(0, room - len(mark) - len(percent) - 14)]
        used = len(mark) + len(title) + 4 + len(percent) + sum(len(note) + 2 for note in notes)
        width = max(0, min(BAR_WIDTH, room - used))
        return "".join((self.paint(mark, "finished"), self.paint(title, "title"), "  ", self.track(width), "  ",
                        self.paint(percent, "title"), *(self.paint(f"  {note}", "quiet") for note in notes)))

    def draw(self) -> None:
        if self.live and self.active:
            self.terminal.write("\r\033[K" + self.bar(shutil.get_terminal_size().columns))
            self.terminal.flush()


@contextmanager
def observed(progress: Progress):
    originals = Pool.imap, Pool.imap_unordered, Pool.map, ProcessPoolExecutor.submit
    unordered, submit = originals[1], originals[3]

    def arrivals(pool, function, iterable, chunksize):
        tasks = list(iterable)
        if not tasks:
            return
        progress.start(len(tasks))
        try:
            for index, result in unordered(pool, Indexed(function), enumerate(tasks), chunksize or 1):
                progress.advance(describe(tasks[index]))
                yield index, result
        finally:
            progress.finish()

    def imap_unordered(pool, function, iterable, chunksize=1):
        for _, result in arrivals(pool, function, iterable, chunksize):
            yield result

    def imap(pool, function, iterable, chunksize=1):
        waiting, following = {}, 0
        for index, result in arrivals(pool, function, iterable, chunksize):
            waiting[index] = result
            while following in waiting:
                yield waiting.pop(following)
                following += 1

    def pool_map(pool, function, iterable, chunksize=None):
        return list(imap(pool, function, iterable, chunksize))

    def counted_submit(executor, function, /, *args, **kwargs):
        future = submit(executor, function, *args, **kwargs)
        progress.grow()
        future.add_done_callback(lambda _: progress.advance(describe(args)))
        return future

    Pool.imap, Pool.imap_unordered, Pool.map = imap, imap_unordered, pool_map
    ProcessPoolExecutor.submit = counted_submit
    try:
        yield
    finally:
        Pool.imap, Pool.imap_unordered, Pool.map, ProcessPoolExecutor.submit = originals
        progress.finish()


@contextmanager
def observed_serial(module, progress: Progress):
    compare, simulate = module.run_comparison, module.measure_network

    def run_comparison(configs, seeds, **options):
        seeds = tuple(seeds)
        if not configs or not seeds:
            return compare(configs, seeds, **options)
        progress.start(2 * len(configs) * len(seeds))
        try:
            return compare(configs, seeds, **options)
        finally:
            progress.finish()

    def measure_network(cfg, seed, **options):
        result = simulate(cfg, seed, **options)
        progress.advance(f"{cfg['protocol']} seed {seed}")
        return result

    module.run_comparison, module.measure_network = run_comparison, measure_network
    try:
        yield
    finally:
        module.run_comparison, module.measure_network = compare, simulate


def is_live(stream, makeflags: str) -> bool:
    return stream.isatty() and "jobserver" not in makeflags


def execute(name: str, arguments: list[str], log_dir: Path, terminal=None, live: bool | None = None) -> int:
    terminal = terminal or sys.stdout
    live = is_live(terminal, os.environ.get("MAKEFLAGS", "")) if live is None else live
    module = importlib.import_module(f"src.{name}")
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"{name}-{datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}.log"
    started, argv, stdout = monotonic(), sys.argv, sys.stdout
    with path.open("w", encoding="utf-8") as log:
        progress = Progress(name, log, terminal, live)
        progress.record(f"Command: python -m src.{shlex.join([name, *arguments])}")
        progress.record(f"Python {platform.python_version()}, {platform.system()}, {os.cpu_count()} logical CPUs")
        terminal.write(f"Log: {path}\n")
        code, outcome = 0, "Finished"
        sys.argv, sys.stdout = [f"src.{name}", *arguments], progress
        try:
            with observed(progress):
                if name == "sprint6":
                    with observed_serial(module, progress):
                        module.main()
                else:
                    module.main()
        except SystemExit as error:
            code = error.code if isinstance(error.code, int) else int(error.code is not None)
            outcome = "Finished" if code == 0 else f"Stopped with exit code {code}"
        except KeyboardInterrupt:
            code, outcome = 130, "Interrupted"
        except Exception:
            code, outcome = 1, "Failed"
            for line in traceback.format_exc().rstrip().split("\n"):
                progress.record(line)
            traceback.print_exc()
        finally:
            sys.argv, sys.stdout = argv, stdout
            if progress.partial:
                progress.write("\n")
        progress.show(f"{outcome} after {clock(monotonic() - started)}. Log: {path}")
        progress.record(f"{outcome} after {clock(monotonic() - started)}")
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description="Run an experiment with a progress bar and a log file.")
    parser.add_argument("--log-dir", type=Path, default=ROOT / "logs")
    parser.add_argument("runner", choices=RUNNERS)
    parser.add_argument("arguments", nargs=argparse.REMAINDER, help="Options passed to the experiment")
    args = parser.parse_args()
    return execute(args.runner, args.arguments, args.log_dir)


if __name__ == "__main__":
    sys.exit(main())
