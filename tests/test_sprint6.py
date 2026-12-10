import csv
import json
from copy import deepcopy
from pathlib import Path

import pytest

from src.config import load_config
from src.sprint6 import BASELINES, configurations, run_comparison, select_gear, summarize


@pytest.fixture
def scenario():
    cfg = load_config(Path(__file__).resolve().parents[1] / "configs/base.yaml")
    cfg.update(n_nodes=3, area=[1, 1], sink=[0, 0], e0_joule=0.001)
    return cfg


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
