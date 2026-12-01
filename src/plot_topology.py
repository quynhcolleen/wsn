"""Vẽ cấu trúc mạng mẫu từ cấu hình mặc định với seed cố định."""

from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from numpy.random import SeedSequence

from .config import load_config
from .network import build


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "configs" / "base.yaml")
    seed = 7
    network, _, _ = build(cfg, SeedSequence(seed))
    width, height = cfg["area"]

    figure = Figure(figsize=(7, 7), dpi=150, layout="constrained")
    axes = figure.subplots()
    links = [(network.nodes[u].position, network.nodes[v].position) for u, v in network.graph.edges]
    axes.add_collection(LineCollection(links, colors="#57768b", linewidths=0.6, alpha=0.25))
    axes.add_patch(Rectangle((0, 0), width, height, fill=False, edgecolor="#334155", linewidth=1))

    sensor_x, sensor_y = zip(*(
        node.position for node_id, node in network.nodes.items() if node_id != network.sink_id
    ))
    axes.scatter(sensor_x, sensor_y, s=20, color="#156582", label="Sensors", zorder=3)
    sink_x, sink_y = network.nodes[network.sink_id].position
    axes.scatter(sink_x, sink_y, s=80, marker="D", color="#b34718", label="Sink", zorder=4)

    axes.set(xlabel="x (m)", ylabel="y (m)", aspect="equal")
    axes.margins(0.05)
    axes.set_title(
        f"Sample topology\nSeed {seed} · {cfg['n_nodes']} sensors · Radio radius {cfg['radius_m']:g} m",
        pad=12,
    )
    axes.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncols=2, frameon=False)

    output = root / "figures" / "sample_topology.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    FigureCanvasAgg(figure).print_png(output)


if __name__ == "__main__":
    main()
