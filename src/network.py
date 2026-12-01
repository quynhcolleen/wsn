"""Tạo mạng cảm biến không dây liên thông bằng cách rải nút theo phân phối đều với seed."""

from __future__ import annotations

from dataclasses import dataclass
from math import inf
from typing import TYPE_CHECKING

import networkx as nx
import numpy as np
from numpy.random import Generator, SeedSequence, default_rng

if TYPE_CHECKING:
    from simpy import Resource


@dataclass
class Node:
    id: int
    position: tuple[float, float]
    e_res: float
    neighbors: list[int]
    alive: bool = True
    radio: Resource | None = None


@dataclass
class Network:
    nodes: dict[int, Node]
    graph: nx.Graph
    sink_id: int


def _build_graph(positions: np.ndarray, radius_m: float) -> nx.Graph:
    offsets = positions[:, None, :] - positions[None, :, :]
    distances = np.linalg.norm(offsets, axis=2)
    sources, targets = np.nonzero(np.triu(distances <= radius_m, k=1))

    graph = nx.Graph()
    graph.add_nodes_from(range(len(positions)))
    graph.add_weighted_edges_from(
        ((int(u), int(v), float(distances[u, v])) for u, v in zip(sources, targets)),
        weight="d",
    )
    return graph


def build(cfg: dict, rng: SeedSequence) -> tuple[Network, Generator, Generator]:
    """Tạo cấu trúc mạng từ một SeedSequence mới và trả về hai luồng số ngẫu nhiên."""
    n_nodes = cfg["n_nodes"]
    if type(n_nodes) is not int or n_nodes <= 0:
        raise ValueError("n_nodes must be a positive integer")

    area = cfg["area"]
    sink = cfg["sink"]
    radius_m = cfg["radius_m"]
    initial_energy = float(cfg["e0_joule"])
    sink_id = n_nodes
    topology_seed, traffic_seed = rng.spawn(2)
    topology_rng = default_rng(topology_seed)
    traffic_rng = default_rng(traffic_seed)

    for _ in range(100):
        sensors = topology_rng.uniform(0, area, size=(n_nodes, 2))
        positions = np.vstack((sensors, sink))
        graph = _build_graph(positions, radius_m)
        if nx.is_connected(graph):
            break
    else:
        raise RuntimeError(
            f"No connected topology after 100 attempts (N={n_nodes}, R={radius_m}, A={area})"
        )

    nodes = {
        node_id: Node(
            id=node_id,
            position=(float(x), float(y)),
            e_res=inf if node_id == sink_id else initial_energy,
            neighbors=sorted(graph.neighbors(node_id)),
        )
        for node_id, (x, y) in enumerate(positions)
    }
    return Network(nodes, graph, sink_id), topology_rng, traffic_rng
