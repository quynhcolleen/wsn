import csv
from hashlib import sha256
import json
from math import inf
from pathlib import Path
import subprocess
import sys

import networkx as nx
import pytest
import yaml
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
    # Direct link 0 -> 2 at 120 m costs e_tx(4000, 120) + e_rx(4000) = 1478.272 uJ.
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

    assert net.spend_rx(net.nodes[1], 10_000_000, e_elec=50e-9, kind="data", now=5.0)
    assert net.metrics.fnd_s == 5.0
    net.now = 5.0
    protocol.on_node_death(net, net.nodes[1])
    assert 0 not in protocol.routes

    assert protocol.next_hop(net.nodes[0], Packet(0, 5.0, 4000, 20)) == 2
    assert protocol.discoveries == 2


def test_aodv_charges_discovery_airtime_and_reuses_cache_until_expiry(scenario):
    net = network_with_edges([(0, 1, 25.0)], sink=1, energy=0.5)
    protocol = AODV(route_timeout_s=9.0)

    metrics = simulate(scenario, net, protocol, until_s=15.1)

    assert metrics.delays_s == pytest.approx([0.017408, 0.016, 0.017408])
    assert protocol.discoveries == 2
    assert protocol.rreq_broadcasts == 2


def test_aodv_prefers_the_first_arrival_over_the_nearer_busy_relay(scenario):
    edges = [(0, 1, 10), (0, 2, 20), (1, 3, 15), (2, 3, 20), (1, 4, 20)]
    net = network_with_edges(edges, sink=3, energy=0.5)
    # Node 4 sends first. Its request is ahead of node 0's on relay 1's radio.
    net.nodes = {node_id: net.nodes[node_id] for node_id in (4, 0, 1, 2, 3)}
    protocol = AODV()

    metrics = simulate(scenario, net, protocol, until_s=5.15)

    assert protocol.routes[0].path == (0, 2, 3)
    assert metrics.paths[0] == [0, 2, 3]


@pytest.mark.parametrize(("sink_distances", "expected"), [((25, 15), 2), ((20, 20), 1)])
def test_aodv_resolves_exact_arrival_ties_by_distance_then_id(scenario, sink_distances, expected):
    edges = [(0, 1, 10), (0, 2, 20), (1, 3, sink_distances[0]), (2, 3, sink_distances[1])]
    net = network_with_edges(edges, sink=3, energy=0.5)
    protocol = AODV()

    simulate(scenario, net, protocol, until_s=5.15)

    assert protocol.routes[0].path == (0, expected, 3)


def test_aodv_reply_waits_behind_data_on_the_relay_radio(scenario):
    net = network_with_edges([(0, 1, 25.0), (1, 2, 25.0)], sink=2, energy=0.5)
    protocol = AODV()

    metrics = simulate(scenario, net, protocol, until_s=5.1)

    # The relay's own data finishes at 17.536 ms. Its 0.640 ms reply
    # to node 0 follows, then node 0's data needs two 16 ms hops.
    assert metrics.delays_s == pytest.approx([0.017536, 0.050176])
    assert metrics.paths == {1: [1, 2], 0: [0, 1, 2]}


def test_aodv_stops_at_first_death_during_rreq(scenario):
    net = network_with_edges([(0, 1, 25.0), (1, 2, 25.0)], sink=2, energy=0.5)
    net.nodes[0].e_res = 10e-6
    protocol = AODV()

    metrics = simulate(scenario, net, protocol)

    # Both sources broadcast first. The remaining 10 uJ at node 0 and the
    # TX and RX at node 1 are the only debits at the cutoff.
    assert metrics.fnd_s == 5.000768
    assert metrics.energy_j == {"data": 0.0, "ctrl": pytest.approx(30.4e-6)}
    assert protocol.rreq_broadcasts == 2
    assert metrics.generated == 2 and metrics.delivered == 0
    assert not metrics.drops
    assert protocol.routes == {}


@pytest.mark.parametrize("order", [(0, 1, 2, 3), (1, 0, 2, 3)])
def test_aodv_completes_rreq_if_another_broadcast_kills_its_sender(scenario, order):
    net = network_with_edges([(0, 1, 25), (1, 2, 25), (2, 3, 25)], sink=3, energy=0.5)
    net.nodes = {node_id: net.nodes[node_id] for node_id in order}
    net.nodes[1].e_res = 5e-6
    protocol = AODV()

    metrics = simulate(scenario, net, protocol)

    # Node 1 depletes its remaining battery. Both live neighbors pay TX and RX.
    assert protocol.rreq_broadcasts == 3
    assert metrics.fnd_s == 5.000768
    assert metrics.energy_j == {"data": 0.0, "ctrl": pytest.approx(45.8e-6)}
    assert not metrics.drops


def test_aodv_stops_at_first_death_during_rrep(scenario):
    net = network_with_edges([(0, 1, 25.0)], sink=1, energy=15e-6)
    protocol = AODV()

    metrics = simulate(scenario, net, protocol)

    assert metrics.fnd_s == 5.001408
    assert metrics.energy_j == {"data": 0.0, "ctrl": pytest.approx(15e-6)}
    assert metrics.generated == 1 and metrics.delivered == 0
    assert not metrics.drops
    assert protocol.routes == {}


def test_aodv_time_limit_leaves_an_unfinished_reply_pending(scenario):
    net = network_with_edges([(0, 1, 25.0)], sink=1, energy=0.5)
    protocol = AODV()

    metrics = simulate(scenario, net, protocol, until_s=5.001)

    assert metrics.fnd_s is None
    assert metrics.energy_j == {"data": 0.0, "ctrl": pytest.approx(10.8e-6)}
    assert metrics.generated == 1 and metrics.delivered == 0
    assert not metrics.drops
    assert protocol.routes == {}


@pytest.mark.parametrize("limit", [5.000768, 5.1])
def test_aodv_flood_without_a_sink_path_records_no_route(scenario, limit):
    net = network_with_edges([], sink=1, energy=0.5)

    metrics = simulate(scenario, net, AODV(), until_s=limit)

    assert metrics.generated == 1 and metrics.delivered == 0
    assert metrics.drops == {"no_route": 1}
    assert metrics.energy_j == {"data": 0.0, "ctrl": pytest.approx(10.8e-6)}


def test_aodv_reuses_a_discovery_already_in_progress(scenario):
    net = network_with_edges([(0, 1, 25.0)], sink=1, energy=0.5)
    protocol = AODV()

    metrics = simulate(dict(scenario, send_interval_s=0.001), net, protocol, until_s=0.019)

    assert protocol.discoveries == 1
    assert protocol.rreq_broadcasts == 1
    assert metrics.generated == 18
    assert metrics.delays_s == pytest.approx([0.017408])


def test_aodv_rediscovers_if_a_waiting_packets_route_expires(scenario):
    net = network_with_edges([(0, 1, 25.0)], sink=1, energy=0.5)
    protocol = AODV(route_timeout_s=0.005)

    metrics = simulate(dict(scenario, send_interval_s=0.001), net, protocol, until_s=0.04)

    assert metrics.delivered == 2
    assert metrics.delays_s == pytest.approx([0.017408, 0.033816])
    assert not metrics.drops


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        ({}, {"rreq_bits": 192, "rrep_bits": 160, "route_timeout_s": 300.0}),
        (
            {"rreq_bits": "96", "rrep_bits": "80", "route_timeout_s": "6.25"},
            {"rreq_bits": 96, "rrep_bits": 80, "route_timeout_s": 6.25},
        ),
    ],
)
def test_aodv_csv_contains_effective_config(scenario, tmp_path, settings, expected):
    cfg = dict(scenario, n_nodes=1, area=[1, 1], sink=[0, 0], e0_joule=0.001)
    if settings:
        cfg["aodv"] = settings
    config_path = tmp_path / "scenario.yaml"
    config_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    output = tmp_path / "result.csv"

    subprocess.run(
        [sys.executable, "-m", "src.run", "--config", str(config_path),
         "--protocol", "aodv", "--seed", "7", "--output", str(output)],
        cwd=Path(__file__).resolve().parents[1], check=True,
    )

    payload = output.read_bytes()
    row, = csv.DictReader(payload.decode("utf-8").splitlines())
    config_json = row["config_json"]
    recorded = json.loads(config_json)
    assert recorded["protocol"] == "aodv"
    assert recorded["aodv"] == expected
    assert row["seed"] == "7"
    assert row["run_id"] == sha256(f"7:{config_json}".encode("utf-8")).hexdigest()
    assert b"\r\n" not in payload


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
