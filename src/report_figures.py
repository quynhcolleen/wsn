"""Draw the single-message figures used in the Vietnamese report."""

from __future__ import annotations

import argparse
from math import cos, dist, pi, sin
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.layout_engine import ConstrainedLayoutEngine
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch, Patch, Rectangle
from matplotlib.ticker import FuncFormatter

from .config import load_config
from .plots import PROTOCOLS, SCENARIO_LABELS
from .radio import e_rx, e_tx
from .report_data import OUTPUT, forced_sources, scenario_network
from .sprint7_analysis import interval
from .sprint7_batch import ROOT, SEEDS

INK, MUTED, GRID, PALE = "#26323d", "#5b6770", "#d9dee2", "#eef1f3"
ALERT, GEAR = "#c0392b", PROTOCOLS["gear_lite"][1]
STYLE = {
    "font.family": ["Arial", "Liberation Sans", "DejaVu Sans"], "mathtext.fontset": "custom",
    "mathtext.rm": "Arial", "mathtext.it": "Arial:italic", "mathtext.bf": "Arial:bold",
    "font.size": 9, "axes.labelsize": 9, "legend.fontsize": 8.5,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "text.color": INK, "axes.labelcolor": INK,
    "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": MUTED, "axes.spines.top": False,
    "axes.spines.right": False, "axes.axisbelow": True, "grid.color": GRID, "legend.frameon": False,
}
WIDTH = 6.3


def vi(value: float, digits: int = 0) -> str:
    """Format a number with Vietnamese separators."""
    whole, _, rest = f"{value:,.{digits}f}".replace("-", "−").partition(".")
    gap = "\u00a0" if sum(c.isdigit() for c in whole) > 4 else ""
    return whole.replace(",", gap) + ("," + rest if rest else "")


def comma_axis(axis) -> None:
    def label(value, _):
        text = f"{round(value, 6):.6f}".rstrip("0").rstrip(".")
        return vi(value, len(text.partition(".")[2]))
    axis.set_major_formatter(FuncFormatter(label))


def padded_figure(width: float, height: float, *, top: float = .13) -> Figure:
    """Reserve blank space, in inches, above the chart title."""
    engine = ConstrainedLayoutEngine(rect=(0, 0, 1, 1 - top / height))
    return Figure(figsize=(width, height), dpi=300, layout=engine)


def canvas(height: float, title: str, *, width: float = WIDTH):
    fig = padded_figure(width, height)
    ax = fig.subplots()
    ax.set_title(title, fontsize=10.5, fontweight="bold", pad=15)
    return fig, ax


def tint(color: str, strength: float = .38) -> tuple:
    rgb = np.array(matplotlib.colors.to_rgb(color))
    return tuple(1 - strength * (1 - rgb))


# --- Data access -----------------------------------------------------------------------------

def estimate(values: pd.Series, seeds=SEEDS) -> tuple[float, float]:
    """Return the mean and the 95% half-width of one value per expected seed."""
    if sorted(values.index) != sorted(seeds) or values.isna().any():
        raise ValueError(f"{values.name}: expected one value for each of {len(seeds)} seeds")
    _, mean, low, high = interval(values)
    return mean, 0.0 if low is None else (high - low) / 2


class Measurements:
    def __init__(self, frame: pd.DataFrame) -> None:
        self.main = frame[frame.family == "main"]

    def values(self, scenario: str, protocol: str, kind: str, metric: str) -> pd.Series:
        rows = self.main[(self.main.scenario == scenario) & (self.main.protocol == protocol)
                         & (self.main.run_kind == kind)]
        return rows.set_index("seed")[metric]


def ring_summary(nodes: pd.DataFrame, sink: tuple, radius: float) -> pd.DataFrame:
    """Per protocol and seed: mean energy spent in the sink's range and by the busiest sensor."""
    nodes = nodes.assign(spent=nodes.e0 - nodes.residual_j,
                         near=np.hypot(nodes.x - sink[0], nodes.y - sink[1]) <= radius)
    keys = ["protocol", "seed"]
    return pd.DataFrame(dict(ring_mean=nodes[nodes.near].groupby(keys).spent.mean(),
                             busiest=nodes.groupby(keys).spent.max()))


def hop_energy(distance: float, hops: int, bits: int, radio: dict) -> dict[str, float]:
    """Sensor energy for one packet on equal hops; the sink receives for free."""
    electronics = e_rx(bits, e_elec=radio["e_elec"])
    total_tx = hops * e_tx(bits, distance / hops, **radio)
    return dict(tx_electronics=hops * electronics, rx_electronics=(hops - 1) * electronics,
                amplifier=total_tx - hops * electronics)


# --- Statistical charts ----------------------------------------------------------------------

def protocol_bars(data, title, ylabel, groups, kind, metric, *, scale=1.0, digits=0, height=3.3):
    """Compare the four protocols within each group."""
    fig, ax = canvas(height, title)
    top = 0.0
    for j, (protocol, (name, color, _)) in enumerate(PROTOCOLS.items()):
        stats = [estimate(data.values(s, protocol, kind, metric) * scale) for s, _ in groups]
        for g, (mean, half) in enumerate(stats):
            x = g + (j - 1.5) * .205
            ax.bar(x, mean, .185, color=color, label=name if g == 0 else None)
            ax.errorbar(x, mean, half, color=INK, elinewidth=.9, capsize=2)
            ax.annotate(vi(mean, digits), (x, mean + half), xytext=(0, 2), textcoords="offset points",
                        ha="center", va="bottom", fontsize=8)
            top = max(top, mean + half)
    ax.set_xticks(range(len(groups)), [label for _, label in groups])
    ax.set_ylim(0, top * 1.1)
    ax.set_ylabel(ylabel)
    ax.grid(axis="y")
    ax.tick_params(axis="x", length=0)
    comma_axis(ax.yaxis)
    fig.legend(loc="outside lower center", ncols=4)
    return fig


def paired_bars(entries, title, ylabel, states, *, digits=0, height=3.3, reference=None):
    """Compare two states of each entry: a pale bar and a solid bar of the same hue."""
    fig, ax = canvas(height, title)
    top = 0.0
    for g, (_, color, stats) in enumerate(entries):
        for j, (mean, half) in enumerate(stats):
            x = g + (j - .5) * .37
            ax.bar(x, mean, .34, color=color if j else tint(color))
            ax.errorbar(x, mean, half, color=INK, elinewidth=.9, capsize=2.5)
            ax.annotate(vi(mean, digits), (x, mean + half), xytext=(0, 2), textcoords="offset points",
                        ha="center", va="bottom", fontsize=8.5)
            top = max(top, mean + half)
    if reference is not None:
        ax.axhline(reference[0], color=PROTOCOLS["mte"][1], linestyle=(0, (4, 3)), linewidth=1.3)
    ax.set_xticks(range(len(entries)), [name for name, _, _ in entries])
    ax.set_ylim(0, top * 1.12)
    ax.set_ylabel(ylabel)
    ax.grid(axis="y")
    ax.tick_params(axis="x", length=0)
    comma_axis(ax.yaxis)
    same = len({color for _, color, _ in entries}) == 1
    shade = entries[0][1] if same else MUTED
    handles = [Patch(color=tint(shade), label=states[0]), Patch(color=shade, label=states[1])]
    if reference is not None:
        handles.append(Line2D([], [], color=PROTOCOLS["mte"][1], linestyle=(0, (4, 3)), label=reference[1]))
    fig.legend(handles=handles, loc="outside lower center", ncols=len(handles))
    return fig


def pdr_sink(data):
    groups = (("default", "Sink ở tâm (50, 50)"), ("outside", "Sink ngoài vùng (110, 50)"))
    fig, ax = canvas(3.3, "Tỷ lệ phân phát gói tin theo vị trí sink")
    for j, (protocol, (name, color, marker)) in enumerate(PROTOCOLS.items()):
        for g, (scenario, _) in enumerate(groups):
            mean, half = estimate(data.values(scenario, protocol, "common_window", "pdr") * 100)
            x = g + (j - 1.5) * .2
            ax.errorbar(x, mean, half, color=color, marker=marker, markersize=6, capsize=3,
                        linestyle="none", label=name if g == 0 else None)
            ax.annotate(vi(mean, 2), (x, mean), xytext=(6, 0), textcoords="offset points",
                        va="center", fontsize=8)
    ax.set_xticks(range(2), [label for _, label in groups])
    ax.set_xlim(-.5, 1.55)
    ax.set_ylabel("Tỷ lệ phân phát gói tin (%)")
    ax.grid(axis="y")
    ax.tick_params(axis="x", length=0)
    comma_axis(ax.yaxis)
    handles = [Line2D([], [], color=c, marker=m, linestyle="none", label=n) for n, c, m in PROTOCOLS.values()]
    fig.legend(handles=handles, loc="outside lower center", ncols=4)
    return fig


def jain(data):
    fig, ax = canvas(3.9, "Chỉ số công bằng Jain theo kịch bản")
    scenarios = list(SCENARIO_LABELS)
    for j, (protocol, (_, color, marker)) in enumerate(PROTOCOLS.items()):
        for row, scenario in enumerate(scenarios):
            mean, half = estimate(data.values(scenario, protocol, "common_window", "jain_energy"))
            ax.errorbar(mean, row + (j - 1.5) * .17, xerr=half, color=color, marker=marker,
                        markersize=5.5, capsize=2.5, linestyle="none")
    for row in range(len(scenarios) - 1):
        ax.axhline(row + .5, color=GRID, linewidth=.8)
    ax.set_yticks(range(len(scenarios)), [SCENARIO_LABELS[s] for s in scenarios])
    ax.set_ylim(len(scenarios) - .5, -.5)
    ax.set_xlim(0, 1)
    ax.set_xlabel("Chỉ số công bằng Jain")
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    comma_axis(ax.xaxis)
    handles = [Line2D([], [], color=c, marker=m, linestyle="none", label=n) for n, c, m in PROTOCOLS.values()]
    fig.legend(handles=handles, loc="outside lower center", ncols=4)
    return fig


def control_share(data):
    fig, ax = canvas(3.1, "Tỷ lệ năng lượng điều khiển của AODV theo kịch bản")
    color = PROTOCOLS["aodv"][1]
    for row, scenario in enumerate(SCENARIO_LABELS):
        def total(metric):
            return data.values(scenario, "aodv", "common_window", metric)
        estimate(total("e_ctrl_j"))
        share = 100 * total("e_ctrl_j").sum() / total("e_total_j").sum()
        ax.barh(row, share, .62, color=color)
        ax.annotate(f"{vi(share, 1)}%", (share, row),
                    xytext=(4, 0), textcoords="offset points", va="center", fontsize=8)
    ax.set_yticks(range(len(SCENARIO_LABELS)), list(SCENARIO_LABELS.values()))
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel("Tỷ lệ năng lượng điều khiển (%)")
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    return fig


def alpha_curve(table, metric, title, ylabel, scale, *, reference=None):
    fig, ax = canvas(3.3, title)
    x, y = table.alpha.to_numpy(float), table[metric].to_numpy(float) * scale
    ax.fill_between(x, table[metric + "_lo"] * scale, table[metric + "_hi"] * scale, color=GEAR, alpha=.15, lw=0)
    ax.plot(x, y, "o-", color=GEAR, linewidth=1.8, markersize=5, label="GEAR")
    best = int(np.flatnonzero(table.selected.to_numpy(bool))[0])
    ax.plot(x[best], y[best], "*", color="#a04b0b", markersize=14, linestyle="none", zorder=5,
            label=f"α = {vi(x[best], 1)}")
    ax.axvline(.25, color=MUTED, linestyle=(0, (4, 3)), linewidth=1, label="α = 0,25")
    if reference is not None:
        ax.axhline(reference, color=PROTOCOLS["mte"][1], linewidth=1.3, label="MTE")
    ax.set_ylim(0, (table[metric + "_hi"] * scale).max() * 1.08)
    ax.set_xticks(x)
    ax.set_xlabel("Trọng số khoảng cách α")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y")
    comma_axis(ax.xaxis)
    comma_axis(ax.yaxis)
    fig.legend(loc="outside lower center", ncols=4)
    return fig


def bottleneck_trend(bottleneck, data):
    table = bottleneck[bottleneck.scenario == "nodes50"].set_index("seed")
    life = {p: data.values("nodes50", p, "lifetime", "fnd_s") for p in PROTOCOLS}
    gear = life["gear_lite"]
    estimate(gear)
    forced = table.forced_sources.reindex(gear.index)
    lost = pd.concat([life[p] > gear for p in PROTOCOLS if p != "gear_lite"], axis=1).any(axis=1)
    fig, ax = canvas(3.4, "FND của GEAR theo số nguồn bị buộc qua một node")
    ax.scatter(forced[~lost], gear[~lost], s=34, color=GEAR, edgecolor="white", linewidth=.7,
               label="GEAR có FND cao nhất")
    ax.scatter(forced[lost], gear[lost], s=46, marker="X", color=ALERT, edgecolor="white", linewidth=.7,
               label="GEAR không có FND cao nhất")
    for seed in gear.index[lost]:
        ax.annotate(f"seed {seed}", (forced[seed], gear[seed]), xytext=(0, -13), textcoords="offset points",
                    ha="center", fontsize=8)
    ax.set_xlim(-.5, 15.2)
    ax.set_ylim(0, 1650)
    ax.set_xlabel("Số nguồn bị buộc qua một node")
    ax.set_ylabel("FND của GEAR (s)")
    comma_axis(ax.yaxis)
    ax.grid()
    fig.legend(loc="outside lower center", ncols=2)
    return fig


def paired_fnd(pairs):
    scenarios = list(SCENARIO_LABELS)
    fig, ax = canvas(4.1, "Chênh lệch FND giữa GEAR và giao thức cơ sở")
    for j, protocol in enumerate(("shortest_hop", "mte", "aodv")):
        name, color, marker = PROTOCOLS[protocol]
        rows = pairs[pairs.baseline == protocol].set_index("scenario").loc[scenarios]
        ax.errorbar(rows.mean_diff_s, np.arange(len(scenarios)) + (j - 1) * .22,
                    xerr=(rows.ci_high - rows.ci_low) / 2, color=color, marker=marker, markersize=5.5,
                    capsize=2.5, linestyle="none", label=name)
    ax.axvline(0, color=INK, linewidth=1)
    ax.set_yticks(range(len(scenarios)), [SCENARIO_LABELS[s] for s in scenarios])
    ax.set_ylim(len(scenarios) - .5, -.5)
    ax.set_xlabel("Chênh lệch FND (s)")
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    comma_axis(ax.xaxis)
    handles = [Line2D([], [], color=PROTOCOLS[p][1], marker=PROTOCOLS[p][2], linestyle="none", label=PROTOCOLS[p][0])
               for p in ("shortest_hop", "mte", "aodv")]
    fig.legend(handles=handles, loc="outside lower center", ncols=3)
    return fig


def hop_chart(cfg):
    distance = 100
    fig, ax = canvas(3.3, "Năng lượng truyền gói tin theo số hop, D = 100 m")
    parts = (("tx_electronics", "Điện tử phát", "#2773a5"), ("rx_electronics", "Điện tử thu", "#8fb8d3"),
             ("amplifier", "Khuếch đại", "#b35d16"))
    counts = range(1, 9)
    for n in counts:
        energy, base = hop_energy(distance, n, cfg["packet_bits"], cfg["radio"]), 0.0
        for key, label, color in parts:
            value = energy[key] * 1e6
            ax.bar(n, value, .66, bottom=base, color=color, edgecolor="white", linewidth=.8,
                   label=label if n == 1 else None)
            base += value
        ax.annotate(vi(base), (n, base), xytext=(0, 2), textcoords="offset points", ha="center", fontsize=8.5)
    ax.set_xlim(.45, 8.55)
    ax.set_ylim(0, 3400)
    ax.set_xticks(list(counts), [f"{n}\n({vi(distance / n, 0 if distance % n == 0 else 1)} m)" for n in counts])
    ax.set_xlabel("Số hop (độ dài mỗi hop)")
    ax.set_ylabel("Năng lượng cảm biến tiêu (µJ)")
    ax.grid(axis="y")
    ax.tick_params(axis="x", length=0)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: vi(v)))
    fig.legend(loc="outside lower center", ncols=3)
    return fig


def windows(data, seed=SEEDS[0]):
    life = {p: data.values("default", p, "lifetime", "fnd_s")[seed] for p in PROTOCOLS}
    cutoff = min(life.values())
    fig, ax = canvas(3.4, f"Hai cửa sổ đo của seed {seed}")
    for block, start in enumerate((0, 5)):
        for j, (protocol, (name, color, _)) in enumerate(PROTOCOLS.items()):
            value = cutoff if block else life[protocol]
            ax.barh(start + j, value, .62, color=tint(color) if block else color)
            ax.annotate(name, (0, start + j), xytext=(-5, 0), textcoords="offset points",
                        ha="right", va="center", fontsize=8.5)
            if not block:
                ax.annotate(f"{vi(value, 1)} s", (value, start + j), xytext=(4, 0),
                            textcoords="offset points", va="center", fontsize=8.5)
    right = max(life.values()) * 1.15
    ax.text(0, -.75, "Đến FND riêng", fontsize=9, fontweight="bold")
    ax.text(0, 4.3, "Cửa sổ chung",
            fontsize=9, fontweight="bold", bbox=dict(facecolor="white", edgecolor="none", pad=1))
    ax.plot([cutoff, cutoff], [4.65, 8.5], color=ALERT, linestyle=(0, (4, 2)), linewidth=1.4)
    ax.annotate(f"Cutoff: {vi(cutoff, 1)} s", (cutoff, 6.5),
                xytext=(7, 0), textcoords="offset points", va="center", fontsize=8.5)
    ax.set_ylim(8.6, -1.2)
    ax.set_xlim(0, right)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Thời gian mô phỏng (s)")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: vi(v)))
    return fig


def residual_map(spatial, cfg):
    """Keep the four maps together: the comparison between them is the message."""
    width, height = cfg["area"]
    fig = padded_figure(5.6, 6.8, top=.48)
    axes = fig.subplots(2, 2, sharex=True, sharey=True)
    for ax, (protocol, (name, _, _)) in zip(axes.flat, PROTOCOLS.items()):
        cells = np.full((5, 5), np.nan)
        for row in spatial[spatial.protocol == protocol].itertuples():
            cells[row.y_bin, row.x_bin] = row.mean_j
        if np.isnan(cells).any() or cells.min() < .3:
            raise ValueError(f"{protocol}: residual energy falls outside the plotted range")
        image = ax.imshow(cells, origin="lower", extent=(0, width, 0, height), cmap="Oranges_r",
                          vmin=.3, vmax=.5, interpolation="nearest")
        for (y, x), value in np.ndenumerate(cells):
            central = x == y == 2
            ax.text((x + .5) * width / 5, (y + (.2 if central else .5)) * height / 5, vi(value, 2),
                    ha="center", va="center", fontsize=8.5, color="white" if value < .385 else INK)
        ax.plot(*cfg["sink"], "D", color="white", markeredgecolor="black", markersize=6)
        ax.set_title(name, fontsize=9.5, fontweight="bold")
        ax.spines[["top", "right"]].set_visible(True)
        ax.set_xticks(range(0, 101, 20))
        ax.set_yticks(range(0, 101, 20))
    for ax in axes[-1]:
        ax.set_xlabel("x (m)")
    for ax in axes[:, 0]:
        ax.set_ylabel("y (m)")
    bar = fig.colorbar(image, ax=axes, location="bottom", shrink=.7, aspect=32,
                       label="Pin còn lại (J)")
    comma_axis(bar.ax.xaxis)
    fig.suptitle("Pin còn lại trung bình theo vị trí", y=.973, fontsize=10.5, fontweight="bold")
    return fig


# --- Network maps ----------------------------------------------------------------------------

def field(title, cfg, *, height=5.6, xlim=(-4, 104)):
    fig, ax = canvas(height, title, width=5.6)
    ax.add_patch(Rectangle((0, 0), *cfg["area"], fill=False, edgecolor=MUTED, linewidth=.8))
    ax.set(xlim=xlim, ylim=(-4, 104), aspect="equal", xlabel="x (m)", ylabel="y (m)")
    ax.spines[:].set_visible(False)
    return fig, ax


def label_node(ax, position, text, offset=(0, 9), **style):
    ax.annotate(text, position, xytext=offset, textcoords="offset points", ha="center", va="center",
                fontsize=8.5, zorder=8, bbox=dict(facecolor="white", edgecolor="none", alpha=.85, pad=.8), **style)


def relay_load(table, cfg):
    sink = cfg["sink"]
    positions = table.set_index("node")[["x", "y"]].to_dict("index")
    fig, ax = field(f"Tải chuyển tiếp của Shortest-hop, seed {table.seed.iloc[0]}", cfg, height=5.1)
    links = [((row.x, row.y), tuple(positions[row.next_hop].values()) if row.next_hop in positions else tuple(sink))
             for row in table.itertuples()]
    ax.add_collection(LineCollection(links, colors=MUTED, linewidths=.7, alpha=.55))
    ax.add_patch(Circle(sink, cfg["radius_m"], fill=False, edgecolor=ALERT, linestyle=(0, (4, 3)), linewidth=1.1))
    fig.legend(handles=[Line2D([], [], marker="D", color="#1f4e79", linestyle="none", markersize=7, label="Sink"),
                        Line2D([], [], color=ALERT, linestyle=(0, (4, 3)), label=f"Bán kính {cfg['radius_m']} m")],
               loc="outside lower center", ncols=2)
    image = ax.scatter(table.x, table.y, s=22 + 11 * table.relayed, c=table.relayed, cmap="Oranges",
                       vmin=-3, vmax=table.relayed.max(), edgecolor=INK, linewidth=.6, zorder=4)
    ax.plot(*sink, "D", color="#1f4e79", markersize=9, zorder=6)
    for row in table.nlargest(3, "relayed").itertuples():
        label_node(ax, (row.x, row.y), f"Node {row.node}: {row.relayed}", (0, -16))
    bar = fig.colorbar(image, ax=ax, shrink=.6, label="Gói tin chuyển tiếp mỗi vòng")
    bar.ax.set_ylim(0, table.relayed.max())
    return fig


def draw_links(ax, net):
    links = [(net.nodes[u].position, net.nodes[v].position) for u, v in net.graph.edges]
    ax.add_collection(LineCollection(links, colors="#57768b", linewidths=.6, alpha=.22))


def topology_map(base, cfg, seed=7):
    net = scenario_network(base, "default", seed)
    fig, ax = field(f"Topology 100 node, seed {seed}", cfg)
    draw_links(ax, net)
    sensors = [node.position for i, node in net.nodes.items() if i != net.sink_id]
    ax.scatter(*zip(*sensors), s=26, color="#2773a5", edgecolor="white", linewidth=.5, zorder=4,
               label="Node cảm biến")
    ax.scatter(*net.nodes[net.sink_id].position, s=80, marker="D", color="#1f4e79", zorder=6, label="Sink")
    fig.legend(loc="outside lower center", ncols=2)
    return fig


def bottleneck_map(base, cfg):
    net = scenario_network(base, "nodes50", 101)
    forced = forced_sources(net)
    hub = min(forced, key=lambda i: (-len(forced[i]), i))
    fig, ax = field("Topology 50 node, seed 101", cfg)
    draw_links(ax, net)
    sink = net.nodes[net.sink_id].position
    inside = forced[hub] | {hub}
    for i in inside:
        here = net.nodes[i].position
        for j in net.nodes[i].neighbors:
            there = net.nodes[j].position
            if dist(there, sink) < dist(here, sink):
                # Every forward hop of a forced source must stay inside the region behind the hub.
                if i != hub and j not in inside:
                    raise ValueError(f"Source {i} can bypass node {hub}")
                ax.annotate("", there, here, arrowprops=dict(arrowstyle="-|>", color="#a04b0b", linewidth=.9,
                                                            shrinkA=4, shrinkB=5, mutation_scale=8), zorder=3)
    groups = ((f"Nguồn bị buộc qua node {hub}", forced[hub], "#e08a3c", 42),
              ("Node khác", set(net.nodes) - inside - {net.sink_id}, "#9fb4c0", 26))
    for label, members, color, size in groups:
        ax.scatter(*zip(*(net.nodes[i].position for i in sorted(members))), s=size, color=color,
                   edgecolor="white", linewidth=.6, zorder=5, label=label)
    ax.scatter(*net.nodes[hub].position, s=130, color=ALERT, edgecolor="white", zorder=6, label=f"Node {hub}")
    ax.scatter(*sink, s=80, marker="D", color="#1f4e79", zorder=6, label="Sink")
    label_node(ax, net.nodes[hub].position, f"Node {hub}", (-30, 8))
    fig.legend(loc="outside lower center", ncols=4, columnspacing=1.2, handletextpad=.3)
    return fig


def dead_end_map(base, cfg):
    net = scenario_network(base, "outside", 108)
    node, path = 30, (30, 14, 43, 87, 12, net.sink_id)
    for link in zip(path, path[1:]):
        if not net.graph.has_edge(*link):
            raise ValueError(f"Seed 108 has no link {link}")
    near = net.nodes[node].neighbors
    fig, ax = field("Topology seed 108, sink tại (110, 50)", cfg, height=5.4, xlim=(-4, 115))
    draw_links(ax, net)
    others = [i for i in net.nodes if i not in near and i not in path]
    ax.scatter(*zip(*(net.nodes[i].position for i in others)), s=22, color="#9fb4c0", zorder=4, label="Node khác")
    ax.scatter(*zip(*(net.nodes[i].position for i in near)), s=42, color="#e08a3c", edgecolor="white",
               linewidth=.6, zorder=5, label=f"Node kề của node {node}")
    for u, v in zip(path, path[1:]):
        ax.annotate("", net.nodes[v].position, net.nodes[u].position, zorder=6,
                    arrowprops=dict(arrowstyle="-|>", color=GEAR, linewidth=2, shrinkA=5, shrinkB=6, mutation_scale=12))
    inner = [i for i in path[1:-1] if i not in near]
    ax.scatter(*zip(*(net.nodes[i].position for i in inner)), s=42, color=GEAR, edgecolor="white", zorder=7)
    ax.scatter(*net.nodes[node].position, s=130, color=ALERT, edgecolor="white", zorder=7, label=f"Node {node}")
    ax.scatter(*net.nodes[net.sink_id].position, s=80, marker="D", color="#1f4e79", zorder=7, label="Sink")
    for i in path[:-1]:
        label_node(ax, net.nodes[i].position, str(i), (0, 14 if i == node else 11))
    handles, _ = ax.get_legend_handles_labels()
    handles.append(Line2D([], [], color=GEAR, linewidth=2, label="Đường tới sink"))
    fig.legend(handles=handles, loc="outside lower center", ncols=3, columnspacing=1.2, handletextpad=.5)
    return fig


# --- Diagrams, drawn in inches ---------------------------------------------------------------

def board(height, *, width=WIDTH):
    fig = Figure(figsize=(width, height), dpi=300)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, width), ylim=(0, height))
    ax.set_axis_off()
    return fig, ax


def box(ax, x, y, text, detail="", *, w=1.4, h=.62, face="#e8f0f5", edge="#2773a5"):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=.06",
                                facecolor=face, edgecolor=edge, linewidth=1, zorder=3))
    lines = detail.count("\n") + 1
    shift = .075 * lines if detail else 0
    ax.text(x, y + shift, text, ha="center", va="center", fontsize=9, fontweight="bold", zorder=4)
    if detail:
        ax.text(x, y - .1, detail, ha="center", va="center", fontsize=8, color=INK, zorder=4, linespacing=1.2)


def arrow(ax, *points, color=MUTED):
    xs, ys = zip(*points)
    ax.plot(xs[:-1], ys[:-1], color=color, linewidth=1.2, zorder=2, solid_capstyle="round")
    ax.annotate("", points[-1], points[-2], zorder=2,
                arrowprops=dict(arrowstyle="-|>", color=color, linewidth=1.2, shrinkA=0, shrinkB=0, mutation_scale=11))


def energy_hole():
    fig, ax = board(4.5)
    center, radii, counts = (2.25, 2.25), (.72, 1.35, 1.98), (6, 12, 18)
    colors = (ALERT, "#e8a15f", "#9fb4c0")
    for radius in reversed(radii):
        ax.add_patch(Circle(center, radius + .18, facecolor="none", edgecolor=GRID, linewidth=1))
    ax.add_patch(Circle(center, radii[0] + .18, facecolor="#fbe9e6", edgecolor=ALERT, linestyle=(0, (4, 3))))
    rings = [[(center[0] + r * cos(2 * pi * (k + .5) / n), center[1] + r * sin(2 * pi * (k + .5) / n))
              for k in range(n)] for r, n in zip(radii, counts)]
    for outer, inner, weight in ((rings[2], rings[1], .9), (rings[1], rings[0], 1.5)):
        for point in outer:
            target = min(inner, key=lambda q: (round(dist(point, q), 6), q))
            ax.annotate("", target, point, arrowprops=dict(arrowstyle="-|>", color=MUTED, linewidth=weight,
                                                           shrinkA=5, shrinkB=6, mutation_scale=8))
    for point in rings[0]:
        ax.annotate("", center, point, arrowprops=dict(arrowstyle="-|>", color=ALERT, linewidth=2.6,
                                                       shrinkA=6, shrinkB=9, mutation_scale=11))
    for ring, color, size in zip(rings, colors, (105, 62, 46)):
        ax.scatter(*zip(*ring), s=size, color=color, edgecolor="white", zorder=5)
    ax.scatter(*center, s=125, marker="D", color="#1f4e79", zorder=6)
    for y, color, name in ((2.85, "#1f4e79", "Sink"), (2.45, ALERT, "Vòng sát sink"),
                           (2.05, "#e8a15f", "Vòng giữa"), (1.65, "#9fb4c0", "Vòng ngoài")):
        ax.scatter(4.72, y, s=60, marker="D" if name == "Sink" else "o", color=color)
        ax.text(4.87, y, name, fontsize=9, va="center")
    return fig


def radio_model():
    fig, ax = board(1.6)
    for x, w, color, name in ((1.73, 3.3, "#b35d16", "Node phát"), (5.32, 1.8, "#2773a5", "Node thu")):
        ax.add_patch(Rectangle((x - w / 2, .12), w, 1.1, facecolor=tint(color, .07), edgecolor=tint(color, .6)))
        ax.text(x - w / 2, 1.31, name, fontsize=9, fontweight="bold")
    box(ax, .98, .67, "Mạch điện tử", r"$k \times E_{elec}$", face="white", edge="#b35d16")
    box(ax, 2.55, .67, "Khuếch đại", r"$k \times \epsilon \times d^{\,n}$", face="white", edge="#b35d16")
    box(ax, 5.32, .67, "Mạch điện tử", r"$k \times E_{elec}$", face="white", edge="#2773a5")
    arrow(ax, (1.68, .67), (1.85, .67))
    arrow(ax, (3.38, .67), (4.42, .67), color=INK)
    ax.text(3.9, .77, "d", ha="center", fontsize=9, fontstyle="italic")
    return fig


def architecture():
    fig, ax = board(4.35)
    for y, h, name, color in ((1.58, 2.73, "Lõi mô phỏng", "#2773a5"), (.08, 1.22, "Thí nghiệm", GEAR)):
        ax.add_patch(Rectangle((.04, y), WIDTH - .08, h, facecolor=tint(color, .06), edgecolor=tint(color, .35)))
        ax.text(WIDTH - .12, y + h - .06, name, fontsize=8.5, fontweight="bold", ha="right", va="top", color=color)
    x1, x2, x3, x4 = .82, 2.37, 3.93, 5.48
    core, lab = dict(face="white", edge="#2773a5"), dict(face="white", edge=GEAR, w=1.42)
    box(ax, x1, 3.58, "config.py", "Cấu hình", h=.78, **core)
    box(ax, x2, 3.58, "radio.py", "Năng lượng vô tuyến", h=.78, **core)
    box(ax, x3, 3.58, "timing.py", "Thứ tự sự kiện", h=.78, **core)
    box(ax, x4, 3.58, "protocols/", "Bốn giao thức", h=.78, **core)
    middle = (x1 + x2) / 2
    box(ax, middle, 2.15, "network.py", "Topology, pin", w=1.7, h=.82, **core)
    box(ax, x3, 2.15, "run.py", "Vòng lặp sự kiện", h=.82, **core)
    box(ax, x4, 2.15, "metrics.py", "Chỉ số đo", h=.82, **core)
    top, bottom = 3.19, 2.56
    arrow(ax, (x1, top), (x1, 2.86), (middle - .2, 2.86), (middle - .2, bottom))
    arrow(ax, (x2, top), (x2, 2.86), (middle + .2, 2.86), (middle + .2, bottom))
    arrow(ax, (x3, top), (x3, bottom))
    arrow(ax, (x4, top), (x4, 2.86), (x3 + .4, 2.86), (x3 + .4, bottom))
    arrow(ax, (middle + .85, 2.15), (x3 - .7, 2.15))
    arrow(ax, (x3 + .7, 2.15), (x4 - .7, 2.15))
    box(ax, x1, .52, "sprint6.py", "Tinh chỉnh", h=.74, **lab)
    box(ax, x2, .52, "sprint7_batch", "Chạy thí nghiệm", h=.74, **lab)
    box(ax, x3, .52, "sprint7_analysis", "Thống kê", h=.74, **lab)
    box(ax, x4, .52, "plots.py", "Vẽ hình", h=.74, **lab)
    arrow(ax, (x4, 1.74), (x4, 1.44), (x1, 1.44), (x1, .89))
    arrow(ax, (x2, 1.44), (x2, .89))
    arrow(ax, (x2 + .71, .52), (x3 - .71, .52))
    arrow(ax, (x3 + .71, .52), (x4 - .71, .52))
    return fig


def seed_streams():
    fig, ax = board(2.3)
    box(ax, .68, 1.15, "Seed", "", w=1.0)
    box(ax, 2.2, 1.15, "SeedSequence", "spawn(2)", w=1.36)
    used, idle = dict(face="#e6f2ef", edge=GEAR), dict(face=PALE, edge=MUTED)
    box(ax, 3.93, 1.72, "Luồng 0", "Vị trí node", w=1.42, **used)
    box(ax, 5.48, 1.72, "Topology", "Bốn giao thức", w=1.45, **used)
    box(ax, 3.93, .58, "Luồng 1", "Lưu lượng, giao thức", w=1.42, **idle)
    box(ax, 5.48, .58, "Chưa sử dụng", "", w=1.45, **idle)
    arrow(ax, (1.18, 1.15), (1.52, 1.15))
    for y in (1.72, .58):
        arrow(ax, (2.88, 1.15), (3.08, 1.15), (3.08, y), (3.22, y))
        arrow(ax, (4.64, y), (4.755, y))
    return fig


def statistics():
    fig, ax = board(3.1)
    middle, left, right = WIDTH / 2, 1.6, 4.7
    calm, size = dict(face="white", edge="#2773a5"), dict(w=2.2, h=.46)
    box(ax, middle, 2.82, "FND theo seed", **size, **calm)
    box(ax, middle, 2.1, "Hiệu FND theo cặp", **size, **calm)
    box(ax, left, 1.2, "CI 95%", **size, **calm)
    box(ax, right, 1.2, "Kiểm định t theo cặp", **size, **calm)
    box(ax, right, .36, "Tinh chỉnh Holm", **size, **calm)
    box(ax, left, .36, "Kết quả so sánh", **size, face="#e6f2ef", edge=GEAR)
    arrow(ax, (middle, 2.59), (middle, 2.33))
    for x in (left, right):
        arrow(ax, (middle, 1.87), (middle, 1.65), (x, 1.65), (x, 1.43))
        arrow(ax, (x, .97), (x, .59))
    arrow(ax, (right - 1.1, .36), (left + 1.1, .36))
    return fig


# --- Publication -----------------------------------------------------------------------------

def figures(base, data_dir: Path, sprint7: Path):
    """Yield every figure with its file name."""
    data = Measurements(pd.read_csv(sprint7 / "measurements.csv"))
    alpha = pd.read_csv(sprint7 / "alpha_selection.csv")
    ring = ring_summary(pd.read_csv(sprint7 / "residual_energy.csv"), base["sink"], base["radius_m"])
    trials = pd.read_csv(data_dir / "ablation.csv")
    mte = estimate(data.values("default", "mte", "lifetime", "fnd_s"))[0]

    yield "energy_hole", energy_hole()
    yield "relay_load_seed7", relay_load(pd.read_csv(data_dir / "relay_load.csv"), base)
    yield "radio_model", radio_model()
    yield "hop_energy", hop_chart(base)
    yield "architecture", architecture()
    yield "seed_streams", seed_streams()
    yield "topology_seed7", topology_map(base, base)
    yield "windows", windows(data)
    yield "statistics", statistics()

    yield "sink_ring", paired_bars(
        [(name, color, [estimate(ring.loc[p, column]) for column in ("ring_mean", "busiest")])
         for p, (name, color, _) in PROTOCOLS.items()],
        "Năng lượng đã tiêu quanh sink theo giao thức", "Năng lượng đã tiêu (J)",
        ("Trung bình trong bán kính 25 m", "Node bận nhất"), digits=3)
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

    yield "paired_fnd", paired_fnd(pd.read_csv(sprint7 / "paired_fnd.csv"))
    yield "bottleneck_seed101", bottleneck_map(base, base)
    yield "bottleneck_trend", bottleneck_trend(pd.read_csv(data_dir / "bottleneck.csv"), data)

    nodes = (("nodes50", "50 node"), ("default", "100 node"), ("nodes200", "200 node"))
    sink = (("default", "Sink ở tâm (50, 50)"), ("outside", "Sink ngoài vùng (110, 50)"))
    for name, title, ylabel, groups, kind, metric, scale, digits in (
        ("fnd_nodes", "FND theo số node", "FND (s)", nodes, "lifetime", "fnd_s", 1, 0),
        ("fnd_sink", "FND theo vị trí sink", "FND (s)", sink, "lifetime", "fnd_s", 1, 0),
        ("fnd_interval", "FND theo chu kỳ gửi", "FND (vòng)",
         (("fast", "T = 1 s"), ("default", "T = 5 s"), ("slow", "T = 10 s")), "lifetime", "fnd_round", 1, 1),
        ("fnd_battery", "FND theo pin ban đầu", "FND (s)",
         (("default", "0,5 J"), ("battery2", "2 J")), "lifetime", "fnd_s", 1, 0),
        ("energy_nodes", "Năng lượng mỗi gói tin theo số node", "Năng lượng (mJ)",
         nodes, "common_window", "e_per_pkt_j", 1e3, 2),
        ("delay_sink", "Độ trễ trung bình theo vị trí sink", "Độ trễ (ms)", sink, "common_window",
         "delay_mean_s", 1e3, 0),
    ):
        yield name, protocol_bars(data, title, ylabel, groups, kind, metric, scale=scale, digits=digits)
    yield "pdr_sink", pdr_sink(data)

    yield "residual_map", residual_map(pd.read_csv(sprint7 / "spatial.csv"), base)
    yield "jain", jain(data)
    yield "control_share", control_share(data)
    yield "alpha_fnd", alpha_curve(alpha, "lifetime_fnd_s", "FND của GEAR theo α", "FND (s)", 1, reference=mte)
    yield "alpha_delay", alpha_curve(alpha, "delay_mean_s", "Độ trễ của GEAR theo α", "Độ trễ (ms)", 1000)
    entries = []
    for value, label in ((1.0, "α = 1"), (.25, "α = 0,25")):
        stats = [estimate(trials[(trials.alpha == value) & (trials.theta == theta)].set_index("seed").fnd_s)
                 for theta in (0.0, 0.2)]
        entries.append((label, GEAR, stats))
    yield "ablation", paired_bars(
        entries, "FND của GEAR theo α và θ", "FND (s)",
        ("θ = 0", "θ = 0,2"), digits=1, reference=(mte, "MTE"))
    yield "dead_end_seed108", dead_end_map(base, base)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=OUTPUT)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "figures/report")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    with matplotlib.rc_context(STYLE):
        for name, fig in figures(load_config(ROOT / "configs/base.yaml"), args.data_dir, ROOT / "results/sprint7"):
            FigureCanvasAgg(fig).print_png(args.output_dir / f"{name}.png")
            count += 1
    print(f"Wrote {count} figures to {args.output_dir}")


if __name__ == "__main__":
    main()
