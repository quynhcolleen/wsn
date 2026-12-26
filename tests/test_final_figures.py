import pandas as pd
import pytest

from src.extended import PROTOCOLS as MEASURED
from src.final_figures import PROTOCOLS, gear_differences, place


def test_figures_show_every_measured_protocol_in_the_same_order():
    assert list(PROTOCOLS) == list(MEASURED)
    assert len({color for _, color, _ in PROTOCOLS.values()}) == len({m for *_, m in PROTOCOLS.values()}) == 5
    assert sum(place(j, .18) for j in range(5)) == pytest.approx(0)


def test_differences_are_always_gear_minus_the_other_protocol():
    def pair(first, second, mean):
        return dict(scenario="default", criterion="fnd_s", first=first, second=second, mean_diff=mean,
                    ci_low=mean - 5, ci_high=mean + 5)

    pairs = pd.DataFrame([pair("mte", "gear_lite", 30), pair("gear_lite", "arpees", 20)])
    assert gear_differences(pairs, "default", "mte") == (30, 5)
    assert gear_differences(pairs, "default", "arpees") == (-20, 5)
