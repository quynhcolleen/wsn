from math import inf
from pathlib import Path

import networkx as nx
import pytest
from numpy.random import SeedSequence

from src.config import load_config
from src.metrics import Metrics
from src.network import Network, Node, Packet, build
from src.protocols.aodv import AODV
from src.protocols.mte import MTE
from src.protocols.shortest_hop import ShortestHop
from src.radio import e_rx, e_tx
from src.run import simulate


class RecordingMetrics(Metrics):
    def __init__(self):
        super().__init__()
        self.paths = {}

    def on_deliver(self, pkt, now):
        super().on_deliver(pkt, now)
        self.paths[pkt.source_id] = pkt.path.copy()


@pytest.fixture
def scenario():
    return load_config(Path(__file__).resolve().parents[1] / "configs" / "base.yaml")


def network_with_edges(edges, *, sink, energy, radius_m=25.0):
    graph = nx.Graph()
    graph.add_nodes_from(range(sink + 1))
    graph.add_weighted_edges_from(edges, weight="d")
    nodes = {
        i: Node(i, (25.0 * i, 0.0), inf if i == sink else energy, sorted(graph[i]))
        for i in graph
    }
    return Network(nodes, graph, sink, metrics=RecordingMetrics(), radius_m=radius_m)


def test_mte_chooses_lower_energy_multihop_over_expensive_direct_link():
    # Direct link 0 -> 2 at 120 m costs e_tx(4000, 120) + e_rx(4000) ≈ 1278.7 uJ.
    # Two 60 m hops 0 -> 1 -> 2 cost 2 * (e_tx(4000, 60) + e_rx(4000)) = 1088 uJ.
    net = network_with_edges([(0, 2, 120.0), (0, 1, 60.0), (1, 2, 60.0)], sink=2, energy=0.5)
    protocol = MTE()
    protocol.setup(net)

    assert protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == 1
    assert protocol.next_hop(net.nodes[1], Packet(0, 0, 4000, 20)) == 2


@pytest.mark.parametrize(("distance_to_one", "expected"), [(20.0, 2), (10.0, 1)])
def test_mte_ties_use_distance_then_id(distance_to_one, expected):
    # Path 0 -> 2 -> 3 has hop lengths (10, 20), total energy identical to (20, 10).
    net = network_with_edges(
        [(0, 1, distance_to_one), (0, 2, 10.0), (1, 3, 30.0 - distance_to_one), (2, 3, 20.0)],
        sink=3,
        energy=0.5,
    )
    protocol = MTE()
    protocol.setup(net)

    assert protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == expected


def test_mte_reroutes_after_node_death():
    net = network_with_edges([(0, 1, 20.0), (1, 3, 20.0), (0, 2, 25.0), (2, 3, 25.0)], sink=3, energy=0.5)
    protocol = MTE()
    protocol.setup(net)
    assert protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == 1

    net.nodes[1].alive = False
    protocol.on_node_death(net, net.nodes[1])
    assert protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == 2


def test_aodv_rreq_broadcasts_match_reachable_sensors_and_ctrl_energy():
    # Connected diamond: sensors {0, 1, 2}, sink = 3. Node 4 is isolated.
    graph = nx.Graph()
    graph.add_nodes_from(range(5))
    graph.add_weighted_edges_from([(0, 1, 20.0), (0, 2, 25.0), (1, 3, 20.0), (2, 3, 25.0)], weight="d")
    nodes = {i: Node(i, (10.0 * i, 0.0), inf if i == 3 else 0.5, sorted(graph[i])) for i in graph}
    net = Network(nodes, graph, sink_id=3, metrics=RecordingMetrics(), radius_m=25.0)

    protocol = AODV()
    protocol.setup(net)
    nxt = protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20))

    assert nxt == 1
    assert protocol.rreq_broadcasts == 3  # Only reachable sensors {0, 1, 2} broadcast RREQ once
    assert 0 in protocol.routes
    assert protocol.routes[0].path == (0, 1, 3)

    # Hand-calculated control energy:
    # RREQ (192 bits): node 0 tx + rx(1, 2); node 1 tx + rx(0, 3[free]); node 2 tx + rx(0, 3[free])
    # = 3 * e_tx(192, 25) + 4 * e_rx(192)
    # RREP (160 bits) along 3 -> 1 -> 0: 3->1 (0 tx + 1 rx) + 1->0 (1 tx + 1 rx)
    expected_ctrl = (
        3 * e_tx(192, 25.0)
        + 4 * e_rx(192)
        + e_rx(160)
        + e_tx(160, 20.0)
        + e_rx(160)
    )
    assert net.metrics.energy_j["data"] == 0.0
    assert net.metrics.energy_j["ctrl"] == pytest.approx(expected_ctrl)
    assert net.metrics.total_energy_j == pytest.approx(sum(0.5 - net.nodes[i].e_res for i in [0, 1, 2, 4]))


def test_aodv_deletes_route_on_node_death_and_rediscovers():
    net = network_with_edges([(0, 1, 20.0), (1, 3, 20.0), (0, 2, 25.0), (2, 3, 25.0)], sink=3, energy=0.5)
    protocol = AODV()
    protocol.setup(net)

    assert protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == 1
    assert 0 in protocol.routes

    net.nodes[1].alive = False
    protocol.on_node_death(net, net.nodes[1])
    assert 0 not in protocol.routes

    assert protocol.next_hop(net.nodes[0], Packet(0, 5.0, 4000, 20)) == 2
    assert protocol.discoveries == 2


def test_only_aodv_incurs_control_energy_and_all_baselines_conserve_energy(scenario):
    results = {}
    for name, proto in [("shortest_hop", ShortestHop()), ("mte", MTE()), ("aodv", AODV())]:
        cfg = dict(scenario, protocol=name)
        net, _, _ = build(cfg, SeedSequence(7))
        metrics = simulate(cfg, net, proto)
        results[name] = metrics

        spent = sum(cfg["e0_joule"] - node.e_res for nid, node in net.nodes.items() if nid != net.sink_id)
        assert metrics.total_energy_j == pytest.approx(spent)
        assert metrics.pdr is not None and 0 < metrics.pdr <= 1.0

    assert results["shortest_hop"].energy_j["ctrl"] == 0.0
    assert results["mte"].energy_j["ctrl"] == 0.0
    assert results["aodv"].energy_j["ctrl"] > 0.0