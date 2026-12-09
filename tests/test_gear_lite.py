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
    net.nodes[1].e_res = 0.05                       # below theta * E0
    proto = GearLite(alpha=0.5, energy_threshold=0.2, penalty=0.2)
    proto.setup(net)
    assert route(proto, net, 0)[0] == [0, 2, 3]


def test_dead_end_drops_as_hole_then_next_packet_escapes():
    # 1 is the greedy choice from 0 but has no other neighbor; 2-3-5 is the detour
    pos = {0: (40.0, 0.0), 1: (30.0, 8.0), 2: (40.0, -22.0),
           3: (20.0, -22.0), 5: (10.0, -15.0), 4: (0.0, 0.0)}
    net = make_net(pos, 4)
    proto = GearLite(alpha=1.0, energy_threshold=0.0, penalty=0.2)
    proto.setup(net)
    assert route(proto, net, 0) == ([0, 1], "hole")
    assert proto.learned[1] == inf
    path, reason = route(proto, net, 0)
    assert reason is None and path == [0, 2, 3, 5, 4]
    assert len(path) == len(set(path))

def test_full_run_explains_every_drop_and_conserves_energy(scenario):
    cfg = dict(scenario, protocol="gear_lite")
    net, _, _ = build(cfg, SeedSequence(7))
    metrics = simulate(cfg, net, GearLite())
    assert metrics.fnd_s is not None
    assert metrics.drops["no_route"] == 0
    spent = sum(cfg["e0_joule"] - n.e_res for n in net.nodes.values() if n.id != net.sink_id)
    assert spent == pytest.approx(metrics.total_energy_j)