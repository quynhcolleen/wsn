from fractions import Fraction
from math import fsum, inf
from pathlib import Path

import networkx as nx
import pytest
from numpy.random import SeedSequence, default_rng

from src.config import load_config, model_settings, validate_config
from src.metrics import DROP_REASONS, Metrics
from src.network import Network, Node, build
from src.protocols.aodv import AODV
from src.protocols.mte import MTE
from src.protocols.shortest_hop import ShortestHop
from src.run import SUPPORTED_PROTOCOLS, create_protocol, simulate
from src.sprint6 import measure_network

TX, RX, ACK_TX, ACK_RX = 225e-6, 200e-6, 4.95e-6, 4.4e-6
FLOOD_TX, FLOOD_RX = 10.8e-6, 9.6e-6
REPLY_RX = 8e-6


class RecordingMetrics(Metrics):
    def __init__(self):
        super().__init__()
        self.generated_at = {}
        self.paths = {}

    def on_generate(self, pkt):
        super().on_generate(pkt)
        self.generated_at.setdefault(pkt.source_id, []).append(pkt.generated_at)

    def on_deliver(self, pkt, now):
        super().on_deliver(pkt, now)
        self.paths[pkt.source_id] = pkt.path.copy()


class Script:
    def __init__(self, *values):
        self.values = list(values)

    def random(self):
        return self.values.pop(0)


@pytest.fixture
def scenario():
    return load_config(Path(__file__).resolve().parents[1] / "configs" / "base.yaml")


def network(edges, energies):
    sink = len(energies)
    graph = nx.Graph()
    graph.add_nodes_from(range(sink + 1))
    graph.add_weighted_edges_from(edges, weight="d")
    batteries = [*energies, inf]
    nodes = {i: Node(i, (25.0 * i, 0.0), batteries[i], sorted(graph[i])) for i in graph}
    return Network(nodes, graph, sink, metrics=RecordingMetrics(), radius_m=25.0)


LOST, HEARD = 0.499, 0.5


def lossy(scenario):
    return dict(scenario, model={"loss_rate": 0.5})


def test_offsets_are_fixed_per_sensor_and_shared_by_protocols(scenario):
    cfg = dict(scenario, model={"staggered_sources": True})
    draws = default_rng(5).uniform(0, 5, size=2)
    expected = {i: [k * 5 + Fraction(int(draw * 1_000_000), 1_000_000) for k in (1, 2, 3)]
                for i, draw in enumerate(draws)}
    for protocol in (ShortestHop(), AODV()):
        net = network([(0, 2, 25), (1, 2, 25)], [0.5, 0.5])
        metrics = simulate(cfg, net, protocol, until_s=20, rng=default_rng(5))
        assert metrics.generated_at == expected
        assert metrics.delivered == 6


def test_run_stops_at_the_first_death_when_sources_are_staggered(scenario):
    class Offsets:
        def uniform(self, low, high, size):
            return [0, 0.008]

    net = network([(0, 2, 25), (1, 2, 25)], [100e-6, 100e-6])
    metrics = simulate(dict(scenario, model={"staggered_sources": True}), net, ShortestHop(), rng=Offsets())

    assert metrics.fnd_s == 5.016
    assert (metrics.generated, metrics.delivered) == (2, 1)
    assert metrics.total_energy_j == pytest.approx(100e-6)


def test_lost_packet_is_sent_again_and_every_attempt_costs_energy(scenario):
    net = network([(0, 1, 25)], [0.5])

    metrics = simulate(lossy(scenario), net, ShortestHop(), until_s=6, rng=Script(LOST, HEARD))

    assert metrics.delays_s == [0.032704]
    assert metrics.energy_j == {"data": pytest.approx(2 * TX), "ctrl": pytest.approx(ACK_RX)}
    assert (metrics.data_tx_bits, metrics.control_tx_bits) == (8000, 88)


def test_relay_pays_for_lost_receptions_and_for_its_ack(scenario):
    net = network([(0, 1, 25), (1, 2, 25)], [0.5, 0.5])
    script = Script(LOST, HEARD, HEARD, HEARD)

    metrics = simulate(lossy(scenario), net, ShortestHop(), until_s=6, rng=script)

    assert metrics.paths == {1: [1, 2], 0: [0, 1, 2]} and not script.values
    assert 0.5 - net.nodes[0].e_res == pytest.approx(2 * TX + ACK_RX)
    assert 0.5 - net.nodes[1].e_res == pytest.approx(2 * TX + 2 * ACK_RX + 2 * RX + ACK_TX)


def test_packet_is_dropped_after_three_retransmissions(scenario):
    net = network([(0, 1, 25)], [0.5])

    metrics = simulate(lossy(scenario), net, ShortestHop(), until_s=6, rng=Script(*[LOST] * 4))

    assert metrics.drops == {"loss": 1} and metrics.delivered == 0
    assert "loss" not in DROP_REASONS
    assert metrics.energy_j == {"data": pytest.approx(4 * TX), "ctrl": 0}


def test_sender_that_dies_on_a_lost_attempt_drops_its_packet(scenario):
    net = network([(0, 1, 25)], [100e-6])

    metrics = simulate(lossy(scenario), net, ShortestHop(), rng=Script(LOST))

    assert metrics.fnd_s == 5.016352
    assert metrics.drops == {"dead": 1}


def test_time_limit_between_attempts_leaves_the_packet_pending(scenario):
    net = network([(0, 1, 25)], [0.5])

    metrics = simulate(lossy(scenario), net, ShortestHop(), until_s=5.016352, rng=Script(LOST))

    assert metrics.generated == 1 and not metrics.delivered and not metrics.drops


def test_broadcasts_are_lost_separately_and_not_repeated(scenario):
    net = network([(0, 1, 20), (1, 3, 20), (0, 2, 25), (2, 3, 25)], [0.5] * 3)
    protocol = AODV()
    protocol.setup(net)

    class LoseFirst:
        used = False

        def random(self):
            lost, self.used = not self.used, True
            return LOST if lost else HEARD

    metrics = simulate(lossy(scenario), net, protocol, until_s=6, rng=LoseFirst())

    assert metrics.paths[0] == [0, 2, 3]
    assert protocol.discoveries_by_source == {0: 1, 1: 1, 2: 1}
    assert metrics.delivered == 3


def test_lost_route_reply_is_sent_again(scenario):
    net = network([(0, 1, 25)], [0.5])
    script = Script(HEARD, LOST, HEARD, HEARD)

    metrics = simulate(lossy(scenario), net, AODV(), until_s=6, rng=script)

    assert metrics.delays_s == [pytest.approx(768e-6 + 2 * (640e-6 + 352e-6) + 16.352e-3)]
    assert metrics.energy_j == {
        "data": pytest.approx(TX), "ctrl": pytest.approx(FLOOD_TX + 2 * REPLY_RX + ACK_TX + ACK_RX)}
    assert metrics.control_tx_bits == 192 + 2 * 160 + 2 * 88


def test_source_searches_again_if_every_route_reply_is_lost(scenario):
    net = network([(0, 1, 25)], [0.5])
    script = Script(HEARD, *[LOST] * 4, HEARD, HEARD, HEARD)
    protocol = AODV()

    metrics = simulate(lossy(scenario), net, protocol, until_s=6, rng=script)

    assert protocol.discoveries == 2 and not script.values
    assert metrics.delivered == 1 and not metrics.drops


def test_packet_is_dropped_if_no_node_hears_its_route_request(scenario):
    net = network([(0, 1, 25)], [0.5])

    metrics = simulate(lossy(scenario), net, AODV(), until_s=6, rng=Script(LOST))

    assert metrics.drops == {"no_route": 1}


def test_route_replies_are_overheard(scenario):
    net = network([(0, 1, 20), (0, 2, 20), (1, 2, 20)], [0.5, 0.5])

    metrics = simulate(dict(scenario, model={"overhearing": True}), net, AODV(), until_s=6)

    assert metrics.energy_j["ctrl"] == pytest.approx(4 * (FLOOD_TX + FLOOD_RX) + 4 * REPLY_RX)
    assert metrics.energy_j["data"] == pytest.approx(2 * (216e-6 + RX))


def test_overhearing_neighbors_pay_for_each_unicast(scenario):
    net = network([(0, 2, 25), (1, 2, 25), (0, 1, 25)], [0.5, 0.5])

    metrics = simulate(dict(scenario, model={"overhearing": True}), net, ShortestHop(), until_s=6)

    assert metrics.delivered == 2
    assert metrics.energy_j == {"data": pytest.approx(2 * (TX + RX)), "ctrl": 0}
    assert all(0.5 - net.nodes[i].e_res == pytest.approx(TX + RX) for i in (0, 1))


def test_receiver_is_charged_once_when_overhearing_is_on(scenario):
    net = network([(0, 1, 25), (1, 2, 25)], [0.5, 0.5])

    simulate(dict(scenario, model={"overhearing": True}), net, ShortestHop(), until_s=6)

    assert 0.5 - net.nodes[0].e_res == pytest.approx(TX + 2 * RX)
    assert 0.5 - net.nodes[1].e_res == pytest.approx(RX + 2 * TX)


def test_death_by_overhearing_updates_the_protocol(scenario):
    net = network([(0, 1, 25), (0, 4, 25), (1, 4, 25), (1, 3, 25), (3, 4, 25), (2, 1, 25)],
                  [0.5, 150e-6, 0.5, 0.5])
    protocol = ShortestHop()

    metrics = simulate(dict(scenario, model={"overhearing": True}), net, protocol, until_s=5.02,
                       stop_at="disconnected")

    assert not net.nodes[1].alive
    assert 1 not in protocol.hops and 2 not in protocol.hops
    assert metrics.fnd_s == metrics.partition_s == 5.016
    assert metrics.delivered == 3 and metrics.drops == {"dead": 1}
    assert metrics.total_energy_j == pytest.approx(150e-6 + 3 * TX + 3 * RX)


def test_idle_radio_is_charged_for_each_completed_round(scenario):
    net = network([(0, 1, 25)], [0.5])

    metrics = simulate(dict(scenario, model={"idle_power_w": 100e-6}), net, ShortestHop(), until_s=14.9)

    assert metrics.energy_j == {"data": pytest.approx(2 * TX), "ctrl": 0, "idle": pytest.approx(1000e-6)}
    assert 0.5 - net.nodes[0].e_res == pytest.approx(1450e-6)


def test_transmission_ending_with_a_round_is_charged_before_idle_energy(scenario):
    cfg = dict(scenario, send_interval_s=0.016, model={"idle_power_w": 6.25e-3})

    metrics = simulate(cfg, network([(0, 1, 25)], [300e-6]), ShortestHop())

    assert metrics.fnd_s == 0.032 and metrics.delivered == 1
    assert metrics.energy_j == {"data": pytest.approx(200e-6), "ctrl": 0, "idle": pytest.approx(100e-6)}


def test_window_ending_at_an_idle_death_repeats_the_lifetime_run(scenario):
    cfg = dict(scenario, model={"idle_power_w": 100e-6})
    lifetime = simulate(cfg, network([(0, 1, 25)], [1000e-6]), ShortestHop())
    window = simulate(cfg, network([(0, 1, 25)], [1000e-6]), ShortestHop(), until_s=lifetime.fnd_time)

    assert lifetime.fnd_s == window.fnd_s == 10
    assert lifetime.generated == window.generated == 1
    assert lifetime.energy_j == window.energy_j == {
        "data": pytest.approx(TX), "ctrl": 0, "idle": pytest.approx(775e-6)}


@pytest.mark.parametrize("protocol", [ShortestHop, MTE])
def test_map_based_protocols_pay_to_collect_the_topology(scenario, protocol):
    cfg = dict(scenario, model={"topology_updates": True})
    edges = [(0, 2, 25), (1, 2, 25), (0, 1, 25)]
    net = network(edges, [0.5, 0.5])

    metrics = simulate(cfg, net, protocol(), until_s=1)
    assert metrics.energy_j == {"data": 0, "ctrl": pytest.approx(2 * (FLOOD_TX + FLOOD_RX))}

    net = network(edges, [100e-6, 0.5])
    metrics = simulate(cfg, net, protocol(), until_s=6, stop_at="disconnected")
    assert metrics.deaths == 1
    assert metrics.energy_j["ctrl"] == pytest.approx(3 * FLOOD_TX + 2 * FLOOD_RX)


def test_topology_updates_do_not_charge_other_protocols(scenario):
    cfg = dict(scenario, model={"topology_updates": True})
    for name in ("aodv", "gear_lite"):
        metrics = simulate(cfg, network([(0, 1, 25)], [0.5]), create_protocol(name), until_s=4)
        assert metrics.total_energy_j == 0


@pytest.mark.parametrize("name", SUPPORTED_PROTOCOLS)
@pytest.mark.parametrize("stop_at", ["first_death", "disconnected"])
def test_accounts_balance_with_every_option_on(scenario, name, stop_at):
    cfg = dict(scenario, protocol=name, n_nodes=25, area=[70, 70], sink=[35, 35], e0_joule=0.02, model={
        "staggered_sources": True, "loss_rate": 0.2, "overhearing": True, "idle_power_w": 1e-5,
        "topology_updates": True})
    net, _, rng = build(cfg, SeedSequence(3))

    metrics = simulate(cfg, net, create_protocol(name), stop_at=stop_at, rng=rng)

    spent = fsum(cfg["e0_joule"] - node.e_res for i, node in net.nodes.items() if i != net.sink_id)
    assert metrics.total_energy_j == pytest.approx(spent, abs=1e-9)
    assert min(metrics.energy_j.values()) > 0
    pending = metrics.generated - metrics.delivered - sum(metrics.drops.values())
    assert 0 <= pending <= 2 * cfg["n_nodes"]
    assert metrics.delivered > 0


def test_measurements_with_options_repeat_exactly(scenario):
    cfg = dict(scenario, protocol="aodv", n_nodes=25, area=[70, 70], sink=[35, 35], e0_joule=0.01,
               model={"loss_rate": 0.2, "staggered_sources": True})
    assert measure_network(cfg, 3)[0] == measure_network(cfg, 3)[0]


@pytest.mark.parametrize(("settings", "message"), [
    ({"loss_rate": 1}, "loss_rate"), ({"loss_rate": -0.1}, "loss_rate"), ({"idle_power_w": inf}, "idle_power_w"),
    ({"overhearing": 1}, "overhearing"), ({"overhears": True}, "overhears"), ([], "model"),
])
def test_invalid_model_settings_are_rejected(scenario, settings, message):
    with pytest.raises(ValueError, match=message):
        validate_config(dict(scenario, model=settings), "scenario.yaml")


def test_options_are_off_without_a_model_section(scenario):
    assert "model" not in scenario
    assert not any(model_settings(scenario).values())
    with pytest.raises(ValueError, match="rng"):
        simulate(lossy(scenario), network([(0, 1, 25)], [0.5]), ShortestHop(), until_s=6)


def test_exported_row_explains_losses_and_idle_energy(scenario):
    cfg = dict(scenario, protocol="mte", n_nodes=25, area=[70, 70], sink=[35, 35], e0_joule=0.02)
    plain, _ = measure_network(cfg, 3)
    assert not {"drops_loss", "e_idle_j"} & set(plain)

    row, net = measure_network(dict(cfg, model={"loss_rate": 0.5, "idle_power_w": 1e-5}), 3)
    assert row["drops_loss"] == net.metrics.drops["loss"] > 0
    assert row["e_idle_j"] > 0
    assert row["e_total_j"] == pytest.approx(row["e_data_j"] + row["e_ctrl_j"] + row["e_idle_j"])
