from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import platform
from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction
from importlib.metadata import version
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, perf_counter

import pandas as pd
from numpy.random import SeedSequence

from .config import load_config, validate_config
from .extended_analysis import CRITERIA, DISPLAY, SIGNIFICANCE, criteria_table, number, pairwise
from .metrics import DROP_REASONS
from .network import build
from .protocols.aodv import AODV
from .protocols.arpees import Arpees
from .protocols.gear_lite import GearLite
from .protocols.mte import MTE
from .protocols.shortest_hop import ShortestHop
from .run import write_results
from .sprint6 import measure_network
from .sprint7_analysis import export, holm
from .sprint7_batch import ROOT, SEEDS, atomic_json, digest, file_hash

CONFIG = ROOT / "configs/extended.yaml"
OUTPUT = ROOT / "results/sprint12_13/extended"
PROTOCOLS = {"shortest_hop": ShortestHop, "mte": MTE, "aodv": AODV, "gear_lite": GearLite, "arpees": Arpees}
PROTOCOL_NAMES = {
    "shortest_hop": "Shortest-hop", "mte": "MTE", "aodv": "AODV", "gear_lite": "GEAR", "arpees": "ARPEES",
}
CORE = ("config", "metrics", "network", "radio", "run", "timing", "sprint6", "protocols/__init__", "protocols/base")
ALPHA = 0.25
REFERENCE = "default"
SETTINGS = {
    "default": ({}, "Mạng mặc định"),
    "nodes50_outside": ({"n_nodes": 50, "sink": [110, 50]}, "50 node, sink ở (110, 50)"),
    "nodes200_outside": ({"n_nodes": 200, "sink": [110, 50]}, "200 node, sink ở (110, 50)"),
    "radius20": ({"radius_m": 20}, "Tầm phát 20 m"),
    "radius35": ({"radius_m": 35}, "Tầm phát 35 m"),
    "radius50": ({"radius_m": 50}, "Tầm phát 50 m"),
    "low_e_elec": ({"radio": {"e_elec": 5e-9}}, "`e_elec` giảm 10 lần"),
    "staggered": ({"model": {"staggered_sources": True}}, "Gửi lệch nhau"),
    "loss5": ({"model": {"loss_rate": 0.05}}, "Mất gói tin 5%"),
    "loss10": ({"model": {"loss_rate": 0.1}}, "Mất gói tin 10%"),
    "loss20": ({"model": {"loss_rate": 0.2}}, "Mất gói tin 20%"),
    "overhearing": ({"model": {"overhearing": True}}, "Overhearing"),
    "idle10": ({"model": {"idle_power_w": 10e-6}}, "Radio rỗi 10 µW"),
    "idle50": ({"model": {"idle_power_w": 50e-6}}, "Radio rỗi 50 µW"),
    "idle100": ({"model": {"idle_power_w": 100e-6}}, "Radio rỗi 100 µW"),
    "topology_updates": ({"model": {"topology_updates": True}}, "Phí thu thập thông tin"),
}
OMITTED = ("config_json", "aodv_discoveries_by_source_json", "sink_pos", "T", "e0", "alpha", "hello_every_rounds",
           "energy_threshold", "penalty", "ttl", "hnd_round", "fnd_round")


ROW_VERSION = 1


@dataclass(frozen=True)
class Job:
    setting: str
    seed: int


def file_key(path, root=ROOT) -> str:
    return path.relative_to(root).as_posix()


def setting_config(base: dict, setting: str) -> dict:
    if "relay_frames" not in base.get("arpees", {}):
        raise ValueError("The scenario needs arpees.relay_frames; run src.arpees_tuning to choose it")
    cfg = deepcopy(base)
    for key, value in SETTINGS[setting][0].items():
        cfg[key] = {**cfg.get(key, {}), **value} if isinstance(value, dict) else value
    cfg["gear_lite"]["alpha"] = ALPHA
    return validate_config(cfg, setting)


def setting_configs(base: dict, setting: str) -> dict[str, dict]:
    shared = setting_config(base, setting)
    return {name: validate_config(
        {**{key: deepcopy(value) for key, value in shared.items() if key not in PROTOCOLS or key == name},
         "protocol": name}, setting) for name in PROTOCOLS}


def fingerprint(protocol: str) -> str:
    module = PROTOCOLS[protocol].__module__.rsplit(".", 1)[-1]
    files = [ROOT / "src" / f"{name}.py" for name in (*CORE, f"protocols/{module}")]
    return digest([{path.name: file_hash(path) for path in files}, platform.python_version(),
                   {name: version(name) for name in ("simpy", "networkx", "numpy")}])


def code_identity() -> dict:
    paths = {*(ROOT / "src" / f"{name}.py" for name in CORE), *(ROOT / "src/protocols").glob("*.py"),
             Path(__file__).resolve(), ROOT / "src/extended_analysis.py", ROOT / "src/sprint7_analysis.py",
             ROOT / "src/sprint7_batch.py", CONFIG}
    return dict(engine={name: fingerprint(name) for name in PROTOCOLS},
                files={file_key(path): file_hash(path) for path in sorted(paths)})


def check_row(row: dict) -> None:
    lost = sum(row[f"drops_{reason}"] for reason in (*DROP_REASONS, "loss"))
    if row["pending"] < 0 or row["generated"] != row["delivered"] + row["pending"] + lost:
        raise ValueError("Packet-count mismatch")
    parts = row["e_data_j"] + row["e_ctrl_j"] + row["e_idle_j"]
    if abs(row["e_total_j"] - parts) > 1e-12 or abs(row["energy_balance_error_j"]) > 1e-9:
        raise ValueError("Energy-ledger mismatch")


def measure(cfg: dict, seed: int, cutoff: Fraction | None, checkpoints: Path, source: str) -> dict:
    key = digest([source, ROW_VERSION, cfg, seed, str(cutoff), OMITTED])
    path = checkpoints / f"{key}.json"
    if path.exists():
        try:
            entry = json.loads(path.read_bytes())
            if entry["key"] == key and digest([key, entry["row"]]) == entry["checksum"]:
                return entry["row"]
        except (ValueError, KeyError, TypeError):
            pass
    row, net = measure_network(cfg, seed, cutoff=cutoff, protocol=PROTOCOLS[cfg["protocol"]]())
    metrics, fnd = net.metrics, net.metrics.fnd_time
    row = {name: value for name, value in row.items() if name not in OMITTED and name != "run_id"}
    row.update(drops_loss=metrics.drops["loss"], e_idle_j=metrics.energy_j.get("idle", 0.0),
               data_tx_bits=metrics.data_tx_bits, control_tx_bits=metrics.control_tx_bits,
               fnd_numerator=fnd.numerator if fnd is not None else None,
               fnd_denominator=fnd.denominator if fnd is not None else None,
               topology=digest([(n.id, n.position, n.neighbors) for n in net.nodes.values()]))
    check_row(row)
    atomic_json(path, dict(key=key, checksum=digest([key, row]), row=row))
    return row


def run_job(job: Job, base: dict, checkpoints: Path, engine: dict[str, str]) -> list[dict]:
    configs = setting_configs(base, job.setting)
    try:
        build(configs["mte"], SeedSequence(job.seed))
    except RuntimeError:
        return []
    own = {name: measure(cfg, job.seed, None, checkpoints, engine[name]) for name, cfg in configs.items()}
    deaths = {name: Fraction(row["fnd_numerator"], row["fnd_denominator"]) for name, row in own.items()}
    cutoff = min(deaths.values())
    rows = []
    for name, cfg in configs.items():
        window = measure(cfg, job.seed, cutoff, checkpoints, engine[name])
        if (deaths[name] == cutoff) != (window["fnd_s"] is not None):
            raise ValueError("Incorrect FND observation at the shared cutoff")
        if deaths[name] == cutoff and window != own[name]:
            raise ValueError("Replay disagrees with the lifetime run")
        for kind, stamp, row in (("lifetime", deaths[name], own[name]), ("common_window", cutoff, window)):
            rows.append(dict(scenario=job.setting, run_kind=kind, cutoff_s=float(stamp), **row))
    if len({row["topology"] for row in rows}) != 1:
        raise ValueError("Unpaired topology")
    return rows


def _run_job(args) -> tuple[Job, list[dict], float]:
    job, base, checkpoints, engine = args
    started = perf_counter()
    try:
        return job, run_job(job, base, checkpoints, engine), perf_counter() - started
    except Exception as exc:
        raise RuntimeError(f"{job.setting} seed {job.seed}: {exc}") from exc


def run_all(settings, seeds, base: dict, checkpoints: Path, workers: int, engine: dict[str, str]):
    first = ("nodes200_outside", "low_e_elec", "radius50")
    ordered = sorted(settings, key=lambda name: (name not in first, list(SETTINGS).index(name)))
    jobs = [Job(name, seed) for name in ordered for seed in seeds]
    rows, skipped, seconds = [], [], dict.fromkeys(settings, 0.0)
    started = monotonic()
    with multiprocessing.Pool(min(workers, len(jobs))) as pool:
        tasks = [(job, base, checkpoints, engine) for job in jobs]
        for index, (job, result, elapsed) in enumerate(pool.imap_unordered(_run_job, tasks, chunksize=1), 1):
            rows += result
            seconds[job.setting] += elapsed
            if not result:
                skipped.append(dict(scenario=job.setting, seed=job.seed))
            if index % 20 == 0 or index == len(jobs):
                print(f"{index}/{len(jobs)} jobs, {monotonic() - started:.0f} s", flush=True)
    settings_order, protocol_order = list(SETTINGS), list(PROTOCOLS)
    rows.sort(key=lambda r: (settings_order.index(r["scenario"]), r["seed"], protocol_order.index(r["protocol"]),
                             r["run_kind"] != "lifetime"))
    skipped.sort(key=lambda r: (settings_order.index(r["scenario"]), r["seed"]))
    return rows, skipped, seconds


def analysis_tables(rows: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = pd.DataFrame(rows).assign(family="main")
    means, pairs = [], []
    for name in dict.fromkeys(frame.scenario):
        seeds = sorted(frame[frame.scenario == name].seed.unique())
        means.append(criteria_table(frame, [name], seeds, tuple(PROTOCOLS)))
        pairs.append(pairwise(frame, [name], seeds, tuple(PROTOCOLS)))
    pairs = pd.concat(pairs, ignore_index=True)
    tested = pairs.p_raw.notna()
    pairs["p_holm"] = float("nan")
    if tested.any():
        pairs.loc[tested, "p_holm"] = holm(pairs.loc[tested, "p_raw"])
    larger = pairs.criterion.map(lambda criterion: CRITERIA[criterion][1])
    favored = pairs.second.where((pairs.mean_diff > 0) == larger, pairs["first"]).where(pairs.mean_diff != 0, "")
    pairs["favored"] = favored
    pairs["better"] = favored.where(pairs.p_holm < SIGNIFICANCE, "")
    return pd.concat(means, ignore_index=True), pairs


def rank_changes(means: pd.DataFrame, pairs: pd.DataFrame) -> pd.DataFrame:
    ranks = means.set_index(["scenario", "criterion", "protocol"])["rank"]
    verdicts = pairs.set_index(["scenario", "criterion", "first", "second"])
    table = []
    for scenario in dict.fromkeys(means.scenario):
        for criterion in CRITERIA:
            clear, small = [], []
            for pair in combinations(PROTOCOLS, 2):
                now, before = (verdicts.loc[(name, criterion, *pair)] for name in (scenario, REFERENCE))
                if now.favored == before.favored:
                    continue
                both = now.better and before.better
                loser = pair[0] if now.favored == pair[1] else pair[1]
                (clear if both else small).append(f"{now.favored}>{loser}" if now.favored else "=".join(pair))
            row = {name: int(ranks[scenario, criterion, name]) for name in PROTOCOLS}
            table.append(dict(
                scenario=scenario, criterion=criterion, **{f"rank_{name}": rank for name, rank in row.items()},
                changed=any(rank != ranks[REFERENCE, criterion, name] for name, rank in row.items()),
                clear_reversals=" ".join(clear), small_reversals=" ".join(small)))
    return pd.DataFrame(table)


def reversal_text(names: str) -> str:
    def one(name):
        for symbol, word in ((">", " hơn "), ("=", " bằng ")):
            if symbol in name:
                return word.join(PROTOCOL_NAMES[part] for part in name.split(symbol))
    return ", ".join(map(one, names.split()))


def join(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " và " + parts[-1]


def delivery_note(rows: list[dict]) -> str:
    own = pd.DataFrame([row for row in rows if row["run_kind"] == "lifetime"])
    mean = own.groupby(["scenario", "protocol"], sort=False)[["fnd_s", "pdr"]].mean()
    ahead = [name for name in dict.fromkeys(own.scenario)
             if mean.loc[(name, "arpees"), "fnd_s"] > mean.loc[(name, "gear_lite"), "fnd_s"]]
    if not ahead:
        return ""
    values = [f"{number(100 * mean.loc[(name, 'arpees'), 'pdr'], 2)}% so với "
              f"{number(100 * mean.loc[(name, 'gear_lite'), 'pdr'], 2)}% của GEAR ({SETTINGS[name][1]})" for name in ahead]
    return ("- FND của ARPEES cần đọc cùng PDR trong lượt chạy riêng, tính tới FND của chính nó. Ở các thiết lập mà ARPEES "
            f"có FND trung bình cao hơn GEAR, PDR này là {join(values)}. ARPEES có thể chọn một node mà gói tin đã đi qua, "
            "khi đó gói tin bị bỏ để tránh lặp vòng và được ghi là `no_route`. Gói tin bị bỏ không tốn năng lượng ở các "
            "hop sau, nên FND cao hơn chưa có nghĩa là mạng phân phát được nhiều gói tin hơn. PDR trên cửa sổ chung ở bảng "
            "trên không cho thấy hết phần này, vì cửa sổ đó kết thúc sớm hơn.")


def report(means: pd.DataFrame, pairs: pd.DataFrame, changes: pd.DataFrame, skipped: list[dict], seeds,
           note: str = "") -> str:
    names = list(dict.fromkeys(means.scenario))
    label = {name: SETTINGS[name][1] for name in names}
    cell = means.set_index(["scenario", "criterion", "protocol"])
    change = changes.set_index(["scenario", "criterion"])
    pair = pairs.set_index(["scenario", "criterion", "first", "second"])
    lines = [
        "# Phép thử độ nhạy của mô hình", "",
        f"Năm giao thức chạy trên {len(names)} thiết lập, seed {seeds[0]}-{seeds[-1]}. Mỗi thiết lập chỉ đổi một "
        "yếu tố so với mạng mặc định, trừ hai tổ hợp khó đổi cả số node và vị trí sink. AODV dùng cấu hình đã tinh chỉnh trong `configs/extended.yaml`, GEAR dùng α = 0,25.", "",
        "FND đo trong lượt chạy riêng của từng giao thức. PDR, độ trễ và năng lượng mỗi gói tin đo trên cửa sổ chung, "
        "kết thúc tại FND sớm nhất của năm giao thức trên cùng seed. Các so sánh đều theo cặp trên cùng seed, tinh "
        f"chỉnh Holm trên cả {len(pairs)} phép so.", ""]
    lines += ["ARPEES ở đây chỉ gồm phần chọn node chuyển tiếp. Phần lập cụm theo sự kiện không áp dụng cho mạng gửi "
              "định kỳ. ARPEES dùng chu kỳ chọn lại đã tinh chỉnh trong `configs/extended.yaml`.", ""]
    lines += ["## GEAR so với giao thức cơ sở tốt nhất về FND", "",
              "Giao thức cơ sở được chọn là giao thức có FND trung bình cao nhất trong các giao thức còn lại.", "",
              "| Thiết lập | GEAR (s) | Giao thức cơ sở (s) | Chênh lệch (s) | CI 95% (s) | p sau Holm |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    baselines = [name for name in PROTOCOLS if name != "gear_lite"]
    lost, unclear = [], []
    for name in names:
        best = max(baselines, key=lambda p: cell.loc[(name, "fnd_s", p), "mean"])
        if (name, "fnd_s", best, "gear_lite") in pair.index:
            test = pair.loc[(name, "fnd_s", best, "gear_lite")]
            difference, low, high = test.mean_diff, test.ci_low, test.ci_high
        else:
            test = pair.loc[(name, "fnd_s", "gear_lite", best)]
            difference, low, high = -test.mean_diff, -test.ci_high, -test.ci_low
        p_value = "< 0,001" if test.p_holm < 0.001 else number(test.p_holm, 3)
        lines.append(
            f"| {label[name]} | {number(cell.loc[(name, 'fnd_s', 'gear_lite'), 'mean'], 1)} "
            f"| {number(cell.loc[(name, 'fnd_s', best), 'mean'], 1)} ({PROTOCOL_NAMES[best]}) "
            f"| {number(difference, 1, signed=True)} | {number(low, 1)} đến {number(high, 1)} "
            f"| {p_value} |")
        if not test.p_holm < SIGNIFICANCE:
            unclear.append(label[name])
        elif difference < 0:
            lost.append(label[name])
    won = len(names) - len(lost) - len(unclear)
    lines += ["", f"GEAR có FND cao hơn giao thức cơ sở tốt nhất, có ý nghĩa thống kê, ở {won}/{len(names)} thiết lập."]
    if lost:
        lines.append(f"GEAR có FND thấp hơn, có ý nghĩa thống kê, ở: {join(lost)}.")
    if unclear:
        lines.append(f"Chênh lệch chưa có ý nghĩa thống kê ở: {join(unclear)}.")
    lines += ["", "CI 95% trong bảng tính riêng cho từng cặp, chưa tinh chỉnh cho nhiều phép so. Kết luận dựa vào cột "
              "p sau Holm."]
    lines += ["", "## Giá trị và thứ hạng", "",
              "Số trong ngoặc là thứ hạng theo trung bình, hạng 1 là tốt nhất. Cột cuối so với mạng mặc định. "
              "Một cặp giao thức chỉ được coi là đảo hạng rõ khi chênh lệch có ý nghĩa thống kê ở cả hai thiết lập. "
              "Các trường hợp còn lại được ghi là đảo chưa rõ, kể cả khi chênh lệch có ý nghĩa thống kê ở một trong hai "
              "thiết lập."]
    for criterion in CRITERIA:
        title, unit, scale, decimals = DISPLAY[criterion]
        lines += ["", f"### {title} ({unit})", "",
                  "| Thiết lập | " + " | ".join(PROTOCOL_NAMES.values()) + " | Đổi thứ hạng so với mặc định |",
                  "| --- |" + " ---: |" * len(PROTOCOLS) + " --- |"]
        for name in names:
            values = [cell.loc[(name, criterion, p)] for p in PROTOCOLS]
            notes = []
            if change.loc[(name, criterion), "clear_reversals"]:
                notes.append("**đảo rõ:** " + reversal_text(change.loc[(name, criterion), "clear_reversals"]))
            if change.loc[(name, criterion), "small_reversals"]:
                notes.append("đảo chưa rõ: " + reversal_text(change.loc[(name, criterion), "small_reversals"]))
            text = "mốc so sánh" if name == REFERENCE else "; ".join(notes) or "không"
            lines.append(f"| {label[name]} | " + " | ".join(
                f"{number(scale * v['mean'], decimals)} ({int(v['rank'])})" for v in values) + f" | {text} |")
    lines += ["", "## Quy ước của các tùy chọn", "",
              "- **Gửi lệch nhau:** mỗi node có một độ lệch cố định trong một chu kỳ, năm giao thức trên cùng seed dùng "
              "chung. HELLO của GEAR vẫn gửi ở đầu vòng.",
              "- **Mất gói tin:** gói tin dữ liệu và RREP được gửi tối đa 4 lần. Lần nào cũng trừ pin ở cả hai đầu và chờ "
              "ACK. ACK dài 88 bit, tính vào năng lượng điều khiển và được giả định là không bao giờ mất. Bản tin "
              "broadcast (HELLO, RREQ) mất riêng ở từng node nhận và không được gửi lại, nên AODV có thể không tìm thấy "
              "tuyến dù mạng vẫn liên thông. Khi đó gói tin bị bỏ ngay, trong khi RFC 3561 cho phép phát lại RREQ. Nếu "
              "RREP mất cả 4 lần thì node nguồn tìm tuyến lại. Với ARPEES, bản tin hỏi có thể mất ở từng node kề, còn bản "
              "tin trả lời được gửi tối đa 4 lần. Node hỏi chỉ chọn trong các node trả lời được.",
              "- **Overhearing:** mọi node kề còn sống của node gửi đều trả năng lượng thu cho mỗi lần unicast.",
              "- **Radio rỗi:** đây là công suất trung bình khi radio có lịch ngủ. Mức rỗi thật của radio luôn bật cao hơn "
              "nhiều. Năng lượng được trừ vào cuối mỗi vòng trọn vẹn, vòng bị cắt ngang không bị trừ.",
              "- **Phí thu thập thông tin:** Shortest-hop và MTE trả một lượt broadcast 192 bit qua mọi node, lúc đầu và "
              "sau mỗi node chết. Các lượt chạy ở đây dừng tại FND nên chỉ có lượt lúc đầu, vì vậy tác động rất nhỏ.",
              "- **Tuyến AODV:** code lưu cả tuyến theo node nguồn, nên mỗi lần dùng sẽ gia hạn cho cả tuyến.",
              "- Lần truyền đang diễn ra vẫn hoàn tất dù node gửi chết giữa chừng.",
              "", "## Giới hạn", "",
              "- Các tùy chọn của mô hình được bật riêng lẻ, nên chưa biết chúng kết hợp với nhau ra sao.",
              "- Ở tầm phát khác 25 m, seed nào phải tạo lại mạng để liên thông thì có thể có vị trí node khác với mạng "
              "mặc định. Năm giao thức trong cùng thiết lập vẫn dùng chung một mạng.",
              "- α của GEAR, cấu hình AODV và chu kỳ chọn lại của ARPEES được chọn ở mạng mặc định, không tinh chỉnh lại "
              "cho từng thiết lập.",
              "- Bản tin hỏi và trả lời của ARPEES dài 200 bit, còn HELLO của GEAR dài 64 bit. Phép thử ARPEES với bản tin "
              "64 bit ở mạng mặc định nằm trong [thư mục riêng](../arpees_64bit/README.md)."]
    if note:
        lines.append(note)
    if skipped:
        by_setting = {name: [str(row["seed"]) for row in skipped if row["scenario"] == name]
                      for name in dict.fromkeys(row["scenario"] for row in skipped)}
        for name, missing in by_setting.items():
            lines.append(f"- {SETTINGS[name][1]}: seed {join(missing)} không tạo được mạng liên thông sau 100 lần thử, "
                         f"nên thiết lập này còn {len(seeds) - len(missing)} seed.")
    else:
        lines.append("- Mọi seed đều tạo được mạng liên thông, kể cả ở tầm phát 20 m.")
    lines += ["", "## Tái lập", "", "```bash", ".venv/bin/python -m src.extended", "```", "",
              "- [Từng lượt chạy](runs.csv)", "- [Trung bình, CI 95% và thứ hạng](criteria.csv)",
              "- [So sánh từng cặp](pairwise.csv)", "- [Thay đổi thứ hạng](rank_changes.csv)",
              "- [Cấu hình, nguồn dữ liệu và mã băm](manifest.json)", ""]
    return "\n".join(lines)


def publish(rows: list[dict], skipped: list[dict], base: dict, seeds, output: Path, identity: dict) -> None:
    if code_identity() != identity:
        raise RuntimeError("Source files changed during the run")
    means, pairs = analysis_tables(rows)
    changes = rank_changes(means, pairs)
    rounded = pairs.drop(columns="favored").assign(**{
        name: pairs[name].map(lambda p: p if pd.isna(p) else float(f"{p:.12g}"))
        for name in ("p_raw", "wilcoxon_sensitivity_p", "p_holm")})
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as stage_name:
        stage = Path(stage_name)
        write_results(stage / "runs.csv", rows)
        export(stage / "criteria.csv", means)
        export(stage / "pairwise.csv", rounded)
        export(stage / "rank_changes.csv", changes)
        (stage / "README.md").write_text(report(means, pairs, changes, skipped, seeds, delivery_note(rows)),
                                         encoding="utf-8", newline="\n")
        names = sorted(path.name for path in stage.iterdir())
        settings = list(dict.fromkeys(row["scenario"] for row in rows))
        manifest = dict(
            seeds=list(seeds), skipped=skipped, runs=len(rows),
            configs={name: setting_config(base, name) for name in settings}, **identity,
            packages={name: version(name) for name in ("simpy", "networkx", "numpy", "scipy", "pandas")},
            tables={name: file_hash(stage / name) for name in names})
        for name in names:
            (stage / name).replace(output / name)
        atomic_json(output / "manifest.json", manifest)
    print(f"Wrote {len(rows)} runs to {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Repeat the main comparison under harder settings.")
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--trial", action="store_true",
                        help="Run only the first seed, estimate the full run, and publish nothing")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    identity = code_identity()
    base = load_config(CONFIG)
    setting_config(base, REFERENCE)
    seeds = SEEDS[:1] if args.trial else SEEDS
    rows, skipped, seconds = run_all(list(SETTINGS), seeds, base, args.output_dir / ".checkpoints", args.workers,
                                     identity["engine"])
    if not args.trial:
        publish(rows, skipped, base, seeds, args.output_dir, identity)
        return
    for name, elapsed in seconds.items():
        fnd = {r["protocol"]: r["fnd_s"] for r in rows if r["scenario"] == name and r["run_kind"] == "lifetime"}
        print(f"{name:17} {elapsed:6.1f} s  FND " + "  ".join(f"{p}={v:.1f}" for p, v in fnd.items()))
    print(f"Estimated full run: {sum(seconds.values()) * len(SEEDS) / args.workers / 60:.0f} min")


if __name__ == "__main__":
    main()
