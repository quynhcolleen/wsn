"""Shortest-hop routing on the live sensor network."""

import networkx as nx

from ..network import Network, Node, Packet
from .base import Protocol


class ShortestHop(Protocol):
    uses_network_map = True

    def setup(self, net: Network) -> None:
        self.network = net
        alive_graph = nx.subgraph_view(net.graph, filter_node=lambda i: net.nodes[i].alive)
        self.hops = nx.single_source_shortest_path_length(alive_graph, net.sink_id)

    def next_hop(self, node: Node, pkt: Packet) -> int | None:
        hops = self.hops.get(node.id)
        if not node.alive or hops is None or hops == 0:
            return None

        candidates = (
            neighbor for neighbor in node.neighbors
            if self.network.nodes[neighbor].alive and self.hops.get(neighbor) == hops - 1
        )
        distances = self.network.graph[node.id]
        return min(candidates, key=lambda i: (distances[i]["d"], i), default=None)

    def on_node_death(self, net: Network, node: Node) -> None:
        self.setup(net)
