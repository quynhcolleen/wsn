from __future__ import annotations

import argparse
import json
import multiprocessing
import os
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import pandas as pd

from .config import load_config, validate_config
from .extended import (
    CONFIG, OUTPUT as REFERENCE, code_identity as extended_identity, file_key, measure, setting_config, setting_configs,
)
from .extended_analysis import number, paired_test
from .protocols.arpees import DEFAULTS
from .run import write_results
from .sprint7_analysis import holm, interval
from .sprint7_batch import ROOT, SEEDS, atomic_json, file_hash

BITS = 64
OUTPUT = ROOT / "results/sprint12_13/arpees_64bit"


def message_config(base: dict, bits: int) -> dict:
    cfg = setting_configs(base, "default")["arpees"]
    cfg["arpees"] = {**cfg["arpees"], "request_bits": bits, "reply_bits": bits}
    return validate_config(cfg, "ARPEES message size")


def _measure(job) -> dict:
    cfg, seed, checkpoints, source = job
    row = measure(cfg, seed, None, checkpoints, source)
    settings = {name: cfg["arpees"][name] for name in ("request_bits", "reply_bits", "relay_frames")}
    return {"seed": seed, **settings, **row}


def load_reference(folder: Path, engine: dict[str, str], base: dict, seeds) -> tuple[pd.DataFrame, pd.DataFrame]:
    manifest = json.loads((folder / "manifest.json").read_bytes())
    if any(manifest["engine"][name] != engine[name] for name in ("gear_lite", "arpees")):
        raise RuntimeError("The five-protocol results come from different simulator code")
    if manifest["configs"].get("default") != setting_config(base, "default") or manifest["seeds"] != list(seeds):
        raise RuntimeError("The five-protocol results come from a different scenario or seeds")
    for name in ("runs.csv", "pairwise.csv"):
        if file_hash(folder / name) != manifest["tables"][name]:
            raise RuntimeError(f"{name} does not match its manifest")
    runs = pd.read_csv(folder / "runs.csv")
    own = runs[(runs.scenario == "default") & (runs.run_kind == "lifetime")]
    return own[own.protocol.isin(("gear_lite", "arpees"))], pd.read_csv(folder / "pairwise.csv")


def compare(rows: list[dict], reference: pd.DataFrame, pairs: pd.DataFrame) -> dict:
    small = pd.DataFrame(rows).set_index("seed")
    gear, large = (reference[reference.protocol == name].set_index("seed") for name in ("gear_lite", "arpees"))
    for other in (gear, large):
        if set(other.index) != set(small.index) or not other.topology.reindex(small.index).equals(small.topology):
            raise ValueError("Unpaired topology")

    def contrast(first, second):
        diff = (first.fnd_s - second.fnd_s.reindex(first.index)).to_numpy()
        _, mean, low, high = interval(diff)
        return dict(mean_diff=mean, ci_low=low, ci_high=high, higher=int((diff > 0).sum()), **paired_test(diff))

    gear_small, small_large, gear_large = (contrast(gear, small), contrast(small, large), contrast(gear, large))
    target = ((pairs.scenario == "default") & (pairs.criterion == "fnd_s") & (pairs["first"] == "gear_lite")
              & (pairs.second == "arpees"))
    if target.sum() != 1:
        raise ValueError("The GEAR and ARPEES comparison is missing")
    family = pairs.p_raw.where(~target, gear_small["p_raw"])
    adjusted = pd.Series(holm(family.dropna()), index=family.dropna().index)
    return dict(groups={"gear": gear, "large": large, "small": small}, gear_small=gear_small, small_large=small_large,
                gear_large=gear_large, p_holm=float(adjusted[target].iloc[0]),
                p_holm_large=float(pairs.p_holm[target].iloc[0]), family=len(adjusted))


def p_text(value: float) -> str:
    return "< 0,001" if value < 0.001 else number(value, 3)


def report(result: dict, seeds) -> str:
    published = DEFAULTS["request_bits"]
    groups = result["groups"]
    labels = {"gear": "GEAR", "large": f"ARPEES, bản tin {published} bit", "small": f"ARPEES, bản tin {BITS} bit"}
    lines = [
        f"# ARPEES với bản tin {BITS} bit", "",
        f"Bản tin hỏi và trả lời của ARPEES dài {published} bit trong phép so chính, còn HELLO của GEAR dài 64 bit. Phép "
        f"thử này chạy lại ARPEES với cả hai bản tin dài {BITS} bit, để biết thứ tự FND giữa GEAR và ARPEES có phụ thuộc "
        "vào kích thước bản tin hay không.", "",
        f"Các lượt chạy dùng mạng mặc định, seed {seeds[0]}-{seeds[-1]} và dừng ở FND. Cấu hình còn lại giữ như "
        "`configs/extended.yaml`. Số của GEAR và của ARPEES "
        f"{published} bit lấy từ [kết quả năm giao thức](../extended/README.md), trên cùng seed và cùng mạng.", "",
        "## Giá trị trung bình", "",
        "Mọi cột đo trong lượt chạy riêng, tính tới FND của chính lượt đó. Vì vậy PDR và năng lượng ở đây khác với số đo "
        "trên cửa sổ chung trong kết quả năm giao thức.", "",
        "| Giao thức | FND (s) | PDR (%) | Năng lượng điều khiển (J) | Năng lượng mỗi gói tin (mJ) |",
        "| --- | ---: | ---: | ---: | ---: |"]
    for name, label in labels.items():
        mean = groups[name][["fnd_s", "pdr", "e_ctrl_j", "e_per_pkt_j"]].mean()
        lines.append(f"| {label} | {number(mean.fnd_s, 1)} | {number(100 * mean.pdr, 2)} | {number(mean.e_ctrl_j, 3)} "
                     f"| {number(1000 * mean.e_per_pkt_j, 3)} |")
    lines += ["", "## So sánh FND theo cặp", "",
              "Giá trị p trong bảng là của từng phép so riêng, chưa tinh chỉnh cho nhiều phép so.", "",
              "| Phép so | Chênh lệch (s) | CI 95% (s) | p | Số seed có chênh lệch dương |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for key, label in (("gear_large", f"GEAR trừ ARPEES {published} bit"), ("gear_small", f"GEAR trừ ARPEES {BITS} bit"),
                       ("small_large", f"ARPEES {BITS} bit trừ ARPEES {published} bit")):
        test = result[key]
        lines.append(f"| {label} | {number(test['mean_diff'], 1, signed=True)} | {number(test['ci_low'], 1)} đến "
                     f"{number(test['ci_high'], 1)} | {p_text(test['p_raw'])} | {test['higher']}/{len(seeds)} |")
    small, large = result["gear_small"], result["gear_large"]
    flipped = (small["mean_diff"] > 0) != (large["mean_diff"] > 0)
    order = (f"Thứ tự FND trung bình giữa GEAR và ARPEES đổi chiều khi bản tin ngắn lại từ {published} xuống {BITS} bit."
             if flipped else
             f"Thứ tự FND trung bình giữa GEAR và ARPEES không đổi khi bản tin ngắn lại từ {published} xuống {BITS} bit.")
    lines += [
        "", "## Cách đọc kết quả", "",
        f"{order} Kế hoạch đặt phép thử này ngoài bộ {result['family']} phép so của kết quả năm giao thức. Nếu thay nó vào "
        f"chỗ của phép so GEAR với ARPEES trong bộ đó thì p sau Holm là {p_text(result['p_holm'])}, còn với bản tin "
        f"{published} bit là {p_text(result['p_holm_large'])}.", "",
        "FND của ARPEES cần đọc cùng PDR. ARPEES có thể chọn một node mà gói tin đã đi qua, khi đó gói tin bị bỏ để tránh "
        "lặp vòng. Gói tin bị bỏ không tốn năng lượng ở các hop sau.",
        "", "## Giới hạn", "",
        f"- Bài báo ghi bản tin hỏi dài 200 bit và không ghi kích thước bản tin trả lời. Mức {BITS} bit là giả định của phép "
        "thử, không phải cấu hình của bài báo.",
        "- Chu kỳ chọn lại node chuyển tiếp được tinh chỉnh với bản tin 200 bit và không tinh chỉnh lại ở đây.",
        "- Phép thử chỉ có mạng mặc định và chỉ so FND. Các thiết lập và tiêu chí khác chưa được thử với bản tin này.",
        "", "## Tái lập", "", "```bash", ".venv/bin/python -m src.arpees_message_size", "```", "",
        "Lệnh này đọc `runs.csv` và `pairwise.csv` trong `results/sprint12_13/extended/`, nên phải có kết quả năm giao thức "
        "trước.", "",
        "- [Từng lượt chạy](runs.csv)", "- [Cấu hình, nguồn dữ liệu và mã băm](manifest.json)", ""]
    return "\n".join(lines)


def code_identity() -> dict:
    identity = extended_identity()
    path = Path(__file__).resolve()
    identity["files"][file_key(path)] = file_hash(path)
    return identity


def publish(rows: list[dict], base: dict, seeds, reference: Path, output: Path, identity: dict) -> dict:
    if code_identity() != identity:
        raise RuntimeError("Source files changed during the run")
    result = compare(rows, *load_reference(reference, identity["engine"], base, seeds))
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as stage_name:
        stage = Path(stage_name)
        write_results(stage / "runs.csv", rows)
        (stage / "README.md").write_text(report(result, seeds), encoding="utf-8", newline="\n")
        names = ("README.md", "runs.csv")
        manifest = dict(
            seeds=list(seeds), runs=len(rows), config=message_config(base, BITS), engine=identity["engine"]["arpees"], files=identity["files"],
            inputs={name: file_hash(reference / name) for name in ("runs.csv", "pairwise.csv")},
            comparisons={name: result[name] for name in ("gear_large", "gear_small", "small_large")},
            p_holm_if_replaced=result["p_holm"],
            packages={name: version(name) for name in ("simpy", "networkx", "numpy", "scipy", "pandas")},
            tables={name: file_hash(stage / name) for name in names})
        for name in names:
            (stage / name).replace(output / name)
        atomic_json(output / "manifest.json", manifest)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Repeat ARPEES in the default network with 64-bit messages.")
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--reference-dir", type=Path, default=REFERENCE)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    started = monotonic()
    identity = code_identity()
    base = load_config(CONFIG)
    load_reference(args.reference_dir, identity["engine"], base, SEEDS)
    cfg = message_config(base, BITS)
    jobs = [(cfg, seed, args.output_dir / ".checkpoints", identity["engine"]["arpees"]) for seed in SEEDS]
    with multiprocessing.Pool(min(args.workers, len(jobs))) as pool:
        rows = pool.map(_measure, jobs, chunksize=1)
    result = publish(rows, base, SEEDS, args.reference_dir, args.output_dir, identity)
    print(f"GEAR minus ARPEES: {result['gear_small']['mean_diff']:.1f} s; wrote {args.output_dir} "
          f"({monotonic() - started:.0f} s)")


if __name__ == "__main__":
    main()
