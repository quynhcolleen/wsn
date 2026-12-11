import json
from fractions import Fraction

import pytest

from src.config import load_config
from src.sprint6 import measure_network
from src.sprint7_batch import ROOT, Group, check_group, checkpoint, counts, run_batch, scenario_configs


@pytest.fixture
def small():
    cfg = load_config(ROOT / "configs/base.yaml")
    cfg.update(n_nodes=2, area=[1, 1], sink=[0, 0], e0_joule=0.0004)
    return cfg


def test_production_counts():
    assert counts(7, 30, True) == dict(main_lifetime=840, sweep_lifetime=330,
                                      main_window=840, sweep_window=420, total=2430)


@pytest.mark.parametrize(("protocol", "data_bits", "control_bits"), [
    ("shortest_hop", 1, 0), ("aodv", 0, 1),
])
def test_transmitted_bits_follow_exact_completion(small, protocol, data_bits, control_bits):
    small.update(n_nodes=1, e0_joule=1e-8, packet_bits=1, send_interval_s=1,
                 bitrate_bps=3, protocol=protocol, aodv={"rreq_bits": 1})
    _, early = measure_network(small, 0, cutoff=Fraction(4, 3) - Fraction(1, 10**18))
    assert early.metrics.data_tx_bits == early.metrics.control_tx_bits == 0
    row, net = measure_network(small, 0, cutoff=Fraction(4, 3))
    assert net.metrics.data_tx_bits == data_bits and net.metrics.control_tx_bits == control_bits
    assert row["e_total_j"] == small["e0_joule"]


def test_checkpoint_keeps_sub_float_cutoffs_and_source_identity(small, tmp_path):
    cfg = dict(small, n_nodes=1, e0_joule=1e-8, packet_bits=2, send_interval_s=1,
               bitrate_bps=10**18, protocol="shortest_hop")
    group = Group("default", 100, {}, tmp_path, "first")
    early = Fraction(1) + Fraction(1, 10**18)
    late = Fraction(1) + Fraction(2, 10**18)
    assert float(early) == float(late)
    assert checkpoint(group, cfg, early)["row"]["pending"] == 1
    assert checkpoint(group, cfg, late)["row"]["delivered"] == 1
    group.source = "updated"
    checkpoint(group, cfg, late)
    assert len(list(tmp_path.glob("*.json"))) == 3


def test_batch_resumes_and_parallel_matches_serial(small, tmp_path, monkeypatch):
    scenarios = {"default": {}, "larger": {"n_nodes": 3}}
    seeds = [100]
    clean, resumed = tmp_path / "clean", tmp_path / "resumed"
    run_batch(small, scenarios, seeds, clean, 2)
    from src import sprint7_batch
    write = sprint7_batch.atomic_json
    completed = []

    def interrupt(path, data):
        if len(completed) == 3:
            raise KeyboardInterrupt
        write(path, data)
        completed.append(path)

    with monkeypatch.context() as patch:
        patch.setattr(sprint7_batch, "atomic_json", interrupt)
        with pytest.raises(KeyboardInterrupt):
            run_batch(small, scenarios, seeds, resumed, 1)
    assert not (resumed / "manifest.json").exists()
    completed[1].write_text("{", encoding="utf-8")
    keep = completed[0].stat().st_mtime_ns
    run_batch(small, scenarios, seeds, resumed, 1)
    assert completed[0].stat().st_mtime_ns == keep
    for name in ("measurements.csv", "residual_energy.csv", "manifest.json"):
        assert (clean / name).read_bytes() == (resumed / name).read_bytes()
    assert json.loads((resumed / "manifest.json").read_bytes())["counts"]["total"] == 41


def test_single_seed_analysis_reports_missing_ci_and_rejects_modified_table(small, tmp_path, monkeypatch):
    from src import plots
    from src.sprint7_analysis import analyze, read_measurements

    run_batch(small, {"default": {}}, [100], tmp_path, 1)
    monkeypatch.setattr(plots, "render", lambda *args: None)
    analyze(tmp_path, tmp_path / "figures")
    assert "chưa đủ" in (tmp_path / "README.md").read_text(encoding="utf-8")
    with (tmp_path / "measurements.csv").open("a") as stream:
        stream.write("\n")
    with pytest.raises(ValueError, match="manifest"):
        read_measurements(tmp_path)


def test_paired_batch_uses_exact_minimum_when_reported_deaths_tie(small, tmp_path):
    from src.sprint7_batch import measure_group
    small.update(n_nodes=1, e0_joule=1e-8, packet_bits=2, send_interval_s=1,
                 bitrate_bps=10**18, aodv={"rreq_bits": 1})
    group = Group("timing", 100, scenario_configs(small, {}), tmp_path, "test")
    rows, nodes = measure_group(group)
    check_group(group, rows, nodes)
    assert {r["fnd_s"] for r in rows if r["run_kind"] == "lifetime"} == {1.0}
    windows = {r["protocol"]: r for r in rows if r["run_kind"] == "common_window"}
    assert windows["aodv"]["control_tx_bits"] == 1
    assert windows["shortest_hop"]["pending"] == 1
    assert windows["shortest_hop"]["data_tx_bits"] == 0
    assert windows["shortest_hop"]["e_total_j"] == 0


def test_broadcast_counts_one_transmission_with_two_receivers(small):
    small["protocol"] = "aodv"
    # Both sensors transmit a 192-bit RREQ reaching the other sensor and the sink.
    _, net = measure_network(small, 0, cutoff=Fraction("5.000768"))
    assert net.metrics.control_tx_bits == 2 * 192
    assert net.metrics.data_tx_bits == 0
