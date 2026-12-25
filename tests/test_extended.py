import json
from fractions import Fraction
from pathlib import PureWindowsPath

import pandas as pd
import pytest

from src import extended
from src.config import load_config
from src.extended import (
    CONFIG, CORE, PROTOCOLS, SETTINGS, Job, analysis_tables, check_row, code_identity, fingerprint, measure, publish,
    rank_changes, report, run_all, run_job, setting_config, setting_configs,
)


ENGINE = dict.fromkeys(PROTOCOLS, "test")


@pytest.fixture
def small():
    return dict(load_config(CONFIG), n_nodes=10, area=[40, 40], sink=[20, 20], e0_joule=0.004)


def test_each_setting_changes_one_thing_in_the_tuned_scenario():
    base = load_config(CONFIG)
    default = setting_configs(base, "default")
    assert {name: changes for name, (changes, _) in SETTINGS.items()} == {
        "default": {}, "nodes50_outside": {"n_nodes": 50, "sink": [110, 50]},
        "nodes200_outside": {"n_nodes": 200, "sink": [110, 50]},
        "radius20": {"radius_m": 20}, "radius35": {"radius_m": 35}, "radius50": {"radius_m": 50},
        "low_e_elec": {"radio": {"e_elec": 5e-9}}, "staggered": {"model": {"staggered_sources": True}},
        "loss5": {"model": {"loss_rate": 0.05}}, "loss10": {"model": {"loss_rate": 0.10}},
        "loss20": {"model": {"loss_rate": 0.20}}, "overhearing": {"model": {"overhearing": True}},
        "idle10": {"model": {"idle_power_w": 1e-5}}, "idle50": {"model": {"idle_power_w": 5e-5}},
        "idle100": {"model": {"idle_power_w": 1e-4}}, "topology_updates": {"model": {"topology_updates": True}}}
    assert default["aodv"]["aodv"] == base["aodv"] and default["gear_lite"]["gear_lite"]["alpha"] == 0.25
    assert [name for name in PROTOCOLS if "aodv" in default[name]] == ["aodv"]
    assert [name for name in PROTOCOLS if "gear_lite" in default[name]] == ["gear_lite"]
    assert [name for name in PROTOCOLS if "arpees" in default[name]] == ["arpees"]
    assert default["arpees"]["arpees"] == base["arpees"]
    for name, (changes, _) in SETTINGS.items():
        for protocol, cfg in setting_configs(base, name).items():
            assert cfg["protocol"] == protocol
            different = {key for key in cfg if cfg[key] != default[protocol].get(key)}
            assert different == set(changes)
    radio = setting_configs(base, "low_e_elec")["mte"]["radio"]
    assert radio == dict(base["radio"], e_elec=5e-9)
    assert load_config(CONFIG) == base


def test_job_pairs_all_protocols_over_the_earliest_death(small, tmp_path):
    rows = run_job(Job("loss20", 100), small, tmp_path, ENGINE)

    assert [(r["protocol"], r["run_kind"]) for r in rows] == [
        (name, kind) for name in PROTOCOLS for kind in ("lifetime", "common_window")]
    own = [Fraction(r["fnd_numerator"], r["fnd_denominator"]) for r in rows if r["run_kind"] == "lifetime"]
    assert {r["cutoff_s"] for r in rows if r["run_kind"] == "common_window"} == {float(min(own))}
    assert len({r["topology"] for r in rows}) == 1


def test_checkpoints_are_reused_unless_damaged(small, tmp_path, monkeypatch):
    cfg = setting_configs(small, "default")["mte"]
    first = measure(cfg, 100, None, tmp_path, "code")
    path, = tmp_path.glob("*.json")

    calls = []
    real = extended.measure_network
    monkeypatch.setattr(extended, "measure_network", lambda *a, **k: calls.append(a) or real(*a, **k))
    assert measure(cfg, 100, None, tmp_path, "code") == first and not calls

    entry = json.loads(path.read_text())
    entry["row"]["delivered"] += 1
    path.write_text(json.dumps(entry))
    assert measure(cfg, 100, None, tmp_path, "code") == first and len(calls) == 1
    measure(cfg, 101, None, tmp_path, "code")
    measure(dict(cfg, model={"overhearing": True}), 100, None, tmp_path, "code")
    measure(cfg, 100, None, tmp_path, "changed code")
    monkeypatch.setattr(extended, "ROW_VERSION", -1)
    measure(cfg, 100, None, tmp_path, "code")
    assert len(calls) == 5


def test_checkpoint_identity_ignores_the_other_protocols(monkeypatch):
    before = {name: fingerprint(name) for name in PROTOCOLS}
    assert len(set(before.values())) == len(PROTOCOLS)
    real = extended.file_hash

    def changed(target):
        monkeypatch.setattr(extended, "file_hash", lambda path: "new" if path == target else real(path))
        return {name for name in PROTOCOLS if fingerprint(name) != before[name]}

    src = extended.ROOT / "src"
    assert changed(src / "protocols/aodv.py") == {"aodv"}
    assert {"run", "network", "sprint6", "timing", "protocols/base"} <= set(CORE)
    for name in CORE:
        assert changed(src / f"{name}.py") == set(PROTOCOLS)


def test_identity_covers_the_scenario_and_every_helper():
    files = set(code_identity()["files"])
    assert {"configs/extended.yaml", "src/extended.py", "src/extended_analysis.py", "src/sprint7_analysis.py",
            "src/sprint7_batch.py", "src/protocols/aodv.py"} <= files


def test_seed_without_a_connected_network_is_reported(small, tmp_path):
    sparse = dict(small, n_nodes=3, area=[1000, 1000])
    assert run_job(Job("default", 100), sparse, tmp_path, ENGINE) == []
    assert not list(tmp_path.iterdir())


def test_unbalanced_accounts_are_rejected():
    row = dict(generated=5, delivered=3, pending=0, drops_hole=0, drops_ttl=0, drops_dead=1, drops_no_route=0,
               drops_loss=1, e_data_j=1.0, e_ctrl_j=0.5, e_idle_j=0.25, e_total_j=1.75, energy_balance_error_j=0)
    check_row(row)
    with pytest.raises(ValueError, match="Packet"):
        check_row(dict(row, drops_loss=0))
    with pytest.raises(ValueError, match="Energy"):
        check_row(dict(row, e_idle_j=0))


def synthetic(default, other, delays=((1, 2, 3, 4), (1, 2, 3, 4)), arpees=10):
    rows = []
    for scenario, values, delay in (("default", default, (*delays[0], 9)), ("radius20", other, (*delays[1], 9))):
        for seed in range(8):
            for index, (protocol, value) in enumerate(zip(PROTOCOLS, (*values, arpees), strict=True)):
                fnd = Fraction(value) + Fraction((seed * (index + 3)) % 5 - 2, 10)
                rows += [dict(scenario=scenario, seed=seed, protocol=protocol, run_kind=kind, fnd_s=float(fnd),
                              fnd_numerator=fnd.numerator, fnd_denominator=fnd.denominator, pdr=0.9 + index / 100,
                              delay_mean_s=delay[index] + float(fnd - Fraction(value)) / 100, e_per_pkt_j=0.1 + index / 100)
                         for kind in ("lifetime", "common_window")]
    return rows


def test_only_significant_reversals_are_called_clear():
    means, pairs = analysis_tables(synthetic((100, "100.1", 90, 200), ("100.1", 100, 150, 200)))
    changes = rank_changes(means, pairs).set_index(["scenario", "criterion"])

    row = changes.loc[("radius20", "fnd_s")]
    assert row.changed and row.rank_aodv == 2 and row.rank_gear_lite == 1
    assert set(row.clear_reversals.split()) == {"aodv>shortest_hop", "aodv>mte"}
    assert row.small_reversals == "shortest_hop>mte"
    assert not changes.loc["default"].changed.any()
    assert not changes.loc[("radius20", "pdr")].changed


def test_reversal_that_is_only_significant_in_one_setting_is_small():
    means, pairs = analysis_tables(synthetic((100, "100.1", 90, 200), (150, 100, 90, 200)))
    row = rank_changes(means, pairs).set_index(["scenario", "criterion"]).loc[("radius20", "fnd_s")]
    assert row.small_reversals == "shortest_hop>mte" and row.clear_reversals == ""


def test_reversal_that_is_only_significant_in_the_default_network_is_small():
    means, pairs = analysis_tables(synthetic((150, 100, 90, 200), (100, "100.1", 90, 200)))
    row = rank_changes(means, pairs).set_index(["scenario", "criterion"]).loc[("radius20", "fnd_s")]
    assert row.small_reversals == "mte>shortest_hop" and row.clear_reversals == ""


def test_setting_with_one_seed_supports_no_verdict():
    rows = [row for row in synthetic((100, 110, 120, 200), (100, 110, 200, 120))
            if row["scenario"] == "default" or row["seed"] == 0]
    means, pairs = analysis_tables(rows)
    text = report(means, pairs, rank_changes(means, pairs), [], tuple(range(8)))
    assert "Chênh lệch chưa có ý nghĩa thống kê ở: Tầm phát 20 m." in text and "GEAR có FND thấp hơn" not in text


def test_each_protocol_uses_the_hash_of_its_own_code(small, tmp_path, monkeypatch):
    used = []
    real = extended.measure
    monkeypatch.setattr(extended, "measure", lambda cfg, seed, cutoff, path, source: (
        used.append((cfg["protocol"], source)), real(cfg, seed, cutoff, path, source))[1])
    run_job(Job("default", 100), small, tmp_path, {name: f"code of {name}" for name in PROTOCOLS})
    assert used == [(name, f"code of {name}") for name in (*PROTOCOLS, *PROTOCOLS)]


def test_lower_delay_ranks_first():
    values = (100, 110, 120, 200)
    means, pairs = analysis_tables(synthetic(values, values, ((1, 2, 3, 4), (2, 1, 3, 4))))
    row = rank_changes(means, pairs).set_index(["scenario", "criterion"]).loc[("radius20", "delay_mean_s")]
    assert (row.rank_mte, row.rank_shortest_hop, row.rank_gear_lite) == (1, 2, 4)
    assert row.clear_reversals == "mte>shortest_hop"


def test_report_counts_only_significant_wins():
    def text(other):
        means, pairs = analysis_tables(synthetic((100, 110, 120, 200), other))
        return report(means, pairs, rank_changes(means, pairs), [], tuple(range(8)))

    losing = text((100, 110, 200, 120))
    assert "có ý nghĩa thống kê, ở 1/2 thiết lập." in losing
    assert "GEAR có FND thấp hơn, có ý nghĩa thống kê, ở: Tầm phát 20 m." in losing
    unclear = text((100, 110, 200, "200.01"))
    assert "Chênh lệch chưa có ý nghĩa thống kê ở: Tầm phát 20 m." in unclear and "thấp hơn" not in unclear


@pytest.mark.parametrize(("arpees", "difference", "verdict"), [
    (150, "+50,0", "có ý nghĩa thống kê, ở 2/2 thiết lập."),
    (260, "-60,0", "GEAR có FND thấp hơn, có ý nghĩa thống kê, ở: Mạng mặc định và Tầm phát 20 m."),
])
def test_report_compares_gear_with_arpees_when_it_is_the_best_baseline(arpees, difference, verdict):
    values = (100, 110, 120, 200)
    means, pairs = analysis_tables(synthetic(values, values, arpees=arpees))
    text = report(means, pairs, rank_changes(means, pairs), [], tuple(range(8)))
    row = next(line for line in text.splitlines() if line.startswith("| Mạng mặc định"))
    cells = [cell.strip() for cell in row.replace("\N{MINUS SIGN}", "-").strip("|").split("|")]
    assert "(ARPEES)" in cells[2] and cells[3] == difference
    low, high = (float(value.replace(",", ".")) for value in cells[4].split(" đến "))
    assert low < float(difference.replace(",", ".")) < high
    assert verdict in text


def test_reversal_with_one_significant_difference_is_not_called_small():
    means, pairs = analysis_tables(synthetic((100, "100.1", 90, 200), (150, 100, 90, 200)))
    text = extended.report(means, pairs, rank_changes(means, pairs), [], tuple(range(8)))
    assert "đảo chưa rõ: Shortest-hop hơn MTE" in text and "chênh lệch nhỏ" not in text


def test_delivery_note_names_the_settings_where_arpees_outlives_gear():
    def run(scenario, protocol, fnd, pdr, kind="lifetime"):
        return dict(scenario=scenario, protocol=protocol, run_kind=kind, fnd_s=fnd, pdr=pdr)

    behind = [run("default", "gear_lite", 200, 0.99), run("default", "arpees", 100, 0.95)]
    ahead = [run("radius20", "gear_lite", 100, 0.98), run("radius20", "arpees", 200, 0.75),
             run("radius20", "arpees", 100, 0.97, "common_window")]
    note = extended.delivery_note(behind + ahead)
    assert "75,00% so với 98,00% của GEAR (Tầm phát 20 m)" in note and "Mạng mặc định" not in note
    assert extended.delivery_note(behind) == ""


def test_holm_family_covers_every_setting():
    _, pairs = analysis_tables(synthetic((100, "100.1", 90, 200), ("100.1", 100, 150, 200)))
    assert len(pairs) == 2 * 4 * 10
    smallest = pairs.p_raw.min()
    assert pairs.loc[pairs.p_raw.idxmin(), "p_holm"] == pytest.approx(min(1, 80 * smallest))


def test_publish_writes_every_table_and_names_missing_seeds(small, tmp_path):
    rows, skipped, _ = run_all(["default", "overhearing"], (100, 101, 102), small, tmp_path / ".checkpoints", 2,
                               ENGINE)
    assert not skipped
    missing, seeds = [dict(scenario="radius20", seed=103)], (100, 101, 102)
    with pytest.raises(RuntimeError, match="changed during the run"):
        publish(rows, missing, small, seeds, tmp_path / "stale", dict(code_identity(), files={}))
    assert not (tmp_path / "stale").exists()
    publish(rows, missing, small, seeds, tmp_path, code_identity())

    manifest = json.loads((tmp_path / "manifest.json").read_bytes())
    assert set(manifest["tables"]) == {"README.md", "criteria.csv", "pairwise.csv", "rank_changes.csv", "runs.csv"}
    assert all(extended.file_hash(tmp_path / name) == value for name, value in manifest["tables"].items())
    assert manifest["configs"]["overhearing"] == setting_config(small, "overhearing")
    assert manifest["runs"] == len(pd.read_csv(tmp_path / "runs.csv")) == 2 * 3 * 5 * 2
    assert "seed 103 không tạo được mạng liên thông" in (tmp_path / "README.md").read_text(encoding="utf-8")


def test_recorded_file_names_are_the_same_on_windows():
    root = PureWindowsPath("C:/project")
    assert extended.file_key(root / "src" / "extended.py", root) == "src/extended.py"


def test_scenario_without_the_tuned_relay_period_is_rejected(small):
    del small["arpees"]
    with pytest.raises(ValueError, match="arpees.relay_frames"):
        setting_configs(small, "default")
