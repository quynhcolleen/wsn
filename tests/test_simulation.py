from math import inf
from pathlib import Path

import networkx as nx
import pytest

from src.config import load_config
from src.metrics import Metrics
from src.network import Network, Node, Packet
from src.protocols.shortest_hop import ShortestHop
from src.run import simulate


class RecordingMetrics(Metrics):
    def __init__(self):
        super().__init__()
        self.paths = {}
        self.deliveries = []

    def on_deliver(self, pkt, now):
        super().on_deliver(pkt, now)
        self.paths[pkt.source_id] = pkt.path.copy()
        self.deliveries.append((pkt.source_id, pkt.generated_at, now, tuple(pkt.path)))


@pytest.fixture
def scenario():
    return load_config(Path(__file__).resolve().parents[1] / "configs" / "base.yaml")


def network_with_edges(edges, *, sink, energy):
    graph = nx.Graph()
    graph.add_nodes_from(range(sink + 1))
    graph.add_weighted_edges_from(edges, weight="d")
    nodes = {
        i: Node(i, (25.0 * i, 0.0), inf if i == sink else energy, sorted(graph[i]))
        for i in graph
    }
    return Network(nodes, graph, sink, metrics=RecordingMetrics())


def test_chain_routes_and_energy_match_hand_calculation(scenario):
    net = network_with_edges(((i, i + 1, 25.0) for i in range(4)), sink=4, energy=0.5)

    metrics = simulate(dict(scenario, ttl=4), net, ShortestHop(), until_s=5.1)

    assert metrics.generated == metrics.delivered == 4
    assert metrics.paths[0] == [0, 1, 2, 3, 4]
    assert all(len(path) == len(set(path)) for path in metrics.paths.values())
    assert metrics.hops_mean == 2.5
    assert max(metrics.delays_s) == pytest.approx(0.064)
    assert metrics.energy_j == {"data": pytest.approx(10 * 225e-6 + 6 * 200e-6), "ctrl": 0}
    assert metrics.total_energy_j == pytest.approx(sum(0.5 - net.nodes[i].e_res for i in range(4)))
    assert net.nodes[4].e_res == inf


def test_energy_ledger_conserves_small_debits_across_a_long_run():
    net = network_with_edges([], sink=100, energy=2.0)
    for i in range(100):
        for _ in range(8_000):
            net.spend_rx(net.nodes[i], 4000, e_elec=50e-9, kind="data", now=0)

    # Each of 100 sensors received 8,000 packets at 200 µJ per packet.
    consumed = sum(2.0 - net.nodes[i].e_res for i in range(100))
    assert net.metrics.total_energy_j == pytest.approx(160.0, abs=1e-9)
    assert net.metrics.total_energy_j == pytest.approx(consumed, abs=1e-9)


def test_unlimited_energy_and_fifo_at_relay(scenario):
    net = network_with_edges([(0, 2, 25), (1, 2, 25), (2, 3, 25)], sink=3, energy=inf)

    metrics = simulate(scenario, net, ShortestHop(), until_s=5.1)

    assert metrics.pdr == 1
    assert metrics.fnd_s is None
    assert metrics.hops == [1, 2, 2]
    assert metrics.delays_s == pytest.approx([0.016, 0.032, 0.048])
    assert metrics.paths == {2: [2, 3], 0: [0, 2, 3], 1: [1, 2, 3]}


def test_round_boundary_preserves_relay_fifo_order(scenario):
    net = network_with_edges([(0, 1, 25), (1, 2, 25)], sink=2, energy=inf)

    metrics = simulate(dict(scenario, send_interval_s=0.016), net, ShortestHop(), until_s=0.065)

    assert metrics.hops == [1, 1, 2]
    assert metrics.delays_s == pytest.approx([0.016, 0.016, 0.048])


def test_simultaneous_arrivals_preserve_fifo_at_busy_relay(scenario):
    edges = [(0, 1, 25), (1, 3, 25), (2, 3, 25), (3, 4, 25)]
    net = network_with_edges(edges, sink=4, energy=inf)
    cfg = dict(scenario, send_interval_s=0.046875, bitrate_bps=128_000)

    metrics = simulate(cfg, net, ShortestHop(), until_s=0.34)

    assert (metrics.delivered, metrics.generated) == (9, 28)
    assert metrics.deliveries[-1] == (2, 0.140625, 0.328125, (2, 3, 4))
    assert metrics.delay_mean_s == pytest.approx(0.11979166666666667)
    assert metrics.hops_mean == pytest.approx(16 / 9)


@pytest.mark.parametrize(("distance_to_one", "expected"), [(20, 2), (10, 1)])
def test_shortest_hop_ties_use_distance_then_id(distance_to_one, expected):
    net = network_with_edges(
        [(0, 1, distance_to_one), (0, 2, 10), (1, 3, 20), (2, 3, 20)], sink=3, energy=0.5,
    )
    protocol = ShortestHop()
    protocol.setup(net)

    assert protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == expected


@pytest.mark.parametrize("source_order", [(0, 1), (1, 0)])
def test_sender_death_at_sink_preserves_simultaneous_completions(scenario, source_order):
    net = network_with_edges([(0, 2, 25), (1, 2, 25)], sink=2, energy=0.5)
    net.nodes = {node_id: net.nodes[node_id] for node_id in (*source_order, 2)}
    net.nodes[0].e_res = 100e-6
    protocol = ShortestHop()

    metrics = simulate(scenario, net, protocol)

    assert metrics.paths == {0: [0, 2], 1: [1, 2]}
    assert metrics.generated == metrics.delivered == 2
    assert metrics.pdr == 1.0
    assert metrics.fnd_s == pytest.approx(5.016)
    assert metrics.total_energy_j == pytest.approx(325e-6)
    assert net.nodes[0].e_res == 0
    assert net.nodes[0].alive is False
    assert net.nodes[1].e_res == pytest.approx(0.5 - 225e-6)
    assert protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) is None


@pytest.mark.parametrize("source_order", [(0, 1), (1, 0)])
def test_receiver_death_cuts_route_and_keeps_completed_hop_energy(scenario, source_order):
    net = network_with_edges([(0, 1, 25), (1, 2, 25)], sink=2, energy=0.5)
    net.nodes = {node_id: net.nodes[node_id] for node_id in (*source_order, 2)}
    net.nodes[1].e_res = 300e-6
    protocol = ShortestHop()

    metrics = simulate(scenario, net, protocol)

    assert metrics.paths == {1: [1, 2]}
    assert metrics.drops == {"dead": 1}
    assert metrics.deaths == 1
    assert metrics.fnd_s == metrics.hnd_s == pytest.approx(5.016)
    assert metrics.total_energy_j == pytest.approx(225e-6 + 300e-6)
    assert net.nodes[1].alive is False
    assert protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) is None


def test_first_death_at_round_boundary_prevents_new_generation(scenario):
    net = network_with_edges([(0, 1, 25)], sink=1, energy=100e-6)

    metrics = simulate(dict(scenario, send_interval_s=0.016), net, ShortestHop())

    assert metrics.fnd_s == pytest.approx(0.032)
    assert metrics.generated == metrics.delivered == 1


def test_packet_at_live_relay_remains_pending_at_first_death(scenario):
    net = network_with_edges([(0, 3, 25), (1, 2, 25), (2, 3, 25)], sink=3, energy=0.5)
    net.nodes[0].e_res = 100e-6

    metrics = simulate(scenario, net, ShortestHop())

    assert metrics.fnd_s == pytest.approx(5.016)
    assert metrics.paths == {0: [0, 3], 2: [2, 3]}
    assert metrics.generated == 3
    assert metrics.pdr == pytest.approx(2 / 3)
    assert not metrics.drops
    assert metrics.total_energy_j == pytest.approx(750e-6)


@pytest.mark.parametrize(("limit", "delivered"), [(0.031, 0), (0.032, 1)])
def test_time_limit_includes_only_transmissions_completed_by_cutoff(scenario, limit, delivered):
    net = network_with_edges([(0, 1, 25)], sink=1, energy=0.5)

    metrics = simulate(dict(scenario, send_interval_s=0.016), net, ShortestHop(), until_s=limit)

    assert metrics.fnd_s is None
    assert metrics.generated == 1
    assert metrics.delivered == delivered
    assert metrics.total_energy_j == pytest.approx(225e-6 * delivered)


@pytest.mark.parametrize("until_s", [None, 0.3])
def test_decimal_cutoff_counts_completion_without_starting_round(scenario, until_s):
    net = network_with_edges([(0, 1, 25)], sink=1, energy=100e-6)
    cfg = dict(scenario, send_interval_s=0.1, bitrate_bps=20_000)

    metrics = simulate(cfg, net, ShortestHop(), until_s=until_s)

    assert metrics.fnd_s == 0.3
    assert metrics.generated == 2
    assert metrics.delivered == 1
    assert metrics.total_energy_j == pytest.approx(100e-6)


def test_time_limit_one_float_below_completion_excludes_it(scenario):
    net = network_with_edges([(0, 1, 25)], sink=1, energy=100e-6)
    cfg = dict(scenario, send_interval_s=0.1, bitrate_bps=20_000)

    metrics = simulate(cfg, net, ShortestHop(), until_s=0.29999999999999993)

    assert metrics.fnd_s is None
    assert metrics.generated == 2
    assert metrics.delivered == 0
    assert metrics.total_energy_j == 0


def test_ttl_exhaustion_and_unreachable_source(scenario):
    net = network_with_edges([(0, 1, 25), (1, 3, 25)], sink=3, energy=0.5)

    metrics = simulate(dict(scenario, ttl=1), net, ShortestHop(), until_s=5.1)

    assert metrics.paths == {1: [1, 3]}
    assert metrics.drops == {"ttl": 1, "no_route": 1}
    assert metrics.pdr == pytest.approx(1 / 3)


def test_no_packets_before_first_round(scenario):
    net = network_with_edges([(0, 1, 25)], sink=1, energy=0.5)

    metrics = simulate(scenario, net, ShortestHop(), until_s=1)

    assert metrics.generated == 0
    assert metrics.pdr is None
    assert metrics.delay_mean_s is None
    assert metrics.hops_mean is None
    assert metrics.total_energy_j == 0


@pytest.mark.parametrize(("field", "value"), [("send_interval_s", 0), ("bitrate_bps", inf), ("ttl", 0)])
def test_invalid_simulation_parameters(scenario, field, value):
    net = network_with_edges([(0, 1, 25)], sink=1, energy=0.5)

    with pytest.raises(ValueError, match=field):
        simulate(dict(scenario, **{field: value}), net, ShortestHop())
