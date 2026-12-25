from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from math import inf
from typing import TYPE_CHECKING

import networkx as nx
import numpy as np
from numpy.random import Generator, SeedSequence, default_rng

from .metrics import EnergyKind, Metrics
from .radio import e_rx, e_tx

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
class Packet:
    source_id: int
    generated_at: float | Fraction
    bits: int
    ttl: int
    path: list[int] = field(init=False)
    visited: set[int] = field(init=False)
    drop_reason: str | None = field(default=None, init=False)
    in_transit: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        self.path = [self.source_id]
        self.visited = {self.source_id}


@dataclass
class Network:
    nodes: dict[int, Node]
    graph: nx.Graph
    sink_id: int
    metrics: Metrics = field(default_factory=Metrics)
    radius_m: float | None = None
    config: dict | None = None
    now: float = 0.0
    stopped: bool = False
    time_limit: float | Fraction = inf

    def reachable_sensors(self) -> set[int]:
        live = nx.subgraph_view(self.graph, filter_node=lambda i: self.nodes[i].alive)
        return nx.node_connected_component(live, self.sink_id) - {self.sink_id}

    def spend_tx(
        self, sender: Node, receiver: Node, bits: int, *,
        radio: dict, kind: EnergyKind, now: float | Fraction,
    ) -> bool:
        """Debit a completed transmission and report whether the sender died."""
        distance = self.graph[sender.id][receiver.id]["d"]
        return self._spend(sender, e_tx(bits, distance, **radio), kind, now)

    def spend_rx(
        self, receiver: Node, bits: int, *, e_elec: float, kind: EnergyKind, now: float | Fraction,
    ) -> bool:
        """Debit a reception and report whether the receiver died."""
        return self._spend(receiver, e_rx(bits, e_elec=e_elec), kind, now)

    def spend_broadcast(
        self, sender: Node, bits: int, *, radio: dict, kind: EnergyKind, now: float | Fraction,
        radius_m: float | None = None, in_flight: bool = False,
    ) -> list[Node]:
        """Debit a broadcast, including live receivers if it was already in flight."""
        if not in_flight and not sender.alive and sender.id != self.sink_id:
            return []

        tx_range = self.radius_m if radius_m is None else radius_m
        if tx_range is None:
            tx_range = max(
                (data["d"] for _, _, data in self.graph.edges(data=True)),
                default=0.0,
            )

        died: list[Node] = []
        if self._spend(sender, e_tx(bits, tx_range, **radio), kind, now):
            died.append(sender)

        for neighbor_id in sender.neighbors:
            neighbor = self.nodes[neighbor_id]
            if neighbor.alive and self._spend(
                neighbor, e_rx(bits, e_elec=radio["e_elec"]), kind, now,
            ):
                died.append(neighbor)
        return died

    def spend_control(
        self, sender: Node, receiver: Node | None, bits: int, *, radio: dict, now: float | Fraction,
    ) -> list[Node]:
        """Debit one completed control broadcast or unicast."""
        if receiver is None:
            return self.spend_broadcast(sender, bits, radio=radio, kind="ctrl", now=now, in_flight=True)

        return self.spend_unicast(sender, receiver, bits, radio=radio, kind="ctrl", now=now)

    def spend_unicast(
        self, sender: Node, receiver: Node, bits: int, *, radio: dict, kind: EnergyKind,
        now: float | Fraction, overhearing: bool = False,
    ) -> list[Node]:
        died = []
        if self.spend_tx(sender, receiver, bits, radio=radio, kind=kind, now=now):
            died.append(sender)
        listeners = [receiver]
        if overhearing:
            listeners += [self.nodes[i] for i in sender.neighbors if i != receiver.id]
        for node in listeners:
            if self.spend_rx(node, bits, e_elec=radio["e_elec"], kind=kind, now=now):
                died.append(node)
        return died

    def spend_idle(self, joules: float, now: float | Fraction) -> list[Node]:
        return [node for node in self.nodes.values() if self._spend(node, joules, "idle", now)]

    def _spend(self, node: Node, cost: float, kind: EnergyKind, now: float | Fraction) -> bool:
        if node.id == self.sink_id or not node.alive:
            return False

        spent = min(node.e_res, cost)
        node.e_res -= spent
        self.metrics.record_energy(kind, spent)
        if node.e_res > 0:
            return False

        node.alive = False
        self.metrics.on_node_death(now, len(self.nodes) - 1)
        return True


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
    return (
        Network(nodes, graph, sink_id, radius_m=float(radius_m), config=cfg),
        topology_rng,
        traffic_rng,
    )
