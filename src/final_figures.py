from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

from .config import load_config
from .extended import CONFIG, SETTINGS
from .plots import PROTOCOLS as ORIGINAL, SCENARIO_LABELS
from .report_figures import (
    ALERT, GEAR, GRID, INK, STYLE, WIDTH, Measurements, alpha_curve, canvas, comma_axis, estimate, padded_figure,
    paired_bars, ring_summary, tint, vi,
)
from .sprint7_batch import ROOT, SCENARIOS, SEEDS

PROTOCOLS = {**ORIGINAL, "arpees": ("ARPEES", "#b0871f", "P")}
NODES = (("nodes50", "50 node"), ("default", "100 node"), ("nodes200", "200 node"))
SINK = (("default", "Sink ở tâm (50, 50)"), ("outside", "Sink ngoài vùng (110, 50)"))
INTERVAL = (("fast", "T = 1 s"), ("default", "T = 5 s"), ("slow", "T = 10 s"))
BATTERY = (("default", "0,5 J"), ("battery2", "2 J"))
RESULTS = ROOT / "results/final"


def place(j: int, step: float) -> float:
    return (j - (len(PROTOCOLS) - 1) / 2) * step


def markers() -> list[Line2D]:
    return [Line2D([], [], color=color, marker=marker, linestyle="none", label=name)
            for name, color, marker in PROTOCOLS.values()]


def draw_bars(ax, data, groups, kind, metric, scale, digits) -> None:
    top = 0.0
    for j, (protocol, (name, color, _)) in enumerate(PROTOCOLS.items()):
        for g, (scenario, _) in enumerate(groups):
            mean, half = estimate(data.values(scenario, protocol, kind, metric) * scale)
            x = g + place(j, .18)
            ax.bar(x, mean, .16, color=color, label=name if g == 0 else None)
            ax.errorbar(x, mean, half, color=INK, elinewidth=.9, capsize=2)
            ax.annotate(vi(mean, digits), (x, mean + half), xytext=(0, 2), textcoords="offset points",
                        ha="center", va="bottom", fontsize=7.2)
            top = max(top, mean + half)
    ax.set_ylim(0, top * 1.12)
    ax.grid(axis="y")
    ax.tick_params(axis="x", length=0)
    comma_axis(ax.yaxis)


def draw_points(ax, data, groups, kind, metric, scale, digits) -> None:
    for j, (protocol, (_, color, marker)) in enumerate(PROTOCOLS.items()):
        for g, (scenario, _) in enumerate(groups):
            mean, half = estimate(data.values(scenario, protocol, kind, metric) * scale)
            x = g + place(j, .18)
            ax.errorbar(x, mean, half, color=color, marker=marker, markersize=5.5, capsize=2.5, linestyle="none")
            ax.annotate(vi(mean, digits), (x, mean - half), xytext=(0, -5), textcoords="offset points",
                        ha="center", va="top", fontsize=7.2)
    low, high = ax.get_ylim()
    ax.set_ylim(low - .25 * (high - low), high + .06 * (high - low))
    ax.grid(axis="y")
    ax.tick_params(axis="x", length=0)
    comma_axis(ax.yaxis)


def protocol_bars(data, title, ylabel, groups, kind, metric, scale, digits):
    fig, ax = canvas(3.3, title)
    draw_bars(ax, data, groups, kind, metric, scale, digits)
    ax.set_xticks(range(len(groups)), [label for _, label in groups])
    ax.set_ylabel(ylabel)
    fig.legend(loc="outside lower center", ncols=5)
    return fig


def lifetime_with_pdr(data, title, groups, metric="fnd_s", unit="s", digits=0):
    fig = padded_figure(WIDTH, 4.9)
    upper, lower = fig.subplots(2, 1, sharex=True, height_ratios=(1.55, 1))
    upper.set_title(title, fontsize=10.5, fontweight="bold", pad=15)
    draw_bars(upper, data, groups, "lifetime", metric, 1, digits)
    draw_points(lower, data, groups, "lifetime", "pdr", 100, 1)
    upper.set_ylabel(f"FND ({unit})")
    lower.set_ylabel("PDR tới FND riêng (%)")
    lower.set_xticks(range(len(groups)), [label for _, label in groups])
    fig.legend(*upper.get_legend_handles_labels(), loc="outside lower center", ncols=5)
    return fig


def protocol_points(data, title, ylabel, groups, metric, scale, digits):
    fig, ax = canvas(3.3, title)
    draw_points(ax, data, groups, "common_window", metric, scale, digits)
    ax.set_xticks(range(len(groups)), [label for _, label in groups])
    ax.set_ylabel(ylabel)
    fig.legend(handles=markers(), loc="outside lower center", ncols=5)
    return fig


def rows_chart(title, labels, height):
    fig, ax = canvas(height, title)
    for row in range(len(labels) - 1):
        ax.axhline(row + .5, color=GRID, linewidth=.8)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_ylim(len(labels) - .5, -.5)
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    return fig, ax


def jain(data):
    fig, ax = rows_chart("Chỉ số công bằng Jain theo kịch bản", list(SCENARIO_LABELS.values()), 4.3)
    for j, (protocol, (_, color, marker)) in enumerate(PROTOCOLS.items()):
        for row, scenario in enumerate(SCENARIO_LABELS):
            mean, half = estimate(data.values(scenario, protocol, "common_window", "jain_energy"))
            ax.errorbar(mean, row + place(j, .16), xerr=half, color=color, marker=marker, markersize=5,
                        capsize=2, linestyle="none")
    ax.set_xlim(0, 1)
    ax.set_xlabel("Chỉ số công bằng Jain")
    comma_axis(ax.xaxis)
    fig.legend(handles=markers(), loc="outside lower center", ncols=5)
    return fig


def control_share(data):
    fig, ax = rows_chart("Tỷ lệ năng lượng điều khiển theo kịch bản", list(SCENARIO_LABELS.values()), 3.9)
    shown = ("aodv", "arpees", "gear_lite")
    for j, protocol in enumerate(shown):
        name, color, _ = PROTOCOLS[protocol]
        for row, scenario in enumerate(SCENARIO_LABELS):
            control, total = (data.values(scenario, protocol, "common_window", m) for m in ("e_ctrl_j", "e_total_j"))
            estimate(control)
            share = 100 * control.sum() / total.sum()
            y = row + (j - 1) * .27
            ax.barh(y, share, .24, color=color, label=name if row == 0 else None)
            ax.annotate(f"{vi(share, 1)}%", (share, y), xytext=(4, 0), textcoords="offset points", va="center",
                        fontsize=7.5)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Tỷ lệ năng lượng điều khiển (%)")
    fig.legend(loc="outside lower center", ncols=3)
    return fig


def gear_differences(pairs: pd.DataFrame, scenario: str, other: str) -> tuple[float, float]:
    rows = pairs[(pairs.scenario == scenario) & (pairs.criterion == "fnd_s")].set_index(["first", "second"])
    if (other, "gear_lite") in rows.index:
        row = rows.loc[(other, "gear_lite")]
        return row.mean_diff, (row.ci_high - row.ci_low) / 2
    row = rows.loc[("gear_lite", other)]
    return -row.mean_diff, (row.ci_high - row.ci_low) / 2


def rows_with_pdr(title, labels, height, data, scenarios, seeds_of):
    fig = padded_figure(WIDTH, height, top=.42)
    left, right = fig.subplots(1, 2, sharey=True, width_ratios=(1.7, 1))
    fig.suptitle(title, y=1 - .17 / height, fontsize=10.5, fontweight="bold")
    for ax in (left, right):
        for row in range(len(labels) - 1):
            ax.axhline(row + .5, color=GRID, linewidth=.8)
        ax.grid(axis="x")
        ax.tick_params(axis="y", length=0)
    left.set_yticks(range(len(labels)), labels)
    left.set_ylim(len(labels) - .5, -.5)
    for j, (protocol, (_, color, marker)) in enumerate(PROTOCOLS.items()):
        for row, scenario in enumerate(scenarios):
            mean, half = estimate(100 * data.values(scenario, protocol, "lifetime", "pdr"), seeds_of(scenario))
            right.errorbar(mean, row + place(j, .16), xerr=half, color=color, marker=marker, markersize=4.5,
                           capsize=1.5, linestyle="none")
    right.set_xlabel("PDR tới FND riêng (%)")
    comma_axis(right.xaxis)
    fig.legend(handles=markers(), loc="outside lower center", ncols=5)
    return fig, left


def paired_fnd(pairs, data):
    fig, ax = rows_with_pdr("Chênh lệch FND giữa GEAR và bốn giao thức còn lại", list(SCENARIO_LABELS.values()), 4.5,
                            data, list(SCENARIO_LABELS), lambda _: SEEDS)
    for j, (protocol, (_, color, marker)) in enumerate(PROTOCOLS.items()):
        if protocol == "gear_lite":
            continue
        for row, scenario in enumerate(SCENARIO_LABELS):
            mean, half = gear_differences(pairs, scenario, protocol)
            ax.errorbar(mean, row + place(j, .16), xerr=half, color=color, marker=marker, markersize=5,
                        capsize=2, linestyle="none")
    ax.axvline(0, color=INK, linewidth=1)
    ax.set_xlabel("FND của GEAR trừ giao thức kia (s)")
    comma_axis(ax.xaxis)
    return fig


def bottleneck_trend(bottleneck, data):
    forced = bottleneck[bottleneck.scenario == "nodes50"].set_index("seed").forced_sources
    life = pd.DataFrame({name: data.values("nodes50", name, "lifetime", "fnd_s") for name in PROTOCOLS})
    estimate(life.gear_lite)
    lost = life.drop(columns="gear_lite").gt(life.gear_lite, axis=0).any(axis=1)
    forced = forced.reindex(life.index)
    fig, ax = canvas(3.4, "FND của GEAR theo số nguồn bị buộc qua một node")
    for rows, color, marker, label in ((~lost, GEAR, "o", "GEAR có FND cao nhất"),
                                       (lost, ALERT, "X", "GEAR không có FND cao nhất")):
        ax.scatter(forced[rows], life.gear_lite[rows], s=40, marker=marker, color=color, edgecolor="white",
                   linewidth=.7, label=label)
    ax.set_xlim(left=-.5)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Số nguồn bị buộc qua một node")
    ax.set_ylabel("FND của GEAR (s)")
    comma_axis(ax.yaxis)
    ax.grid()
    fig.legend(loc="outside lower center", ncols=2)
    return fig


def windows(data, seed=SEEDS[0]):
    life = {p: data.values("default", p, "lifetime", "fnd_s")[seed] for p in PROTOCOLS}
    delivered = {p: data.values("default", p, "lifetime", "pdr")[seed] for p in PROTOCOLS}
    cutoff, count = min(life.values()), len(PROTOCOLS)
    fig, ax = canvas(3.9, f"Hai cửa sổ đo của seed {seed}")
    second = count + 1
    for start, shared in ((0, False), (second, True)):
        for j, (protocol, (name, color, _)) in enumerate(PROTOCOLS.items()):
            value = cutoff if shared else life[protocol]
            ax.barh(start + j, value, .62, color=tint(color) if shared else color)
            ax.annotate(name, (0, start + j), xytext=(-5, 0), textcoords="offset points", ha="right", va="center",
                        fontsize=8.5)
            if not shared:
                ax.annotate(f"{vi(value, 1)} s, PDR {vi(100 * delivered[protocol], 1)}%", (value, start + j), xytext=(4, 0), textcoords="offset points",
                            va="center", fontsize=8.5)
    ax.text(0, -.75, "Đến FND riêng", fontsize=9, fontweight="bold")
    ax.text(0, second - .7, "Cửa sổ chung", fontsize=9, fontweight="bold")
    ax.plot([cutoff, cutoff], [second - .4, second + count - .5], color=ALERT, linestyle=(0, (4, 2)), linewidth=1.4)
    ax.annotate(f"Cutoff: {vi(cutoff, 1)} s", (cutoff, second + (count - 1) / 2), xytext=(7, 0),
                textcoords="offset points", va="center", fontsize=8.5)
    ax.set_ylim(second + count - .4, -1.2)
    ax.set_xlim(0, max(life.values()) * 1.3)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Thời gian mô phỏng (s)")
    comma_axis(ax.xaxis)
    return fig


def residual_map(spatial, cfg):
    width, height = cfg["area"]
    low = np.floor(20 * spatial.mean_j.min()) / 20
    fig = padded_figure(WIDTH, 5.5, top=.48)
    axes = fig.subplots(2, 3, sharex=True, sharey=True)
    for ax, (protocol, (name, _, _)) in zip(axes.flat, PROTOCOLS.items()):
        cells = np.full((5, 5), np.nan)
        for row in spatial[spatial.protocol == protocol].itertuples():
            cells[row.y_bin, row.x_bin] = row.mean_j
        if np.isnan(cells).any():
            raise ValueError(f"{protocol}: the residual-energy map has empty cells")
        image = ax.imshow(cells, origin="lower", extent=(0, width, 0, height), cmap="Oranges_r", vmin=low,
                          vmax=cfg["e0_joule"], interpolation="nearest")
        for (y, x), value in np.ndenumerate(cells):
            dark = value < low + .42 * (cfg["e0_joule"] - low)
            ax.text((x + .5) * width / 5, (y + (.2 if x == y == 2 else .5)) * height / 5, vi(value, 2), ha="center",
                    va="center", fontsize=7.2, color="white" if dark else INK)
        ax.plot(*cfg["sink"], "D", color="white", markeredgecolor="black", markersize=5)
        ax.set_title(name, fontsize=9.5, fontweight="bold")
        ax.spines[["top", "right"]].set_visible(True)
        ax.set_xticks(range(0, 101, 50))
        ax.set_yticks(range(0, 101, 50))
        ax.set_xlabel("x (m)")
        ax.xaxis.set_tick_params(labelbottom=True)
    for ax in axes[:, 0]:
        ax.set_ylabel("y (m)")
    axes[1, 2].set_axis_off()
    bar = fig.colorbar(image, ax=axes, location="bottom", shrink=.7, aspect=32, label="Pin còn lại (J)")
    comma_axis(bar.ax.xaxis)
    fig.suptitle("Pin còn lại trung bình theo vị trí", y=.965, fontsize=10.5, fontweight="bold")
    return fig


def after_times(after, data):
    stages = (("fnd_s", "FND", "o", 8), ("partition_s", "Mạng bị chia cắt", "s", -15), ("end_s", "Lúc dừng", "D", 8))
    title, height = "Các mốc thời gian sau FND và PDR tới FND", 3.8
    fig = padded_figure(WIDTH, height, top=.42)
    left, right = fig.subplots(1, 2, sharey=True, width_ratios=(2.4, 1))
    fig.suptitle(title, y=1 - .17 / height, fontsize=10.5, fontweight="bold")
    for row, (protocol, (_, color, _)) in enumerate(PROTOCOLS.items()):
        runs = after[after.protocol == protocol].set_index("seed")
        stats = [estimate(runs[metric]) for metric, *_ in stages]
        left.plot([stats[0][0], stats[-1][0]], [row, row], color=tint(color), linewidth=3, zorder=1)
        for (mean, half), (_, _, marker, offset) in zip(stats, stages):
            left.errorbar(mean, row, xerr=half, color=color, marker=marker, markersize=6, capsize=3, linestyle="none")
            left.annotate(vi(mean), (mean, row), xytext=(0, offset), textcoords="offset points", ha="center",
                          fontsize=7.5)
        mean, half = estimate(100 * data.values("default", protocol, "lifetime", "pdr"))
        right.errorbar(mean, row, xerr=half, color=color, marker="o", markersize=6, capsize=3, linestyle="none")
        right.annotate(vi(mean, 1), (mean, row), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=7.5)
    for ax in (left, right):
        for row in range(len(PROTOCOLS) - 1):
            ax.axhline(row + .5, color=GRID, linewidth=.8)
        ax.grid(axis="x")
        ax.tick_params(axis="y", length=0)
        comma_axis(ax.xaxis)
    left.set_yticks(range(len(PROTOCOLS)), [name for name, _, _ in PROTOCOLS.values()])
    left.set_ylim(len(PROTOCOLS) - .5, -.5)
    left.set_xlim(left=0)
    left.set_xlabel("Thời gian mô phỏng (s)")
    right.set_xlabel("PDR tới FND riêng (%)")
    fig.legend(handles=[Line2D([], [], color=INK, marker=marker, linestyle="none", label=label)
                        for _, label, marker, _ in stages], loc="outside lower center", ncols=3)
    return fig


def after_delivered(after):
    fig, ax = canvas(3.1, "Số gói tin tới sink tới lúc dừng")
    top = 0.0
    for j, (protocol, (_, color, _)) in enumerate(PROTOCOLS.items()):
        mean, half = estimate(after[after.protocol == protocol].set_index("seed").delivered)
        ax.bar(j, mean, .6, color=color)
        ax.errorbar(j, mean, half, color=INK, elinewidth=.9, capsize=3)
        ax.annotate(vi(mean), (j, mean + half), xytext=(0, 2), textcoords="offset points", ha="center", fontsize=8.5)
        top = max(top, mean + half)
    ax.set_xticks(range(len(PROTOCOLS)), [name for name, _, _ in PROTOCOLS.values()])
    ax.set_ylim(0, top * 1.12)
    ax.set_ylabel("Gói tin tới sink")
    ax.grid(axis="y")
    ax.tick_params(axis="x", length=0)
    comma_axis(ax.yaxis)
    return fig


def sensitivity(runs):
    own = runs[runs.run_kind == "lifetime"]
    data = Measurements(runs.assign(family="main"))
    seeds = {setting: sorted(own[own.scenario == setting].seed.unique()) for setting in SETTINGS}
    fig, ax = rows_with_pdr("FND và PDR theo thiết lập của mô hình",
                            [label.replace("`", "") for _, label in SETTINGS.values()], 6.8, data, list(SETTINGS),
                            seeds.get)
    for j, (protocol, (_, color, marker)) in enumerate(PROTOCOLS.items()):
        for row, setting in enumerate(SETTINGS):
            mean, half = estimate(data.values(setting, protocol, "lifetime", "fnd_s"), seeds[setting])
            ax.errorbar(mean, row + place(j, .16), xerr=half, color=color, marker=marker, markersize=4.5, capsize=1.5,
                        linestyle="none")
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator([50, 100, 200, 500, 1000, 2000, 5000, 10000]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: vi(value)))
    ax.tick_params(axis="x", labelsize=7.5)
    ax.set_xlabel("FND (s), thang logarit")
    return fig


def figures(folder: Path, cfg: dict):
    frame = pd.read_csv(folder / "measurements.csv").assign(family="main")
    interval_s = frame.scenario.map(lambda name: SCENARIOS[name].get("send_interval_s", cfg["send_interval_s"]))
    data = Measurements(frame.assign(fnd_round=frame.fnd_s / interval_s))
    after, alpha = pd.read_csv(folder / "after_fnd.csv"), pd.read_csv(folder / "alpha.csv")
    ring = ring_summary(pd.read_csv(folder / "residual_energy.csv"), cfg["sink"], cfg["radius_m"])
    trials = pd.read_csv(folder / "report/ablation.csv")
    mte = estimate(data.values("default", "mte", "lifetime", "fnd_s"))[0]

    yield "windows", windows(data)
    yield "fnd_nodes", lifetime_with_pdr(data, "FND và PDR theo số node", NODES)
    yield "fnd_sink", lifetime_with_pdr(data, "FND và PDR theo vị trí sink", SINK)
    yield "fnd_interval", lifetime_with_pdr(data, "FND và PDR theo chu kỳ gửi", INTERVAL, "fnd_round", "vòng")
    yield "fnd_battery", lifetime_with_pdr(data, "FND và PDR theo pin ban đầu", BATTERY)
    yield "paired_fnd", paired_fnd(pd.read_csv(folder / "pairwise.csv"), data)
    yield "bottleneck_trend", bottleneck_trend(pd.read_csv(folder / "report/bottleneck.csv"), data)
    yield "energy_nodes", protocol_bars(data, "Năng lượng mỗi gói tin theo số node", "Năng lượng (mJ)", NODES,
                                        "common_window", "e_per_pkt_j", 1e3, 2)
    yield "delay_sink", protocol_bars(data, "Độ trễ trung bình theo vị trí sink", "Độ trễ (ms)", SINK,
                                      "common_window", "delay_mean_s", 1e3, 0)
    yield "pdr_sink", protocol_points(data, "Tỷ lệ phân phát gói tin theo vị trí sink",
                                      "Tỷ lệ phân phát gói tin (%)", SINK, "pdr", 100, 2)
    yield "jain", jain(data)
    yield "control_share", control_share(data)
    yield "sink_ring", paired_bars(
        [(name, color, [estimate(ring.loc[p, column]) for column in ("ring_mean", "busiest")])
         for p, (name, color, _) in PROTOCOLS.items()],
        "Năng lượng đã tiêu quanh sink theo giao thức", "Năng lượng đã tiêu (J)",
        (f"Trung bình trong bán kính {cfg['radius_m']} m", "Node bận nhất"), digits=3)
    for name, metric, title, ylabel, scale, digits in (
        ("life_hops", "hops_mean", "Số hop trung bình theo giao thức", "Số hop", 1, 2),
        ("life_energy", "e_per_pkt_j", "Năng lượng mỗi gói tin theo giao thức", "Năng lượng (mJ)", 1e3, 2),
        ("life_delay", "delay_mean_s", "Độ trễ trung bình theo giao thức", "Độ trễ (ms)", 1e3, 1),
    ):
        yield name, paired_bars(
            [(label, color, [estimate(data.values("default", p, kind, metric) * scale)
                             for kind in ("common_window", "lifetime")])
             for p, (label, color, _) in PROTOCOLS.items()],
            title, ylabel, ("Cửa sổ chung", "Đến FND riêng"), digits=digits)
    yield "residual_map", residual_map(pd.read_csv(folder / "spatial.csv"), cfg)
    yield "alpha_fnd", alpha_curve(alpha, "lifetime_fnd_s", "FND của GEAR theo α", "FND (s)", 1, reference=mte)
    yield "alpha_delay", alpha_curve(alpha, "delay_mean_s", "Độ trễ của GEAR theo α", "Độ trễ (ms)", 1000)
    yield "ablation", paired_bars(
        [(label, GEAR, [estimate(trials[(trials.alpha == value) & (trials.theta == theta)].set_index("seed").fnd_s)
                        for theta in (0.0, 0.2)]) for value, label in ((1.0, "α = 1"), (.25, "α = 0,25"))],
        "FND của GEAR theo α và θ", "FND (s)", ("θ = 0", "θ = 0,2"), digits=1, reference=(mte, "MTE"))
    yield "after_times", after_times(after, data)
    yield "after_delivered", after_delivered(after)
    yield "sensitivity", sensitivity(pd.read_csv(folder / "extended/runs.csv"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw the five-protocol figures from the final results.")
    parser.add_argument("--data-dir", type=Path, default=RESULTS)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "figures/final")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    with matplotlib.rc_context(STYLE):
        for name, fig in figures(args.data_dir, load_config(CONFIG)):
            FigureCanvasAgg(fig).print_png(args.output_dir / f"{name}.png")
            count += 1
    print(f"Wrote {count} figures to {args.output_dir}")


if __name__ == "__main__":
    main()
