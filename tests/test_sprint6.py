import csv
import json
import sys
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

import pytest
import yaml

from src.config import load_config
from src.sprint6 import BASELINES, configurations, main, measure, run_comparison, select_gear, summarize


@pytest.fixture
def scenario():
    cfg = load_config(Path(__file__).resolve().parents[1] / "configs/base.yaml")
    cfg.update(n_nodes=3, area=[1, 1], sink=[0, 0], e0_joule=0.001)
    return cfg


@pytest.mark.parametrize("protocol", BASELINES)
def test_measure_baseline_without_gear_settings(scenario, protocol):
    scenario["protocol"] = protocol
    del scenario["gear_lite"]

    row = measure(scenario, 0)

    assert row["protocol"] == protocol
    assert row["fnd_s"] is not None
    for field in ("alpha", "hello_every_rounds", "energy_threshold", "penalty"):
        assert row[field] is None
    assert "gear_lite" not in json.loads(row["config_json"])


def test_stage_configurations_preserve_base_and_change_one_factor(scenario):
    original = deepcopy(scenario)
    initial = configurations(scenario, "initial")
    assert len(initial) == 8
    assert {cfg["gear_lite"]["alpha"] for label, cfg in initial.items() if label not in BASELINES} == {0, .25, .5, .75, 1}
    assert all(cfg["gear_lite"]["hello_every_rounds"] == 10 for cfg in initial.values())
    tuning = configurations(scenario, "tune", alpha=.25)
    assert len(tuning) == 12
    reference = tuning["reference"]
    for label, cfg in tuning.items():
        if label in BASELINES or label == "reference":
            continue
        differences = int(cfg["ttl"] != reference["ttl"]) + sum(
            cfg["gear_lite"][key] != value for key, value in reference["gear_lite"].items()
        )
        assert differences == 1
    assert scenario == original
    with pytest.raises(ValueError, match="Unknown stage"):
        configurations(scenario, "invalid")


def test_paired_runs_use_fresh_networks_record_config_and_reproduce_bytes(scenario, tmp_path):
    configs = configurations(scenario, "final", alpha=.25, hello=1)
    paths = [tmp_path / "first.csv", tmp_path / "second.csv"]
    paths[0].write_bytes(b"previous results\n")
    rows = run_comparison(configs, [0, 1], stage="final", output=paths[0])
    run_comparison(configs, [0, 1], stage="final", output=paths[1])

    assert paths[0].read_bytes() == paths[1].read_bytes()
    assert len(rows) == 16
    for seed in (0, 1):
        lifetime = [row for row in rows if row["seed"] == seed and row["run_kind"] == "lifetime"]
        window = [row for row in rows if row["seed"] == seed and row["run_kind"] == "common_window"]
        cutoff = min(row["fnd_s"] for row in lifetime)
        assert {row["cutoff_s"] for row in window} == {cutoff}
        assert len({row["run_id"] for row in lifetime + window}) == 8
        for row in window:
            own, = [r for r in lifetime if r["configuration"] == row["configuration"]]
            assert row["lifetime_fnd_s"] == own["fnd_s"]
            assert row["generated"] <= own["generated"]
            assert row["pdr"] == row["delivered"] / row["generated"]
            assert abs(row["energy_balance_error_j"]) < 1e-9
            assert row["e_total_j"] == row["e_data_j"] + row["e_ctrl_j"]
            assert row["pending"] >= 0
            recorded = json.loads(row["config_json"])
            assert recorded["protocol"] == row["protocol"]
            if row["protocol"] == "aodv":
                counts = json.loads(row["aodv_discoveries_by_source_json"])
                assert sum(counts.values()) == row["aodv_discoveries"]
                assert recorded["aodv"]["route_timeout_s"] == 300
    with paths[0].open() as stream:
        assert len(list(csv.DictReader(stream))) == 16
    assert summarize(rows)["gear_lite"]["e_ctrl_j"] > 0


def test_selection_uses_shared_window_pdr_boundary_and_own_fnd():
    def row(label, pdr, fnd):
        return dict(configuration=label, run_kind="common_window", pdr=pdr,
                    lifetime_fnd_s=fnd, delay_mean_s=0.1, hops_mean=2,
                    e_total_j=1, e_ctrl_j=0, e_per_pkt_j=.001)

    rows = [row(name, .99, 100) for name in BASELINES]
    rows += [row("alpha=0", .979, 500), row("alpha=0.25", .98, 400), row("alpha=0.5", .99, 300)]
    selected, threshold = select_gear(rows)
    assert selected == "alpha=0.25" and threshold == pytest.approx(.98)
    rows = [r for r in rows if r["configuration"] in BASELINES or r["configuration"] == "alpha=0"]
    assert select_gear(rows)[0] is None


@pytest.mark.parametrize(("protocol", "deliveries", "energy"), [
    ("shortest_hop", 1, "e_data_j"),
    ("aodv", 0, "e_ctrl_j"),
])
def test_shared_window_includes_exact_first_death(scenario, tmp_path, protocol, deliveries, energy):
    # The first data transmission or RREQ starts at 1 s and lasts exactly 1/3 s.
    scenario.update(n_nodes=1, e0_joule=1e-8, packet_bits=1, send_interval_s=1,
                    bitrate_bps=3, protocol=protocol, aodv={"rreq_bits": 1})
    own, window = run_comparison({protocol: scenario}, [0], stage="final", output=tmp_path / "out.csv")
    assert own["fnd_s"] == window["fnd_s"] == float(Fraction(4, 3))
    assert own["delivered"] == window["delivered"] == deliveries
    assert own[energy] == window[energy] == scenario["e0_joule"]
    assert own["e_total_j"] == window["e_total_j"]

    just_before = Fraction(4, 3) - Fraction(1, 10**18)
    earlier = measure(scenario, 0, cutoff=just_before)
    assert earlier["fnd_s"] is None and earlier["delivered"] == 0
    assert earlier["e_total_j"] == 0


def test_shared_window_distinguishes_deaths_that_round_to_the_same_float(scenario, tmp_path):
    # After t = 1 s, the one-bit RREQ finishes one attosecond before the two-bit data packet.
    scenario.update(n_nodes=1, e0_joule=1e-8, send_interval_s=1, bitrate_bps=10**18, packet_bits=2)
    configs = {
        "shortest_hop": dict(scenario, protocol="shortest_hop"),
        "aodv": dict(scenario, protocol="aodv", aodv={"rreq_bits": 1}),
    }
    rows = run_comparison(configs, [0], stage="final", output=tmp_path / "results.csv")
    lifetime = {r["protocol"]: r for r in rows if r["run_kind"] == "lifetime"}
    window = {r["protocol"]: r for r in rows if r["run_kind"] == "common_window"}

    assert lifetime["shortest_hop"]["fnd_s"] == lifetime["aodv"]["fnd_s"] == 1.0
    assert lifetime["shortest_hop"]["delivered"] == 1
    assert lifetime["shortest_hop"]["delay_mean_s"] == 2e-18
    assert window["aodv"]["fnd_s"] == 1.0
    assert window["aodv"]["e_ctrl_j"] == scenario["e0_joule"]
    later = window["shortest_hop"]
    assert later["fnd_s"] is None
    assert later["delivered"] == 0 and later["pending"] == 1
    assert later["e_total_j"] == 0


@pytest.mark.parametrize("cutoff", [Fraction(0), Fraction(-1, 3)])
def test_measure_rejects_nonpositive_fractional_cutoff(scenario, cutoff):
    with pytest.raises(ValueError, match="until_s"):
        measure(scenario, 0, cutoff=cutoff)


def test_later_seed_failure_preserves_existing_output(scenario, tmp_path):
    output = tmp_path / "results.csv"
    output.write_bytes(b"previous results\n")
    with pytest.raises(ValueError, match="non-negative"):
        run_comparison(configurations(scenario, "final"), [0, -1], stage="final", output=output)
    assert output.read_bytes() == b"previous results\n"
    assert list(tmp_path.iterdir()) == [output]


def test_csv_write_failure_preserves_existing_output(scenario, tmp_path):
    output = tmp_path / "results.csv"
    output.write_bytes(b"previous results\n")
    # A lone surrogate causes UTF-8 encoding to fail after the header is written.
    with pytest.raises(UnicodeEncodeError):
        run_comparison({"\ud800": scenario}, [0], stage="final", output=output)
    assert output.read_bytes() == b"previous results\n"
    assert list(tmp_path.iterdir()) == [output]


def run_trial_cli(monkeypatch, tmp_path, scenario, *args, stage="final"):
    config = tmp_path / "scenario.yaml"
    config.write_text(yaml.safe_dump(scenario), encoding="utf-8")
    output = tmp_path / "results.csv"
    monkeypatch.setattr(sys, "argv", [
        "sprint6", "--config", str(config), "--output", str(output),
        "--stage", stage, "--seeds", "0", *args,
    ])
    main()
    return output


@pytest.mark.parametrize("battery", [-0.01, 0, float("inf"), float("nan"), True])
def test_experiment_config_rejects_invalid_battery(scenario, battery):
    with pytest.raises(ValueError, match="e0_joule"):
        configurations(dict(scenario, e0_joule=battery), "final")


def test_duplicate_seeds_rejected_before_publication(scenario, tmp_path):
    output = tmp_path / "results.csv"
    output.write_bytes(b"previous results\n")
    with pytest.raises(ValueError, match="distinct"):
        run_comparison(configurations(scenario, "final"), [0, 0, 1], stage="final", output=output)
    assert output.read_bytes() == b"previous results\n"


def test_flood_cost_averages_source_reachable_components(scenario):
    # The two sensors reach only the sink. The sink receives without rebroadcasting.
    cfg = dict(scenario, n_nodes=2, area=[50, 50], sink=[25, 25], protocol="aodv")
    row = measure(cfg, 7, cutoff=Fraction("5.000768"))
    assert row["aodv_rreq_broadcasts"] == 2
    assert row["e_ctrl_j"] == pytest.approx(21.6e-6)
    assert row["aodv_one_flood_j"] == pytest.approx(10.8e-6)


def test_flood_cost_weights_each_source_equally(scenario):
    # Two sources reach each other, the third can reach only the sink.
    cfg = dict(scenario, n_nodes=3, area=[50, 50], sink=[25, 25], protocol="aodv")
    row = measure(cfg, 0, cutoff=Fraction("5.000768"))
    # Either connected source incurs two TX and two sensor RX. The third incurs one TX.
    assert row["aodv_one_flood_j"] == pytest.approx((40.8e-6 + 40.8e-6 + 10.8e-6) / 3)


def test_trial_cli_resolves_gear_settings_for_baseline_yaml(scenario, tmp_path, monkeypatch):
    del scenario["gear_lite"]
    scenario["protocol"] = "shortest_hop"
    output = run_trial_cli(monkeypatch, tmp_path, scenario, "--alpha", "1", "--theta", "0",
                           "--penalty", "0", "--ttl", "1")
    with output.open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 8
    cfg = json.loads(next(row["config_json"] for row in rows if row["protocol"] == "gear_lite"))
    assert cfg["gear_lite"] == dict(alpha=1, energy_threshold=0, penalty=0,
                                    hello_bits=64, hello_every_rounds=10)
    assert cfg["ttl"] == 1


@pytest.mark.parametrize(("option", "value", "field"), [
    ("--alpha", "2", "gear_lite.alpha"),
    ("--theta", "-1", "gear_lite.energy_threshold"),
    ("--penalty", "-1", "gear_lite.penalty"),
    ("--alpha", "nan", "gear_lite.alpha"),
    ("--penalty", "inf", "gear_lite.penalty"),
    ("--hello", "0", "gear_lite.hello_every_rounds"),
    ("--ttl", "0", "ttl"),
])
def test_trial_cli_rejects_invalid_reference_before_sweep(
    scenario, tmp_path, monkeypatch, capsys, option, value, field,
):
    output = tmp_path / "results.csv"
    output.write_bytes(b"previous results\n")
    with pytest.raises(SystemExit) as error:
        run_trial_cli(monkeypatch, tmp_path, scenario, option, value, stage="initial")
    assert error.value.code == 2
    assert field in capsys.readouterr().err
    assert output.read_bytes() == b"previous results\n"
