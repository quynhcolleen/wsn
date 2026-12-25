"""Minimum Transmission Energy (MTE) routing on the live sensor network."""

from __future__ import annotations

from math import isclose

import networkx as nx

from ..config import RADIO_FIELDS
from ..network import Network, Node, Packet
from ..radio import E_ELEC, EPS_FS, EPS_MP, e_rx, e_tx
from .base import Protocol


class MTE(Protocol):
    uses_network_map = True

    def __init__(self, *, packet_bits: int | None = None, radio: dict | None = None) -> None:
        self._override_bits = packet_bits
        self._override_radio = radio
        self.cost_to_sink: dict[int, float] = {}

    def setup(self, net: Network) -> None:
        self.network = net
        cfg = net.config or {}
        self.packet_bits = (
            self._override_bits if self._override_bits is not None else int(cfg.get("packet_bits", 4000))
        )
        if self._override_radio is not None:
            self.radio = dict(self._override_radio)
        elif "radio" in cfg:
            self.radio = {key: cfg["radio"][key] for key in RADIO_FIELDS}
        else:
            self.radio = {"e_elec": E_ELEC, "eps_fs": EPS_FS, "eps_mp": EPS_MP}

        for u, v, data in net.graph.edges(data=True):
            data["w"] = e_tx(self.packet_bits, data["d"], **self.radio) + e_rx(
                self.packet_bits, e_elec=self.radio["e_elec"],
            )

        alive_graph = nx.subgraph_view(net.graph, filter_node=lambda i: net.nodes[i].alive)
        self.cost_to_sink = nx.single_source_dijkstra_path_length(
            alive_graph, net.sink_id, weight="w",
        )

    def next_hop(self, node: Node, pkt: Packet) -> int | None:
        node_cost = self.cost_to_sink.get(node.id)
        if not node.alive or node_cost is None or node.id == self.network.sink_id:
            return None

        edges = self.network.graph[node.id]
        valid_neighbors = [
            neighbor for neighbor in node.neighbors
            if self.network.nodes[neighbor].alive
            and neighbor in self.cost_to_sink
            and self.cost_to_sink[neighbor] < node_cost
        ]
        if not valid_neighbors:
            return None

        best_total = min(
            edges[neighbor]["w"] + self.cost_to_sink[neighbor]
            for neighbor in valid_neighbors
        )
        candidates = [
            neighbor for neighbor in valid_neighbors
            if isclose(
                edges[neighbor]["w"] + self.cost_to_sink[neighbor],
                best_total,
                rel_tol=1e-12,
                abs_tol=1e-15,
            )
        ]
        return min(candidates, key=lambda i: (edges[i]["d"], i), default=None)

    def on_node_death(self, net: Network, node: Node) -> None:
        self.setup(net)