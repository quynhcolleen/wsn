from __future__ import annotations

import argparse
import multiprocessing
import os
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory
from time import monotonic

from .aodv_tuning import BASE, EXTENDED, PDR_MARGIN, SEEDS, check_row, check_writable, number
from .config import load_config, validate_config
from .protocols.arpees import DEFAULTS, Arpees
from .run import write_results
from .sprint6 import measure_network
from .sprint7_batch import ROOT, atomic_json, engine_identity, file_hash

FRAMES = (1, 5, 10, 30, 60)
PUBLISHED = DEFAULTS["relay_frames"]
OUTPUT = ROOT / "results/sprint9_11/arpees_tuning"
SECTION = "\narpees:\n"


def arpees_config(base: dict, frames: int) -> dict:
    cfg = deepcopy(base)
    cfg.update(protocol="arpees", arpees={"relay_frames": frames})
    return validate_config(cfg, "ARPEES tuning")


def _measure(job) -> tuple[dict, Fraction | None]:
    base, frames, seed, cutoff = job
    protocol = Arpees()
    row, net = measure_network(arpees_config(base, frames), seed, cutoff=cutoff, protocol=protocol)
    check_row(row)
    row = dict(relay_frames=frames, run_kind="lifetime" if cutoff is None else "common_window",
               cutoff_s=row["fnd_s"] if cutoff is None else float(cutoff), requests=protocol.requests.total(), **row)
    return row, net.metrics.fnd_time


def tune(base: dict, seeds, pool) -> list[dict]:
    jobs = [(base, frames, seed, None) for frames in FRAMES for seed in seeds]
    lifetime = pool.map(_measure, jobs, chunksize=1)
    cutoffs = {seed: min(fnd for job, (_, fnd) in zip(jobs, lifetime) if job[2] == seed) for seed in seeds}
    window = pool.map(_measure, [(*job[:3], cutoffs[job[2]]) for job in jobs], chunksize=1)
    return [row for row, _ in (*lifetime, *window)]


def select(table: list[dict]) -> dict:
    best = max(row["pdr_mean"] for row in table)
    eligible = [row for row in table if row["pdr_mean"] >= best - PDR_MARGIN]
    return min(eligible, key=lambda row: (-row["fnd_mean_s"], -row["pdr_mean"], -row["relay_frames"]))


def summarize(rows: list[dict]) -> list[dict]:
    table = []
    for frames in FRAMES:
        own, window = ([row for row in rows if (row["relay_frames"], row["run_kind"]) == (frames, kind)]
                       for kind in ("lifetime", "common_window"))
        table.append(dict(
            relay_frames=frames, seeds=len(own), fnd_mean_s=fmean(r["fnd_s"] for r in own),
            pdr_mean=fmean(r["pdr"] for r in window), delay_mean_s=fmean(r["delay_mean_s"] for r in window),
            hops_mean=fmean(r["hops_mean"] for r in window), e_ctrl_mean_j=fmean(r["e_ctrl_j"] for r in window),
            e_per_pkt_mean_j=fmean(r["e_per_pkt_j"] for r in window),
            requests_mean=fmean(r["requests"] for r in window)))
    best = max(row["pdr_mean"] for row in table)
    chosen = select(table)
    for row in table:
        row.update(eligible=row["pdr_mean"] >= best - PDR_MARGIN, selected=row is chosen)
    return table


def extended_text(text: str, frames: int) -> str:
    return text.split(SECTION)[0].rstrip("\n") + f"\n{SECTION}  relay_frames: {frames}\n"


def report(table: list[dict], rows: list[dict], seeds) -> str:
    chosen = next(row for row in table if row["selected"])
    lines = [
        "# Tinh chỉnh ARPEES", "",
        f"Năm mức chu kỳ chọn lại node chuyển tiếp chạy ở mạng mặc định trên seed {seeds[0]}-{seeds[-1]}. Mức gốc trong "
        f"các bài báo là {PUBLISHED} khung dữ liệu mỗi vòng, ứng với {PUBLISHED} chu kỳ gửi ở đây. FND đo trong lượt chạy "
        "riêng của từng mức. Các cột còn lại đo trên cửa sổ chung, kết thúc tại FND sớm nhất của năm mức trên cùng seed.",
        "",
        "| Chu kỳ chọn lại | FND (s) | PDR (%) | Độ trễ (ms) | Số hop | Năng lượng điều khiển (J) "
        "| Năng lượng mỗi gói tin (mJ) | Số lần hỏi | Đạt ngưỡng PDR |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    for row in table:
        mark = "**" if row["selected"] else ""
        origin = " (mức gốc)" if row["relay_frames"] == PUBLISHED else ""
        lines.append(
            f"| {mark}{row['relay_frames']}{mark}{origin} | {mark}{number(row['fnd_mean_s'])}{mark} "
            f"| {number(100 * row['pdr_mean'], 2)} | {number(1000 * row['delay_mean_s'])} "
            f"| {number(row['hops_mean'], 2)} | {number(row['e_ctrl_mean_j'], 3)} "
            f"| {number(1000 * row['e_per_pkt_mean_j'], 3)} | {number(row['requests_mean'])} "
            f"| {'có' if row['eligible'] else 'không'} |")
    own = {(row["relay_frames"], row["seed"]): row["fnd_s"] for row in rows if row["run_kind"] == "lifetime"}
    lines += ["", "## FND của từng seed", "",
              "| Seed | " + " | ".join(str(frames) for frames in FRAMES) + " |",
              "| ---: |" + " ---: |" * len(FRAMES)]
    lines += [f"| {seed} | " + " | ".join(number(own[frames, seed]) for frames in FRAMES) + " |" for seed in seeds]
    lines += [
        "", "## Mức được chọn", "",
        "Luật chọn giống luật của AODV: trong các mức có PDR không thấp hơn mức tốt nhất quá 1 điểm phần trăm, lấy mức có "
        "FND trung bình cao nhất. Nếu hòa thì lấy PDR cao hơn, rồi chu kỳ dài hơn.", "",
        f"Luật này chọn {chosen['relay_frames']} chu kỳ. Mức này đã ghi vào `configs/extended.yaml` và không đổi nữa.",
        "", "## Giới hạn", "",
        "- Một bản thử tạm đã chạy trên cùng bộ seed này trước khi luật chọn được ghi ra. Luật được giữ nguyên như của "
        "AODV, nhưng không thể coi là chốt trước khi thấy số.",
        f"- Phép tinh chỉnh chỉ có {len(seeds)} seed, nên chênh lệch nhỏ giữa hai mức gần nhau chưa đủ để kết luận mức "
        "nào tốt hơn.",
        "- Đây chỉ là phần chọn node chuyển tiếp của ARPEES. Phần lập cụm theo sự kiện không áp dụng cho mạng gửi định kỳ.",
        "- Bản tin hỏi dài 200 bit theo bài báo. Các bài không ghi kích thước bản tin trả lời, nên dự án cũng lấy 200 bit.",
        "", "## Tái lập", "", "```bash", ".venv/bin/python -m src.arpees_tuning", "```", "",
        "- [Từng lượt chạy](runs.csv)", "- [Bảng năm mức](settings.csv)",
        "- [Nguồn dữ liệu và mã băm](manifest.json)", ""]
    return "\n".join(lines)


def code_identity() -> dict:
    return dict(engine=engine_identity(),
                analysis={name: file_hash(ROOT / "src" / name) for name in ("arpees_tuning.py", "aodv_tuning.py")},
                inputs={"configs/base.yaml": file_hash(BASE)})


def publish(rows: list[dict], table: list[dict], seeds, output: Path, config: Path, identity: dict) -> None:
    if code_identity() != identity:
        raise RuntimeError("Source files changed during the run")
    chosen = next(row for row in table if row["selected"])
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as stage_name, TemporaryDirectory(dir=config.parent) as config_stage:
        stage, scenario = Path(stage_name), Path(config_stage) / "extended.yaml"
        write_results(stage / "runs.csv", rows)
        write_results(stage / "settings.csv", table)
        (stage / "README.md").write_text(report(table, rows, seeds), encoding="utf-8", newline="\n")
        scenario.write_text(extended_text(config.read_text(encoding="utf-8"), chosen["relay_frames"]),
                            encoding="utf-8", newline="\n")
        before, after = load_config(config), load_config(scenario)
        if after.pop("arpees") != {"relay_frames": chosen["relay_frames"]}:
            raise RuntimeError("The scenario file does not hold the chosen level")
        before.pop("arpees", None)
        if after != before:
            raise RuntimeError("The scenario file has settings after the arpees section")
        names = ("README.md", "runs.csv", "settings.csv")
        manifest = dict(seeds=list(seeds), **identity, config=dict(name=config.name, sha256=file_hash(scenario)),
                        tables={name: file_hash(stage / name) for name in names})
        scenario.replace(config)
        for name in names:
            (stage / name).replace(output / name)
        atomic_json(output / "manifest.json", manifest)


def main() -> None:
    parser = argparse.ArgumentParser(description="Choose how often ARPEES selects a relay, on the tuning seeds.")
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--config", type=Path, default=EXTENDED, help="Scenario file that receives the chosen level")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    check_writable(args.output_dir, args.config.parent)
    started = monotonic()
    identity = code_identity()
    base = load_config(BASE)
    with multiprocessing.Pool(args.workers) as pool:
        rows = tune(base, SEEDS, pool)
    table = summarize(rows)
    publish(rows, table, SEEDS, args.output_dir, args.config, identity)
    chosen = next(row for row in table if row["selected"])
    print(f"Chose {chosen['relay_frames']} frames; wrote {args.output_dir} ({monotonic() - started:.0f} s)")


if __name__ == "__main__":
    main()
