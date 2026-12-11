from copy import deepcopy
from math import inf, isfinite
from pathlib import Path

import pytest

from src.config import load_config
from src.network import Packet
from src.protocols.gear_lite import GearLite
from src.run import simulate
from tests.test_gear_lite import make_net


@pytest.fixture
def scenario():
    cfg = load_config(Path(__file__).resolve().parents[1] / "configs/base.yaml")
    cfg = deepcopy(cfg)
    cfg["gear_lite"]["hello_every_rounds"] = 1
    return cfg


def hello_net(cfg, *, energy=0.5):
    net = make_net({0: (0, 0), 1: (10, 0), 2: (20, 0)}, 2, energy=energy)
    net.config = cfg
    return net


@pytest.mark.parametrize("limit", [5.0, 5.016, 5.016128, 5.016256])
def test_hello_updates_only_on_completed_reception_and_uses_creation_snapshot(scenario, limit):
    net = hello_net(scenario)
    net.nodes[1].e_res = 0.4
    proto = GearLite()
    metrics = simulate(scenario, net, proto, until_s=limit)

    completed = limit == 5.016256
    assert proto.e_est[0][1] == (0.4 if completed else 0.5)
    assert metrics.energy_j["ctrl"] == pytest.approx(13.6e-6 if completed else 0)
    if completed:
        assert net.nodes[1].e_res < proto.e_est[0][1]
        assert metrics.generated == metrics.delivered == 2
        assert net.nodes[2].e_res == inf
        assert 2 not in proto.e_est


def test_estimate_stays_stale_between_hellos_and_is_local_to_receiver(scenario):
    net = hello_net(scenario)
    net.nodes[1].e_res = 0.4
    scenario["gear_lite"]["hello_every_rounds"] = 2
    proto = GearLite()
    metrics = simulate(scenario, net, proto, until_s=15.1)

    assert proto.e_est[0][1] == pytest.approx(0.4 - 204e-6)
    assert net.nodes[1].e_res < proto.e_est[0][1]
    assert metrics.energy_j["ctrl"] == pytest.approx(13.6e-6)
    assert proto.e_est[1][0] != proto.e_est[0][1]


def test_data_fnd_cancels_queued_hellos_without_updating_estimates(scenario):
    net = hello_net(scenario)
    net.nodes[0].e_res = 100e-6
    proto = GearLite()
    metrics = simulate(scenario, net, proto)

    assert metrics.fnd_s == 5.016
    assert metrics.energy_j["ctrl"] == 0
    assert proto.e_est[1][0] == scenario["e0_joule"]


def test_broadcast_without_receivers_still_pays_tx(scenario):
    net = make_net({0: (0, 0), 1: (100, 0)}, 1)
    net.config = scenario
    metrics = simulate(scenario, net, GearLite(), until_s=5.001)

    assert metrics.energy_j["ctrl"] == pytest.approx(3.6e-6)
    assert metrics.drops == {"hole": 1}


@pytest.mark.parametrize("dead_neighbor", [False, True])
def test_64_bit_hello_charges_one_range_tx_and_each_live_sensor_rx(scenario, dead_neighbor):
    net = make_net({0: (0, 0), 1: (10, 0), 2: (-10, 0), 3: (0, 10)}, 3)
    if dead_neighbor:
        net.nodes[2].alive = False
        net.nodes[2].e_res = 0
    net.spend_control(net.nodes[0], None, 64, radio=scenario["radio"], now=1)

    assert net.nodes[0].e_res == pytest.approx(0.5 - 3.6e-6)
    assert net.nodes[1].e_res == pytest.approx(0.5 - 3.2e-6)
    assert net.nodes[2].e_res == pytest.approx(0 if dead_neighbor else 0.5 - 3.2e-6)
    assert net.nodes[3].e_res == inf
    assert net.metrics.energy_j == {"data": 0, "ctrl": pytest.approx(3.6e-6 + (1 if dead_neighbor else 2) * 3.2e-6)}


@pytest.mark.parametrize("alpha,threshold", [(0, 0), (1, 0.6)])
def test_routing_uses_estimates_for_cost_and_threshold_and_filters_dead_relays(alpha, threshold):
    net = make_net({0: (40, 0), 1: (20, 5), 2: (20, -5), 3: (0, 0)}, 3)
    proto = GearLite(alpha=alpha, energy_threshold=threshold)
    proto.setup(net)
    net.nodes[1].e_res = 0.01
    assert proto.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == 1
    proto.e_est[0][1] = 0.25
    assert proto.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == 2
    net.nodes[2].alive = False
    assert proto.next_hop(net.nodes[0], Packet(0, 0, 4000, 20)) == 1


@pytest.mark.parametrize("victim", [0, 1])
def test_hello_can_cause_fnd_and_completed_broadcast_is_accounted(scenario, victim):
    net = hello_net(scenario)
    # Leave the victim 1 uJ after its data packet; TX or RX of HELLO then kills it.
    initial = {0: 217e-6 if victim == 0 else 0.4,
               1: 205e-6 if victim == 1 else 0.5}
    for i, energy in initial.items():
        net.nodes[i].e_res = energy
    proto = GearLite()
    metrics = simulate(scenario, net, proto)

    assert metrics.fnd_s == 5.016256
    assert not net.nodes[victim].alive
    assert metrics.generated == metrics.delivered == 2
    assert metrics.energy_j["ctrl"] == pytest.approx(7.8e-6)
    assert metrics.total_energy_j == pytest.approx(
        sum(initial[i] - net.nodes[i].e_res for i in initial)
    )
    assert proto.e_est[1][0] == initial[0]
    if victim == 1:
        # This receiver completed HELLO before its RX debit exhausted its battery.
        assert proto.e_est[1][0] == 0.4
        assert proto.e_est[0][1] == initial[1]


def test_hello_round_clock_uses_integer_rounds_for_decimal_interval(scenario):
    scenario["send_interval_s"] = 0.1
    scenario["gear_lite"]["hello_every_rounds"] = 3
    net = hello_net(scenario)
    metrics = simulate(scenario, net, GearLite(), until_s=0.917)

    assert metrics.generated == metrics.delivered == 18
    assert metrics.energy_j["ctrl"] == pytest.approx(3 * 13.6e-6)


@pytest.mark.parametrize("infinite_e0", [False, True])
def test_infinite_batteries_have_finite_costs_and_deliver_all_packets(scenario, infinite_e0):
    if infinite_e0:
        scenario["e0_joule"] = inf
    net = hello_net(scenario, energy=inf)
    proto = GearLite(alpha=0)
    metrics = simulate(scenario, net, proto, until_s=10.1)

    assert metrics.pdr == 1 and metrics.fnd_s is None
    assert metrics.energy_j["ctrl"] == pytest.approx(2 * 13.6e-6)
    assert proto.e_est[0][1] == inf
    assert all(isfinite(proto._cost(i, j)) for i in (0, 1) for j in net.nodes[i].neighbors)


@pytest.mark.parametrize("field,value", [("hello_bits", 0), ("hello_every_rounds", 1.5)])
def test_invalid_hello_settings_are_rejected(scenario, field, value):
    scenario["gear_lite"][field] = value
    with pytest.raises(ValueError, match=field):
        simulate(scenario, hello_net(scenario), GearLite(), until_s=5.1)
