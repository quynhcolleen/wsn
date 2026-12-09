from math import dist, inf
from pathlib import Path

import networkx as nx
import pytest
from numpy.random import SeedSequence

from src.config import load_config
from src.metrics import Metrics
from src.network import Network, Node, Packet, build
from src.protocols.gear_lite import GearLite
from src.run import simulate


@pytest.fixture
def scenario():
    return load_config(Path(__file__).resolve().parents[1] / "configs" / "base.yaml")


def make_net(positions, sink, *, energy=0.5, radius=25.0):
    """Unit-disk graph from explicit coordinates; the sink has infinite energy."""
    graph = nx.Graph()
    graph.add_nodes_from(positions)
    for a in positions:
        for b in positions:
            if a < b and dist(positions[a], positions[b]) <= radius:
                graph.add_edge(a, b, d=dist(positions[a], positions[b]))
    nodes = {
        i: Node(i, p, inf if i == sink else energy, sorted(graph[i]))
        for i, p in positions.items()
    }
    return Network(nodes, graph, sink, metrics=Metrics(), radius_m=radius,
                   config={"e0_joule": energy})


def route(proto, net, src, ttl=20):
    """Walk one packet hop by hop without SimPy; return (path, drop_reason)."""
    pkt = Packet(src, 0.0, 4000, ttl)
    node = net.nodes[src]
    while node.id != net.sink_id:
        nxt = proto.next_hop(node, pkt)
        if nxt is None:
            return pkt.path, pkt.drop_reason
        pkt.path.append(nxt)
        pkt.visited.add(nxt)
        node = net.nodes[nxt]
    return pkt.path, None
