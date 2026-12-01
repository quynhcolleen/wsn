import pytest

from src.radio import d0, e_rx, e_tx


def test_reference_packet():
    assert e_tx(4000, 30) == pytest.approx(236e-6)
    assert e_rx(4000) == pytest.approx(200e-6)
    assert e_tx(4000, 100) == pytest.approx(720e-6)


def test_crossover():
    threshold = d0()
    assert threshold == pytest.approx(87.7, abs=0.05)
    free_space = 4000 * (5e-8 + 1e-11 * threshold**2)
    multipath = 4000 * (5e-8 + 1.3e-15 * threshold**4)
    assert e_tx(4000, threshold) == pytest.approx(free_space)
    assert free_space == pytest.approx(multipath)


def test_transmission_energy_increases_with_distance():
    distances = [0, 1, 30, d0() - 0.01, d0(), d0() + 0.01, 100]
    costs = [e_tx(4000, distance) for distance in distances]
    assert costs[0] == e_rx(4000)
    assert all(left < right for left, right in zip(costs, costs[1:]))


def test_coefficient_overrides_move_the_crossover():
    # Với ngưỡng chuyển mô hình 10 m, truyền ở 20 m dùng mô hình lan truyền đa đường.
    assert d0(eps_fs=1e-10, eps_mp=1e-12) == pytest.approx(10)
    assert e_tx(1000, 20, e_elec=1e-8, eps_fs=1e-10, eps_mp=1e-12) == pytest.approx(170e-6)
    assert e_rx(1000, e_elec=1e-8) == pytest.approx(10e-6)
