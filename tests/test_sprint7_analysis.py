import numpy as np
import pandas as pd
import pytest

from src.sprint6 import BASELINES
from src.sprint7_analysis import alpha_selection, holm, interval, paired_contrasts, spatial_summary


def test_mean_interval_and_missing_values():
    n, mean, low, high = interval([1, 2, 3, None])
    assert n == 3 and mean == 2
    assert (low, high) == pytest.approx((-0.4841377117, 4.4841377117))
    assert interval([None]) == (0, None, None, None)
    assert interval([2.0]) == (1, 2, None, None)
    np.testing.assert_allclose(holm([.03, .001, .02]), [.04, .003, .04])


def lifetime_data():
    rows = []
    for seed in range(4):
        for protocol, seconds in [
            ("gear_lite", 10), ("shortest_hop", 10), ("mte", 8), ("aodv", 6+seed)
        ]:
            rows.append(dict(seed=seed, protocol=protocol, family="main", scenario="default",
                             run_kind="lifetime", fnd_numerator=seconds, fnd_denominator=1))
    return pd.DataFrame(rows)


def test_pairs_use_seed_identity_and_handle_ties_and_constant_effects():
    frame = lifetime_data().sample(frac=1, random_state=1)
    table = paired_contrasts(frame, range(4)).set_index("baseline")
    assert table.loc["shortest_hop", "ties"] == 4 and table.loc["shortest_hop", "p_raw"] == 1
    assert table.loc["shortest_hop", "best_baseline"]
    assert table.loc["mte", "mean_diff_s"] == 2
    assert table.loc["mte", "p_raw"] == pytest.approx(0.125)
    assert table.loc["aodv", "mean_diff_s"] == 2.5
    assert table.loc["aodv", "p_raw"] == pytest.approx(0.0304663)
    with pytest.raises(ValueError, match="Incomplete paired"):
        paired_contrasts(frame.iloc[1:], range(4))


def test_alpha_eligibility_uses_pdr_then_lower_alpha_for_ties():
    rows = []
    def add(protocol, alpha, fnd, pdr):
        for seed in (100, 101):
            rows.append(dict(family="sweep", run_kind="common_window", protocol=protocol,
                             alpha=alpha, lifetime_fnd_s=fnd, pdr=pdr, delay_mean_s=.1, seed=seed))
    for baseline in BASELINES:
        add(baseline, None, 10, .99)
    for alpha, fnd, pdr in [(0, 40, .979), (.1, 30, .98), (.2, 30, .99), (.3, 30, .99)]:
        add("gear_lite", alpha, fnd, pdr)
    frame = pd.DataFrame(rows)
    result = alpha_selection(frame)
    assert result.loc[result.selected, "alpha"].tolist() == [.2]
    assert result.eligible.tolist() == [False, True, True, True]
    frame.loc[frame.protocol == "gear_lite", "pdr"] = 0
    assert not alpha_selection(frame).selected.any()


def test_spatial_ci_weights_each_contributing_seed_once():
    nodes = pd.DataFrame({"protocol": ["mte"]*4, "seed": [1, 1, 1, 2],
                          "x": [3]*4, "y": [4]*4, "residual_j": [0.5, 0.5, 0.5, 0.1]})
    cell = spatial_summary(nodes, [100, 100]).iloc[0]
    assert cell.n == 2 and cell.mean_j == pytest.approx(0.3)
    assert cell.half_width_j > 0
