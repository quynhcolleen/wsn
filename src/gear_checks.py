"""Check GEAR by changing its configuration only.

The first part switches off the two battery-aware mechanisms: alpha = 1 removes the
battery term from the cost and theta = 0 removes the energy threshold. The second
part compares alpha = 0.1 with 0.25 on seeds that played no role in choosing 0.1.
"""

from __future__ import annotations

import argparse
import csv
import multiprocessing
import os
from copy import deepcopy
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import numpy as np
import pandas as pd
from scipy import stats

from .config import load_config
from .extended_analysis import CRITERIA, DISPLAY, SCENARIO_NAMES, SIGNIFICANCE, number, paired_test
from .metrics import DROP_REASONS
from .report_data import ABLATION, check_against_published
from .run import write_results
from .sprint7_analysis import export, holm, interval, read_measurements
from .sprint7_batch import (
    ROOT, SCENARIOS, SEEDS, Group, atomic_json, checkpoint, death_time, digest, engine_identity,
    file_hash, scenario_configs,
)

SOURCE = ROOT / "results/sprint7"
DEFAULT_ABLATION = ROOT / "results/report/ablation.csv"
OUTPUT = ROOT / "results/sprint12_13/gear_checks"
# All 120 stored default-scenario lifetimes were re-simulated and matched on 2026-12-25.
# Sprint 7 only covers theta = 0.2, so the digest protects the theta = 0 rows.
DEFAULT_DIGEST = "f9220bcbcb628d76b05f17200b0e8d7724f9166d6d24a36e489e93e64521d923"
NEW_SCENARIOS = ("nodes50", "nodes200", "outside")
ALPHA_SEEDS = tuple(range(200, 230))
ALPHA_LEVELS = (0.1, 0.25)

OFF, COST, THRESHOLD, FULL = (1.0, 0.0), (0.25, 0.0), (1.0, 0.2), (0.25, 0.2)
MTE = "mte"
# Contrast: (first, second); the difference is second minus first.
CONTRASTS = {
    "full_minus_off": (OFF, FULL),
    "cost_minus_off": (OFF, COST),
    "threshold_minus_off": (OFF, THRESHOLD),
    "full_minus_threshold": (THRESHOLD, FULL),
    "full_minus_cost": (COST, FULL),
    "off_minus_mte": (MTE, OFF),
}
CONTRAST_NAMES = {
    "full_minus_off": "Bật cả hai so với tắt cả hai",
    "cost_minus_off": "Chỉ bật pin trong chi phí so với tắt cả hai",
    "threshold_minus_off": "Chỉ bật ngưỡng pin so với tắt cả hai",
    "full_minus_threshold": "Bật cả hai so với chỉ bật ngưỡng pin",
    "full_minus_cost": "Bật cả hai so với chỉ bật pin trong chi phí",
    "off_minus_mte": "GEAR tắt cả hai so với MTE",
}


@dataclass(frozen=True)
class Job:
    """One seed of one scenario; a paired job also replays the shared window."""

    scenario: str
    seed: int
    settings: tuple[tuple[float, float], ...]
    paired: bool


def gear_config(base: dict, scenario: str, alpha: float, theta: float) -> dict:
    cfg = deepcopy(scenario_configs(base, SCENARIOS[scenario])["gear_lite"])
    cfg["gear_lite"].update(alpha=alpha, energy_threshold=theta)
    return cfg


def check_row(row: dict) -> None:
    lost = sum(row[f"drops_{reason}"] for reason in DROP_REASONS)
    if row["pending"] < 0 or row["generated"] != row["delivered"] + row["pending"] + lost:
        raise ValueError("Packet-count mismatch")
    if row["e_total_j"] != row["e_data_j"] + row["e_ctrl_j"] or abs(row["energy_balance_error_j"]) > 1e-9:
        raise ValueError("Energy-ledger mismatch")


def run_job(job: Job, base: dict, cache: Path, source: str) -> list[dict]:
    """Run every setting to its own FND, then replay paired ones to the earlier FND."""
    group = Group(job.scenario, job.seed, {}, cache, source)
    configs = {setting: gear_config(base, job.scenario, *setting) for setting in job.settings}
    own = {setting: checkpoint(group, cfg) for setting, cfg in configs.items()}
    samples = [(setting, "lifetime", death_time(record), record) for setting, record in own.items()]
    if job.paired:
        cutoff = min(stamp for _, _, stamp, _ in samples)
        samples += [(setting, "common_window", cutoff, checkpoint(group, cfg, cutoff))
                    for setting, cfg in configs.items()]
    rows = []
    for (alpha, theta), kind, stamp, record in samples:
        row = {key: value for key, value in record["row"].items() if not key.startswith("aodv_")}
        check_row(row)
        full = own[alpha, theta]["row"]
        if kind == "common_window":
            dies = death_time(own[alpha, theta]) == stamp
            if dies != (row["fnd_s"] is not None):
                raise ValueError("Incorrect FND observation at the shared cutoff")
            if dies and any(row[key] != full[key] for key in
                            ("fnd_s", "generated", "delivered", "pending", "e_total_j")):
                raise ValueError("Replay disagrees with the lifetime run")
        row.update(scenario=job.scenario, theta=theta, run_kind=kind, cutoff_s=float(stamp),
                   run_id=digest([source, row["run_id"], job.scenario, kind, str(stamp)]))
        rows.append(row)
    if len({row["topology"] for row in rows}) != 1:
        raise ValueError("Unpaired topology")
    return rows


def _run_job(args) -> tuple[Job, list[dict]]:
    job, base, cache, source = args
    try:
        return job, run_job(job, base, cache, source)
    except Exception as exc:
        raise RuntimeError(f"{job.scenario} seed {job.seed}: {exc}") from exc


def plan_jobs(ablation_seeds, alpha_seeds) -> list[Job]:
    # The paired jobs and the largest networks run longest, so they start first.
    jobs = [Job("default", seed, tuple((alpha, 0.2) for alpha in ALPHA_LEVELS), True) for seed in alpha_seeds]
    for scenario in ("nodes200", "outside", "nodes50"):
        jobs += [Job(scenario, seed, (setting,), False) for seed in ablation_seeds for setting in ABLATION]
    return jobs


def run_all(jobs: list[Job], base: dict, cache: Path, workers: int) -> tuple[list[dict], list[dict]]:
    """Return the ablation rows and the alpha rows in a fixed order."""
    source = digest(engine_identity())
    started = monotonic()
    ablation, alpha = [], []
    with multiprocessing.Pool(min(workers, len(jobs))) as pool:
        tasks = [(job, base, cache, source) for job in jobs]
        for index, (job, rows) in enumerate(pool.imap_unordered(_run_job, tasks, chunksize=1), 1):
            (alpha if job.paired else ablation).extend(rows)
            if index % 20 == 0 or index == len(jobs):
                print(f"{index}/{len(jobs)} jobs, {monotonic() - started:.0f} s", flush=True)
    order = {name: index for index, name in enumerate(SCENARIOS)}
    for rows in (ablation, alpha):
        rows.sort(key=lambda r: (order[r["scenario"]], r["alpha"], r["theta"], r["seed"], r["run_kind"]))
    return ablation, alpha


def check_published(rows: list[dict], published: pd.DataFrame) -> int:
    """Every ablation run must share its topology, and the full setting its FND, with Sprint 7."""
    gear = published[(published.family == "main") & (published.run_kind == "lifetime")
                     & (published.protocol == "gear_lite")].set_index(["scenario", "seed"])
    checked = 0
    for row in rows:
        reference = gear.loc[(row["scenario"], row["seed"])]
        if row["topology"] != reference.topology:
            raise ValueError(f"Topology differs from Sprint 7: {row['scenario']} seed {row['seed']}")
        if (row["alpha"], row["theta"]) == FULL:
            exact = (str(row["fnd_numerator"]), str(row["fnd_denominator"]))
            if exact != (reference.fnd_numerator, reference.fnd_denominator):
                raise ValueError(f"FND differs from Sprint 7: {row['scenario']} seed {row['seed']}")
            checked += 1
    if not checked:
        raise ValueError("No run uses the Sprint 7 setting")
    return checked


def read_default_ablation(path: Path, published: pd.DataFrame) -> pd.DataFrame:
    """Load the stored default-scenario runs, rejecting any lifetime that was not re-verified."""
    with path.open(encoding="utf-8", newline="") as stream:
        rows = [[row[key] for key in ("alpha", "theta", "seed", "fnd_s")] for row in csv.DictReader(stream)]
    if digest(sorted(rows)) != DEFAULT_DIGEST:
        raise ValueError(f"{path} differs from the verified default-scenario lifetimes")
    frame = pd.read_csv(path)
    check_against_published(frame.to_dict("records"), published)
    return frame.assign(scenario="default")


def lifetimes(ablation: pd.DataFrame, published: pd.DataFrame, scenario: str, seeds) -> dict:
    """Per-seed FND arrays, in seed order, for each GEAR setting and for MTE."""
    rows = ablation[ablation.scenario == scenario]
    columns = {setting: rows[(rows.alpha == setting[0]) & (rows.theta == setting[1])].set_index("seed").fnd_s
               for setting in ABLATION}
    columns[MTE] = published[(published.family == "main") & (published.scenario == scenario)
                             & (published.run_kind == "lifetime")
                             & (published.protocol == MTE)].set_index("seed").fnd_s
    if any(column.index.duplicated().any() for column in columns.values()):
        raise ValueError(f"Duplicate lifetimes for {scenario}")
    values = {key: column.reindex(list(seeds)).to_numpy(dtype=float) for key, column in columns.items()}
    if any(np.isnan(column).any() for column in values.values()):
        raise ValueError(f"Incomplete lifetimes for {scenario}")
    return values


def signed_rank_p(diff: np.ndarray) -> float | None:
    if len(diff) < 2:
        return None
    return float(stats.wilcoxon(diff, alternative="two-sided").pvalue) if diff.any() else 1.0


def difference_row(first, second) -> dict:
    diff = np.asarray(second, dtype=float) - np.asarray(first, dtype=float)
    n, mean, low, high = interval(diff)
    return dict(n=n, mean_diff=mean, ci_low=low, ci_high=high, median_diff=float(np.median(diff)),
                higher=int((diff > 0).sum()), ties=int((diff == 0).sum()), lower=int((diff < 0).sum()),
                **paired_test(diff), wilcoxon_p=signed_rank_p(diff))


def add_holm(rows: list[dict]) -> pd.DataFrame:
    table = pd.DataFrame(rows)
    table["p_holm"] = np.nan
    valid = table.p_raw.notna()
    if valid.any():
        table.loc[valid, "p_holm"] = holm(table.loc[valid, "p_raw"].astype(float))
    return table


def ablation_tables(ablation: pd.DataFrame, published: pd.DataFrame, scenarios, seeds):
    """Mean FND of each setting, and the paired contrasts as one Holm family."""
    means, contrasts = [], []
    for scenario in scenarios:
        values = lifetimes(ablation, published, scenario, seeds)
        for alpha, theta in ABLATION:
            n, mean, low, high = interval(values[alpha, theta])
            means.append(dict(scenario=scenario, alpha=alpha, theta=theta, n=n, fnd_mean_s=mean,
                              ci_low=low, ci_high=high))
        for name, (first, second) in CONTRASTS.items():
            contrasts.append(dict(scenario=scenario, contrast=name, **difference_row(values[first], values[second])))
    return pd.DataFrame(means), add_holm(contrasts)


def alpha_table(alpha: pd.DataFrame, seeds) -> pd.DataFrame:
    """Compare alpha = 0.1 minus 0.25 on the four criteria as one Holm family."""
    rows = []
    for criterion, (kind, _) in CRITERIA.items():
        table = alpha[alpha.run_kind == kind].pivot(index="seed", columns="alpha", values=criterion)
        table = table.reindex(index=list(seeds), columns=list(ALPHA_LEVELS)).astype(float)
        if table.isna().any().any():
            raise ValueError(f"Incomplete {criterion} measurements for the alpha recheck")
        low_alpha, main_alpha = (table[level].to_numpy() for level in ALPHA_LEVELS)
        rows.append(dict(criterion=criterion, run_kind=kind, mean_alpha_0_1=float(low_alpha.mean()),
                         mean_alpha_0_25=float(main_alpha.mean()), **difference_row(main_alpha, low_alpha)))
    return add_holm(rows)


def earlier_alpha_gap(published: pd.DataFrame) -> dict:
    """The same FND difference on the Sprint 7 seeds that led to choosing alpha = 0.1."""
    gear = published[(published.run_kind == "lifetime") & (published.protocol == "gear_lite")
                     & (published.scenario == "default")]
    # The sweep moves in steps of 0.1, so alpha = 0.25 exists only in the main comparison.
    low = gear[(gear.family == "sweep") & (gear.alpha == ALPHA_LEVELS[0])].set_index("seed").fnd_s
    main_level = gear[(gear.family == "main") & (gear.alpha == ALPHA_LEVELS[1])].set_index("seed").fnd_s
    if low.empty or set(low.index) != set(main_level.index):
        raise ValueError("Sprint 7 lacks paired lifetimes for the two alpha levels")
    return difference_row(main_level, low.reindex(main_level.index))


def p_text(value: float) -> str:
    return "-" if pd.isna(value) else "< 0,001" if value < 0.001 else number(value, 3)


def ci_text(row, scale=1, decimals=1) -> str:
    if row.ci_low is None or pd.isna(row.ci_low):
        return "-"
    return f"{number(scale * row.ci_low, decimals)} đến {number(scale * row.ci_high, decimals)}"


def verdict(row) -> str:
    """Describe the tested difference, treating a missing p-value as no evidence."""
    if pd.isna(row.p_holm) or row.p_holm >= SIGNIFICANCE:
        return "chưa đủ bằng chứng"
    return "cao hơn" if row.mean_diff > 0 else "thấp hơn"


def switched_verdicts(table: pd.DataFrame, *, every: bool = False) -> pd.DataFrame:
    """Return tests whose verdict changes under Wilcoxon, with the new p-value in p_switched.

    By default only the skewed pairs switch, as the Sprint 7 rule says.
    """
    p = (table.wilcoxon_p if every else
         table.wilcoxon_sensitivity_p.astype(float).fillna(table.p_raw.astype(float))).astype(float)
    if p.isna().any():
        return table.iloc[0:0].assign(p_switched=[])
    switched = table.assign(p_switched=holm(p))
    return switched[(switched.p_switched < SIGNIFICANCE) != (switched.p_holm < SIGNIFICANCE)]


def join(parts: list[str]) -> str:
    return " và ".join(filter(None, (", ".join(parts[:-1]), parts[-1])))


def lower_first(text: str) -> str:
    """Lower the first letter unless the text starts with an acronym."""
    return text if text[:2].isupper() else text[0].lower() + text[1:]


def ablation_lines(means: pd.DataFrame, contrasts: pd.DataFrame, seeds) -> list[str]:
    scenarios = list(dict.fromkeys(means.scenario))
    lines = [
        "## Phép tắt phần xét pin", "",
        "GEAR chọn hop kế tiếp trong các node kề gần sink hơn node đang gửi, và lấy node có chi phí thấp nhất. "
        "Mỗi node biết pin của node kề qua bản tin HELLO được broadcast định kỳ. "
        "GEAR dùng thông tin này ở hai chỗ:", "",
        "- Trong hàm chi phí, α là trọng số của khoảng cách tới sink, còn 1 − α là trọng số của pin. "
        "Khi α = 1, chi phí không xét pin.",
        "- Ngưỡng θ = 0,2 loại các node kề có pin dưới 20% pin ban đầu. Nếu mọi node kề gần sink hơn đều dưới ngưỡng "
        "thì GEAR vẫn xét tất cả. Khi θ = 0, ngưỡng này tắt.", "",
        f"Mỗi tổ hợp chạy trên seed {min(seeds)}-{max(seeds)}, tới lúc node đầu tiên của chính lượt đó hết pin.", "",
        "### FND trung bình (s)", "",
        "Số trong ngoặc là CI 95%.", "",
        "| Kịch bản | α = 1, θ = 0 (tắt cả hai) | α = 0,25, θ = 0 | α = 1, θ = 0,2 | α = 0,25, θ = 0,2 (GEAR) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for scenario in scenarios:
        cells = []
        for alpha, theta in (OFF, COST, THRESHOLD, FULL):
            row = means[(means.scenario == scenario) & (means.alpha == alpha) & (means.theta == theta)].iloc[0]
            cells.append(f"{number(row.fnd_mean_s, 1)} ({ci_text(row)})")
        lines.append(f"| {SCENARIO_NAMES[scenario]} | {' | '.join(cells)} |")
    lines += [
        "", "### Chênh lệch FND theo cặp", "",
        "Mỗi dòng lấy FND của cấu hình đứng trước trừ FND của cấu hình đứng sau trên cùng seed. "
        f"Kiểm định dùng t theo cặp, và p được tinh chỉnh Holm trên cả {len(contrasts)} phép so. "
        "CI trong bảng chưa tinh chỉnh cho nhiều phép so, nên có thể có dòng CI không chứa 0 "
        "mà vẫn chưa đủ bằng chứng. Chênh lệch được tính từ số chưa làm tròn. "
        "Cột cuối ghi số seed có FND cao hơn, bằng và thấp hơn.", "",
        "| Kịch bản | Phép so | Chênh lệch (s) | CI 95% | p Holm | Kết luận về FND | Cao/bằng/thấp |",
        "| --- | --- | ---: | ---: | ---: | --- | ---: |",
    ]
    for row in contrasts.itertuples():
        lines.append(
            f"| {SCENARIO_NAMES[row.scenario]} | {CONTRAST_NAMES[row.contrast]} | "
            f"{number(row.mean_diff, 1, signed=True)} | {ci_text(row)} | {p_text(row.p_holm)} | {verdict(row)} | "
            f"{row.higher}/{row.ties}/{row.lower} |")

    lines += ["", "### Thay đổi FND khi tắt phần xét pin", "",
              "Bảng dưới cho biết FND trung bình thay đổi bao nhiêu khi tắt cả hai chỗ xét pin, "
              "so với GEAR đầy đủ.", "",
              "| Kịch bản | Thay đổi (s) | Thay đổi (%) |", "| --- | ---: | ---: |"]
    for scenario in scenarios:
        gain = contrasts[(contrasts.scenario == scenario) & (contrasts.contrast == "full_minus_off")].iloc[0]
        full = means[(means.scenario == scenario) & (means.alpha == FULL[0]) & (means.theta == FULL[1])].iloc[0]
        lines.append(f"| {SCENARIO_NAMES[scenario]} | {number(-gain.mean_diff, 1, signed=True)} | "
                     f"{number(-100 * gain.mean_diff / full.fnd_mean_s, 1, signed=True)} |")
    lines += ["", "### Nhận xét", ""]
    for name, subject in (
        ("full_minus_off", "So với lúc tắt cả hai chỗ xét pin, GEAR đầy đủ có FND"),
        ("full_minus_cost", "So với lúc chỉ xét pin trong chi phí, GEAR đầy đủ có FND"),
        ("full_minus_threshold", "So với lúc chỉ dùng ngưỡng θ, GEAR đầy đủ có FND"),
        ("off_minus_mte", "So với MTE, GEAR đã tắt cả hai chỗ xét pin có FND"),
    ):
        rows = contrasts[contrasts.contrast == name]
        parts = []
        for outcome, label in (("cao hơn", "cao hơn"), ("thấp hơn", "thấp hơn"),
                               ("chưa đủ bằng chứng", "chưa khác rõ rệt")):
            places = [SCENARIO_NAMES[r.scenario] for r in rows.itertuples() if verdict(r) == outcome]
            if places:
                parts.append(f"{label} ở {len(places)} kịch bản ({', '.join(places)})")
        text = f"- {subject} {join(parts)}."
        if name == "full_minus_cost":
            ties = [f"{r.ties}/{r.n} ({SCENARIO_NAMES[r.scenario]})" for r in rows.itertuples()]
            text += f" Số seed có FND giống hệt nhau là {join(ties)}."
            higher = [r.scenario for r in rows.itertuples() if verdict(r) == "cao hơn"]
            if higher == ["default"] and len(rows) > 1:
                text += (f" Mức tăng ở kịch bản {SCENARIO_NAMES['default']} không lặp lại rõ rệt "
                         f"ở {len(rows) - 1} kịch bản còn lại.")
        if name == "off_minus_mte" and (rows.mean_diff < 0).all() and all(
                verdict(r) == "chưa đủ bằng chứng" for r in rows.itertuples()):
            text += (" Mọi chênh lệch trung bình đều nghiêng về phía MTE nhưng chưa đủ bằng chứng, "
                     "nên chưa thể kết luận hai giao thức như nhau hay khác nhau.")
        lines.append(text)
    gains = contrasts.pivot(index="scenario", columns="contrast", values="mean_diff")
    if (gains.cost_minus_off + gains.threshold_minus_off > gains.full_minus_off).all():
        lines.append("- Ở mọi kịch bản, tổng mức tăng khi bật riêng từng chỗ lớn hơn mức tăng khi bật cả hai. "
                     "Vì vậy không cộng hai mức tăng riêng lại được.")
    return lines


def alpha_lines(table: pd.DataFrame, earlier: dict, seeds) -> list[str]:
    lines = [
        "", "## So α = 0,1 với α = 0,25 trên seed mới", "",
        "Đợt khảo sát trước chọn α = 0,1 sau khi đã xem kết quả của seed 100-129, "
        f"nên phép so này dùng seed {min(seeds)}-{max(seeds)} chưa từng dùng để chọn tham số. "
        "Mạng ở cấu hình mặc định, θ = 0,2. FND đo trong lượt chạy riêng của từng mức. PDR, độ trễ và năng lượng "
        "mỗi gói tin đo trên cửa sổ chung, kết thúc tại FND sớm hơn của hai mức trên cùng seed. "
        "FND là tiêu chí chính. Chênh lệch được tính từ số chưa làm tròn.", "",
        "| Tiêu chí | α = 0,1 | α = 0,25 | Chênh lệch | CI 95% | p Holm | α = 0,1 so với 0,25 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in table.itertuples():
        title, unit, scale, decimals = DISPLAY[row.criterion]
        lines.append(
            f"| {title} ({unit}) | {number(scale * row.mean_alpha_0_1, decimals)} | "
            f"{number(scale * row.mean_alpha_0_25, decimals)} | "
            f"{number(scale * row.mean_diff, decimals, signed=True)} | {ci_text(row, scale, decimals)} | "
            f"{p_text(row.p_holm)} | {verdict(row)} |")
    fnd = table[table.criterion == "fnd_s"].iloc[0]
    old = pd.Series(earlier)
    lines += [
        "", f"Trên seed mới, chênh lệch FND là {number(fnd.mean_diff, 1, signed=True)} s và α = 0,1 có FND cao hơn ở "
        f"{fnd.higher} trên {fnd.n} seed. Trên seed 100-129, chênh lệch này là "
        f"{number(old.mean_diff, 1, signed=True)} s (CI 95% từ {ci_text(old)}).", "",
        "PDR, độ trễ và năng lượng mỗi gói tin của hai bộ seed không so trực tiếp được, "
        "vì cửa sổ chung của đợt trước còn tính cả ba giao thức cơ sở nên ngắn hơn nhiều.", "",
    ]
    conclusion = {
        "cao hơn": "Kết quả trên seed mới ủng hộ việc α = 0,1 cho FND cao hơn 0,25.",
        "thấp hơn": "Kết quả trên seed mới trái với đợt trước, vì α = 0,1 cho FND thấp hơn 0,25.",
        "chưa đủ bằng chứng": "Kết quả trên seed mới chưa đủ để nói α = 0,1 cho FND khác 0,25.",
    }[verdict(fnd)]
    costs = []
    for row in table[table.criterion != "fnd_s"].itertuples():
        title, unit, scale, decimals = DISPLAY[row.criterion]
        worse = "cao hơn" if not CRITERIA[row.criterion][1] else "thấp hơn"
        if verdict(row) != worse:
            continue
        change = number(scale * abs(row.mean_diff), decimals)
        costs.append(f"{lower_first(title)} giảm {change} điểm phần trăm" if row.criterion == "pdr" else
                     f"{lower_first(title)} tăng {change} {unit} "
                     f"({number(100 * row.mean_diff / row.mean_alpha_0_25, 1)}%)")
    if costs:
        opening = "Đổi lại, khi" if verdict(fnd) == "cao hơn" else "Khi"
        conclusion += f" {opening} dùng α = 0,1 thì {join(costs)}."
    lines.append(conclusion + " Mức α của so sánh chính vẫn là 0,25 như đã chốt trước khi chạy.")
    return lines


def wilcoxon_lines(contrasts: pd.DataFrame, alpha: pd.DataFrame) -> list[str]:
    def changes(every: bool) -> list[str]:
        listed = [f"- FND ở kịch bản {SCENARIO_NAMES[r.scenario]}, {lower_first(CONTRAST_NAMES[r.contrast])}: "
                  f"p Holm từ {p_text(r.p_holm)} thành {p_text(r.p_switched)}."
                  for r in switched_verdicts(contrasts, every=every).itertuples()]
        for r in switched_verdicts(alpha, every=every).itertuples():
            title, unit, scale, decimals = DISPLAY[r.criterion]
            listed.append(f"- {title} giữa hai mức α: p Holm từ {p_text(r.p_holm)} thành {p_text(r.p_switched)}, "
                          f"với chênh lệch {number(scale * r.mean_diff, decimals, signed=True)} "
                          f"{'điểm phần trăm' if r.criterion == 'pdr' else unit}.")
        return listed

    total = len(contrasts) + len(alpha)
    skewed = int(contrasts.wilcoxon_sensitivity_p.notna().sum() + alpha.wilcoxon_sensitivity_p.notna().sum())
    lines = ["", "## Kiểm tra bằng Wilcoxon", "",
             f"Các kết luận ở trên dùng kiểm định t theo cặp. Có {skewed} trên {total} phép so có chênh lệch phân bố "
             "lệch nhiều (hệ số lệch có trị tuyệt đối trên 1)."]
    partial = changes(False)
    if skewed:
        lines[-1] += (f" Khi chỉ thay {skewed} phép so này bằng kiểm định Wilcoxon, "
                      + (f"{len(partial)} kết luận thay đổi:" if partial else "không kết luận nào thay đổi."))
        lines += ["", *partial] if partial else []
    every = changes(True)
    lines += ["", f"Khi dùng Wilcoxon cho cả {total} phép so, "
              + (f"{len(every)} kết luận thay đổi:" if every else "không kết luận nào thay đổi.")]
    if every:
        lines += ["", *every, "", "Các kết luận này nên coi là chưa chắc chắn."]
    lines += ["", f"Cách kiểm tra trên cả {total} phép so được thêm sau khi đã xem số liệu, "
              "nên không thay cho kết luận trong bảng."]
    return lines


def write_report(path: Path, means, contrasts, alpha, earlier, ablation_seeds, alpha_seeds) -> None:
    lines = [
        "# Kiểm tra GEAR bằng cách đổi cấu hình", "",
        "Hai phép thử dưới đây chỉ đổi tham số của GEAR, không sửa code mô phỏng. "
        "Phép thứ nhất đo phần xét pin giúp GEAR kéo dài FND bao nhiêu. "
        "Phép thứ hai kiểm tra lại mức α = 0,1 trên seed mới. "
        "FND là lúc node đầu tiên hết pin.", "",
        *ablation_lines(means, contrasts, ablation_seeds),
        *alpha_lines(alpha, earlier, alpha_seeds),
        *wilcoxon_lines(contrasts, alpha),
        "", "## Giới hạn", "",
        "- Phép tắt phần xét pin cho biết thông tin pin giúp GEAR được bao nhiêu. "
        "Nó không thay được việc so GEAR với một giao thức khác cũng xét pin, và đợt này không có phép so đó.",
        "- Khi tắt phần xét pin, node vẫn gửi HELLO và vẫn tốn pin cho HELLO, còn MTE không có khoản này. "
        "Phép so chưa tính phần pin tiết kiệm được nếu bỏ hẳn HELLO.",
        "- Kịch bản Mặc định lấy từ [ablation.csv](../../report/ablation.csv) và đã được xem từ trước. "
        "Ở ba kịch bản còn lại, FND của GEAR đầy đủ và MTE cũng đã có từ Sprint 7, "
        "chỉ ba tổ hợp tắt bớt là số đo mới.",
        "- Phép so α chỉ chạy ở mạng mặc định và chỉ so hai mức, "
        "nên chưa cho biết 0,1 có phải mức tốt nhất hay không.",
        "", "## Tệp dữ liệu", "",
        "- [Từng lượt chạy của phép tắt phần xét pin](ablation.csv). PDR, độ trễ và năng lượng trong file này "
        "đo tới FND riêng của từng lượt, nên không dùng để so các tổ hợp.",
        "- [FND trung bình theo tổ hợp](ablation_summary.csv)",
        "- [Chênh lệch FND theo cặp](ablation_contrasts.csv)",
        "- [Từng lượt chạy của phép so α](alpha_runs.csv)",
        "- [So α theo bốn tiêu chí](alpha_comparison.csv). Cột `mean_diff` là giá trị ở α = 0,1 trừ giá trị ở 0,25.",
        "- [Nguồn dữ liệu và mã băm](manifest.json)",
        "", "Chạy lại bằng lệnh `.venv/bin/python -m src.gear_checks`.", "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def rounded_p(table: pd.DataFrame) -> pd.DataFrame:
    """Keep 12 significant digits: SciPy p-values differ in the last ones between platforms."""
    columns = [name for name in ("p_raw", "wilcoxon_sensitivity_p", "wilcoxon_p", "p_holm") if name in table]
    return table.assign(**{name: table[name].map(lambda p: p if p is None else float(f"{p:.12g}"))
                           for name in columns})


def publish(ablation_rows: list[dict], alpha_rows: list[dict], published: pd.DataFrame, output: Path,
            ablation_seeds, alpha_seeds) -> None:
    """Validate every input, stage all files, then replace them with the manifest last."""
    checked = check_published(ablation_rows, published)
    default = read_default_ablation(DEFAULT_ABLATION, published)
    ablation = pd.concat([default, pd.DataFrame(ablation_rows)], ignore_index=True)
    means, contrasts = ablation_tables(ablation, published, ("default", *NEW_SCENARIOS), ablation_seeds)
    alpha = alpha_table(pd.DataFrame(alpha_rows), alpha_seeds)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as stage_name:
        stage = Path(stage_name)
        write_results(stage / "ablation.csv", ablation_rows)
        write_results(stage / "alpha_runs.csv", alpha_rows)
        export(stage / "ablation_summary.csv", means)
        export(stage / "ablation_contrasts.csv", rounded_p(contrasts))
        export(stage / "alpha_comparison.csv", rounded_p(alpha))
        write_report(stage / "README.md", means, contrasts, alpha, earlier_alpha_gap(published),
                     ablation_seeds, alpha_seeds)
        names = sorted(path.name for path in stage.iterdir())
        manifest = dict(
            ablation_seeds=list(ablation_seeds), alpha_seeds=list(alpha_seeds),
            runs=dict(ablation=len(ablation_rows), alpha=len(alpha_rows)), engine=engine_identity(),
            analysis={name: file_hash(Path(__file__).with_name(name))
                      for name in ("gear_checks.py", "extended_analysis.py", "sprint7_analysis.py", "report_data.py")},
            packages={name: version(name) for name in ("scipy", "pandas")},
            inputs={str(path.relative_to(ROOT)): file_hash(path)
                    for path in (SOURCE / "measurements.csv", DEFAULT_ABLATION, ROOT / "configs/base.yaml")},
            tables={name: file_hash(stage / name) for name in names})
        for name in names:
            (stage / name).replace(output / name)
        atomic_json(output / "manifest.json", manifest)
    print(f"{checked} lifetimes match Sprint 7; wrote {len(ablation_rows)} ablation and "
          f"{len(alpha_rows)} alpha rows to {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--trial", action="store_true",
                        help="Run only the first seed of each part, check it, and publish nothing")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    ablation_seeds, alpha_seeds = (SEEDS[:1], ALPHA_SEEDS[:1]) if args.trial else (SEEDS, ALPHA_SEEDS)
    published = read_measurements(SOURCE)[1]
    ablation, alpha = run_all(plan_jobs(ablation_seeds, alpha_seeds), load_config(ROOT / "configs/base.yaml"),
                              args.output_dir / ".checkpoints", args.workers)
    if args.trial:
        for row in ablation + alpha:
            print(f"{row['scenario']:9} seed {row['seed']} alpha={row['alpha']:g} theta={row['theta']:g} "
                  f"{row['run_kind']:13} FND={row['fnd_s']} PDR={row['pdr']:.4f}")
        print(f"{check_published(ablation, published)} lifetimes match Sprint 7")
        return
    publish(ablation, alpha, published, args.output_dir, ablation_seeds, alpha_seeds)


if __name__ == "__main__":
    main()
