from itertools import combinations
from math import dist, hypot, inf, pi
from pathlib import Path

import networkx as nx
import numpy as np
import pytest
from numpy.random import SeedSequence, default_rng

from src.config import load_config
from src.network import build


BASE_CONFIG = Path(__file__).resolve().parents[1] / "configs" / "base.yaml"


@pytest.fixture
def scenario():
    return load_config(BASE_CONFIG)


@pytest.mark.parametrize("protocol", ["shortest_hop", "mte", "aodv", "gear_lite"])
def test_seed_reproduces_topology_across_protocols(scenario, protocol):
    expected, _, _ = build(scenario, SeedSequence(7))
    actual, _, traffic_rng = build(dict(scenario, protocol=protocol), SeedSequence(7))

    assert {i: node.position for i, node in actual.nodes.items()} == {
        i: node.position for i, node in expected.nodes.items()
    }
    assert nx.get_edge_attributes(actual.graph, "d") == nx.get_edge_attributes(expected.graph, "d")

    traffic_child = SeedSequence(7).spawn(2)[1]
    np.testing.assert_array_equal(traffic_rng.random(8), default_rng(traffic_child).random(8))


@pytest.mark.parametrize("sink", [[50, 50], [112.5, 50]], ids=["center", "outside"])
def test_topology_geometry_and_node_state(scenario, sink):
    network, _, _ = build(dict(scenario, sink=sink), SeedSequence(7))
    n_nodes = scenario["n_nodes"]
    width, height = scenario["area"]
    expected_ids = set(range(n_nodes + 1))

    assert not network.graph.is_directed()
    assert network.sink_id == n_nodes
    assert set(network.graph) == set(network.nodes) == expected_ids
    assert network.nodes[network.sink_id].position == tuple(sink)
    for node_id, node in network.nodes.items():
        assert node.id == node_id
        assert node.alive is True
        assert node.radio is None
        assert node.neighbors == sorted(network.graph.neighbors(node_id))
        if node_id == network.sink_id:
            assert node.e_res == inf
        else:
            assert node.e_res == scenario["e0_joule"]
            x, y = node.position
            assert 0 <= x < width and 0 <= y < height

    expected_distances = {}
    for u, v in combinations(range(n_nodes + 1), 2):
        x_u, y_u = network.nodes[u].position
        x_v, y_v = network.nodes[v].position
        distance = hypot(x_u - x_v, y_u - y_v)
        if distance <= scenario["radius_m"]:
            expected_distances[u, v] = distance

    assert {tuple(sorted(edge)) for edge in network.graph.edges} == set(expected_distances)
    for (u, v), distance in expected_distances.items():
        assert network.graph[u][v]["d"] == pytest.approx(distance, abs=1e-12, rel=0)


def test_edge_at_exact_radio_radius_is_included(scenario):
    topology_child = SeedSequence(7).spawn(2)[0]
    x, y = default_rng(topology_child).random(2)
    config = dict(scenario, n_nodes=1, area=[1, 1], sink=[x - 1, y], radius_m=1)

    network, _, _ = build(config, SeedSequence(7))

    assert set(network.graph.edges) == {(0, network.sink_id)}
    assert network.graph[0][network.sink_id]["d"] == 1.0


def test_disconnected_candidate_is_replaced_by_next_draw(scenario):
    topology_child = SeedSequence(7).spawn(2)[0]
    reference_rng = default_rng(topology_child)
    first, second = reference_rng.uniform(0, scenario["area"], size=(2, 2))
    radius = dist(first, second) / 2
    config = dict(scenario, n_nodes=1, sink=second.tolist(), radius_m=radius)

    network, topology_rng, traffic_rng = build(config, SeedSequence(7))

    assert network.nodes[0].position == tuple(second)
    assert topology_rng.random() == reference_rng.random()
    traffic_child = SeedSequence(7).spawn(2)[1]
    assert traffic_rng.random() == default_rng(traffic_child).random()


def test_unreachable_sink_stops_after_100_attempts(scenario, monkeypatch):
    checks = 0
    is_connected = nx.is_connected

    def count_connectivity_check(graph):
        nonlocal checks
        checks += 1
        return is_connected(graph)

    monkeypatch.setattr(nx, "is_connected", count_connectivity_check)

    with pytest.raises(RuntimeError) as error:
        build(dict(scenario, sink=[151, 50]), SeedSequence(7))

    assert checks == 100
    for detail in ("N=100", "R=25", "A=[100, 100]"):
        assert detail in str(error.value)


@pytest.mark.parametrize("n_nodes", [0, -1, True, 1.5])
def test_node_count_must_be_a_positive_integer(scenario, n_nodes):
    with pytest.raises(ValueError, match="n_nodes"):
        build(dict(scenario, n_nodes=n_nodes), SeedSequence(7))


@pytest.mark.parametrize("n_nodes", [50, 100, 200])
def test_connected_topologies_and_mean_sensor_degree(scenario, n_nodes):
    config = dict(scenario, n_nodes=n_nodes)
    mean_degrees = []
    for seed in range(100):
        network, _, _ = build(config, SeedSequence(seed))
        assert nx.is_connected(network.graph), f"N={n_nodes}, seed={seed}"
        sensor_graph = network.graph.subgraph(range(n_nodes))
        mean_degrees.append(2 * sensor_graph.number_of_edges() / n_nodes)

    width, height = config["area"]
    expected_degree = pi * config["radius_m"] ** 2 * n_nodes / (width * height)
    assert np.mean(mean_degrees) == pytest.approx(expected_degree, rel=0.30)
