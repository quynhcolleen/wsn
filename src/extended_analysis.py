"""Compare every pair of protocols on four criteria using the Sprint 7 measurements.

This reads the published measurements and runs no simulation. FND comes from each
protocol's own lifetime run, the other criteria from the shared common window.
"""

from __future__ import annotations

import argparse
import json
from fractions import Fraction
from importlib.metadata import version
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from scipy import stats

from .metrics import DROP_REASONS
from .run import SUPPORTED_PROTOCOLS
from .sprint7_analysis import export, holm, interval, read_measurements
from .sprint7_batch import ROOT, SCENARIOS, SEEDS, atomic_json, file_hash

SOURCE = ROOT / "results/sprint7"
OUTPUT = ROOT / "results/sprint9_11"
# Criterion: (run kind, whether a larger value is better).
CRITERIA = {
    "fnd_s": ("lifetime", True),
    "pdr": ("common_window", True),
    "delay_mean_s": ("common_window", False),
    "e_per_pkt_j": ("common_window", False),
}
SIGNIFICANCE = 0.05

PROTOCOL_NAMES = {"shortest_hop": "Shortest-hop", "mte": "MTE", "aodv": "AODV", "gear_lite": "GEAR"}
SCENARIO_NAMES = {
    "default": "Mặc định", "nodes50": "50 node", "nodes200": "200 node", "outside": "Sink ngoài",
    "fast": "T = 1 s", "slow": "T = 10 s", "battery2": "Pin 2 J",
}
# Criterion: (heading, unit, scale from SI, decimals).
DISPLAY = {
    "fnd_s": ("FND", "s", 1, 1),
    "pdr": ("PDR", "%", 100, 2),
    "delay_mean_s": ("Độ trễ", "ms", 1000, 1),
    "e_per_pkt_j": ("Năng lượng mỗi gói tin", "mJ", 1000, 3),
}


def criterion_values(
    frame: pd.DataFrame, scenario: str, criterion: str, seeds, protocols=SUPPORTED_PROTOCOLS,
) -> pd.DataFrame:
    """Return one row per seed and one column per protocol, rejecting gaps."""
    kind, _ = CRITERIA[criterion]
    rows = frame[(frame.family == "main") & (frame.scenario == scenario) & (frame.run_kind == kind)]
    if criterion == "fnd_s":
        exact = [Fraction(int(n), int(d)) for n, d in zip(rows.fnd_numerator, rows.fnd_denominator)]
        rows = rows.assign(fnd_s=pd.Series(exact, index=rows.index, dtype=object))
    table = rows.pivot(index="seed", columns="protocol", values=criterion).reindex(
        index=list(seeds), columns=list(protocols))
    if table.isna().any().any():
        raise ValueError(f"Incomplete {criterion} measurements for {scenario}")
    return table


def paired_test(differences: np.ndarray) -> dict:
    """Apply the Sprint 7 rule: paired t, plus a Wilcoxon check when |skew| > 1."""
    n = len(differences)
    skew, signed_rank = 0.0, None
    if n < 2:
        method, p = "insufficient pairs", None
    elif not differences.any():
        method, p = "all tied", 1.0
    elif np.all(differences == differences[0]):
        wins = int(np.sum(differences > 0))
        method, p = "exact sign", float(stats.binomtest(wins, n).pvalue)
    else:
        method, p = "paired t", float(stats.ttest_1samp(differences, 0).pvalue)
        skew = float(stats.skew(differences, bias=False))
        if abs(skew) > 1:
            signed_rank = float(stats.wilcoxon(differences, alternative="two-sided").pvalue)
    return dict(skew=skew, method=method, p_raw=p, wilcoxon_sensitivity_p=signed_rank)


def pairwise(frame: pd.DataFrame, scenarios, seeds, protocols=SUPPORTED_PROTOCOLS) -> pd.DataFrame:
    """Test second minus first for all protocol pairs, with one Holm family."""
    rows = []
    for scenario in scenarios:
        for criterion, (_, larger_is_better) in CRITERIA.items():
            values = criterion_values(frame, scenario, criterion, seeds, protocols)
            for first, second in combinations(protocols, 2):
                diff = (values[second] - values[first]).astype(float).to_numpy()
                n, mean, low, high = interval(diff)
                favored = second if (mean > 0) == larger_is_better else first
                rows.append(dict(
                    scenario=scenario, criterion=criterion, first=first, second=second, n=n,
                    mean_diff=mean, ci_low=low, ci_high=high, median_diff=float(np.median(diff)),
                    second_higher=int(np.sum(diff > 0)), ties=int(np.sum(diff == 0)),
                    second_lower=int(np.sum(diff < 0)), **paired_test(diff),
                    favored=favored if mean else None))
    table = pd.DataFrame(rows)
    table["p_holm"] = np.nan
    valid = table.p_raw.notna()
    if valid.any():
        table.loc[valid, "p_holm"] = holm(table.loc[valid, "p_raw"])
    table["better"] = table.favored.where(table.p_holm < SIGNIFICANCE, "")
    return table.drop(columns="favored")


def criteria_table(frame: pd.DataFrame, scenarios, seeds, protocols=SUPPORTED_PROTOCOLS) -> pd.DataFrame:
    """Mean, 95% CI and rank (1 is best) of each protocol on each criterion."""
    rows = []
    for scenario in scenarios:
        for criterion, (kind, larger_is_better) in CRITERIA.items():
            values = criterion_values(frame, scenario, criterion, seeds, protocols).astype(float)
            ranks = values.mean().rank(ascending=not larger_is_better, method="min").astype(int)
            for protocol in protocols:
                n, mean, low, high = interval(values[protocol])
                rows.append(dict(scenario=scenario, criterion=criterion, protocol=protocol, run_kind=kind,
                                 n=n, mean=mean, ci_low=low, ci_high=high, rank=ranks[protocol]))
    return pd.DataFrame(rows)


def loss_table(frame: pd.DataFrame, scenarios) -> pd.DataFrame:
    """Split undelivered packets into pending ones and drops by reason, in percent."""
    window = frame[(frame.family == "main") & (frame.run_kind == "common_window")]
    drops = window[[f"drops_{reason}" for reason in DROP_REASONS]].sum(axis=1)
    if (window.generated != window.delivered + window.pending + drops).any():
        raise ValueError("Packet outcomes do not add up to the generated packets")
    shares = window[["scenario", "protocol", "cutoff_s"]].assign(
        pending=100 * window.pending / window.generated, dropped=100 * drops / window.generated,
        **{reason: 100 * window[f"drops_{reason}"] / window.generated for reason in DROP_REASONS})
    rows = []
    for scenario in scenarios:
        for protocol in SUPPORTED_PROTOCOLS:
            group = shares[(shares.scenario == scenario) & (shares.protocol == protocol)]
            row = dict(scenario=scenario, protocol=protocol, n=len(group), cutoff_mean_s=group.cutoff_s.mean())
            for column in ("pending", "dropped", *DROP_REASONS):
                _, mean, low, high = interval(group[column])
                row.update({f"{column}_pct": mean, f"{column}_ci_low": low, f"{column}_ci_high": high})
            rows.append(row)
    return pd.DataFrame(rows)


def settled_pdr(frame: pd.DataFrame, scenarios, seeds) -> pd.DataFrame:
    """Repeat the paired tests with pending packets left out of the PDR.

    This sensitivity check was added after seeing the results. It keeps the
    same Holm family and returns only the PDR rows.
    """
    drops = frame[[f"drops_{reason}" for reason in DROP_REASONS]].sum(axis=1)
    pairs = pairwise(frame.assign(pdr=frame.delivered / (frame.delivered + drops)), scenarios, seeds)
    return pairs[pairs.criterion == "pdr"].reset_index(drop=True)


def pdr_gaps(losses: pd.DataFrame) -> pd.DataFrame:
    """Split the best-to-worst PDR gap of each scenario into pending packets and drops."""
    rows = []
    for scenario, group in losses.groupby("scenario", sort=False):
        group = group.set_index("protocol")
        undelivered = group.pending_pct + group.dropped_pct
        best, worst = undelivered.idxmin(), undelivered.idxmax()
        rows.append(dict(scenario=scenario, best=best, worst=worst, gap=undelivered[worst] - undelivered[best],
                         pending=group.pending_pct[worst] - group.pending_pct[best],
                         dropped=group.dropped_pct[worst] - group.dropped_pct[best]))
    return pd.DataFrame(rows)


def method_dependent(pairs: pd.DataFrame) -> pd.DataFrame:
    """Return tests whose verdict changes when skewed pairs use the Wilcoxon p-value."""
    p = pairs.wilcoxon_sensitivity_p.astype(float).fillna(pairs.p_raw)
    return pairs[(holm(p) < SIGNIFICANCE) != (pairs.p_holm < SIGNIFICANCE)]


def number(value: float, decimals: int, *, signed: bool = False) -> str:
    """Format a number with Vietnamese separators, without a sign on zero."""
    text = f"{value:{'+' if signed else ''},.{decimals}f}"
    if not text.strip("+-0.,"):
        text = text.lstrip("+-")
    return text.translate(str.maketrans(",.-", ".,−"))


def h2_conclusion(pairs: pd.DataFrame, losses: pd.DataFrame, settled: pd.DataFrame, expiry: dict) -> list[str]:
    """State what the complete Sprint 7 data say about hypothesis H2."""
    pdr = pairs[pairs.criterion == "pdr"]
    gaps = pdr_gaps(losses)
    widest = gaps.loc[gaps.gap.idxmax()]
    others = gaps.drop(gaps.gap.idxmax()).gap
    timeout = number(expiry["timeout_s"], 0)
    lines = [
        "### Độ lớn của chênh lệch PDR", "",
        f"Khoảng cách giữa PDR cao nhất và thấp nhất lớn nhất ở kịch bản {SCENARIO_NAMES[widest.scenario]}, "
        f"là {number(widest.gap, 2)} điểm phần trăm. Ở các kịch bản còn lại, khoảng cách từ "
        f"{number(others.min(), 2)} đến {number(others.max(), 2)} điểm. Các khoảng cách này nhỏ, nhưng "
        f"{int((pdr.better != '').sum())} trên {len(pdr)} phép so PDR vẫn có ý nghĩa thống kê. "
        "Vì vậy chỉ nên nói PDR gần nhau về độ lớn, không nên nói các giao thức như nhau.", "",
        "### Nguồn gốc của chênh lệch PDR", "",
        "Bảng dưới tách khoảng cách giữa giao thức có PDR cao nhất và thấp nhất thành phần do gói tin dở dang "
        "và phần do gói tin rơi. Các số tính theo điểm phần trăm.", "",
        "| Kịch bản | Cao nhất | Thấp nhất | Khoảng cách | Do dở dang | Do rơi |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for row in gaps.itertuples():
        lines.append(f"| {SCENARIO_NAMES[row.scenario]} | {PROTOCOL_NAMES[row.best]} | {PROTOCOL_NAMES[row.worst]} | "
                     f"{number(row.gap, 2)} | {number(row.pending, 2)} | {number(row.dropped, 2)} |")
    waiting = gaps[gaps.pending > gaps.dropped]
    names = ", ".join(SCENARIO_NAMES[s] for s in waiting.scenario)
    lines += [
        "", f"Ở {len(waiting)} kịch bản ({names}), khoảng cách chủ yếu do gói tin dở dang. "
        "Những gói tin này chưa bị ghi là rơi, chỉ là chưa tới sink khi cửa sổ đo kết thúc. "
        f"Nếu bỏ gói tin dở dang ra khỏi phép tính, số phép so PDR có ý nghĩa thống kê giảm từ "
        f"{int((pdr.better != '').sum())} xuống {int((settled.better != '').sum())}. "
        "Cách tính này được thêm sau khi đã xem số liệu nên chỉ dùng để kiểm tra độ nhạy, "
        "không thay cho PDR trong so sánh chính.",
    ]
    gear = settled[(settled["first"] == "mte") & (settled["second"] == "gear_lite")]
    before = pdr[(pdr["first"] == "mte") & (pdr["second"] == "gear_lite")]
    if (before.better == "mte").all() and (gear.better == "").all():
        lines.append(f"Khi đó, MTE không còn hơn GEAR một cách có ý nghĩa ở cả {len(gear)} kịch bản.")
    if widest.worst == "gear_lite":
        lines.append(f"Riêng ở kịch bản {SCENARIO_NAMES[widest.scenario]}, GEAR có PDR thấp nhất và kém "
                     f"{PROTOCOL_NAMES[widest.best]} {number(widest.gap, 2)} điểm phần trăm, trong đó "
                     f"{number(widest.pending, 2)} điểm là do gói tin dở dang.")

    slow = pdr[(pdr.scenario == "slow") & (pdr["first"] == "mte") & (pdr["second"] == "aodv")].iloc[0]
    lines += [
        "", "### Gói tin rơi của AODV", "",
        f"Khi T = 10 s, chênh lệch PDR giữa AODV và MTE là {number(100 * slow.mean_diff, 2, signed=True)} điểm "
        f"phần trăm (CI 95% từ {number(100 * slow.ci_low, 2)} đến {number(100 * slow.ci_high, 2)}, "
        f"p sau tinh chỉnh Holm {'dưới 0,001' if slow.p_holm < 0.001 else number(slow.p_holm, 3)}). "
        "Gần như toàn bộ chênh lệch này là gói tin rơi vì không có tuyến.", "",
    ]
    if expiry["affected"] and not expiry["affected_before_timeout"]:
        aodv = losses[(losses.protocol == "aodv") & (losses.no_route_pct > 0)]
        rest = expiry["runs"] - expiry["affected"] - expiry["short_runs"]
        lines += [
            f"AODV có kiểu rơi này ở {len(aodv)} kịch bản ({', '.join(SCENARIO_NAMES[s] for s in aodv.scenario)}). "
            f"Trong {expiry['runs']} lượt chạy AODV, có {expiry['affected']} lượt gặp và tất cả đều dài hơn "
            f"{timeout} s. Cả {expiry['short_runs']} lượt không dài quá {timeout} s đều không gặp. "
            f"Còn {rest} lượt dài hơn {timeout} s nhưng không gặp. "
            f"Điều này phù hợp với việc tuyến AODV hết hạn sau {timeout} s dù đang được dùng. "
            "Bước tinh chỉnh AODV sau này sẽ kiểm tra bằng cách bật gia hạn tuyến.", "",
        ]
    lines += [
        "### Kết luận", "",
        "H2 chỉ được ủng hộ một phần. PDR của các giao thức gần nhau về độ lớn. "
        "Tuy nhiên, khác biệt đã có trước khi node đầu tiên chết. Nó đến từ gói tin dở dang hoặc từ gói tin AODV "
        "rơi vì không có tuyến, còn đường cụt hầu như không góp phần. Mọi cửa sổ chung đều kết thúc đúng lúc node đầu tiên chết, "
        "nên dữ liệu này chưa cho biết PDR thay đổi thế nào sau đó.",
    ]
    return lines


def write_report(path: Path, pairs: pd.DataFrame, criteria: pd.DataFrame, losses: pd.DataFrame,
                 settled: pd.DataFrame, seeds, expiry: dict) -> None:
    """Write the Vietnamese handoff from the exported tables."""
    scenarios = list(dict.fromkeys(criteria.scenario))
    header = " | ".join(PROTOCOL_NAMES[p] for p in SUPPORTED_PROTOCOLS)
    align = " | ".join(["---:"] * len(SUPPORTED_PROTOCOLS))
    lines = [
        "# So sánh từng cặp giao thức trên bốn tiêu chí", "",
        f"Bảng này tính lại từ số đo của Sprint 7 trên {len(seeds)} seed ({min(seeds)}-{max(seeds)}), "
        "không chạy thêm mô phỏng. FND là lúc node đầu tiên hết pin, đo trong lượt chạy riêng của từng giao thức. "
        "PDR, độ trễ và năng lượng mỗi gói tin đo trên cửa sổ chung. Với mỗi seed, cửa sổ này bắt đầu từ lúc "
        "mạng chạy và kết thúc tại FND sớm nhất của bốn giao thức.", "",
        "## Kết quả theo tiêu chí", "",
        "Số trong bảng là trung bình, số trong ngoặc là CI 95%. "
        "Giá trị trung bình tốt nhất ở mỗi dòng được in đậm, dù chênh lệch có thể chưa có ý nghĩa thống kê.", "",
    ]
    for criterion, (title, unit, scale, decimals) in DISPLAY.items():
        lines += [f"### {title} ({unit})", ""]
        if criterion == "pdr":
            lines += ["PDR tính cả gói tin chưa tới sink khi cửa sổ đo kết thúc. "
                      "Mục về gói tin dở dang và gói tin rơi tách riêng hai loại này.", ""]
        lines += [f"| Kịch bản | {header} |", f"| --- | {align} |"]
        for scenario in scenarios:
            rows = criteria[(criteria.scenario == scenario) & (criteria.criterion == criterion)]
            cells = []
            for protocol in SUPPORTED_PROTOCOLS:
                row = rows[rows.protocol == protocol].iloc[0]
                mean = number(scale * row["mean"], decimals)
                mean = f"**{mean}**" if row["rank"] == 1 else mean
                ci = ("" if pd.isna(row.ci_low) else
                      f" ({number(scale * row.ci_low, decimals)} đến {number(scale * row.ci_high, decimals)})")
                cells.append(mean + ci)
            lines.append(f"| {SCENARIO_NAMES[scenario]} | {' | '.join(cells)} |")
        lines.append("")

    significant = int((pairs.better != "").sum())
    skewed = int(pairs.wilcoxon_sensitivity_p.notna().sum())
    lines += [
        "## Kiểm định từng cặp", "",
        f"Có {len(pairs)} phép so: 6 cặp × 4 tiêu chí × {len(scenarios)} kịch bản. "
        "Mỗi phép so dùng kiểm định t theo cặp trên cùng seed. "
        f"Giá trị p được tinh chỉnh Holm trên cả {len(pairs)} phép so, và {significant} phép so có p dưới 0,05. "
        "Bảng dưới ghi giao thức tốt hơn ở những phép so đó. "
        "Dấu = nghĩa là chưa đủ bằng chứng để nói hai giao thức khác nhau.", "",
        "Bảng không cho biết chênh lệch lớn hay nhỏ. Độ lớn nằm ở cột `mean_diff` của "
        "[pairwise.csv](pairwise.csv). CI trong file đó chưa tinh chỉnh cho nhiều phép so, "
        "nên có dòng CI không chứa 0 nhưng vẫn mang dấu =.", "",
    ]
    if skewed:
        changed = method_dependent(pairs)
        text = (f"Có {skewed} phép so có chênh lệch phân bố lệch nhiều (hệ số lệch có trị tuyệt đối trên 1). "
                "Khi thay bằng kiểm định Wilcoxon cho các phép so này, ")
        if len(changed):
            text += f"{len(changed)} kết luận thay đổi: " + "; ".join(
                f"{DISPLAY[r.criterion][0]} ở kịch bản {SCENARIO_NAMES[r.scenario]} giữa "
                f"{PROTOCOL_NAMES[r.first]} và {PROTOCOL_NAMES[r.second]}" for r in changed.itertuples()) + "."
        else:
            text += "không kết luận nào thay đổi."
        lines += [text, ""]
    for criterion, (title, *_) in DISPLAY.items():
        subset = pairs[pairs.criterion == criterion]
        combos = list(combinations(SUPPORTED_PROTOCOLS, 2))
        lines += [f"### Kiểm định {title if title.isupper() else title[0].lower() + title[1:]}", "",
                  "| Kịch bản | " + " | ".join(f"{PROTOCOL_NAMES[a]} và {PROTOCOL_NAMES[b]}" for a, b in combos) + " |",
                  "| --- | " + " | ".join(["---"] * len(combos)) + " |"]
        for scenario in scenarios:
            cells = []
            for first, second in combos:
                row = subset[(subset.scenario == scenario) & (subset["first"] == first)
                             & (subset["second"] == second)].iloc[0]
                cells.append(PROTOCOL_NAMES.get(row.better, "="))
            lines.append(f"| {SCENARIO_NAMES[scenario]} | {' | '.join(cells)} |")
        lines.append("")

    lines += [
        "## Gói tin dở dang và gói tin rơi", "",
        "Gói tin dở dang là gói tin đã được tạo nhưng chưa tới sink khi cửa sổ đo kết thúc, "
        "vì đang được truyền hoặc còn chờ ở một node. "
        "Gói tin rơi là gói tin bị mất hẳn. Các cột tính theo phần trăm số gói tin tạo ra.", "",
        "| Kịch bản | Giao thức | Dở dang | Rơi | Không có tuyến | Node chết | Đường cụt | Hết TTL |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in losses.itertuples():
        cells = (row.pending_pct, row.dropped_pct, row.no_route_pct, row.dead_pct, row.hole_pct, row.ttl_pct)
        lines.append(f"| {SCENARIO_NAMES[row.scenario]} | {PROTOCOL_NAMES[row.protocol]} | "
                     + " | ".join(number(value, 3) for value in cells) + " |")

    lines += ["", "## Kết luận cho giả thuyết H2", "",
              "H2 cho rằng PDR của các giao thức gần nhau khi kênh truyền lý tưởng, "
              "và khác biệt chủ yếu xuất hiện khi node bắt đầu chết hoặc khi gặp đường cụt.", ""]
    if set(scenarios) == set(SCENARIOS) and set(seeds) == set(SEEDS):
        lines += h2_conclusion(pairs, losses, settled, expiry)
    else:
        lines.append("Dữ liệu này không đủ 7 kịch bản và 30 seed của Sprint 7 nên chưa thể kết luận.")
    lines += [
        "", "## Tệp dữ liệu", "",
        "- [Kiểm định từng cặp](pairwise.csv). Cột `mean_diff` là giá trị của `second` trừ giá trị của `first`.",
        "- [Kiểm định PDR khi bỏ gói tin dở dang](pdr_settled.csv)",
        "- [Bốn tiêu chí theo kịch bản](criteria.csv)",
        "- [Gói tin dở dang và rơi](losses.csv). CI dùng phân phối t nên cận dưới có thể nhỏ hơn 0.",
        "- [Nguồn dữ liệu và mã băm](manifest.json)",
        "", "Chạy lại bằng lệnh `.venv/bin/python -m src.extended_analysis`.", "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def route_expiry(frame: pd.DataFrame) -> dict:
    """Count AODV windows with missing-route drops on either side of the route timeout."""
    runs = frame[(frame.family == "main") & (frame.protocol == "aodv") & (frame.run_kind == "common_window")]
    timeouts = {json.loads(text)["aodv"]["route_timeout_s"] for text in runs.config_json}
    if len(timeouts) != 1:
        raise ValueError("AODV measurements use more than one route timeout")
    timeout = timeouts.pop()
    affected, short = runs.drops_no_route > 0, runs.cutoff_s <= timeout
    return dict(timeout_s=timeout, runs=len(runs), affected=int(affected.sum()),
                short_runs=int(short.sum()), affected_before_timeout=int((affected & short).sum()))


def analyze(source: Path, output: Path) -> None:
    manifest, frame, _ = read_measurements(source)
    scenarios = [name for name in SCENARIOS if name in manifest["scenarios"]]
    seeds = manifest["seeds"]
    pairs = pairwise(frame, scenarios, seeds)
    criteria = criteria_table(frame, scenarios, seeds)
    losses = loss_table(frame, scenarios)
    settled = settled_pdr(frame, scenarios, seeds)
    tables = {"pairwise.csv": pairs, "pdr_settled.csv": settled, "criteria.csv": criteria, "losses.csv": losses}
    output.mkdir(parents=True, exist_ok=True)
    # Publish only after every file has been produced; the manifest goes last.
    with TemporaryDirectory(dir=output) as stage_name:
        stage = Path(stage_name)
        for name, table in tables.items():
            export(stage / name, table)
        write_report(stage / "README.md", pairs, criteria, losses, settled, seeds, route_expiry(frame))
        names = (*tables, "README.md")
        manifest = dict(
            measurements=file_hash(source / "measurements.csv"),
            packages={name: version(name) for name in ("scipy", "pandas", "numpy")},
            sources={name: file_hash(Path(__file__).with_name(name))
                     for name in ("extended_analysis.py", "sprint7_analysis.py")},
            tables={name: file_hash(stage / name) for name in names})
        for name in names:
            (stage / name).replace(output / name)
        atomic_json(output / "manifest.json", manifest)
    print(f"Wrote {len(pairs)} paired tests to {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.output_dir.resolve() == args.source.resolve():
        parser.error("Use an output directory separate from the source measurements")
    analyze(args.source, args.output_dir)


if __name__ == "__main__":
    main()
