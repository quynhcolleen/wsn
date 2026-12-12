"""Seed-level summaries, paired contrasts and spatial averages for Sprint 7."""

import json
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from scipy import stats

from .run import write_results
from .sprint6 import BASELINES
from .sprint7_batch import ALPHAS, atomic_json, counts, file_hash

METRICS = (
    "fnd_s", "fnd_round", "pdr", "delay_mean_s", "hops_mean", "e_per_pkt_j", "e_total_j",
    "e_data_j", "e_ctrl_j", "jain_energy", "std_eres", "control_bit_ratio", "generated",
    "delivered", "pending", "drops_hole", "drops_ttl", "drops_dead", "drops_no_route",
    "hnd_round", "hnd_observed", "pending_pct", "drops_pct",
)


def interval(values):
    values = pd.Series(values, dtype=float).dropna()
    n = len(values)
    avg = float(values.mean()) if n else None
    if n < 2:
        return n, avg, None, None
    half = float(stats.t.ppf(0.975, n - 1) * values.std(ddof=1) / np.sqrt(n))
    return n, avg, avg - half, avg + half


def summaries(frame):
    frame = frame.copy()
    frame["hnd_observed"] = frame.hnd_round.notna().astype(float)
    denom = frame.generated.replace(0, np.nan)
    frame["pending_pct"] = 100 * frame.pending / denom
    frame["drops_pct"] = 100 * frame[[c for c in frame if c.startswith("drops_")]].sum(axis=1) / denom
    keys = ["family", "scenario", "run_kind", "configuration"]
    rows = []
    for key, group in frame.groupby(keys, sort=True):
        for metric in METRICS:
            n, avg, lo, hi = interval(group[metric])
            rows.append(dict(zip(keys, key), metric=metric, n=n, mean=avg, ci_low=lo, ci_high=hi))
    return pd.DataFrame(rows)


def holm(pvalues):
    values = np.array(pvalues)
    order = np.argsort(values, kind="stable")
    adjusted = np.empty_like(values, dtype=float)
    adjusted[order] = np.minimum(1, np.maximum.accumulate(values[order] * np.arange(len(values), 0, -1)))
    return adjusted


def paired_contrasts(frame, seeds):
    lifetime = frame[(frame.family == "main") & (frame.run_kind == "lifetime")].copy()
    lifetime["exact"] = [Fraction(int(n), int(d)) for n, d in
                         zip(lifetime.fnd_numerator, lifetime.fnd_denominator)]
    rows = []
    for scenario, group in lifetime.groupby("scenario"):
        pivot = group.pivot(index="seed", columns="protocol", values="exact").reindex(seeds)
        if set(pivot.columns) != set((*BASELINES, "gear_lite")) or pivot.isna().any().any():
            raise ValueError(f"Incomplete paired lifetime measurements for {scenario}")
        best = max(BASELINES, key=lambda p: sum(pivot[p]))
        for name in BASELINES:
            differences = (pivot.gear_lite - pivot[name]).astype(float).to_numpy()
            n, avg, lo, hi = interval(differences)
            wins, losses = int(sum(differences > 0)), int(sum(differences < 0))
            skew = 0.0
            signed_rank = None
            if n < 2:
                method, p = "insufficient pairs", None
            elif wins + losses == 0:
                method, p = "all tied", 1.
            elif np.all(differences == differences[0]):
                method, p = "exact sign", float(stats.binomtest(wins, n).pvalue)
            else:
                # A one-sample test of paired differences is the paired t-test.
                method, p = "paired t", float(stats.ttest_1samp(differences, 0).pvalue)
                skew = float(stats.skew(differences, bias=False))
                if abs(skew) > 1:
                    signed_rank = float(stats.wilcoxon(differences, alternative="two-sided").pvalue)
            rows.append(dict(scenario=scenario, baseline=name, best_baseline=name == best, n=n,
                             mean_diff_s=avg, ci_low=lo, ci_high=hi, median_diff_s=float(np.median(differences)),
                             wins=wins, ties=n-wins-losses, losses=losses, skew=skew, method=method,
                             p_raw=p, wilcoxon_sensitivity_p=signed_rank))
    table = pd.DataFrame(rows)
    valid = table.p_raw.notna()
    table["p_holm"] = np.nan
    if valid.any():
        table.loc[valid, "p_holm"] = holm(table.loc[valid, "p_raw"])
    return table


def alpha_selection(frame):
    sweep = frame[frame.family == "sweep"]
    if sweep.empty:
        return pd.DataFrame()
    window = sweep[sweep.run_kind == "common_window"]
    baseline_pdr = window[window.protocol.isin(BASELINES)].groupby("protocol").pdr.mean()
    threshold = float(baseline_pdr.max()) - 0.01
    records = []
    for alpha, group in window[window.protocol == "gear_lite"].groupby("alpha"):
        row = dict(alpha=alpha, threshold=threshold)
        for metric in ("lifetime_fnd_s", "pdr", "delay_mean_s"):
            n, avg, lo, hi = interval(group[metric])
            row.update({metric: avg, metric+"_n": n, metric+"_lo": lo, metric+"_hi": hi})
        row["eligible"] = row["pdr_n"] == len(group) and row["pdr"] >= threshold
        records.append(row)
    table = pd.DataFrame(records)
    eligible = table[table.eligible].sort_values(["lifetime_fnd_s", "pdr", "alpha"], ascending=[False, False, True])
    table["selected"] = table.index == eligible.index[0] if len(eligible) else False
    return table


def spatial_summary(nodes, area):
    if nodes.empty:
        return pd.DataFrame()
    nodes = nodes.copy()
    for axis, extent in zip(("x", "y"), area):
        nodes[axis+"_bin"] = np.clip(np.floor(5 * nodes[axis] / extent), 0, 4).astype(int)
    local = nodes.groupby(["protocol", "x_bin", "y_bin", "seed"]).residual_j.mean()
    rows = []
    for (protocol, x, y), values in local.groupby(level=["protocol", "x_bin", "y_bin"]):
        n, avg, lo, hi = interval(values)
        rows.append(dict(protocol=protocol, x_bin=x, y_bin=y, n=n, mean_j=avg,
                         ci_low=lo, ci_high=hi, half_width_j=(hi-lo)/2 if n >= 2 else None))
    return pd.DataFrame(rows)


def validate_snapshots(nodes, frame, manifest):
    """Tie every spatial observation to the corresponding common-window measurement."""
    keys = ["seed", "protocol"]
    windows = frame[(frame.family == "main") & (frame.scenario == "default")
                    & (frame.run_kind == "common_window")]
    if nodes.duplicated(keys + ["node"]).any():
        raise ValueError("Duplicate sensor in residual-energy snapshots")
    by_node = nodes.groupby(["seed", "node"])
    if (by_node.protocol.nunique() != 4).any() or (by_node[["x", "y"]].nunique() != 1).any().any():
        raise ValueError("Sensor coordinates differ between protocols")
    if not np.isfinite(nodes[["x", "y", "e0", "residual_j"]]).all().all():
        raise ValueError("Non-finite spatial observations")
    if ((nodes.residual_j < 0) | (nodes.residual_j > nodes.e0)).any():
        raise ValueError("Residual energy outside battery bounds")
    for axis, size in zip(("x", "y"), manifest["base"]["area"]):
        if not nodes[axis].between(0, size).all():
            raise ValueError("Sensor outside the scenario area")
    node_keys = [*keys, "cutoff_numerator", "cutoff_denominator", "e0"]
    combined = nodes.assign(spent=nodes.e0 - nodes.residual_j).groupby(node_keys).agg(
        sensors=("node", "count"), spent=("spent", "sum"))
    check = windows.set_index(node_keys).join(combined, how="outer", validate="one_to_one")
    if (check.sensors != check.n_nodes).any() or (check.spent - check.e_total_j).abs().gt(1e-9).any():
        raise ValueError("Residual-energy snapshots disagree with the common-window measurements")


def read_measurements(output):
    manifest = json.loads((output / "manifest.json").read_bytes())
    for name in ("measurements.csv", "residual_energy.csv"):
        if file_hash(output / name) != manifest["tables"][name]:
            raise ValueError(f"Measurement file does not match manifest: {name}")
    frame = pd.read_csv(output / "measurements.csv", dtype={
        c: "string" for c in ("fnd_numerator", "fnd_denominator", "cutoff_numerator", "cutoff_denominator")
    })
    keys = ["family", "scenario", "seed", "configuration", "run_kind"]
    expected = counts(len(manifest["scenarios"]), len(manifest["seeds"]), "default" in manifest["scenarios"])
    if (len(frame) != expected["total"] or frame.duplicated(keys).any()
            or frame.run_id.duplicated().any() or set(frame.seed) != set(manifest["seeds"])):
        raise ValueError("Incomplete or duplicate measurement keys")
    for scenario in manifest["scenarios"]:
        for seed in manifest["seeds"]:
            subset = frame[(frame.scenario == scenario) & (frame.seed == seed)]
            required = {("main", p, k) for p in (*BASELINES, "gear_lite") for k in ("lifetime", "common_window")}
            if scenario == "default":
                required.update(("sweep", f"alpha={a:.1f}", k) for a in ALPHAS for k in ("lifetime", "common_window"))
                required.update(("sweep", name, "common_window") for name in BASELINES)
            if set(zip(subset.family, subset.configuration, subset.run_kind)) != required:
                raise ValueError(f"Missing paired measurements: {scenario}, seed {seed}")
    nodes = pd.DataFrame()
    if "default" in manifest["scenarios"]:
        nodes = pd.read_csv(output / "residual_energy.csv",
                            dtype={"cutoff_numerator": "string", "cutoff_denominator": "string"})
        validate_snapshots(nodes, frame, manifest)
    return manifest, frame, nodes


def export(path, frame):
    write_results(path, frame.astype(object).where(frame.notna(), None).to_dict("records"))


def remove_obsolete(previous, current, directory, optional_names):
    """Remove only unchanged files known to have been generated by the prior analysis."""
    if not isinstance(previous, dict):
        return
    for name in optional_names & (previous.keys() - current.keys()):
        path = directory / name
        if not path.is_symlink() and path.is_file() and file_hash(path) == previous[name]:
            path.unlink()


def analyze(output: Path, figures: Path):
    from .plots import render

    manifest, frame, nodes = read_measurements(output)
    summary = summaries(frame)
    pairs = paired_contrasts(frame, manifest["seeds"])
    alpha = alpha_selection(frame)
    spatial = spatial_summary(nodes, manifest["base"]["area"])
    figures.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "analysis_manifest.json"
    try:
        previous = json.loads(manifest_path.read_bytes())
    except (FileNotFoundError, ValueError):
        # Without verifiable hashes we can regenerate the analysis but cannot safely delete old files.
        previous = {}
    if not isinstance(previous, dict):
        previous = {}
    with TemporaryDirectory(dir=output) as tmp_data, TemporaryDirectory(dir=figures) as tmp_figures:
        data_stage, figure_stage = Path(tmp_data), Path(tmp_figures)
        for name, table in (("summary", summary), ("paired_fnd", pairs),
                            ("alpha_selection", alpha), ("spatial", spatial)):
            export(data_stage / (name + ".csv"), table)
        render(figure_stage, summary, pairs, alpha, spatial, manifest)
        if "default" in manifest["scenarios"]:
            write_report(data_stage, summary, pairs, alpha, manifest)
        provenance = dict(measurement_manifest=file_hash(output / "manifest.json"),
                          packages={name: version(name) for name in ("scipy", "pandas", "matplotlib")},
                          sources={name: file_hash(Path(__file__).with_name(name))
                                   for name in ("sprint7_analysis.py", "plots.py")},
                          tables={p.name: file_hash(p) for p in sorted(data_stage.iterdir())},
                          figures={p.name: file_hash(p) for p in sorted(figure_stage.iterdir())})
        for stage, destination in ((data_stage, output), (figure_stage, figures)):
            for p in stage.iterdir():
                p.replace(destination / p.name)
        remove_obsolete(previous.get("tables", {}), provenance["tables"], output, {"README.md"})
        remove_obsolete(previous.get("figures", {}), provenance["figures"], figures, {
            "nodes.png", "interval.png", "sink.png", "battery.png", "alpha.png", "residual_energy.png",
        })
        atomic_json(manifest_path, provenance)
    print(f"Analyzed {len(frame)} measurements and {len(nodes)} sensor observations in {output}", flush=True)


def write_report(output, summary, pairs, alpha, manifest):
    """Write the Vietnamese handoff from the same summaries used for the figures."""
    main = summary[summary.family == "main"]
    means = main.pivot(index=["scenario", "configuration"], columns=["run_kind", "metric"], values="mean")
    default = means.loc["default"]
    seeds = manifest["seeds"]
    radius = manifest["base"]["radius_m"]
    lines = ["# Kết quả Sprint 7", "",
             f"{manifest['counts']['total']:,} phép đo trên {len(seeds)} seed dùng chung "
             f"({', '.join(map(str, seeds))}). So sánh chính dùng GEAR với α = 0,25 "
             f"và bán kính vô tuyến {radius:g} m.",
             "FND đo đến node chết đầu tiên của mỗi giao thức. PDR, độ trễ và năng lượng mỗi gói tin được phân phát "
             "được so sánh tại FND sớm nhất trên cùng cấu hình và seed.", "",
             "## Kịch bản mặc định", "",
             "| Giao thức | FND (s) | PDR (%) | Độ trễ (ms) | Năng lượng/gói tin được phân phát (mJ) | Điều khiển (J) |",
             "|---|---:|---:|---:|---:|---:|"]
    for name in (*BASELINES, "gear_lite"):
        m = default.loc[name]
        lines.append(f"| {name} | {m['lifetime','fnd_s']:.2f} | {100*m['common_window','pdr']:.2f} "
                     f"| {1000*m['common_window','delay_mean_s']:.2f} | {1000*m['common_window','e_per_pkt_j']:.3f} "
                     f"| {m['common_window','e_ctrl_j']:.4f} |")
    best_default = pairs[(pairs.scenario == "default") & pairs.best_baseline].iloc[0]
    gear, reference = default.loc["gear_lite"], default.loc[best_default.baseline]
    delay_change = 1000 * (gear["common_window", "delay_mean_s"] - reference["common_window", "delay_mean_s"])
    energy_change = 1000 * (gear["common_window", "e_per_pkt_j"] - reference["common_window", "e_per_pkt_j"])
    lines += ["", f"So với {best_default.baseline} trên cùng seed, chênh lệch FND trung bình "
              f"của GEAR là {best_default.mean_diff_s:+.2f} s. Trên cửa sổ chung, chênh lệch "
              f"độ trễ là {delay_change:+.2f} ms và chênh lệch năng lượng mỗi gói tin được phân phát "
              f"là {energy_change:+.3f} mJ."]
    lines += ["", "## Chênh lệch theo cặp so với giao thức cơ sở (baseline) có FND trung bình cao nhất", "",
              "Dấu dương biểu thị FND hoặc PDR của GEAR cao hơn. Chênh lệch PDR tính bằng điểm phần trăm.", "",
              "| Kịch bản | Giao thức cơ sở | Δ FND (s) | CI 95% (s) | Thắng/hòa/thua | p Holm | Δ PDR |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for row in pairs[pairs.best_baseline].itertuples():
        pdr = means.loc[row.scenario, ("common_window", "pdr")]
        diff = 100 * (pdr["gear_lite"] - pdr[row.baseline])
        ci = f"{row.ci_low:.2f} … {row.ci_high:.2f}" if row.n >= 2 else "chưa đủ cặp"
        p = f"{row.p_holm:.4g}" if pd.notna(row.p_holm) else "—"
        lines.append(f"| {row.scenario} | {row.baseline} | {row.mean_diff_s:.2f} | {ci} | "
                     f"{row.wins}/{row.ties}/{row.losses} | {p} | {diff:+.3f} |")
    chosen = alpha[alpha.selected]
    lines += ["", "## Khảo sát α", "",
              f"Ngưỡng PDR trung bình là {alpha.threshold.iloc[0]:.3%}, thấp hơn giao thức cơ sở tốt nhất "
              f"một điểm phần trăm ở cửa sổ chung của khảo sát. Có {int(alpha.eligible.sum())}/{len(alpha)} mức đạt ngưỡng."]
    if len(chosen):
        result = chosen.iloc[0]
        lines.append(f"α = {result.alpha:g} có FND lớn nhất trong các mức đạt ngưỡng "
                     f"({result.lifetime_fnd_s:.2f} s, PDR {result.pdr:.3%}).")
    else:
        lines.append("Không có α trong lưới khảo sát đạt điều kiện PDR.")
    hnd = main[(main.run_kind == "lifetime") & (main.metric == "hnd_round")]
    lines += ["", "## Diễn giải và tái lập", "",
              f"HND được quan sát trong {int(hnd.n.sum())} lượt tuổi thọ của so sánh chính. "
              "Các lượt còn lại dừng tại FND; ô HND trống biểu thị chưa quan sát.",
              "Bảng thống kê ghi số seed đóng góp và CI t 95% cho từng chỉ số. "
              f"Bảng FND ghi đủ {len(pairs)} đối chiếu, với p gốc và p tinh chỉnh Holm. "
              "Kiểm tra Wilcoxon bổ sung dành cho các cặp có hệ số lệch tuyệt đối lớn hơn 1, "
              "với giả định các chênh lệch có phân bố đối xứng.",
              "Các hình thể hiện mô hình MAC lý tưởng, node tĩnh và AODV rút gọn. "
              "Ảnh nhiệt dùng cùng thang màu giữa các giao thức và cùng cutoff trong từng seed.",
              "", "### Dữ liệu cho báo cáo", "",
              "- Kết quả từng lượt và pin từng cảm biến ở thời điểm so sánh. "
              "[Phép đo](measurements.csv) - [Pin còn lại](residual_energy.csv)",
              "- Trung bình, CI và kiểm định giữa các giao thức. "
              "[Thống kê](summary.csv) - [Chênh lệch FND](paired_fnd.csv)",
              "- Độ nhạy theo α và năng lượng còn lại theo vị trí. "
              "[Toàn bộ lưới α](alpha_selection.csv) - [Lưới không gian](spatial.csv)",
              "- Cấu hình, phiên bản mã và checksum. "
              "[Mô phỏng](manifest.json) - [Phân tích và hình](analysis_manifest.json)",
              "", "Chạy `make sprint7` từ thư mục gốc để tái lập bộ kết quả chính. "
              "Lệnh `.venv/bin/python -m src.sprint7 analyze` dựng lại bảng và hình từ dữ liệu đo.", ""]
    (output / "README.md").write_text("\n".join(lines), encoding="utf-8")
