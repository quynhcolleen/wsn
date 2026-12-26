from __future__ import annotations

import argparse
import json
import multiprocessing
import os
from copy import deepcopy
from fractions import Fraction
from functools import partial
from importlib.metadata import version
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import pandas as pd

from .config import load_config, validate_config
from .extended import (
    CONFIG, PROTOCOL_NAMES, PROTOCOLS, Job, check_row, code_identity as extended_identity, file_key, measure, run_job,
    setting_configs,
)
from .extended_analysis import (
    CRITERIA, DISPLAY, SCENARIO_NAMES, SIGNIFICANCE, criteria_table, number, paired_test, pairwise,
)
from .metrics import DROP_REASONS
from .run import write_results
from .sprint6 import measure_network
from .sprint7_analysis import export, holm, interval, spatial_summary
from .sprint7_batch import ALPHAS, ROOT, SCENARIOS, SEEDS, atomic_json, digest, file_hash

OUTPUT = ROOT / "results/final"
CHECKPOINTS = OUTPUT / "extended/.checkpoints"
RUN_VERSION = 1
PDR_MARGIN = 0.01
AFTER_TESTED = {
    "partition_s": ("Lúc mạng bị chia cắt", "s", 1), "end_s": ("Lúc dừng", "s", 1),
    "delivered": ("Gói tin tới sink", "gói tin", 0),
}


def scenario_base(base: dict, scenario: str) -> dict:
    return {**deepcopy(base), **deepcopy(SCENARIOS[scenario])}


def cached(checkpoints: Path, parts: list, compute):
    key = digest(parts)
    path = checkpoints / f"{key}.json"
    if path.exists():
        try:
            entry = json.loads(path.read_bytes())
            if entry["key"] == key and digest([key, entry["data"]]) == entry["checksum"]:
                return entry["data"]
        except (ValueError, KeyError, TypeError):
            pass
    data = json.loads(json.dumps(compute(), allow_nan=False))
    atomic_json(path, dict(key=key, checksum=digest([key, data]), data=data))
    return data


def main_rows(job, base: dict, checkpoints: Path, engine: dict) -> list[dict]:
    scenario, seed = job
    rows = run_job(Job("default", seed), scenario_base(base, scenario), checkpoints, engine)
    if not rows:
        raise ValueError(f"{scenario} seed {seed}: no connected network")
    return [dict(row, scenario=scenario) for row in rows]


def follow(cfg: dict, seed: int) -> dict:
    row, net = measure_network(cfg, seed, stop_at="disconnected", protocol=PROTOCOLS[cfg["protocol"]]())
    metrics = net.metrics
    row = dict(row, drops_loss=metrics.drops["loss"], e_idle_j=metrics.energy_j.get("idle", 0.0))
    check_row(row)
    if not net.stopped or net.reachable_sensors():
        raise ValueError("The run ended while a sensor could still reach the sink")
    return dict(protocol=cfg["protocol"], seed=seed, fnd_s=metrics.fnd_s, partition_s=metrics.partition_s,
                hnd_s=metrics.hnd_s, end_s=net.now, deaths=metrics.deaths, generated=metrics.generated,
                delivered=metrics.delivered, pending=row["pending"],
                **{f"drops_{reason}": metrics.drops[reason] for reason in DROP_REASONS},
                e_total_j=metrics.total_energy_j)


def after_row(job, base: dict, checkpoints: Path, engine: dict) -> dict:
    protocol, seed = job
    cfg = setting_configs(base, "default")[protocol]
    return cached(checkpoints, ["after FND", RUN_VERSION, engine[protocol], cfg, seed], partial(follow, cfg, seed))


def sensors_at(cfg: dict, seed: int, cutoff: Fraction) -> list[dict]:
    row, net = measure_network(cfg, seed, cutoff=cutoff, protocol=PROTOCOLS[cfg["protocol"]]())
    return dict(delivered=row["delivered"], e_total_j=row["e_total_j"], sensors=[
        dict(seed=seed, protocol=cfg["protocol"], node=node.id, x=node.position[0], y=node.position[1],
             e0=cfg["e0_joule"], residual_j=node.e_res)
        for node in sorted(net.nodes.values(), key=lambda node: node.id) if node.id != net.sink_id])


def sensor_rows(job, base: dict, checkpoints: Path, engine: dict) -> list[dict]:
    protocol, seed, cutoff, window = job
    cfg = setting_configs(base, "default")[protocol]
    data = cached(checkpoints, ["sensors", RUN_VERSION, engine[protocol], cfg, seed, str(cutoff)],
                  partial(sensors_at, cfg, seed, cutoff))
    if (data["delivered"], data["e_total_j"]) != window:
        raise ValueError(f"{protocol} seed {seed}: sensor energies disagree with the common window")
    return data["sensors"]


def alpha_rows(seed: int, base: dict, checkpoints: Path, engine: dict) -> list[dict]:
    configs = setting_configs(base, "default")
    gear = configs.pop("gear_lite")
    levels = {}
    for alpha in ALPHAS:
        cfg = deepcopy(gear)
        cfg["gear_lite"]["alpha"] = alpha
        levels[alpha] = validate_config(cfg, "alpha sweep")
    runs = [(None, name, cfg) for name, cfg in configs.items()] + [
        (alpha, "gear_lite", cfg) for alpha, cfg in levels.items()]
    own = [measure(cfg, seed, None, checkpoints, engine[name]) for _, name, cfg in runs]
    cutoff = min(Fraction(row["fnd_numerator"], row["fnd_denominator"]) for row in own)
    rows = []
    for (alpha, name, cfg), lifetime in zip(runs, own):
        window = measure(cfg, seed, cutoff, checkpoints, engine[name])
        rows.append(dict(seed=seed, protocol=name, alpha=alpha, cutoff_s=float(cutoff),
                         lifetime_fnd_s=lifetime["fnd_s"],
                         **{key: window[key] for key in ("pdr", "delay_mean_s", "e_per_pkt_j", "hops_mean")}))
    return rows


def _call(args):
    function, job, shared = args
    try:
        return function(job, *shared)
    except Exception as exc:
        raise RuntimeError(f"{function.__name__} {job[:2] if isinstance(job, tuple) else job}: {exc}") from exc


def run_part(pool, title: str, function, jobs: list, shared: tuple) -> list:
    started, results = monotonic(), []
    for index, result in enumerate(pool.imap(_call, [(function, job, shared) for job in jobs], chunksize=1), 1):
        results.append(result)
        if index % 30 == 0 or index == len(jobs):
            print(f"{title}: {index}/{len(jobs)} jobs, {monotonic() - started:.0f} s", flush=True)
    return results


def run_all(pool, base: dict, scenarios, seeds, checkpoints: Path, engine: dict) -> dict[str, list[dict]]:
    shared = (base, checkpoints, engine)
    groups = run_part(pool, "main", main_rows, [(name, seed) for name in scenarios for seed in seeds], shared)
    measurements = [row for group in groups for row in group]
    after = run_part(pool, "after FND", after_row, [(name, seed) for name in PROTOCOLS for seed in seeds], shared)
    windows = [row for row in measurements if row["scenario"] == "default" and row["run_kind"] == "common_window"]
    lifetimes = {}
    for row in measurements:
        if row["scenario"] == "default" and row["run_kind"] == "lifetime":
            stamp = Fraction(row["fnd_numerator"], row["fnd_denominator"])
            lifetimes[row["seed"]] = min(stamp, lifetimes.get(row["seed"], stamp))
            if [r["fnd_s"] for r in after if (r["protocol"], r["seed"]) == (row["protocol"], row["seed"])] != [
                    row["fnd_s"]]:
                raise ValueError("The run past FND disagrees with the lifetime run")
    sensors = run_part(pool, "sensors", sensor_rows, [
        (row["protocol"], row["seed"], lifetimes[row["seed"]], (row["delivered"], row["e_total_j"]))
        for row in windows], shared)
    alpha = run_part(pool, "alpha", alpha_rows, list(seeds), shared)
    return dict(measurements=measurements, after_fnd=after, residual_energy=[row for part in sensors for row in part],
                alpha_runs=[row for part in alpha for row in part])


def own_pdr_table(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    own = frame[frame.run_kind == "lifetime"]
    for (scenario, protocol), group in own.groupby(["scenario", "protocol"], sort=False):
        n, mean, low, high = interval(group.pdr)
        lost = 100 * group[[f"drops_{reason}" for reason in (*DROP_REASONS, "loss")]].sum(axis=1) / group.generated
        rows.append(dict(scenario=scenario, protocol=protocol, n=n, pdr=mean, ci_low=low, ci_high=high,
                         dropped_pct=lost.mean(), no_route_pct=(100 * group.drops_no_route / group.generated).mean()))
    return pd.DataFrame(rows)


def after_tables(rows: list[dict], seeds) -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = pd.DataFrame(rows)
    means, pairs = [], []
    for metric in ("fnd_s", "partition_s", "hnd_s", "end_s", "generated", "delivered", "deaths"):
        values = frame.pivot(index="seed", columns="protocol", values=metric).reindex(
            index=list(seeds), columns=list(PROTOCOLS)).astype(float)
        if metric != "hnd_s" and values.isna().any().any():
            raise ValueError(f"Incomplete {metric} after FND")
        for protocol in PROTOCOLS:
            n, mean, low, high = interval(values[protocol])
            means.append(dict(metric=metric, protocol=protocol, n=n, mean=mean, ci_low=low, ci_high=high))
        if metric in AFTER_TESTED:
            for first, second in combinations(PROTOCOLS, 2):
                diff = (values[second] - values[first]).to_numpy()
                n, mean, low, high = interval(diff)
                pairs.append(dict(metric=metric, first=first, second=second, n=n, mean_diff=mean, ci_low=low,
                                  ci_high=high, **paired_test(diff)))
    table = pd.DataFrame(pairs)
    table["p_holm"] = float("nan")
    tested = table.p_raw.notna()
    if tested.any():
        table.loc[tested, "p_holm"] = holm(table.loc[tested, "p_raw"].astype(float))
    table["higher"] = table.second.where(table.mean_diff > 0, table["first"]).where(table.p_holm < SIGNIFICANCE, "")
    return pd.DataFrame(means), table


def alpha_table(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    others = frame[frame.protocol != "gear_lite"]
    threshold = others.groupby("protocol").pdr.mean().max() - PDR_MARGIN
    table = []
    for alpha, group in frame[frame.protocol == "gear_lite"].groupby("alpha"):
        row = dict(alpha=alpha, n=len(group), threshold=threshold)
        for metric in ("lifetime_fnd_s", "pdr", "delay_mean_s", "e_per_pkt_j"):
            _, row[metric], row[f"{metric}_lo"], row[f"{metric}_hi"] = interval(group[metric])
        table.append(dict(row, eligible=row["pdr"] >= threshold))
    table = pd.DataFrame(table)
    eligible = table[table.eligible].sort_values(["lifetime_fnd_s", "pdr", "alpha"], ascending=[False, False, True])
    table["selected"] = table.index == (eligible.index[0] if len(eligible) else None)
    return table


def p_text(value) -> str:
    return "chưa đủ cặp" if pd.isna(value) else "< 0,001" if value < 0.001 else number(value, 3)


def ci_text(row, scale: float, decimals: int) -> str:
    return "" if pd.isna(row.ci_low) else (
        f" ({number(scale * row.ci_low, decimals)} đến {number(scale * row.ci_high, decimals)})")


def own_pdr_text(row) -> str:
    return number(100 * row.pdr, 2) + ci_text(row, 100, 2)


def grid(first: str, header: list[str], rows: list[list[str]]) -> list[str]:
    return [f"| {first} | " + " | ".join(header) + " |", "| --- |" + " ---: |" * len(header),
            *("| " + " | ".join(row) + " |" for row in rows), ""]


def pair_lines(pairs: pd.DataFrame, groups: list[tuple[str, str]], column: str, better: str) -> list[str]:
    combos = list(combinations(PROTOCOLS, 2))
    rows = []
    for key, label in groups:
        part = pairs[pairs[column] == key].set_index(["first", "second"])
        rows.append([label, *(PROTOCOL_NAMES.get(part.loc[pair, better], "=") for pair in combos)])
    return grid("", [f"{PROTOCOL_NAMES[a]} và {PROTOCOL_NAMES[b]}" for a, b in combos], rows)


def report(tables: dict[str, pd.DataFrame], seeds) -> str:
    criteria, pairs, own = tables["criteria"], tables["pairwise"], tables["own_pdr"].set_index(["scenario", "protocol"])
    after, after_pairs, alpha = tables["after_summary"], tables["after_pairwise"], tables["alpha"]
    scenarios = list(dict.fromkeys(criteria.scenario))
    names = [PROTOCOL_NAMES[name] for name in PROTOCOLS]
    lines = [
        "# Kết quả chốt", "",
        f"Năm giao thức chạy trên {len(scenarios)} kịch bản, seed {seeds[0]}-{seeds[-1]}. AODV và ARPEES dùng cấu hình đã "
        "tinh chỉnh trong `configs/extended.yaml`, GEAR dùng α = 0,25. ARPEES ở đây chỉ gồm phần chọn node chuyển tiếp.", "",
        "FND đo trong lượt chạy riêng của từng giao thức. PDR, độ trễ và năng lượng mỗi gói tin đo trên cửa sổ chung, kết "
        "thúc tại FND sớm nhất của năm giao thức trên cùng seed. Số trong ngoặc là CI 95%, chưa tinh chỉnh cho nhiều phép "
        "so. Giá trị trung bình tốt nhất ở mỗi dòng được in đậm, dù chênh lệch có thể chưa có ý nghĩa thống kê.", "",
        "## FND và PDR đi kèm", "",
        "Mỗi ô ghi FND trung bình, rồi tới PDR trong lượt chạy riêng, tính tới FND của chính giao thức đó. ARPEES có thể "
        "chọn một node mà gói tin đã đi qua. Khi đó gói tin bị bỏ và không tốn năng lượng ở các hop sau, nên FND cao hơn "
        "chưa có nghĩa là mạng phân phát được nhiều gói tin hơn.", ""]
    cell = criteria.set_index(["scenario", "criterion", "protocol"])
    lines += grid("Kịch bản", names, [[SCENARIO_NAMES[name], *(
        f"{number(cell.loc[(name, 'fnd_s', p), 'mean'], 1)} s, {number(100 * own.loc[(name, p), 'pdr'], 2)}%"
        for p in PROTOCOLS)] for name in scenarios])
    lines += ["## Bốn tiêu chí", ""]
    for criterion, (title, unit, scale, decimals) in DISPLAY.items():
        rows = []
        for name in scenarios:
            cells = []
            for protocol in PROTOCOLS:
                row = cell.loc[(name, criterion, protocol)]
                text = number(scale * row["mean"], decimals)
                cells.append((f"**{text}**" if row["rank"] == 1 else text) + ci_text(row, scale, decimals))
            rows.append([SCENARIO_NAMES[name], *cells])
        lines += [f"### {title} ({unit})", "", *grid("Kịch bản", names, rows)]
        if criterion == "fnd_s":
            lines += ["PDR trong lượt chạy riêng, tính tới FND của chính giao thức đó (%):", "",
                      *grid("Kịch bản", names, [[SCENARIO_NAMES[name], *(
                          own_pdr_text(own.loc[(name, protocol)]) for protocol in PROTOCOLS)] for name in scenarios])]
    lines += [
        "## Kiểm định từng cặp", "",
        f"Có {len(pairs)} phép so: 10 cặp × {len(CRITERIA)} tiêu chí × {len(scenarios)} kịch bản, tinh chỉnh Holm trên cả "
        f"{len(pairs)} phép so. Có {int((pairs.better != '').sum())} phép so có p sau Holm dưới 0,05. Bảng ghi giao thức tốt "
        "hơn ở các phép so đó. Dấu = nghĩa là chưa đủ bằng chứng để nói hai giao thức khác nhau.", ""]
    for criterion, (title, *_) in DISPLAY.items():
        lines += [f"### Kiểm định {title if title.isupper() else title[0].lower() + title[1:]}", ""]
        if criterion == "fnd_s":
            lines += ["Kết quả về FND của ARPEES cần đọc cùng PDR trong lượt chạy riêng ở bảng trên.", ""]
        lines += [
                  *pair_lines(pairs[pairs.criterion == criterion], [(name, SCENARIO_NAMES[name]) for name in scenarios],
                              "scenario", "better")]
    summary = after.set_index(["metric", "protocol"])
    reached = {p: int(summary.loc[("hnd_s", p), "n"]) for p in PROTOCOLS}
    lines += [
        "## Sau FND", "",
        f"Mạng mặc định chạy tiếp trên {len(seeds)} seed tới khi không còn node sống nào có đường tới sink. Mạng bị chia cắt "
        "ở lần đầu có node sống không còn đường tới sink. Các giao thức dừng ở những thời điểm khác nhau, nên PDR sau FND "
        "không so được giữa các giao thức.", ""]
    rows = []
    for metric, label, decimals in (
            ("fnd_s", "FND (s)", 1), ("partition_s", "Lúc mạng bị chia cắt (s)", 1), ("end_s", "Lúc dừng (s)", 1),
            ("deaths", "Số node chết lúc dừng", 1), ("generated", "Gói tin tạo ra", 0),
            ("delivered", "Gói tin tới sink", 0)):
        rows.append([label, *(number(summary.loc[(metric, p), "mean"], decimals)
                              + ci_text(summary.loc[(metric, p)], 1, decimals) for p in PROTOCOLS)])
    rows.insert(1, ["PDR tới FND riêng (%)", *(own_pdr_text(own.loc[("default", p)]) for p in PROTOCOLS)])
    rows.append(["Số seed đạt HND", *(f"{reached[p]}/{len(seeds)}" for p in PROTOCOLS)])
    lines += grid("Đại lượng", names, rows)
    lines += [
        "HND là lúc một nửa số node chết. HND không được kiểm định, vì có lượt dừng trước khi tới mốc này. Bảng sau ghi giao "
        f"thức có giá trị cao hơn, với p sau Holm trên {len(after_pairs)} phép so dưới 0,05.", "",
        *pair_lines(after_pairs, [(metric, label) for metric, (label, *_) in AFTER_TESTED.items()], "metric", "higher")]
    lines += [
        "## Khảo sát α của GEAR", "",
        "FND đo trong lượt chạy riêng. PDR và độ trễ đo trên cửa sổ chung của 11 mức α và bốn giao thức còn lại. Một mức đạt "
        "ngưỡng nếu PDR trung bình không kém giao thức tốt nhất trong bốn giao thức còn lại quá 1 điểm phần trăm, tức từ "
        f"{number(100 * alpha.threshold.iloc[0], 2)}% trở lên.", "",
        *grid("α", ["FND (s)", "PDR (%)", "Độ trễ (ms)", "Đạt ngưỡng"], [[
            f"**{number(row.alpha, 1)}**" if row.selected else number(row.alpha, 1), number(row.lifetime_fnd_s, 1),
            number(100 * row.pdr, 2), number(1000 * row.delay_mean_s, 1), "có" if row.eligible else "không"]
            for row in alpha.itertuples()])]
    if alpha.selected.any():
        best = alpha[alpha.selected].iloc[0]
        lines += [f"Mức α = {number(best.alpha, 1)} có FND trung bình cao nhất trong các mức đạt ngưỡng. So sánh chính vẫn "
                  "dùng α = 0,25, vì mức này được chọn trên bộ seed tinh chỉnh.", ""]
    lines += [
        "## Các kết quả khác trong bộ này", "",
        "- [Phép thử độ nhạy trên 16 thiết lập](extended/README.md)",
        "- [ARPEES với bản tin 64 bit](arpees_64bit/README.md)",
        "- [Tắt phần xét pin của GEAR và so lại α](gear_checks/README.md)", "",
        "## Tái lập", "", "```bash", ".venv/bin/python -m src.final", "```", "",
        "- [Từng lượt chạy](measurements.csv)", "- [Bốn tiêu chí](criteria.csv)", "- [So sánh từng cặp](pairwise.csv)",
        "- [PDR trong lượt chạy riêng](own_pdr.csv)", "- [Từng lượt chạy sau FND](after_fnd.csv)",
        "- [Tổng hợp sau FND](after_summary.csv)", "- [So sánh từng cặp sau FND](after_pairwise.csv)",
        "- [Khảo sát α](alpha.csv)", "- [Từng lượt chạy khảo sát α](alpha_runs.csv)",
        "- [Pin còn lại của từng node](residual_energy.csv)", "- [Pin còn lại theo vị trí](spatial.csv)",
        "- [Cấu hình, nguồn dữ liệu và mã băm](manifest.json)", ""]
    return "\n".join(lines)


def analyze(runs: dict[str, list[dict]], scenarios, seeds, area) -> dict[str, pd.DataFrame]:
    frame = pd.DataFrame(runs["measurements"]).assign(family="main")
    after, after_pairs = after_tables(runs["after_fnd"], seeds)
    return dict(criteria=criteria_table(frame, scenarios, seeds, tuple(PROTOCOLS)),
                pairwise=pairwise(frame, scenarios, seeds, tuple(PROTOCOLS)), own_pdr=own_pdr_table(frame),
                after_summary=after, after_pairwise=after_pairs, alpha=alpha_table(runs["alpha_runs"]),
                spatial=spatial_summary(pd.DataFrame(runs["residual_energy"]), area))


def code_identity() -> dict:
    identity = extended_identity()
    path = Path(__file__).resolve()
    identity["files"][file_key(path)] = file_hash(path)
    return identity


def publish(runs: dict[str, list[dict]], base: dict, scenarios, seeds, output: Path, identity: dict) -> None:
    if code_identity() != identity:
        raise RuntimeError("Source files changed during the run")
    tables = analyze(runs, scenarios, seeds, base["area"])
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as stage_name:
        stage = Path(stage_name)
        for name, rows in runs.items():
            write_results(stage / f"{name}.csv", rows)
        for name, table in tables.items():
            export(stage / f"{name}.csv", table)
        (stage / "README.md").write_text(report(tables, seeds), encoding="utf-8", newline="\n")
        names = sorted(path.name for path in stage.iterdir())
        manifest = dict(
            seeds=list(seeds), scenarios={name: SCENARIOS[name] for name in scenarios}, base=base, alphas=list(ALPHAS),
            **identity, packages={name: version(name) for name in ("simpy", "networkx", "numpy", "scipy", "pandas")},
            tables={name: file_hash(stage / name) for name in names})
        for name in names:
            (stage / name).replace(output / name)
        atomic_json(output / "manifest.json", manifest)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the final five-protocol comparison and write its tables.")
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--checkpoints", type=Path, default=CHECKPOINTS)
    parser.add_argument("--trial", action="store_true", help="Run only the first seed and publish nothing")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    started = monotonic()
    identity, base = code_identity(), load_config(CONFIG)
    seeds, scenarios = SEEDS[:1] if args.trial else SEEDS, list(SCENARIOS)
    with multiprocessing.Pool(args.workers) as pool:
        runs = run_all(pool, base, scenarios, seeds, args.checkpoints, identity["engine"])
    if not args.trial:
        publish(runs, base, scenarios, seeds, args.output_dir, identity)
    print(f"{len(runs['measurements'])} main runs in {monotonic() - started:.0f} s")


if __name__ == "__main__":
    main()
