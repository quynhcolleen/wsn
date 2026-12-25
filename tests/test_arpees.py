from fractions import Fraction
from math import dist, inf
from pathlib import Path

import networkx as nx
import pytest
from numpy.random import SeedSequence

from src.config import load_config
from src.metrics import DROP_REASONS, Metrics
from src.network import Network, Node, Packet, build
from src.protocols.arpees import Arpees
from src.protocols.base import ControlReceipt, DiscoveryOutcome
from src.run import SUPPORTED_PROTOCOLS, simulate
from src.sprint6 import measure_network
from src.timing import SimulationEnvironment

ASKING, A, B, C, SINK = range(5)
EXAMPLE = [(0, 0), (20, 0), (15, 15), (10, 0), (40, 0)]
EXAMPLE_LINKS = [(ASKING, A), (ASKING, B), (ASKING, C), (A, SINK), (B, SINK), (C, SINK)]
REQUEST_TX, CONTROL_RX = 11.25e-6, 10e-6
REPLY_TX = {A: 10.8e-6, B: 10.9e-6, C: 10.2e-6}


class RecordingMetrics(Metrics):
    def __init__(self):
        super().__init__()
        self.paths = {}

    def on_deliver(self, pkt, now):
        super().on_deliver(pkt, now)
        self.paths.setdefault(pkt.source_id, []).append(tuple(pkt.path))


@pytest.fixture
def scenario():
    return load_config(Path(__file__).resolve().parents[1] / "configs" / "base.yaml")


def network(positions, links, energies):
    sink = len(positions) - 1
    graph = nx.Graph()
    graph.add_nodes_from(range(sink + 1))
    for u, v in links:
        graph.add_edge(u, v, d=dist(positions[u], positions[v]))
    batteries = [*energies, inf]
    nodes = {i: Node(i, positions[i], batteries[i], sorted(graph[i])) for i in graph}
    return Network(nodes, graph, sink, metrics=RecordingMetrics(), radius_m=25.0)


def example(energies=(0.5, 0.5, 0.5, 0.5)):
    return network(EXAMPLE, EXAMPLE_LINKS, energies)


def prepared(cfg, net, **settings):
    net.config = dict(cfg, arpees=settings)
    protocol = Arpees()
    protocol.setup(net)
    return protocol


@pytest.mark.parametrize(("energy_a", "scores", "relay"), [
    (0.5, (0.5, 0.257248, 0.166667), A),
    (0.2, (0.2, 0.257248, 0.166667), B),
])
def test_relay_matches_hand_calculation(scenario, energy_a, scores, relay):
    protocol = prepared(scenario, example())
    replies = {A: energy_a, B: 0.5, C: 0.5}

    assert [protocol.score(ASKING, j, replies[j]) for j in (A, B, C)] == pytest.approx(scores, abs=1e-6)
    assert protocol.choose(ASKING, replies) == relay


def test_equal_scores_prefer_the_nearest_then_the_lowest_id(scenario):
    protocol = prepared(scenario, example())
    assert protocol.score(ASKING, A, 0.125) == protocol.score(ASKING, C, 0.375)
    assert protocol.choose(ASKING, {A: 0.125, C: 0.375}) == C

    mirrored = network([(0, 0), (15, -15), (15, 15), (40, 0)], [(0, 1), (0, 2), (1, 3), (2, 3)], [0.5] * 3)
    protocol = prepared(scenario, mirrored)
    assert protocol.choose(0, {2: 0.5, 1: 0.5}) == 1


def test_one_request_charges_every_participant(scenario):
    net = example()
    protocol = Arpees()

    metrics = simulate(scenario, net, protocol, until_s=6)

    replies = sum(REPLY_TX.values())
    assert metrics.energy_j["ctrl"] == pytest.approx(REQUEST_TX + 3 * CONTROL_RX + replies + 3 * CONTROL_RX)
    assert metrics.energy_j["ctrl"] == pytest.approx(103.15e-6)
    data_20_m = 4000 * (50e-9 + 10e-12 * 400)
    assert 0.5 - net.nodes[ASKING].e_res == pytest.approx(REQUEST_TX + 3 * CONTROL_RX + data_20_m)
    assert 0.5 - net.nodes[A].e_res == pytest.approx(CONTROL_RX + REPLY_TX[A] + 200e-6 + 2 * data_20_m)
    assert metrics.control_tx_bits == 4 * 200
    assert protocol.requests == {ASKING: 1}
    assert metrics.paths[ASKING] == [(ASKING, A, SINK)]


def test_data_waits_for_the_last_reply(scenario):
    metrics = simulate(scenario, example(), Arpees(), until_s=6)

    assert max(metrics.delays_s) == pytest.approx(0.016 + 0.0008 + 0.016 + 0.016)


def test_node_in_range_of_the_sink_never_asks(scenario):
    net = network([(0, 0), (10, 0), (20, 0)], [(0, 1), (0, 2), (1, 2)], [0.5, 0.5])
    protocol = Arpees()

    metrics = simulate(scenario, net, protocol, until_s=21)

    assert not protocol.requests and metrics.energy_j["ctrl"] == 0
    assert metrics.paths == {0: [(0, 2)] * 4, 1: [(1, 2)] * 4}


@pytest.mark.parametrize(("frames", "requests"), [(1, 6), (2, 3), (3, 2), (4, 2), (6, 1), (30, 1)])
def test_relay_is_kept_for_one_arpees_round(scenario, frames, requests):
    protocol = Arpees()

    metrics = simulate(dict(scenario, arpees={"relay_frames": frames}), example(), protocol, until_s=31)

    assert protocol.requests == {ASKING: requests}
    assert metrics.energy_j["ctrl"] == pytest.approx(requests * 103.15e-6)
    assert metrics.delivered == metrics.generated == 24


def test_packets_queued_together_share_one_request(scenario):
    positions = [(0, 0), (0, 5), (0, -5), (20, 0), (40, 0)]
    net = network(positions, [(1, 0), (2, 0), (0, 3), (3, 4)], [0.5] * 4)
    protocol = Arpees()

    metrics = simulate(scenario, net, protocol, until_s=6)

    assert protocol.requests == {0: 1, 1: 1, 2: 1}
    assert metrics.paths == {0: [(0, 3, 4)], 1: [(1, 0, 3, 4)], 2: [(2, 0, 3, 4)], 3: [(3, 4)]}


def test_dead_relay_is_replaced_before_the_round_ends(scenario):
    net = example((0.5, 1.2e-3, 1.3e-3, 1.3e-3))
    protocol = Arpees()

    metrics = simulate(scenario, net, protocol, until_s=16, stop_at="disconnected")

    assert [i for i, node in net.nodes.items() if not node.alive] == [A]
    assert 10 < metrics.fnd_s < 15
    assert protocol.requests == {ASKING: 2}
    assert [path[1] for path in metrics.paths[ASKING]] == [A, A, B]


def test_isolated_node_drops_its_packets_and_the_run_ends(scenario):
    positions = [(0, 0), (20, 0), (40, 10), (40, 0)]
    net = network(positions, [(0, 1), (1, 3), (2, 3)], [0.5, 700e-6, 1.2e-3])

    metrics = simulate(scenario, net, Arpees(), stop_at="disconnected")

    assert net.stopped and net.nodes[0].alive
    assert metrics.drops["no_route"] > 0
    pending = metrics.generated - metrics.delivered - metrics.drops.total()
    assert pending == 0


def test_packet_sent_back_to_a_visited_node_is_dropped(scenario):
    positions = [(0, 0), (-5, 20), (-10, 40), (0, 60), (30, 0)]
    net = network(positions, [(0, 1), (1, 2), (2, 3), (3, 4)], [0.5] * 4)

    metrics = simulate(scenario, net, Arpees(), until_s=6)

    assert metrics.paths == {3: [(3, 4)]}
    assert metrics.drops == {"no_route": 3}


def ask(protocol, net, heard, silent=(), after_reply=lambda sender: None):
    env = SimulationEnvironment(Fraction(5))

    def send_control(sender, receiver, size, radio):
        yield env.timeout(0)
        if receiver is None:
            return ControlReceipt(heard)
        after_reply(sender)
        return False if sender.id in silent else ControlReceipt((receiver.id,))

    node, pkt = net.nodes[ASKING], Packet(ASKING, env.now, 4000, 20)
    discovery = protocol.prepare_route(node, pkt, env, send_control)
    assert protocol.prepare_route(node, pkt, env, send_control) is discovery
    env.run()
    assert protocol.requests == {ASKING: 1}
    return discovery.value, protocol.next_hop(node, pkt)


@pytest.mark.parametrize(("heard", "silent", "relay"), [
    ((B, C), (), B), ((A, B, C), (A,), B), ((A, B, C), (A, B), C), ((C,), (), C),
])
def test_only_neighbors_that_answered_are_considered(scenario, heard, silent, relay):
    net = example()
    assert ask(prepared(scenario, net), net, heard, silent) == (DiscoveryOutcome.READY, relay)


@pytest.mark.parametrize(("heard", "silent"), [((), ()), ((A, B, C), (A, B, C))])
def test_no_answer_means_no_route(scenario, heard, silent):
    net = example()
    assert ask(prepared(scenario, net), net, heard, silent) == (DiscoveryOutcome.UNREACHABLE, None)


def test_reply_carries_the_energy_read_before_waiting_for_the_radio(scenario):
    net = example()

    def drain(sender):
        if sender.id == A:
            sender.e_res = 0.01

    assert ask(prepared(scenario, net), net, (A, B, C), after_reply=drain) == (DiscoveryOutcome.READY, A)


def test_neighbor_killed_by_its_own_reply_is_not_chosen(scenario):
    net = example()

    def kill(sender):
        if sender.id == A:
            sender.alive = False

    assert ask(prepared(scenario, net), net, (A, B, C), after_reply=kill) == (DiscoveryOutcome.READY, B)


@pytest.mark.parametrize("model", [
    {}, {"loss_rate": 0.2}, {"overhearing": True}, {"staggered_sources": True}, {"idle_power_w": 1e-4},
])
@pytest.mark.parametrize("stop_at", ["first_death", "disconnected"])
def test_accounts_balance_on_random_networks(scenario, model, stop_at):
    cfg = dict(scenario, protocol="arpees", n_nodes=15, area=[60, 60], sink=[30, 30], e0_joule=0.004,
               model=model, arpees={"relay_frames": 2})
    rows = []
    for _ in range(2):
        row, net = measure_network(cfg, 3, stop_at=stop_at, protocol=Arpees())
        rows.append(row)
        assert abs(row["energy_balance_error_j"]) < 1e-9
        assert row["e_ctrl_j"] > 0 and row["pending"] >= 0
        lost = net.metrics.drops.total()
        assert row["generated"] == row["delivered"] + row["pending"] + lost
        assert set(net.metrics.drops) <= {*DROP_REASONS, "loss"}
    assert rows[0] == rows[1]


def test_delivered_paths_never_repeat_a_node(scenario):
    cfg = dict(scenario, n_nodes=50, e0_joule=0.02)
    net, _, _ = build(cfg, SeedSequence(2))
    net.metrics = RecordingMetrics()

    simulate(cfg, net, Arpees())

    paths = [path for group in net.metrics.paths.values() for path in group]
    assert paths and all(len(set(path)) == len(path) for path in paths)


@pytest.mark.parametrize("settings", [
    {"relay_frames": 0}, {"relay_frames": 1.5}, {"relay_frames": True}, {"request_bits": -1}, {"reply_bits": "200"},
    {"relay_rounds": 30}, None,
])
def test_invalid_settings_are_rejected(scenario, settings):
    net = example()
    net.config = dict(scenario, arpees=settings)
    with pytest.raises(ValueError, match="arpees"):
        Arpees().setup(net)


def test_published_values_are_the_defaults(scenario):
    net = example()
    net.config = scenario
    protocol = Arpees()
    protocol.setup(net)
    assert (protocol.relay_frames, protocol.request_bits, protocol.reply_bits) == (30, 200, 200)
    assert "arpees" not in SUPPORTED_PROTOCOLS


def test_request_cut_by_the_time_limit_leaves_the_packet_pending(scenario):
    net = network([(0, 0), (20, 0), (40, 0)], [(0, 1), (1, 2)], [0.5, 0.5])

    metrics = simulate(scenario, net, Arpees(), until_s=5.0008)

    assert metrics.generated == 2 and not metrics.delivered and not metrics.drops


def test_unheard_request_ending_at_the_time_limit_is_still_a_drop(scenario):
    class Lost:
        def random(self):
            return 0

    net = network([(0, 0), (20, 0), (40, 0)], [(0, 1), (1, 2)], [0.5, 0.5])

    metrics = simulate(dict(scenario, model={"loss_rate": 0.5}), net, Arpees(), until_s=5.0008, rng=Lost())

    assert metrics.drops == {"no_route": 1}
