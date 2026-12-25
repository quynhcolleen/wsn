import json

import numpy as np
import pandas as pd
import pytest

from src.extended_analysis import (
    CRITERIA, SOURCE, analyze, criteria_table, loss_table, method_dependent, number, paired_test, pairwise,
    pdr_gaps, route_expiry, settled_pdr, write_report,
)
from src.run import SUPPORTED_PROTOCOLS
from src.sprint7_analysis import holm, read_measurements
from src.sprint7_batch import SCENARIOS


@pytest.fixture(scope="module")
def published():
    manifest, frame, _ = read_measurements(SOURCE)
    return frame, list(SCENARIOS), manifest["seeds"]


@pytest.fixture(scope="module")
def pairs(published):
    return pairwise(*published)


def small_frame(values):
    """Build lifetime and window rows for one scenario from {protocol: [per seed]}."""
    rows = []
    for protocol, samples in values.items():
        for seed, value in enumerate(samples):
            for kind in ("lifetime", "common_window"):
                # Offset the values that must not be read from this run kind.
                fnd = value if kind == "lifetime" else 500 - value
                other = value if kind == "common_window" else 500 - value
                rows.append(dict(
                    family="main", scenario="default", run_kind=kind, protocol=protocol, seed=seed,
                    fnd_numerator=str(fnd), fnd_denominator="1", pdr=other / 1000,
                    delay_mean_s=other / 1000, e_per_pkt_j=other / 1e6, cutoff_s=10.0, generated=10,
                    delivered=7, pending=1, drops_hole=0, drops_ttl=0, drops_dead=0, drops_no_route=2))
    return pd.DataFrame(rows)


@pytest.fixture
def ordered():
    return small_frame(dict(shortest_hop=[10, 12, 11], mte=[20, 23, 21],
                            aodv=[30, 34, 31], gear_lite=[40, 45, 41]))


def test_better_protocol_respects_the_direction_of_each_criterion(ordered):
    result = pairwise(ordered, ["default"], range(3)).set_index(["criterion", "first", "second"])
    assert len(result) == len(CRITERIA) * 6
    key = ("shortest_hop", "gear_lite")
    assert result.loc[("fnd_s", *key), "mean_diff"] == pytest.approx(31)
    assert result.loc[("fnd_s", *key), "better"] == "gear_lite"
    assert result.loc[("pdr", *key), "better"] == "gear_lite"
    assert result.loc[("delay_mean_s", *key), "better"] == "shortest_hop"
    assert result.loc[("e_per_pkt_j", *key), "better"] == "shortest_hop"


def test_tied_protocols_have_no_winner(tmp_path):
    tied = small_frame({name: [10, 12, 11] for name in SUPPORTED_PROTOCOLS})
    result = pairwise(tied, ["default"], range(3))
    assert (result.better == "").all() and (result.p_holm == 1).all()
    assert (result.ties == 3).all()
    path = tmp_path / "README.md"
    write_report(path, result, criteria_table(tied, ["default"], range(3)), loss_table(tied, ["default"]),
                 result[result.criterion == "pdr"], range(3), {})
    assert path.read_text(encoding="utf-8").count("| Mặc định | = | = | = | = | = | = |") == 4
    assert (criteria_table(tied, ["default"], range(3))["rank"] == 1).all()


def test_ranks_and_missing_seed(ordered):
    table = criteria_table(ordered, ["default"], range(3)).set_index(["criterion", "protocol"])["rank"]
    assert table["fnd_s", "gear_lite"] == table["delay_mean_s", "shortest_hop"] == 1
    assert table["fnd_s", "shortest_hop"] == table["delay_mean_s", "gear_lite"] == 4
    with pytest.raises(ValueError, match="Incomplete"):
        pairwise(ordered, ["default"], range(4))


def test_losses_separate_pending_from_drop_reasons(ordered):
    row = loss_table(ordered, ["default"]).iloc[0]
    assert row.pending_pct == pytest.approx(10)
    assert row.dropped_pct == row.no_route_pct == pytest.approx(20)
    assert row.dead_pct == row.hole_pct == row.ttl_pct == 0
    with pytest.raises(ValueError, match="add up"):
        loss_table(ordered.assign(pending=2), ["default"])


def test_paired_test_handles_degenerate_differences():
    assert paired_test(np.array([1.0]))["p_raw"] is None
    assert paired_test(np.zeros(4))["method"] == "all tied"
    assert paired_test(np.full(4, 2.0))["p_raw"] == pytest.approx(0.125)


def test_gear_lifetime_contrasts_match_the_published_table(pairs):
    expected = pd.read_csv(SOURCE / "paired_fnd.csv").set_index(["scenario", "baseline"]).sort_index()
    actual = pairs[(pairs.criterion == "fnd_s") & (pairs.second == "gear_lite")]
    actual = actual.set_index(["scenario", "first"]).sort_index()
    assert list(actual.index) == list(expected.index) and len(actual) == 21
    for mine, theirs in (("mean_diff", "mean_diff_s"), ("ci_low", "ci_low"), ("ci_high", "ci_high"),
                         ("median_diff", "median_diff_s"), ("p_raw", "p_raw"),
                         ("wilcoxon_sensitivity_p", "wilcoxon_sensitivity_p"),
                         ("second_higher", "wins"), ("ties", "ties"), ("second_lower", "losses")):
        np.testing.assert_allclose(actual[mine], expected[theirs], rtol=1e-12, err_msg=mine)


def test_holm_family_covers_all_168_comparisons(pairs):
    assert len(pairs) == 168
    np.testing.assert_array_equal(pairs.p_holm, holm(pairs.p_raw))
    assert ((pairs.better != "") == (pairs.p_holm < 0.05)).all()
    assert ((pairs.p_raw < 0.05) & (pairs.better == "")).any()


def test_criteria_and_losses_match_the_published_summary(published):
    summary = pd.read_csv(SOURCE / "summary.csv")
    main = summary[summary.family == "main"].set_index(["scenario", "configuration", "run_kind", "metric"])
    kinds = dict(fnd_s="lifetime", pdr="common_window", delay_mean_s="common_window", e_per_pkt_j="common_window")
    for row in criteria_table(*published).itertuples():
        assert row.run_kind == kinds[row.criterion]
        expected = main.loc[(row.scenario, row.protocol, kinds[row.criterion], row.criterion)]
        assert (row.mean, row.ci_low, row.ci_high) == pytest.approx(
            (expected["mean"], expected.ci_low, expected.ci_high), rel=1e-9)
    for row in loss_table(*published[:2]).itertuples():
        for mine, metric in (("pending_pct", "pending_pct"), ("dropped_pct", "drops_pct")):
            expected = main.loc[(row.scenario, row.protocol, "common_window", metric), "mean"]
            assert getattr(row, mine) == pytest.approx(expected, rel=1e-9, abs=1e-12)


def test_analysis_leaves_the_source_untouched_and_is_deterministic(tmp_path):
    before = {path.name: path.read_bytes() for path in SOURCE.iterdir() if path.is_file()}
    analyze(SOURCE, tmp_path / "a")
    analyze(SOURCE, tmp_path / "b")
    assert before == {path.name: path.read_bytes() for path in SOURCE.iterdir() if path.is_file()}
    names = {"pairwise.csv", "pdr_settled.csv", "criteria.csv", "losses.csv", "README.md", "manifest.json"}
    assert {path.name for path in (tmp_path / "a").iterdir()} == names
    for name in names:
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()
    assert set(json.loads((tmp_path / "a/manifest.json").read_bytes())["tables"]) == names - {"manifest.json"}


def test_missing_routes_appear_only_after_the_route_timeout(published):
    assert route_expiry(published[0]) == dict(
        timeout_s=300.0, runs=210, affected=108, short_runs=100, affected_before_timeout=0)


@pytest.mark.parametrize(("value", "decimals", "signed", "expected"), [
    (1127.264, 1, False, "1.127,3"), (-0.546, 2, True, "−0,55"),
    (0.21, 2, True, "+0,21"), (-0.0001, 2, True, "0,00"),
])
def test_numbers_use_vietnamese_separators(value, decimals, signed, expected):
    assert number(value, decimals, signed=signed) == expected


def test_pdr_gap_is_split_between_pending_packets_and_drops(published):
    gaps = pdr_gaps(loss_table(*published[:2])).set_index("scenario")
    np.testing.assert_allclose(gaps.gap, gaps.pending + gaps.dropped)
    outside, slow = gaps.loc["outside"], gaps.loc["slow"]
    assert (outside.best, outside.worst) == ("aodv", "gear_lite")
    assert (outside.gap, outside.pending) == pytest.approx((1.122, 1.104), abs=5e-4)
    assert (slow.worst, slow.dropped) == ("aodv", pytest.approx(0.542, abs=5e-4))


def test_ignoring_pending_packets_removes_most_pdr_differences(published, pairs):
    settled = settled_pdr(*published)
    assert len(settled) == 42
    assert (pairs[pairs.criterion == "pdr"].better != "").sum() == 30
    assert (settled.better != "").sum() == 12
    assert (settled[(settled["first"] == "mte") & (settled.second == "gear_lite")].better == "").all()


def test_four_verdicts_depend_on_the_test_for_skewed_pairs(pairs):
    assert pairs.wilcoxon_sensitivity_p.notna().sum() == 43
    changed = method_dependent(pairs)
    assert set(zip(changed.scenario, changed.criterion, changed["first"], changed.second)) == {
        ("default", "pdr", "shortest_hop", "aodv"), ("outside", "pdr", "shortest_hop", "mte"),
        ("outside", "pdr", "mte", "aodv"), ("battery2", "delay_mean_s", "aodv", "gear_lite")}


def test_report_labels_scales_and_highlights_the_right_cells(ordered, tmp_path):
    scenarios, seeds = ["default"], range(3)
    path = tmp_path / "README.md"
    write_report(path, pairwise(ordered, scenarios, seeds), criteria_table(ordered, scenarios, seeds),
                 loss_table(ordered, scenarios), settled_pdr(ordered, scenarios, seeds), seeds, {})
    text = path.read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line.startswith("| Mặc định |")]
    means = [[cell.split(" (")[0].strip() for cell in row.split("|")[2:-1]] for row in rows[:4]]
    assert means == [["11,0", "21,3", "31,7", "**42,0**"], ["1,10", "2,13", "3,17", "**4,20**"],
                     ["**11,0**", "21,3", "31,7", "42,0"], ["**0,011**", "0,021", "0,032", "0,042"]]
    winners = [[cell.strip() for cell in row.split("|")[2:-1]] for row in rows[4:8]]
    assert winners[0] == winners[1] == ["MTE", "AODV", "GEAR", "AODV", "GEAR", "GEAR"]
    assert winners[2] == winners[3] == ["Shortest-hop"] * 3 + ["MTE"] * 2 + ["AODV"]
    assert rows[8] == "| Mặc định | Shortest-hop | 10,000 | 20,000 | 20,000 | 0,000 | 0,000 | 0,000 |"
    assert "chưa thể kết luận" in text and "ủng hộ một phần" not in text


def test_failed_report_leaves_previous_output_unchanged(tmp_path, monkeypatch):
    analyze(SOURCE, tmp_path)
    (tmp_path / "criteria.csv").write_text("previous")
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}

    def fail(*args):
        raise RuntimeError("report failed")

    monkeypatch.setattr("src.extended_analysis.write_report", fail)
    with pytest.raises(RuntimeError, match="report failed"):
        analyze(SOURCE, tmp_path)
    assert before == {path.name: path.read_bytes() for path in tmp_path.iterdir()}
