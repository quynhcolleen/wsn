"""Render the Sprint 7 figures from seed-level summary tables."""

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

PROTOCOLS = {
    "shortest_hop": ("Shortest-hop", "#2773a5", "o"),
    "mte": ("MTE", "#b35d16", "s"),
    "aodv": ("AODV", "#8151a4", "^"),
    "gear_lite": ("GEAR", "#007966", "D"),
}
SCENARIO_LABELS = {"default": "Mặc định", "nodes50": "50 node", "nodes200": "200 node",
                   "outside": "Sink ngoài", "fast": "T = 1 s", "slow": "T = 10 s", "battery2": "2 J"}
CORE = [
    ("lifetime", "fnd_s", "Thời gian đến FND (s)", 1),
    ("lifetime", "fnd_round", "Số vòng đến FND", 1),
    ("common_window", "pdr", "Tỷ lệ phân phát gói tin (%)", 100),
    ("common_window", "delay_mean_s", "Độ trễ (ms)", 1000),
    ("common_window", "e_per_pkt_j", "Năng lượng mỗi gói tin được phân phát (mJ)", 1000),
    ("common_window", "e_total_j", "Tổng năng lượng ở cửa sổ chung (J)", 1),
]


def sheet(path, title, panels, groups, labels, table, n, *, bars=False):
    columns = 2
    rows = (len(panels) + 1) // columns
    fig = Figure(figsize=(12, 2.9 * rows + 1.0), dpi=155, layout="constrained")
    axes = fig.subplots(rows, columns, squeeze=False)
    table = table.set_index(["run_kind", "metric", "configuration", "scenario"]).sort_index()
    x = np.arange(len(groups))
    for ax, (kind, metric, label, scale) in zip(axes.flat, panels):
        ax.set_title(label, loc="left", fontsize=11, fontweight="bold")
        for j, (protocol, (name, color, marker)) in enumerate(PROTOCOLS.items()):
            subset = table.loc[(kind, metric, protocol)].reindex(groups)
            means = subset["mean"].to_numpy(float) * scale
            # The t intervals are symmetric. Use one half-width per bar, even for a single scenario.
            half = (subset.ci_high - subset.ci_low).to_numpy(float) * scale / 2
            # Every plotted metric is nonnegative, so the lower whisker stops at zero.
            # Plain lists avoid NumPy's array-to-scalar deprecation inside matplotlib for one group.
            errors = np.vstack([np.minimum(half, np.maximum(means, 0)), half]).tolist()
            position = x + (j - 1.5) * (.19 if bars else .105)
            if bars and metric != "pdr":
                ax.bar(position, means, width=.17, color=color, yerr=errors,
                       error_kw={"ecolor": "#303030", "elinewidth": .9, "capsize": 2})
            else:
                # PDR stays near 100 %; points on a fitted axis keep small gaps visible.
                ax.errorbar(position, means, yerr=errors, color=color, marker=marker,
                            linestyle="none", markersize=5, capsize=3)
            for xp, yp, count in zip(position, means, subset.n):
                if 0 < count < n and np.isfinite(yp):
                    ax.annotate(f"n={int(count)}", (xp, yp), xytext=(0, 6),
                                textcoords="offset points", fontsize=7, ha="center")
        ax.set_xticks(x, labels, fontsize=8)
        ax.set_xlim(-0.45, len(groups)-0.55)
        ax.grid(axis="y", alpha=.23)
        ax.spines[["right", "top"]].set_visible(False)
        ax.tick_params(axis="y", labelsize=8)
    for ax in list(axes.flat)[len(panels):]:
        ax.set_axis_off()
    handles = [Patch(color=c, label=name) if bars else Line2D([], [], linestyle="none", marker=m, color=c, label=name)
               for name, c, m in PROTOCOLS.values()]
    fig.legend(handles=handles, loc="outside lower center", ncols=4, frameon=False)
    fig.suptitle(f"{title}\n{n} seed dùng chung - Trung bình và CI 95%", fontsize=14)
    FigureCanvasAgg(fig).print_png(path)


def sweep_plot(path, table, n):
    fig = Figure(figsize=(9, 8), dpi=155, layout="constrained")
    axes = fig.subplots(3, sharex=True)
    x = table.alpha.to_numpy(float)
    for ax, metric, label, scale in zip(axes, ("lifetime_fnd_s", "pdr", "delay_mean_s"),
                                        ("FND riêng (s)", "PDR chung (%)", "Độ trễ chung (ms)"), (1, 100, 1000)):
        y = table[metric].to_numpy(float) * scale
        ax.fill_between(x, table[metric+"_lo"].to_numpy(float)*scale,
                        table[metric+"_hi"].to_numpy(float)*scale, color="#007966", alpha=.17)
        ax.plot(x, y, "o-", color="#007966")
        chosen = table.selected.to_numpy(bool)
        if chosen.any():
            ax.scatter(x[chosen], y[chosen], marker="*", s=150, color="#a04b0b", zorder=5, label="α được chọn")
        if metric == "pdr":
            ax.axhline(table.threshold.iloc[0]*100, linestyle="--", color="#8151a4", label="Ngưỡng PDR")
            ax.legend(frameon=False, fontsize=8)
        ax.set_ylabel(label)
        ax.grid(alpha=.2)
        ax.spines[["right", "top"]].set_visible(False)
    axes[-1].set_xticks(x)
    axes[-1].set_xlabel("Trọng số khoảng cách α")
    fig.suptitle(f"Độ nhạy GEAR theo α - Kịch bản mặc định\n{n} seed - Trung bình và CI 95%")
    FigureCanvasAgg(fig).print_png(path)


def effect_plot(path, pairs, groups, n):
    fig = Figure(figsize=(10, 5.8), dpi=155, layout="constrained")
    ax = fig.subplots()
    yy = np.arange(len(groups))
    for j, protocol in enumerate(("shortest_hop", "mte", "aodv")):
        name, color, marker = PROTOCOLS[protocol]
        data = pairs[pairs.baseline == protocol].set_index("scenario").loc[groups]
        mean = data.mean_diff_s.to_numpy(float)
        xl = data.ci_low.to_numpy(float)
        xh = data.ci_high.to_numpy(float)
        ax.errorbar(mean, yy + (j-1)*.21, xerr=np.maximum([mean-xl, xh-mean], 0),
                    fmt=marker, label=name, color=color, capsize=3)
    ax.set_yticks(yy, [SCENARIO_LABELS.get(s, s) for s in groups])
    ax.invert_yaxis()
    ax.axvline(0, color="0.35", linewidth=1)
    ax.grid(axis="x", alpha=.2)
    ax.legend(frameon=False, ncols=3, loc="upper right")
    ax.set_xlabel("FND của GEAR trừ FND giao thức cơ sở (s)")
    fig.suptitle(f"Chênh lệch tuổi thọ theo cặp - {len(groups)} cấu hình chính\n{n} cặp seed mỗi cấu hình - CI 95%")
    FigureCanvasAgg(fig).print_png(path)


def heatmap(path, spatial, manifest):
    fig = Figure(figsize=(13, 7.4), dpi=155, layout="constrained")
    axes = fig.subplots(2, 4, sharex=True, sharey=True)
    width, height = manifest["base"]["area"]
    sink = manifest["base"]["sink"]
    nseeds = len(manifest["seeds"])
    for axes_row, metric, maximum, cmap, label in zip(
        axes, ("mean_j", "half_width_j"), (manifest["base"]["e0_joule"], spatial.half_width_j.max()),
        ("viridis", "magma"), ("Năng lượng trung bình (J)", "Nửa độ rộng CI 95% (J)"),
    ):
        for ax, (protocol, (name, _, _)) in zip(axes_row, PROTOCOLS.items()):
            grid = spatial[spatial.protocol == protocol]
            cells = np.full((5, 5), np.nan)
            for row in grid.itertuples():
                cells[row.y_bin, row.x_bin] = getattr(row, metric)
            im = ax.imshow(cells, origin="lower", extent=(0, width, 0, height),
                           cmap=cmap, vmin=0, vmax=maximum if maximum > 0 else 1, interpolation="nearest")
            ax.scatter(*sink, marker="D", c="white", edgecolor="black", s=32)
            if metric == "mean_j":
                ax.set_title(name)
            else:
                ax.set_xlabel("x (m)")
                for row in grid.itertuples():
                    ax.text((row.x_bin+.5)*width/5, (row.y_bin+.5)*height/5, str(row.n),
                            ha="center", va="center", color="white", fontsize=7,
                            bbox=dict(facecolor="black", edgecolor="none", alpha=.45, pad=.5))
        axes_row[0].set_ylabel("y (m)")
        fig.colorbar(im, ax=list(axes_row), shrink=.85, label=label)
    fig.suptitle(f"Pin còn lại tại cutoff chung của từng seed - Kịch bản mặc định\n"
                 f"{nseeds} seed - Hình thoi: sink - Số trong ô: số seed đóng góp")
    FigureCanvasAgg(fig).print_png(path)


def render(directory, summary, pairs, alpha, spatial, manifest):
    directory.mkdir(parents=True, exist_ok=True)
    n = len(manifest["seeds"])
    main = summary[summary.family == "main"]
    present = list(manifest["scenarios"])
    for filename, title, scenarios, labels in (
        ("nodes", "Ảnh hưởng của số node cảm biến", ["nodes50", "default", "nodes200"], ["50 node", "100 node", "200 node"]),
        ("interval", "Ảnh hưởng của chu kỳ phát", ["fast", "default", "slow"], ["1 s", "5 s", "10 s"]),
        ("sink", "Ảnh hưởng của vị trí sink", ["default", "outside"], ["Tâm (50, 50)", "Ngoài (110, 50)"]),
        ("battery", "Ảnh hưởng của pin ban đầu", ["default", "battery2"], ["0,5 J", "2 J"]),
    ):
        entries = [(s, label) for s, label in zip(scenarios, labels) if s in present]
        if entries:
            sheet(directory / (filename+".png"), title, CORE, [e[0] for e in entries],
                  [e[1] for e in entries], main, n, bars=True)
    labels = [SCENARIO_LABELS.get(s, s) for s in present]
    sheet(directory / "energy.png", "Năng lượng và chi phí điều khiển", [
        ("lifetime", "e_total_j", "Năng lượng đến FND riêng (J)", 1),
        ("common_window", "e_ctrl_j", "Năng lượng điều khiển chung (J)", 1),
        ("common_window", "e_data_j", "Năng lượng dữ liệu chung (J)", 1),
        ("common_window", "control_bit_ratio", "Bit điều khiển / bit dữ liệu đã phát", 1),
        ("common_window", "jain_energy", "Chỉ số công bằng Jain của năng lượng đã tiêu hao", 1),
        ("common_window", "std_eres", "Độ lệch chuẩn pin còn lại (J)", 1),
    ], present, labels, main, n)
    sheet(directory / "routing.png", "Chuyển tiếp và trạng thái gói tin tại cutoff", [
        ("common_window", "hops_mean", "Số hop mỗi gói tin được phân phát", 1),
        ("common_window", "pending_pct", "Gói tin đang chờ hoặc đang phát (%)", 1),
        ("common_window", "drops_pct", "Tổng tỷ lệ gói tin rơi (%)", 1),
        ("common_window", "drops_hole", "Gói tin rơi ở vùng trống (gói tin/lượt)", 1),
        ("common_window", "drops_ttl", "Gói tin rơi do hết TTL (gói tin/lượt)", 1),
        ("common_window", "drops_dead", "Gói tin rơi do node chết (gói tin/lượt)", 1),
        ("common_window", "drops_no_route", "Gói tin rơi do thiếu tuyến (gói tin/lượt)", 1),
    ], present, labels, main, n)
    effect_plot(directory / "paired_fnd.png", pairs, present, n)
    if not alpha.empty:
        sweep_plot(directory / "alpha.png", alpha, n)
    if not spatial.empty:
        heatmap(directory / "residual_energy.png", spatial, manifest)
