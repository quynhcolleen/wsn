from copy import deepcopy

import numpy as np
import pandas as pd
import pytest
from numpy.random import SeedSequence

from src.config import load_config
from src.extended_analysis import SOURCE
from src import gear_checks
from src.gear_checks import (
    ALPHA_SEEDS, CONTRASTS, COST, DEFAULT_ABLATION, FULL, MTE, NEW_SCENARIOS, OFF, OUTPUT, THRESHOLD, Job,
    ablation_tables, alpha_table, check_published, check_row, earlier_alpha_gap, gear_config, join, main,
    plan_jobs, publish, read_default_ablation, rounded_p, run_all, run_job, switched_verdicts, verdict, write_report,
)
from src.network import Packet, build
from src.protocols.gear_lite import GearLite
from src.sprint7_analysis import read_measurements
from src.sprint7_batch import ROOT, SEEDS



@pytest.fixture(scope="module")
def base():
    return load_config(ROOT / "configs/base.yaml")


@pytest.fixture(scope="module")
def published():
    return read_measurements(SOURCE)[1]


@pytest.fixture
def small(base):
    """A network that dies within a few rounds."""
    cfg = deepcopy(base)
    cfg.update(e0_joule=0.02)
    return cfg


def synthetic(lifetimes, scenario="default"):
    """Build ablation rows and a published MTE table from {setting: [per seed]}."""
    rows = [dict(scenario=scenario, alpha=key[0], theta=key[1], seed=seed, fnd_s=value)
            for key, values in lifetimes.items() if key != MTE for seed, value in enumerate(values)]
    mte = [dict(family="main", scenario=scenario, run_kind="lifetime", protocol=MTE, seed=seed, fnd_s=value)
           for seed, value in enumerate(lifetimes[MTE])]
    return pd.DataFrame(rows), pd.DataFrame(mte)


LIFETIMES = {OFF: [10, 12, 11], COST: [30, 33, 32], THRESHOLD: [20, 23, 21], FULL: [40, 46, 41], MTE: [15, 14, 19]}


def test_planned_runs_cover_both_parts():
    jobs = plan_jobs(SEEDS, ALPHA_SEEDS)
    single = [job for job in jobs if not job.paired]
    paired = [job for job in jobs if job.paired]
    assert len(single) == len(set(single)) == 360
    assert {job.scenario for job in single} == set(NEW_SCENARIOS)
    assert {setting for job in single for setting in job.settings} == {OFF, COST, THRESHOLD, FULL}
    assert {job.seed for job in single} == set(range(100, 130))
    # Two settings times two run kinds per paired job.
    assert sum(2 * len(job.settings) for job in paired) == 120
    assert {job.seed for job in paired} == set(range(200, 230))
    assert {job.settings for job in paired} == {((0.1, 0.2), (0.25, 0.2))}
    assert {job.scenario for job in paired} == {"default"}


def test_configuration_changes_only_the_two_battery_settings(base):
    before = deepcopy(base)
    full, off = gear_config(base, "outside", *FULL), gear_config(base, "outside", *OFF)
    assert base == before
    assert full["sink"] == [110, 50] and full["protocol"] == "gear_lite"
    assert (off["gear_lite"].pop("alpha"), off["gear_lite"].pop("energy_threshold")) == OFF
    assert (full["gear_lite"].pop("alpha"), full["gear_lite"].pop("energy_threshold")) == FULL
    assert off == full


def test_off_setting_ignores_battery_information(base):
    choices = {}
    for setting in (OFF, FULL):
        net = build(gear_config(base, "default", *setting), SeedSequence(100))[0]
        protocol = GearLite()
        protocol.setup(net)
        sources = [i for i in net.nodes if i != net.sink_id and net.sink_id not in net.nodes[i].neighbors]

        def hops():
            return {i: protocol.next_hop(net.nodes[i], Packet(i, 0, 1, 20)) for i in sources}

        before = hops()
        for i, hop in before.items():
            protocol.e_est[i][hop] = 0.01 * protocol.e0
        choices[setting] = (before, hops())
    assert choices[OFF][0] == choices[OFF][1]
    assert choices[FULL][0] != choices[FULL][1]


PAIR = Job("default", 200, ((0.1, 0.2), (0.25, 0.2)), True)


@pytest.fixture
def unequal(base):
    """A battery large enough for the two alpha levels to die at different times."""
    cfg = deepcopy(base)
    cfg.update(e0_joule=0.05)
    return cfg


def test_paired_job_replays_the_earlier_lifetime(unequal, tmp_path):
    rows = run_job(PAIR, unequal, tmp_path, "test")
    own = {r["alpha"]: r for r in rows if r["run_kind"] == "lifetime"}
    window = {r["alpha"]: r for r in rows if r["run_kind"] == "common_window"}
    assert len(rows) == 4 and own.keys() == window.keys() == {0.1, 0.25}
    first, last = sorted(own, key=lambda alpha: own[alpha]["fnd_s"])
    assert own[first]["fnd_s"] < own[last]["fnd_s"]
    assert {r["cutoff_s"] for r in window.values()} == {own[first]["fnd_s"]}
    # The longer-lived setting is cut before its first death.
    assert window[first]["fnd_s"] == own[first]["fnd_s"] and window[last]["fnd_s"] is None
    assert window[last]["generated"] < own[last]["generated"]
    assert {r["seed"] for r in rows} == {200}
    assert len({r["topology"] for r in rows}) == 1
    assert len({r["run_id"] for r in rows}) == 4
    # Resuming from checkpoints must give the same rows.
    assert run_job(PAIR, unequal, tmp_path, "test") == rows


@pytest.mark.parametrize("fault, message", [
    ("no cutoff", "FND observation"), ("changed replay", "disagrees"), ("topology", "Unpaired")])
def test_faulty_replays_are_rejected(unequal, tmp_path, monkeypatch, fault, message):
    real = gear_checks.checkpoint

    def faulty(group, cfg, cutoff=None):
        record = deepcopy(real(group, cfg, None if fault == "no cutoff" else cutoff))
        if cutoff is not None and fault == "changed replay":
            record["row"]["generated"] += 1
            record["row"]["pending"] += 1
        if cutoff is not None and fault == "topology":
            record["row"]["topology"] = "other"
        return record

    monkeypatch.setattr(gear_checks, "checkpoint", faulty)
    with pytest.raises(ValueError, match=message):
        run_job(PAIR, unequal, tmp_path, "test")


def test_all_planned_jobs_return_sorted_rows(small, tmp_path):
    ablation, alpha = run_all(plan_jobs([101], [201]), small, tmp_path, workers=2)
    assert [(r["scenario"], r["alpha"], r["theta"]) for r in ablation] == [
        (scenario, *setting) for scenario in NEW_SCENARIOS for setting in (COST, FULL, OFF, THRESHOLD)]
    assert {r["scenario"]: (r["n_nodes"], r["sink_pos"]) for r in ablation} == {
        "nodes50": (50, "[50,50]"), "nodes200": (200, "[50,50]"), "outside": (100, "[110,50]")}
    assert {r["seed"] for r in ablation} == {101} and {r["seed"] for r in alpha} == {201}
    assert [(r["alpha"], r["run_kind"]) for r in alpha] == [
        (level, kind) for level in (0.1, 0.25) for kind in ("common_window", "lifetime")]


def test_single_job_keeps_its_own_lifetime(small, tmp_path):
    row, = run_job(Job("nodes50", 100, (OFF,), False), small, tmp_path, "test")
    assert (row["scenario"], row["alpha"], row["theta"], row["run_kind"]) == ("nodes50", *OFF, "lifetime")
    assert row["fnd_s"] == row["cutoff_s"] > 0
    assert (row["seed"], row["n_nodes"]) == (100, 50)


@pytest.mark.parametrize("change, message", [
    (dict(delivered=8), "Packet-count"), (dict(pending=-1, delivered=9), "Packet-count"),
    (dict(e_ctrl_j=0.5), "Energy-ledger"), (dict(energy_balance_error_j=1e-6), "Energy-ledger"),
])
def test_inconsistent_accounting_is_rejected(change, message):
    row = dict(generated=10, delivered=7, pending=1, drops_hole=1, drops_ttl=0, drops_dead=1, drops_no_route=0,
               e_total_j=1.25, e_data_j=1.0, e_ctrl_j=0.25, energy_balance_error_j=0.0)
    check_row(row)
    with pytest.raises(ValueError, match=message):
        check_row(row | change)


def test_contrasts_subtract_the_reference_setting():
    ablation, mte = synthetic(LIFETIMES)
    means, contrasts = ablation_tables(ablation, mte, ["default"], range(3))
    table = contrasts.set_index("contrast")
    assert list(table.index) == list(CONTRASTS)
    assert table.mean_diff.to_dict() == pytest.approx(dict(
        full_minus_off=94 / 3, cost_minus_off=62 / 3, threshold_minus_off=31 / 3,
        full_minus_threshold=21, full_minus_cost=32 / 3, off_minus_mte=-5))
    assert table.loc["off_minus_mte", ["higher", "ties", "lower"]].tolist() == [0, 0, 3]
    assert (table.p_holm >= table.p_raw).all()
    full = means[(means.alpha == FULL[0]) & (means.theta == FULL[1])].iloc[0]
    assert full.fnd_mean_s == pytest.approx(127 / 3)


def test_all_scenarios_share_one_holm_family():
    parts = [synthetic(LIFETIMES, name) for name in ("default", "nodes50")]
    ablation, mte = (pd.concat(tables) for tables in zip(*parts))
    _, both = ablation_tables(ablation, mte, ["default", "nodes50"], range(3))
    _, single = ablation_tables(*parts[0], ["default"], range(3))
    assert len(both) == 12
    assert both.p_holm.min() == pytest.approx(2 * single.p_holm.min())


def test_missing_or_duplicate_seed_is_rejected():
    ablation, mte = synthetic(LIFETIMES)
    with pytest.raises(ValueError, match="Incomplete"):
        ablation_tables(ablation.iloc[1:], mte, ["default"], range(3))
    with pytest.raises(ValueError, match="Duplicate"):
        ablation_tables(pd.concat([ablation, ablation.iloc[:1]]), mte, ["default"], range(3))


def alpha_rows():
    rows = []
    for seed in range(3):
        for alpha, shift in ((0.1, 5 + seed), (0.25, 0)):
            for kind in ("lifetime", "common_window"):
                # Values from the wrong run kind are far off, so reading them would show.
                fnd = 100 + shift if kind == "lifetime" else 9000 * (1 + shift)
                other = 0.5 - shift / 100 if kind == "common_window" else 7 * shift
                rows.append(dict(seed=seed, alpha=alpha, run_kind=kind, fnd_s=fnd, pdr=other,
                                 delay_mean_s=other, e_per_pkt_j=other))
    return pd.DataFrame(rows)


def test_alpha_comparison_reads_each_criterion_from_its_window():
    table = alpha_table(alpha_rows(), range(3)).set_index("criterion")
    assert table.mean_diff.to_dict() == pytest.approx(
        dict(fnd_s=6, pdr=-0.06, delay_mean_s=-0.06, e_per_pkt_j=-0.06))
    assert table.loc["fnd_s", "mean_alpha_0_1"] == 106 and table.loc["fnd_s", "mean_alpha_0_25"] == 100
    with pytest.raises(ValueError, match="Incomplete"):
        alpha_table(alpha_rows().iloc[1:], range(3))


def test_verdict_needs_a_small_adjusted_p():
    assert verdict(pd.Series(dict(p_holm=0.01, mean_diff=2))) == "cao hơn"
    assert verdict(pd.Series(dict(p_holm=0.01, mean_diff=-2))) == "thấp hơn"
    assert verdict(pd.Series(dict(p_holm=0.05, mean_diff=2))) == "chưa đủ bằng chứng"
    assert verdict(pd.Series(dict(p_holm=np.nan, mean_diff=2))) == "chưa đủ bằng chứng"


def test_wilcoxon_replaces_only_skewed_tests():
    table = pd.DataFrame(dict(p_raw=[0.01, 0.001], p_holm=[0.01, 0.002], wilcoxon_sensitivity_p=[0.2, None],
                              wilcoxon_p=[0.2, 0.3]))
    assert switched_verdicts(table).p_switched.to_dict() == {0: 0.2}
    assert switched_verdicts(table, every=True).p_switched.to_dict() == {0: 0.4, 1: 0.4}


def test_stored_p_values_ignore_platform_roundoff():
    # Linux and Windows results for the same contrasts.
    linux = pd.DataFrame(dict(p_raw=[7.144946775412223e-17, 0.005428720759837568], wilcoxon_sensitivity_p=[None, None],
                              p_holm=[1.4289893550824445e-15, 0.04885848683853811], mean_diff=[0.1 + 0.2, 1.0]))
    windows = linux.assign(p_raw=[7.144946775412224e-17, 0.005428720759837567],
                           p_holm=[1.4289893550824447e-15, 0.0488584868385381])
    assert not linux.equals(windows)
    pd.testing.assert_frame_equal(rounded_p(linux), rounded_p(windows), check_exact=True)
    assert rounded_p(linux).mean_diff.equals(linux.mean_diff)


def test_published_lifetimes_and_topology_are_enforced(published):
    gear = published[(published.family == "main") & (published.run_kind == "lifetime")
                     & (published.protocol == "gear_lite") & (published.scenario == "nodes50")]
    rows = gear.assign(theta=0.2, fnd_numerator=gear.fnd_numerator.astype(int),
                       fnd_denominator=gear.fnd_denominator.astype(int)).to_dict("records")
    assert check_published(rows, published) == 30
    with pytest.raises(ValueError, match="FND differs"):
        check_published([rows[0] | dict(fnd_numerator=rows[0]["fnd_numerator"] + 1)], published)
    with pytest.raises(ValueError, match="Topology differs"):
        check_published([rows[0] | dict(topology="other", theta=0.0)], published)
    with pytest.raises(ValueError, match="No run"):
        check_published([rows[0] | dict(theta=0.0)], published)


def test_earlier_gap_uses_the_sweep_lifetimes(published):
    gap = earlier_alpha_gap(published)
    # 1159.0 s and 1127.3 s are the published sweep means.
    assert gap["n"] == 30
    assert gap["mean_diff"] == pytest.approx(1159.0 - 1127.3, abs=0.1)


def test_join_lists_parts():
    assert [join(list(parts)) for parts in ("A", "AB", "ABC")] == ["A", "A và B", "A, B và C"]


def report(path, *, contrast_p=0.001, lifetimes=LIFETIMES, **alpha_changes):
    """Write a small report; alpha_changes maps a criterion to its (difference, adjusted p)."""
    ablation, mte = synthetic(lifetimes)
    means, contrasts = ablation_tables(ablation, mte, ["default"], range(3))
    contrasts["p_holm"] = contrast_p
    alpha = alpha_table(alpha_rows(), range(3)).set_index("criterion", drop=False)
    alpha["p_holm"] = 1.0
    for criterion, (difference, p) in alpha_changes.items():
        alpha.loc[criterion, ["mean_diff", "p_holm"]] = difference, p
    write_report(path, means, contrasts, alpha, dict(mean_diff=31.7, ci_low=12.9, ci_high=50.5), range(3), range(3))
    return path.read_text(encoding="utf-8")


def test_alpha_conclusion_follows_the_verdicts(tmp_path):
    path = tmp_path / "README.md"
    better = report(path, fnd_s=(40, 0.001), delay_mean_s=(0.024, 0.001), pdr=(-0.05, 0.001))
    assert "Đổi lại, khi dùng α = 0,1 thì PDR giảm 5,00 điểm phần trăm và độ trễ tăng 24,0 ms" in better
    assert "Mức α của so sánh chính vẫn là 0,25" in better
    unclear = report(path, delay_mean_s=(0.024, 0.001))
    assert "chưa đủ để nói α = 0,1 cho FND khác 0,25. Khi dùng α = 0,1 thì độ trễ tăng" in unclear
    # Improvements are not costs.
    improved = report(path, fnd_s=(40, 0.001), delay_mean_s=(-0.024, 0.001), pdr=(0.05, 0.001))
    assert "Đổi lại" not in improved and "dùng α = 0,1 thì" not in improved


def test_mte_remark_appears_only_without_evidence_and_with_one_direction(tmp_path):
    path, remark = tmp_path / "README.md", "chưa thể kết luận hai giao thức như nhau hay khác nhau"
    assert remark in report(path, contrast_p=1.0)
    assert remark not in report(path, contrast_p=0.001)
    assert remark not in report(path, contrast_p=1.0, lifetimes=LIFETIMES | {MTE: [5, 6, 7]})


@pytest.fixture(scope="module")
def stored():
    return [pd.read_csv(OUTPUT / name, float_precision="round_trip").to_dict("records")
            for name in ("ablation.csv", "alpha_runs.csv")]


def test_published_tables_match_the_stored_runs(stored, published, tmp_path):
    publish(*stored, published, tmp_path, SEEDS, ALPHA_SEEDS)
    text = (tmp_path / "README.md").read_text(encoding="utf-8")
    # The committed report and tables must come from the current code.
    for name in ("README.md", "ablation_summary.csv", "ablation_contrasts.csv", "alpha_comparison.csv"):
        assert (tmp_path / name).read_bytes() == (OUTPUT / name).read_bytes(), name
    # Values recomputed independently from the raw runs.
    for line in (
        "| 200 node | 315,9 (290,2 đến 341,7) | 969,9 (898,3 đến 1.041,5) | 955,4 (886,2 đến 1.024,5) | "
        "971,4 (898,7 đến 1.044,1) |",
        "| Mặc định | Bật cả hai so với chỉ bật pin trong chi phí | +36,3 | 11,6 đến 60,9 | 0,049 | cao hơn | 20/2/8 |",
        "| Mặc định | −706,0 | −62,6 |", "| Sink ngoài | −107,0 | −45,5 |",
        "| PDR (%) | 99,82 | 99,80 | +0,01 | −0,01 đến 0,03 | 0,218 | chưa đủ bằng chứng |",
    ):
        assert line in text
    assert "độ trễ tăng 24,1 ms (16,1%) và năng lượng mỗi gói tin tăng 0,193 mJ (14,9%)" in text
    assert "Mỗi tổ hợp chạy trên seed 100-129" in text and "phép so này dùng seed 200-229" in text
    assert "p Holm từ 0,027 thành 0,062" in text
    fnd = pd.read_csv(tmp_path / "alpha_comparison.csv").iloc[0]
    assert fnd.p_holm == pytest.approx(2 * fnd.p_raw)


def test_publish_rejects_altered_inputs(stored, published, tmp_path, monkeypatch):
    ablation, alpha = deepcopy(stored)
    full = next(row for row in ablation if (row["alpha"], row["theta"]) == FULL)
    full["fnd_numerator"] += 1
    with pytest.raises(ValueError, match="FND differs"):
        publish(ablation, alpha, published, tmp_path / "out", SEEDS, ALPHA_SEEDS)
    # Sprint 7 has no theta = 0 runs, so only the digest can notice this change.
    changed = pd.read_csv(DEFAULT_ABLATION)
    changed.loc[changed.theta == 0, "fnd_s"] *= 2
    changed.to_csv(tmp_path / "ablation.csv", index=False)
    monkeypatch.setattr(gear_checks, "DEFAULT_ABLATION", tmp_path / "ablation.csv")
    with pytest.raises(ValueError, match="verified default-scenario"):
        publish(stored[0], alpha, published, tmp_path / "out", SEEDS, ALPHA_SEEDS)
    assert not (tmp_path / "out").exists()


def test_default_ablation_is_also_checked_against_sprint7(published):
    altered = published.copy()
    rows = (altered.scenario == "default") & (altered.protocol == "gear_lite") & (altered.run_kind == "lifetime")
    altered.loc[rows, "fnd_s"] += 1
    with pytest.raises(ValueError, match="disagrees"):
        read_default_ablation(DEFAULT_ABLATION, altered)


def test_trial_uses_one_seed_and_publishes_nothing(stored, tmp_path, monkeypatch, capsys):
    planned = []

    def fake_run(jobs, base, cache, workers):
        planned.extend(jobs)
        return [row for row in stored[0] if row["seed"] == 100], []

    monkeypatch.setattr(gear_checks, "run_all", fake_run)
    monkeypatch.setattr("sys.argv", ["gear_checks", "--trial", "--output-dir", str(tmp_path / "out")])
    main()
    assert {(job.paired, job.seed) for job in planned} == {(False, 100), (True, 200)}
    assert "3 lifetimes match Sprint 7" in capsys.readouterr().out
    assert not (tmp_path / "out").exists()
