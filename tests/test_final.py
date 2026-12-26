import json

import pandas as pd
import pytest

from src import final
from src.config import load_config
from src.extended import CONFIG, PROTOCOLS
from src.final import after_tables, alpha_table, analyze, code_identity, own_pdr_table, publish, run_all
from src.sprint7_batch import ALPHAS, file_hash

SEEDS = (100, 101, 102)
SCENARIOS = ("default", "slow")


class SerialPool:
    def imap(self, function, jobs, chunksize=1):
        return map(function, jobs)


@pytest.fixture(scope="module")
def base():
    return dict(load_config(CONFIG), n_nodes=15, area=[60, 60], sink=[30, 30], e0_joule=0.004)


@pytest.fixture(scope="module")
def checkpoints(tmp_path_factory):
    return tmp_path_factory.mktemp("checkpoints")


@pytest.fixture(scope="module")
def runs(base, checkpoints):
    return run_all(SerialPool(), base, SCENARIOS, SEEDS, checkpoints, code_identity()["engine"])


def test_every_part_covers_all_protocols_and_seeds(runs, base):
    n = len(SEEDS) * len(PROTOCOLS)
    main = pd.DataFrame(runs["measurements"])
    assert len(main) == 2 * n * len(SCENARIOS) and set(main.protocol) == set(PROTOCOLS)
    assert set(main.scenario) == set(SCENARIOS)
    assert len(runs["after_fnd"]) == n and len(runs["residual_energy"]) == n * base["n_nodes"]
    assert len(runs["alpha_runs"]) == len(SEEDS) * (len(ALPHAS) + len(PROTOCOLS) - 1)


def test_scenarios_change_only_their_own_setting(base):
    assert final.scenario_base(base, "default") == base
    assert final.scenario_base(base, "slow") == dict(base, send_interval_s=10)


def test_runs_continue_past_the_first_death_and_account_for_every_packet(runs):
    for row in runs["after_fnd"]:
        assert row["fnd_s"] <= row["partition_s"] <= row["end_s"] and row["deaths"] >= 1
        lost = sum(row[f"drops_{reason}"] for reason in ("hole", "ttl", "dead", "no_route"))
        assert row["generated"] == row["delivered"] + row["pending"] + lost


def test_sensor_energies_add_up_to_the_common_window(runs, base):
    nodes = pd.DataFrame(runs["residual_energy"])
    spent = (nodes.e0 - nodes.residual_j).groupby([nodes.protocol, nodes.seed]).sum()
    for row in runs["measurements"]:
        if row["scenario"] == "default" and row["run_kind"] == "common_window":
            assert spent[row["protocol"], row["seed"]] == pytest.approx(row["e_total_j"], abs=1e-9)


def test_alpha_window_ends_at_the_earliest_death_of_every_level_and_protocol(runs):
    frame = pd.DataFrame(runs["alpha_runs"])
    for _, group in frame.groupby("seed"):
        assert group.cutoff_s.nunique() == 1 and group.cutoff_s.iloc[0] == group.lifetime_fnd_s.min()


def test_finished_runs_are_not_measured_again(runs, base, checkpoints, monkeypatch):
    def unexpected(*args, **kwargs):
        raise AssertionError("measured again")

    monkeypatch.setattr(final, "measure_network", unexpected)
    monkeypatch.setattr("src.extended.measure_network", unexpected)
    assert run_all(SerialPool(), base, SCENARIOS, SEEDS, checkpoints, code_identity()["engine"]) == runs


def test_own_pdr_uses_the_lifetime_run():
    row = dict(scenario="default", protocol="arpees", generated=100, drops_hole=0, drops_ttl=0, drops_dead=0,
               drops_loss=0)
    frame = pd.DataFrame([dict(row, run_kind="lifetime", pdr=0.7, drops_no_route=30),
                          dict(row, run_kind="lifetime", pdr=0.9, drops_no_route=10),
                          dict(row, run_kind="common_window", pdr=1.0, drops_no_route=0)])
    table = own_pdr_table(frame).iloc[0]
    assert table.pdr == pytest.approx(0.8) and table.no_route_pct == table.dropped_pct == 20


def after(protocol, seed, **changes):
    values = dict(fnd_s=100, partition_s=200, hnd_s=None, end_s=300, generated=50, delivered=40, deaths=3)
    return dict(protocol=protocol, seed=seed, **{**values, **changes})


def test_after_fnd_tests_leave_hnd_out_and_name_the_higher_protocol():
    rows = [after(name, seed, end_s=(900 if name == "mte" else 300) + (seed * (i + 2)) % 5,
                  hnd_s=250 if name == "aodv" and seed == 0 else None)
            for i, name in enumerate(PROTOCOLS) for seed in range(6)]
    means, pairs = after_tables(rows, range(6))

    assert len(pairs) == 3 * 10 and "hnd_s" not in set(pairs.metric)
    reached = means[means.metric == "hnd_s"].set_index("protocol").n
    assert reached["aodv"] == 1 and reached["mte"] == 0
    stop = pairs[pairs.metric == "end_s"].set_index(["first", "second"]).higher
    assert stop["shortest_hop", "mte"] == stop["mte", "arpees"] == "mte"
    assert (pairs[pairs.metric == "delivered"].higher == "").all()


def test_alpha_threshold_comes_from_the_other_protocols():
    def run(protocol, alpha, fnd, pdr):
        return dict(protocol=protocol, alpha=alpha, lifetime_fnd_s=fnd, pdr=pdr, delay_mean_s=1, e_per_pkt_j=1)

    rows = [run("mte", None, 100, 0.99), run("arpees", None, 100, 0.5), run("gear_lite", 0.0, 900, 0.979),
            run("gear_lite", 0.5, 500, 0.981), run("gear_lite", 1.0, 400, 1.0)]
    table = alpha_table(rows).set_index("alpha")
    assert list(table.eligible) == [False, True, True] and list(table.selected) == [False, True, False]


def test_publish_writes_tables_that_match_the_manifest(runs, base, tmp_path):
    with pytest.raises(RuntimeError, match="changed during the run"):
        publish(runs, base, SCENARIOS, SEEDS, tmp_path / "stale", dict(code_identity(), files={}))
    assert not (tmp_path / "stale").exists()

    publish(runs, base, SCENARIOS, SEEDS, tmp_path, code_identity())

    manifest = json.loads((tmp_path / "manifest.json").read_bytes())
    assert all(file_hash(tmp_path / name) == value for name, value in manifest["tables"].items())
    assert set(manifest["scenarios"]) == set(SCENARIOS) and "src/final.py" in manifest["files"]
    text = (tmp_path / "README.md").read_text(encoding="utf-8")
    own = own_pdr_table(pd.DataFrame(runs["measurements"])).set_index(["scenario", "protocol"]).pdr
    assert f"{100 * own['default', 'arpees']:.2f}%".replace(".", ",") in text
    pdr_row = next(line for line in text.splitlines() if line.startswith("| PDR tới FND riêng (%)"))
    assert text.count("PDR trong lượt chạy riêng, tính tới FND") >= 1
    assert f"{100 * own['default', 'arpees']:.2f}".replace(".", ",") in pdr_row
    assert len(analyze(runs, SCENARIOS, SEEDS, base["area"])["pairwise"]) == 2 * 4 * 10
