from __future__ import annotations

import argparse
import csv
import multiprocessing
import os
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory
from time import monotonic, perf_counter

import yaml

from .config import load_config, validate_config
from .metrics import DROP_REASONS
from .run import SUPPORTED_PROTOCOLS, write_results
from .sprint6 import measure_network
from .sprint7_batch import ROOT, atomic_json, engine_identity, file_hash

TIMEOUTS_S = (150, 300, 600, 1200)
SETTINGS = tuple((timeout, refresh) for refresh in (False, True) for timeout in TIMEOUTS_S)
SEEDS = tuple(range(5))
PDR_MARGIN = 0.01
FOLLOW_UP_SEED = 100
BASE = ROOT / "configs/base.yaml"
EXTENDED = ROOT / "configs/extended.yaml"
OUTPUT = ROOT / "results/sprint9_11/aodv_tuning"
REFERENCE = ROOT / "results/sprint6_trial.csv"
DISPLAY = {"shortest_hop": "Shortest-hop", "mte": "MTE", "aodv": "AODV rút gọn", "gear_lite": "GEAR"}


def aodv_config(base: dict, timeout: float, refresh: bool) -> dict:
    cfg = deepcopy(base)
    cfg.update(protocol="aodv", aodv={"route_timeout_s": timeout, "refresh_on_use": refresh})
    return validate_config(cfg, "AODV tuning")


def check_row(row: dict) -> None:
    lost = sum(row[f"drops_{reason}"] for reason in DROP_REASONS)
    if row["pending"] < 0 or row["generated"] != row["delivered"] + row["pending"] + lost:
        raise ValueError("Packet-count mismatch")
    if abs(row["energy_balance_error_j"]) > 1e-9:
        raise ValueError("Energy-ledger mismatch")


def _measure(job) -> tuple[dict, Fraction | None]:
    base, timeout, refresh, seed, cutoff = job
    row, net = measure_network(aodv_config(base, timeout, refresh), seed, cutoff=cutoff)
    check_row(row)
    row = dict(timeout_s=timeout, refresh=refresh, run_kind="lifetime" if cutoff is None else "common_window",
               cutoff_s=row["fnd_s"] if cutoff is None else float(cutoff), **row)
    return row, net.metrics.fnd_time


def tune(base: dict, seeds, pool) -> list[dict]:
    jobs = [(base, *setting, seed, None) for seed in seeds for setting in SETTINGS]
    lifetime = pool.map(_measure, jobs, chunksize=1)
    cutoffs = {seed: min(fnd for job, (_, fnd) in zip(jobs, lifetime) if job[3] == seed) for seed in seeds}
    window = pool.map(_measure, [(*job[:4], cutoffs[job[3]]) for job in jobs], chunksize=1)
    return [row for row, _ in (*lifetime, *window)]


def check_reference(rows: list[dict], path: Path = REFERENCE) -> int:
    with path.open(encoding="utf-8", newline="") as stream:
        published = {int(row["seed"]): row for row in csv.DictReader(stream)
                     if row["protocol"] == "aodv" and row["run_kind"] == "lifetime"}
    current = [row for row in rows if (row["timeout_s"], row["refresh"], row["run_kind"]) == (300, False, "lifetime")]
    for row in current:
        for column in ("fnd_s", "generated", "delivered", "aodv_discoveries"):
            if str(row[column]) != published[row["seed"]][column]:
                raise ValueError(f"AODV differs from Sprint 6 at seed {row['seed']}: {column}")
    if not current:
        raise ValueError("The reference setting was not measured")
    return len(current)


def summarize(rows: list[dict]) -> list[dict]:
    table = []
    for timeout, refresh in SETTINGS:
        own, window = ([row for row in rows if (row["timeout_s"], row["refresh"], row["run_kind"])
                        == (timeout, refresh, kind)] for kind in ("lifetime", "common_window"))
        table.append(dict(
            timeout_s=timeout, refresh=refresh, seeds=len(own), fnd_mean_s=fmean(r["fnd_s"] for r in own),
            pdr_mean=fmean(r["pdr"] for r in window), delay_mean_s=fmean(r["delay_mean_s"] for r in window),
            e_ctrl_mean_j=fmean(r["e_ctrl_j"] for r in window),
            discoveries_mean=fmean(r["aodv_discoveries"] for r in window),
            no_route_mean=fmean(r["drops_no_route"] for r in window)))
    best = max(row["pdr_mean"] for row in table)
    chosen = select(table)
    for row in table:
        row.update(eligible=row["pdr_mean"] >= best - PDR_MARGIN, selected=row is chosen)
    return table


def select(table: list[dict]) -> dict:
    best = max(row["pdr_mean"] for row in table)
    eligible = [row for row in table if row["pdr_mean"] >= best - PDR_MARGIN]
    return min(eligible, key=lambda row: (-row["fnd_mean_s"], -row["pdr_mean"], row["timeout_s"], row["refresh"]))


def extended_text(base_text: str, chosen: dict, arpees: dict | None = None) -> str:
    text = (base_text.rstrip("\n") + "\n\n"
            f"aodv:\n  route_timeout_s: {chosen['timeout_s']}\n"
            f"  refresh_on_use: {str(chosen['refresh']).lower()}\n")
    return text if arpees is None else f"{text}\n{yaml.safe_dump({'arpees': arpees}, sort_keys=False)}"


def check_writable(*folders: Path) -> None:
    for folder in folders:
        folder.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=folder):
            pass


def _follow_up(job) -> dict:
    base, aodv, protocol, seed = job
    cfg = dict(deepcopy(base), protocol=protocol)
    if protocol == "aodv":
        cfg["aodv"] = aodv
    started = perf_counter()
    row, net = measure_network(cfg, seed, stop_at="disconnected")
    elapsed = perf_counter() - started
    check_row(row)
    metrics = net.metrics
    return dict(protocol=protocol, seed=seed, fnd_s=metrics.fnd_s, partition_s=metrics.partition_s,
                hnd_s=metrics.hnd_s, end_s=net.now, deaths=metrics.deaths, generated=metrics.generated,
                delivered=metrics.delivered, pending=row["pending"],
                **{f"drops_{reason}": metrics.drops[reason] for reason in DROP_REASONS},
                e_total_j=metrics.total_energy_j, wall_s=round(elapsed, 2))


def number(value, decimals: int = 1) -> str:
    return "không có" if value is None else f"{value:.{decimals}f}".replace(".", ",")


def report(table: list[dict], after: list[dict], seeds) -> str:
    chosen = next(row for row in table if row["selected"])
    refreshed = [row for row in table if row["refresh"]]
    same = len({(row["fnd_mean_s"], row["pdr_mean"]) for row in refreshed}) == 1
    lines = [
        "# Tinh chỉnh AODV", "",
        f"8 cấu hình AODV chạy ở mạng mặc định trên seed {seeds[0]}-{seeds[-1]}. FND đo trong lượt chạy riêng của "
        "từng cấu hình. Các cột còn lại đo trên cửa sổ chung, kết thúc tại FND sớm nhất của 8 cấu hình trên cùng seed.",
        "",
        "| Thời hạn tuyến (s) | Gia hạn khi dùng | FND (s) | PDR (%) | Độ trễ (ms) | Năng lượng điều khiển (J) "
        "| Số lần tìm tuyến | Đạt ngưỡng PDR |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |"]
    for row in table:
        mark = "**" if row["selected"] else ""
        lines.append(
            f"| {mark}{row['timeout_s']}{mark} | {'có' if row['refresh'] else 'không'} "
            f"| {mark}{number(row['fnd_mean_s'])}{mark} | {number(100 * row['pdr_mean'], 2)} "
            f"| {number(1000 * row['delay_mean_s'])} | {number(row['e_ctrl_mean_j'], 3)} "
            f"| {number(row['discoveries_mean'])} | {'có' if row['eligible'] else 'không'} |")
    lines += [
        "", "## Cấu hình được chọn", "",
        "Luật chọn được chốt trước khi chạy: trong các cấu hình có PDR không thấp hơn cấu hình tốt nhất quá 1 điểm "
        "phần trăm, lấy cấu hình có FND trung bình cao nhất. Nếu hòa thì lấy PDR cao hơn, rồi thời hạn ngắn hơn.", "",
        f"Luật này chọn thời hạn {chosen['timeout_s']} s, {'có' if chosen['refresh'] else 'không'} gia hạn. "
        "Cấu hình đã ghi vào `configs/extended.yaml` và không đổi nữa."]
    if same:
        lines += ["", "Khi bật gia hạn, bốn mức thời hạn cho kết quả giống nhau. Mỗi node gửi gói tin 5 s một lần, "
                  "nên tuyến đang dùng luôn được gia hạn trước khi hết hạn."]
        equal = [str(row["timeout_s"]) for row in table if not row["refresh"]
                 and (row["fnd_mean_s"], row["pdr_mean"]) == (refreshed[0]["fnd_mean_s"], refreshed[0]["pdr_mean"])]
        if equal:
            lines += ["", f"Không gia hạn nhưng đặt thời hạn {' hoặc '.join(equal)} s cũng cho đúng kết quả đó, vì ở mạng "
                      "mặc định các lượt chạy kết thúc trước khi tuyến kịp hết hạn. Luật hòa chọn thời hạn ngắn nhất, "
                      "nên kết quả này không chứng minh việc gia hạn tốt hơn thời hạn dài."]
    lines += [
        "", "Code lưu cả tuyến theo node nguồn, nên mỗi lần dùng sẽ gia hạn cho cả tuyến. RFC 3561 gia hạn riêng "
        "ở từng node trên đường đi. ACTIVE_ROUTE_TIMEOUT mặc định của RFC là 3 s, ngắn hơn chu kỳ gửi 5 s ở đây, nên "
        "nhận xét về gia hạn chỉ đúng với các mức thời hạn đã thử.",
        "", f"## Chạy tiếp sau FND ở seed {after[0]['seed']}", "",
        "Lượt chạy dừng khi không còn node sống nào có đường tới sink. AODV dùng cấu hình vừa chọn. Đây là một seed, "
        "chỉ để biết thời gian chạy và kiểm tra bộ mô phỏng, chưa đủ để so sánh các giao thức.", "",
        "| Giao thức | FND (s) | Chia cắt (s) | HND (s) | Lúc dừng (s) | Node chết | Gói tin tạo ra "
        "| Gói tin tới sink | Thời gian chạy (s) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in after:
        lines.append(
            f"| {DISPLAY[row['protocol']]} | {number(row['fnd_s'])} | {number(row['partition_s'])} "
            f"| {number(row['hnd_s'])} | {number(row['end_s'])} | {row['deaths']} | {row['generated']} "
            f"| {row['delivered']} | {number(row['wall_s'])} |")
    if any(row["hnd_s"] is None for row in after):
        lines += ["", "HND ghi \"không có\" khi mạng dừng trước lúc một nửa số node chết."]
    lines += [
        "", "Node bị tách khỏi sink vẫn tạo gói tin. Các gói này được tính là rơi, nên PDR sau FND không so được "
        "với PDR trên cửa sổ chung. Các giao thức cũng dừng ở những thời điểm khác nhau, nên số gói tin tạo ra và PDR "
        "tính tới lúc dừng không so được giữa các giao thức.",
        "", "## Tái lập", "", "```bash", ".venv/bin/python -m src.aodv_tuning", "```", "",
        "Cấu hình 300 s không gia hạn cho đúng FND, số gói tin và số lần tìm tuyến của AODV trong "
        "`results/sprint6_trial.csv`.",
        "", "- [Từng lượt chạy](runs.csv)", "- [Bảng 8 cấu hình](settings.csv)",
        "- [Lượt chạy sau FND](after_fnd.csv)", "- [Nguồn dữ liệu và mã băm](manifest.json)", ""]
    return "\n".join(lines)


def code_identity() -> dict:
    return dict(engine=engine_identity(), analysis={"aodv_tuning.py": file_hash(Path(__file__))},
                inputs={"configs/base.yaml": file_hash(BASE), "results/sprint6_trial.csv": file_hash(REFERENCE)})


def publish(rows, table, after, seeds, output: Path, config: Path, identity: dict) -> None:
    if code_identity() != identity:
        raise RuntimeError("Source files changed during the run")
    arpees = load_config(config).get("arpees") if config.exists() else None
    output.mkdir(parents=True, exist_ok=True)
    config.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as stage_name, TemporaryDirectory(dir=config.parent) as config_stage:
        stage, scenario = Path(stage_name), Path(config_stage) / "extended.yaml"
        write_results(stage / "runs.csv", rows)
        write_results(stage / "settings.csv", table)
        write_results(stage / "after_fnd.csv", after)
        (stage / "README.md").write_text(report(table, after, seeds), encoding="utf-8", newline="\n")
        scenario.write_text(
            extended_text(BASE.read_text(encoding="utf-8"), next(row for row in table if row["selected"]), arpees),
            encoding="utf-8", newline="\n")
        names = ("README.md", "after_fnd.csv", "runs.csv", "settings.csv")
        manifest = dict(seeds=list(seeds), follow_up_seed=after[0]["seed"], **identity,
                        config=dict(name=config.name, sha256=file_hash(scenario)),
                        tables={name: file_hash(stage / name) for name in names})
        scenario.replace(config)
        for name in names:
            (stage / name).replace(output / name)
        atomic_json(output / "manifest.json", manifest)


def main() -> None:
    parser = argparse.ArgumentParser(description="Choose the AODV route lifetime on the tuning seeds.")
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--config", type=Path, default=EXTENDED, help="Where to write the chosen scenario")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    check_writable(args.output_dir, args.config.parent)
    started = monotonic()
    identity = code_identity()
    base = load_config(BASE)
    with multiprocessing.Pool(args.workers) as pool:
        rows = tune(base, SEEDS, pool)
        print(f"{check_reference(rows)} lifetimes match Sprint 6 ({monotonic() - started:.0f} s)", flush=True)
        table = summarize(rows)
        chosen = next(row for row in table if row["selected"])
        aodv = {"route_timeout_s": chosen["timeout_s"], "refresh_on_use": chosen["refresh"]}
        after = pool.map(_follow_up, [(base, aodv, name, FOLLOW_UP_SEED) for name in SUPPORTED_PROTOCOLS], chunksize=1)
    publish(rows, table, after, SEEDS, args.output_dir, args.config, identity)
    print(f"Chose {aodv}; wrote {args.output_dir} ({monotonic() - started:.0f} s)")


if __name__ == "__main__":
    main()
