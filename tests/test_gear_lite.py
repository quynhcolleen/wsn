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


@pytest.fixture
def dead_end_network():
    positions = {0: (40.0, 0.0), 1: (30.0, 8.0), 2: (40.0, -22.0),
                 3: (20.0, -22.0), 5: (10.0, -15.0), 4: (0.0, 0.0)}
    return make_net(positions, 4)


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


def test_alpha_one_is_greedy_toward_sink():
    pos = {r * 4 + c: (20.0 * c, 20.0 * r + 20.0) for r in range(4) for c in range(4)}
    pos[16] = (0.0, 0.0)
    net = make_net(pos, 16)
    proto = GearLite(alpha=1.0, energy_threshold=0.0, penalty=0.0)
    proto.setup(net)
    path, reason = route(proto, net, 15)
    assert reason is None and path[-1] == 16
    assert all(proto.d_sink[b] < proto.d_sink[a] for a, b in zip(path, path[1:]))


def test_low_energy_relay_is_avoided():
    pos = {0: (40.0, 0.0), 1: (20.0, 5.0), 2: (20.0, -5.0), 3: (0.0, 0.0)}
    net = make_net(pos, 3)
    net.nodes[1].e_res = 0.05
    proto = GearLite(alpha=0.5, energy_threshold=0.2, penalty=0.2)
    proto.setup(net)
    proto.e_est[0][1] = net.nodes[1].e_res
    assert route(proto, net, 0)[0] == [0, 2, 3]


@pytest.mark.parametrize(("relay_energy", "expected"), [(0.125, 1), (0.124, 2)])
def test_energy_threshold_includes_exact_boundary(relay_energy, expected):
    net = make_net({0: (40, 0), 1: (20, 0), 2: (25, 0), 3: (0, 0)}, 3)
    net.nodes[1].e_res = relay_energy
    proto = GearLite(alpha=1.0, energy_threshold=0.25)
    proto.setup(net)
    proto.e_est[0][1] = relay_energy

    assert proto.next_hop(net.nodes[0], Packet(0, 0.0, 4000, 20)) == expected


def test_weak_forward_relay_is_preferred_to_fully_charged_detour():
    net = make_net({0: (40, 0), 1: (20, 0), 2: (45, 0), 3: (0, 0)}, 3)
    net.nodes[1].e_res = 0.05
    proto = GearLite(alpha=0.0, energy_threshold=0.2)
    proto.setup(net)
    proto.e_est[0][1] = net.nodes[1].e_res

    assert proto.next_hop(net.nodes[0], Packet(0, 0.0, 4000, 20)) == 1


@pytest.mark.parametrize(
    ("relay_one", "relay_two", "expected"),
    [pytest.param((20, 0), (30, 0), 2, id="nearest-relay"),
     pytest.param((30, 6), (30, -6), 1, id="lowest-id")],
)
def test_equal_cost_relays_use_hop_distance_then_node_id(relay_one, relay_two, expected):
    net = make_net({0: (40, 0), 1: relay_one, 2: relay_two, 3: (0, 0)}, 3)
    net.nodes[0].neighbors.reverse()
    proto = GearLite(alpha=0.0)
    proto.setup(net)

    assert proto.next_hop(net.nodes[0], Packet(0, 0.0, 4000, 20)) == expected


def test_dead_end_drops_as_hole_then_next_packet_escapes(dead_end_network):
    net = dead_end_network
    proto = GearLite(alpha=1.0, energy_threshold=0.0, penalty=0.2)
    proto.setup(net)
    assert route(proto, net, 0) == ([0, 1], "hole")
    assert proto.learned[1] == inf
    path, reason = route(proto, net, 0)
    assert reason is None and path == [0, 2, 3, 5, 4]
    assert len(path) == len(set(path))


@pytest.mark.parametrize("alpha", [0.0, 1.0])
def test_colocated_sensors_deliver_in_one_hop(scenario, alpha):
    net = make_net({0: (0.0, 0.0), 1: (0.0, 0.0), 2: (0.0, 0.0)}, 2)
    metrics = simulate(
        scenario, net, GearLite(alpha=alpha), until_s=1.5 * scenario["send_interval_s"],
    )

    assert metrics.generated == metrics.delivered == 2
    assert metrics.hops == [1, 1]
    assert not metrics.drops
    expected_energy = 2 * scenario["packet_bits"] * scenario["radio"]["e_elec"]
    assert metrics.energy_j["data"] == pytest.approx(expected_energy)


def test_colocated_sensor_uses_unvisited_relay_when_sink_is_visited():
    net = make_net({0: (0.0, 0.0), 1: (1.0, 0.0), 2: (0.0, 0.0)}, 2)
    proto = GearLite()
    proto.setup(net)
    pkt = Packet(0, 0.0, 4000, 20)
    pkt.visited.add(net.sink_id)

    assert proto.next_hop(net.nodes[0], pkt) == 1


def test_simulation_records_hole_drop(scenario, dead_end_network):
    proto = GearLite(alpha=1.0, energy_threshold=0.0, penalty=0.2)
    metrics = simulate(
        scenario, dead_end_network, proto, until_s=1.5 * scenario["send_interval_s"],
    )

    assert metrics.generated == 5
    assert metrics.delivered == 4
    assert metrics.drops == {"hole": 1}


@pytest.mark.parametrize(
    ("ttl", "hops", "drops"),
    [(1, [1], {"ttl": 1}), (2, [1, 2], {})],
)
def test_ttl_exhaustion_still_allows_delivery_at_sink(scenario, ttl, hops, drops):
    net = make_net({0: (40, 0), 1: (20, 0), 2: (0, 0)}, 2)
    metrics = simulate(
        dict(scenario, ttl=ttl), net, GearLite(alpha=1.0),
        until_s=1.5 * scenario["send_interval_s"],
    )

    assert metrics.generated == 2
    assert sorted(metrics.hops) == hops
    assert metrics.drops == drops


def test_full_run_reaches_fnd_and_conserves_energy(scenario):
    cfg = dict(scenario, protocol="gear_lite")
    net, _, _ = build(cfg, SeedSequence(7))
    metrics = simulate(cfg, net, GearLite())
    assert metrics.fnd_s is not None
    assert metrics.energy_j["ctrl"] > 0
    assert metrics.drops["no_route"] == 0
    spent = sum(cfg["e0_joule"] - n.e_res for n in net.nodes.values() if n.id != net.sink_id)
    assert spent == pytest.approx(metrics.total_energy_j)
