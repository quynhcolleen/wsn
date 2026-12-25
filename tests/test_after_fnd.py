from math import fsum, inf
from pathlib import Path

import networkx as nx
import pytest
from numpy.random import SeedSequence

from src.config import load_config
from src.network import Network, Node, Packet, build
from src.protocols.aodv import AODV
from src.protocols.shortest_hop import ShortestHop
from src.run import SUPPORTED_PROTOCOLS, create_protocol, simulate


@pytest.fixture
def scenario():
    return load_config(Path(__file__).resolve().parents[1] / "configs" / "base.yaml")


def network(edges, energies, order=None):
    sink = len(energies)
    graph = nx.Graph()
    graph.add_nodes_from(range(sink + 1))
    graph.add_weighted_edges_from(edges, weight="d")
    batteries = [*energies, inf]
    nodes = {i: Node(i, (25.0 * i, 0.0), batteries[i], sorted(graph[i])) for i in (*(order or range(sink)), sink)}
    return Network(nodes, graph, sink, radius_m=25.0)


def assert_accounts_balance(net, initial):
    metrics = net.metrics
    spent = fsum(energy - net.nodes[i].e_res for i, energy in enumerate(initial))
    assert metrics.total_energy_j == pytest.approx(spent, abs=1e-9)
    assert metrics.generated >= metrics.delivered + sum(metrics.drops.values())


def relay_dies_first():
    energies = [0.5, 640e-6, 600e-6]
    return network([(0, 1, 25), (1, 3, 25), (2, 3, 25)], energies), energies


def test_partition_and_stop_match_hand_calculation(scenario):
    net, energies = relay_dies_first()

    metrics = simulate(scenario, net, ShortestHop(), stop_at="disconnected")

    assert metrics.fnd_s == metrics.partition_s == 5.032
    assert metrics.hnd_s == 15.016
    assert net.stopped and net.now == 15.016
    assert net.nodes[0].alive
    assert (metrics.generated, metrics.delivered) == (7, 5)
    assert metrics.drops == {"no_route": 2}
    assert metrics.energy_j == {"data": pytest.approx(640e-6 + 600e-6 + 225e-6), "ctrl": 0}
    assert_accounts_balance(net, energies)


def test_default_still_stops_at_first_death(scenario):
    net, _ = relay_dies_first()

    metrics = simulate(scenario, net, ShortestHop())

    assert net.stopped and net.now == metrics.fnd_s == 5.032
    assert metrics.deaths == 1
    assert metrics.partition_s is None
    assert (metrics.generated, metrics.delivered) == (3, 3)


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_sensor_dying_together_with_its_relay_is_not_a_partition(scenario, order):
    net = network([(0, 1, 25), (1, 2, 25)], [200e-6, 200e-6], order)

    metrics = simulate(scenario, net, ShortestHop(), stop_at="disconnected")

    assert metrics.deaths == 2
    assert metrics.partition_s is None
    assert metrics.hnd_s == net.now == 5.016
    assert (metrics.generated, metrics.delivered) == (2, 1)
    assert metrics.drops == {"dead": 1}
    assert_accounts_balance(net, [200e-6, 200e-6])


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0)])
def test_packet_is_dropped_once_if_another_arrival_kills_its_relay(scenario, order):
    energies = [225e-6, 500e-6, 225e-6]
    net = network([(0, 1, 25), (1, 3, 25), (1, 2, 25)], energies, order)

    metrics = simulate(scenario, net, ShortestHop(), stop_at="disconnected")

    assert metrics.deaths == 3
    assert (metrics.generated, metrics.delivered) == (3, 1)
    assert metrics.drops == {"dead": 2}
    assert_accounts_balance(net, energies)


def test_sensor_dying_of_idle_energy_together_with_its_relay_is_not_a_partition(scenario):
    cfg = dict(scenario, send_interval_s=0.016, model={"idle_power_w": 6.25e-3})
    net = network([(0, 1, 25), (1, 2, 25)], [400e-6, 425e-6])

    metrics = simulate(cfg, net, ShortestHop(), stop_at="disconnected")

    assert metrics.deaths == 2 and metrics.fnd_s == metrics.hnd_s == 0.032
    assert metrics.partition_s is None


def test_sensor_dying_at_a_round_boundary_sends_no_new_packet(scenario):
    energies = [100e-6, 600e-6]
    net = network([(0, 2, 25), (1, 2, 25)], energies)

    metrics = simulate(dict(scenario, send_interval_s=0.016), net, ShortestHop(), stop_at="disconnected")

    assert metrics.fnd_s == 0.032 and net.now == 0.064
    assert metrics.generated == metrics.delivered == 4
    assert not metrics.drops
    assert metrics.partition_s is None
    assert_accounts_balance(net, energies)


def test_sensor_without_a_path_at_the_start_counts_as_a_partition(scenario):
    net = network([(1, 2, 25)], [0.5, 200e-6])

    metrics = simulate(scenario, net, ShortestHop(), stop_at="disconnected")

    assert metrics.partition_s == 0
    assert metrics.fnd_s == net.now == 5.016


def test_time_limit_still_applies_after_the_first_death(scenario):
    net, _ = relay_dies_first()

    metrics = simulate(scenario, net, ShortestHop(), until_s=10.016, stop_at="disconnected")

    assert metrics.partition_s == 5.032
    assert (metrics.generated, metrics.delivered) == (5, 4)
    assert not net.stopped


def test_invalid_stop_conditions(scenario):
    net, _ = relay_dies_first()
    with pytest.raises(ValueError, match="stop_at"):
        simulate(scenario, net, ShortestHop(), stop_at="half_dead")
    with pytest.raises(ValueError, match="until_s"):
        simulate(scenario, network([(0, 2, 25), (1, 2, 25)], [0.5, inf]), ShortestHop(), stop_at="disconnected")


def test_aodv_drops_the_packet_of_a_source_that_dies_during_discovery(scenario):
    energies = [10e-6, 300e-6]
    net = network([(0, 2, 25), (1, 2, 25)], energies)

    metrics = simulate(scenario, net, AODV(), stop_at="disconnected")

    assert metrics.fnd_s == 5.000768 and net.now == 10.016
    assert (metrics.generated, metrics.delivered) == (3, 2)
    assert metrics.drops == {"dead": 1}
    assert metrics.energy_j == {"data": pytest.approx(281.2e-6), "ctrl": pytest.approx(28.8e-6)}
    assert_accounts_balance(net, energies)


def test_aodv_source_searches_again_if_a_relay_dies_during_discovery(scenario):
    energies = [0.5, 29e-6, 0.5]
    net = network([(0, 1, 20), (1, 3, 20), (0, 2, 25), (2, 3, 25)], energies)
    protocol = AODV()

    metrics = simulate(scenario, net, protocol, until_s=5.5, stop_at="disconnected")

    assert metrics.fnd_s == 5.001536
    assert protocol.discoveries_by_source == {0: 2, 1: 1, 2: 1}
    assert protocol.routes[0].path == (0, 2, 3)
    assert (metrics.generated, metrics.delivered) == (3, 2)
    assert metrics.drops == {"dead": 1}
    assert_accounts_balance(net, energies)


def test_aodv_death_only_breaks_the_route_up_to_the_dead_node():
    net = network([(0, 1, 25), (1, 2, 25), (2, 3, 25)], [0.5] * 3)
    protocol = AODV()
    protocol.setup(net)
    assert protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == 1
    packet = Packet(0, 0, 4000, 20)

    net.nodes[0].alive = False
    protocol.on_node_death(net, net.nodes[0])
    assert protocol.forwarding_hop(net.nodes[0], packet, 1) is None
    assert protocol.forwarding_hop(net.nodes[1], packet, 1) == 2
    assert protocol.forwarding_hop(net.nodes[2], packet, 1) == 3

    net.nodes[2].alive = False
    protocol.on_node_death(net, net.nodes[2])
    assert not protocol.routes
    assert protocol.forwarding_hop(net.nodes[1], packet, 1) is None


def test_aodv_source_searches_again_while_the_rest_of_its_route_is_kept():
    net = network([(0, 1, 20), (1, 2, 20), (2, 5, 20), (0, 3, 25), (3, 4, 25), (4, 5, 25)], [0.5] * 5)
    protocol = AODV()
    protocol.setup(net)
    assert protocol.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == 1

    net.nodes[1].alive = False
    protocol.on_node_death(net, net.nodes[1])
    assert protocol.forwarding_hop(net.nodes[2], Packet(0, 0, 4000, 20), 1) == 5
    assert protocol.next_hop(net.nodes[0], Packet(0, 1, 4000, 20)) == 3
    assert protocol.discoveries == 2


def test_aodv_source_finds_another_path_after_a_relay_dies(scenario):
    edges = [(0, 1, 20), (1, 2, 20), (2, 5, 20), (0, 3, 25), (3, 4, 25), (4, 5, 25)]
    net = network(edges, [0.5, 0.5, 0.5, 700e-6, 0.5])
    protocol = AODV()

    metrics = simulate(scenario, net, protocol, until_s=16, stop_at="disconnected")

    assert metrics.deaths == 1 and not net.nodes[3].alive
    assert protocol.discoveries_by_source[0] == 2
    assert protocol.routes[0].path == (0, 1, 2, 5)
    assert "no_route" not in metrics.drops


def test_aodv_flood_cut_by_the_time_limit_leaves_the_packet_pending(scenario):
    net = network([(0, 1, 25), (1, 2, 25)], [0.5, 0.5])

    metrics = simulate(scenario, net, AODV(), until_s=5.000768)

    assert metrics.generated == 2 and not metrics.delivered and not metrics.drops


def test_no_packet_is_generated_once_an_idle_death_cuts_every_path(scenario):
    net = network([(0, 1, 25), (1, 2, 25)], [0.5, 500e-6])

    metrics = simulate(dict(scenario, model={"idle_power_w": 100e-6}), net, ShortestHop(), stop_at="disconnected")

    assert metrics.fnd_s == metrics.partition_s == net.now == 5
    assert metrics.generated == 0


def test_aodv_relay_delivers_a_packet_after_its_source_dies(scenario):
    energies = [150e-6, 0.5]
    net = network([(0, 1, 25), (1, 2, 25)], energies)

    metrics = simulate(scenario, net, AODV(), until_s=6, stop_at="disconnected")

    assert metrics.deaths == 1
    assert (metrics.generated, metrics.delivered) == (2, 2)
    assert not metrics.drops
    assert_accounts_balance(net, energies)


def test_aodv_refresh_keeps_a_used_route_alive(scenario):
    def discoveries(refresh):
        cfg = dict(scenario, aodv={"route_timeout_s": 9.0, "refresh_on_use": refresh})
        protocol = AODV()
        metrics = simulate(cfg, network([(0, 1, 25)], [0.5]), protocol, until_s=25.1)
        assert metrics.delivered == 5
        return protocol.discoveries

    assert discoveries(False) == 3
    assert discoveries(True) == 1


def test_aodv_refresh_also_happens_at_relays(scenario):
    net = network([(0, 1, 25), (1, 2, 25)], [0.5, 0.5])
    protocol = AODV(route_timeout_s=10, refresh_on_use=True)
    protocol.setup(net)
    packet = Packet(0, 0, 4000, 20)
    assert protocol.next_hop(net.nodes[0], packet) == 1
    assert protocol.routes[0].expire_at == 10
    assert protocol.forwarding_hop(net.nodes[1], packet, 4) == 2
    assert protocol.routes[0].expire_at == 14


def test_aodv_refresh_is_off_by_default_and_must_be_boolean(scenario):
    protocol = AODV()
    protocol.setup(network([(0, 1, 25)], [0.5]))
    assert protocol.refresh_on_use is False

    net = network([(0, 1, 25)], [0.5])
    net.config = dict(scenario, aodv={"refresh_on_use": "yes"})
    with pytest.raises(ValueError, match="refresh_on_use"):
        AODV().setup(net)


@pytest.mark.parametrize("name", SUPPORTED_PROTOCOLS)
def test_every_protocol_runs_until_no_sensor_reaches_the_sink(scenario, name):
    cfg = dict(scenario, protocol=name, n_nodes=25, area=[70, 70], sink=[35, 35], e0_joule=0.01)
    net, _, _ = build(cfg, SeedSequence(3))

    metrics = simulate(cfg, net, create_protocol(name), stop_at="disconnected")

    assert net.stopped and not net.reachable_sensors()
    assert metrics.deaths > 1 and metrics.delivered > 0
    assert metrics.fnd_s <= metrics.partition_s <= net.now
    assert metrics.drops["no_route"] + metrics.drops["hole"] + metrics.drops["ttl"] > 0
    assert_accounts_balance(net, [cfg["e0_joule"]] * cfg["n_nodes"])
