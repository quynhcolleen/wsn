import networkx as nx
import pandas as pd
import pytest

from src.config import load_config
from src.network import Network, Node
from src.report_data import check_against_published, forced_sources, relay_rows
from src.report_figures import estimate, hop_energy, ring_summary, vi
from src.sprint7_batch import ROOT


def network(positions, links):
    """Build a topology whose last node is the sink."""
    graph = nx.Graph()
    graph.add_nodes_from(range(len(positions)))
    for u, v in links:
        graph.add_edge(u, v, d=((positions[u][0] - positions[v][0])**2 + (positions[u][1] - positions[v][1])**2)**.5)
    nodes = {i: Node(i, p, 1.0, sorted(graph.neighbors(i))) for i, p in enumerate(positions)}
    return Network(nodes, graph, len(positions) - 1)


def test_forced_sources_finds_the_only_way_forward():
    chain = network([(3, 0), (2, 0), (1, 0), (0, 0)], [(0, 1), (1, 2), (2, 3)])
    assert forced_sources(chain) == {0: set(), 1: {0}, 2: {0, 1}}


def test_forced_sources_is_empty_when_a_second_relay_advances():
    diamond = network([(3, 0), (2, 1), (2, -1), (0, 0)], [(0, 1), (0, 2), (1, 3), (2, 3)])
    assert forced_sources(diamond) == {0: set(), 1: set(), 2: set()}


def test_forced_sources_ignores_detours_and_sources_without_a_forward_path():
    # Node 2 could bypass node 0 only through node 1, which is farther from the sink.
    detour = network([(1, 0), (4, 0), (2, 0), (0, 0)], [(0, 3), (2, 0), (2, 1), (1, 3)])
    assert forced_sources(detour)[0] == {2}
    stuck = network([(2, 0), (3, 0), (0, 0)], [(0, 1), (1, 2)])
    assert forced_sources(stuck) == {0: set(), 1: set()}


def test_relay_rows_count_packets_forwarded_for_other_sources():
    chain = network([(3, 0), (2, 0), (1, 0), (0, 0)], [(0, 1), (1, 2), (2, 3)])
    rows = relay_rows(chain, 7)
    assert [r["relayed"] for r in rows] == [0, 1, 2]
    assert [r["next_hop"] for r in rows] == [1, 2, 3]
    assert [r["in_sink_range"] for r in rows] == [False, False, True]


@pytest.mark.parametrize("hops, joules", [(1, 720e-6), (4, 1500e-6), (5, 1880e-6)])
def test_hop_energy_matches_hand_calculation(hops, joules):
    cfg = load_config(ROOT / "configs/base.yaml")
    assert sum(hop_energy(100, hops, cfg["packet_bits"], cfg["radio"]).values()) == pytest.approx(joules)


def test_ring_summary_separates_the_ring_mean_from_the_busiest_sensor():
    nodes = pd.DataFrame([
        dict(protocol="mte", seed=1, x=0, y=5, e0=1.0, residual_j=.2),
        dict(protocol="mte", seed=1, x=3, y=0, e0=1.0, residual_j=.6),
        dict(protocol="mte", seed=1, x=9, y=0, e0=1.0, residual_j=.1),
    ])
    row = ring_summary(nodes, (0, 0), 5).loc[("mte", 1)]
    assert row.ring_mean == pytest.approx(.6) and row.busiest == pytest.approx(.9)


def test_estimate_rejects_missing_seeds_and_values():
    assert estimate(pd.Series([1., 2., 3.], index=[1, 2, 3]), (1, 2, 3)) == pytest.approx((2, 2.4841377))
    for values in (pd.Series([1., 2.], index=[1, 2]), pd.Series([1., None, 3.], index=[1, 2, 3])):
        with pytest.raises(ValueError, match="expected one value"):
            estimate(values, (1, 2, 3))


def test_ablation_must_reproduce_published_lifetimes():
    published = pd.DataFrame([
        dict(run_kind="lifetime", scenario="default", protocol="gear_lite", family=family, alpha=alpha, seed=1, fnd_s=fnd)
        for family, alpha, fnd in (("main", .25, 20.), ("sweep", 1., 10.))
    ])
    rows = [dict(alpha=.25, theta=.2, seed=1, fnd_s=20.), dict(alpha=1., theta=.2, seed=1, fnd_s=10.)]
    check_against_published(rows, published)
    rows[0]["fnd_s"] = 20.5
    with pytest.raises(ValueError, match="alpha=0.25"):
        check_against_published(rows, published)


def test_vietnamese_number_format():
    assert vi(1127.31, 1) == "1127,3" and vi(-0.67, 2) == "−0,67"
    assert vi(26627) == "26\u00a0627" and vi(9999.6) == "10\u00a0000" and vi(-2600, 1) == "−2600,0"
