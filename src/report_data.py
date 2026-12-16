"""Produce the supplementary measurements quoted in the report."""

from __future__ import annotations

import argparse
import multiprocessing
import os
from copy import deepcopy
from math import dist
from pathlib import Path

import networkx as nx
import pandas as pd
from numpy.random import SeedSequence

from .config import load_config
from .network import Network, Packet, build
from .protocols.shortest_hop import ShortestHop
from .run import write_results
from .sprint6 import measure_network
from .sprint7_batch import ROOT, SCENARIOS, SEEDS, scenario_configs

ABLATION = tuple((alpha, theta) for alpha in (1.0, 0.25) for theta in (0.0, 0.2))
DENSITIES = ("nodes50", "default", "nodes200")
RELAY_SEED = 7
PUBLISHED = ROOT / "results/sprint7/measurements.csv"
OUTPUT = ROOT / "results/report"


def scenario_network(base: dict, scenario: str, seed: int) -> Network:
    cfg = scenario_configs(base, SCENARIOS[scenario])["gear_lite"]
    return build(cfg, SeedSequence(seed))[0]


def forced_sources(net: Network) -> dict[int, set[int]]:
    """Map each sensor to the sources that cannot advance to the sink without it.

    Only hops that get strictly closer to the sink count, as in GEAR's forward set.
    Sources that have no such path are left out.
    """
    sink = net.nodes[net.sink_id].position
    distance = {i: dist(node.position, sink) for i, node in net.nodes.items()}
    from_sink = nx.DiGraph()
    from_sink.add_nodes_from(net.nodes)
    from_sink.add_edges_from(
        (j, i) for i, node in net.nodes.items() for j in node.neighbors if distance[j] < distance[i]
    )
    parents = nx.immediate_dominators(from_sink, net.sink_id)
    forced: dict[int, set[int]] = {i: set() for i in net.nodes if i != net.sink_id}
    for source in parents:
        if source == net.sink_id:
            continue
        node = parents[source]
        while node != net.sink_id:
            forced[node].add(source)
            node = parents[node]
    return forced


def bottleneck_rows(base: dict, scenarios=DENSITIES, seeds=SEEDS) -> list[dict]:
    rows = []
    for scenario in scenarios:
        for seed in seeds:
            forced = forced_sources(scenario_network(base, scenario, seed))
            node = min(forced, key=lambda i: (-len(forced[i]), i))
            rows.append(dict(scenario=scenario, seed=seed, node=node, forced_sources=len(forced[node])))
    return rows


def relay_rows(net: Network, seed: int) -> list[dict]:
    """Count the packets each sensor relays per round on the initial shortest-hop routes."""
    protocol = ShortestHop()
    protocol.setup(net)
    sink = net.nodes[net.sink_id].position
    sensors = [i for i in net.nodes if i != net.sink_id]
    next_hop = {i: protocol.next_hop(net.nodes[i], Packet(i, 0, 1, len(net.nodes))) for i in sensors}
    load = dict.fromkeys(sensors, 0)
    for source in sensors:
        hop = next_hop[source]
        while hop != net.sink_id:
            load[hop] += 1
            hop = next_hop[hop]
    return [dict(seed=seed, node=i, x=net.nodes[i].position[0], y=net.nodes[i].position[1],
                 in_sink_range=net.sink_id in net.nodes[i].neighbors,
                 sink_distance_m=dist(net.nodes[i].position, sink),
                 next_hop=next_hop[i], relayed=count)
            for i, count in load.items()]


def _ablation_run(job) -> dict:
    base, alpha, theta, seed = job
    cfg = deepcopy(base)
    cfg["protocol"] = "gear_lite"
    cfg["gear_lite"].update(alpha=alpha, energy_threshold=theta)
    row, _ = measure_network(cfg, seed)
    return dict(alpha=alpha, theta=theta, seed=seed, fnd_s=row["fnd_s"], hops_mean=row["hops_mean"],
                e_per_pkt_j=row["e_per_pkt_j"], delay_mean_s=row["delay_mean_s"], pdr=row["pdr"],
                run_id=row["run_id"], config_json=row["config_json"])


def check_against_published(rows: list[dict], published: pd.DataFrame) -> None:
    """The unmodified threshold must reproduce the published lifetimes exactly."""
    lifetimes = published[(published.run_kind == "lifetime") & (published.scenario == "default")
                          & (published.protocol == "gear_lite")]
    for alpha, family in ((0.25, "main"), (1.0, "sweep")):
        expected = lifetimes[(lifetimes.family == family) & (lifetimes.alpha == alpha)]
        expected = expected.set_index("seed").fnd_s.to_dict()
        actual = {r["seed"]: r["fnd_s"] for r in rows if r["alpha"] == alpha and r["theta"] == 0.2}
        if not actual or any(expected.get(seed) != value for seed, value in actual.items()):
            raise ValueError(f"Ablation at alpha={alpha:g} disagrees with the published lifetimes")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")

    base = load_config(ROOT / "configs/base.yaml")
    write_results(args.output_dir / "relay_load.csv",
                  relay_rows(scenario_network(base, "default", RELAY_SEED), RELAY_SEED))
    write_results(args.output_dir / "bottleneck.csv", bottleneck_rows(base))

    jobs = [(base, alpha, theta, seed) for alpha, theta in ABLATION for seed in SEEDS]
    with multiprocessing.Pool(args.workers) as pool:
        rows = pool.map(_ablation_run, jobs, chunksize=1)
    check_against_published(rows, pd.read_csv(PUBLISHED))
    write_results(args.output_dir / "ablation.csv", rows)
    print(f"Wrote {len(rows)} ablation runs and the topology tables to {args.output_dir}")


if __name__ == "__main__":
    main()
