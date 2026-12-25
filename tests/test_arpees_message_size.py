import json
from pathlib import Path

import pandas as pd
import pytest

from src import extended
from src.arpees_message_size import _measure, code_identity, compare, load_reference, message_config, publish, report
from src.config import load_config
from src.extended import setting_configs
from src.sprint7_batch import file_hash

CONFIGS = Path(__file__).resolve().parents[1] / "configs"
SEEDS = (100, 101, 102)


@pytest.fixture
def small():
    return dict(load_config(CONFIGS / "extended.yaml"), n_nodes=15, area=[60, 60], sink=[30, 30], e0_joule=0.004)


def runs(values, topology="a"):
    return [dict(seed=seed, fnd_s=value, pdr=0.9, e_ctrl_j=1.0, e_per_pkt_j=0.001, topology=f"{topology}{seed}")
            for seed, value in enumerate(values)]


def inputs(gear, large):
    reference = pd.DataFrame([dict(row, protocol=name) for name, values in (("gear_lite", gear), ("arpees", large))
                              for row in runs(values)])
    pairs = pd.DataFrame([
        dict(scenario="default", criterion="fnd_s", first="gear_lite", second="arpees", p_raw=0.5, p_holm=0.5),
        dict(scenario="default", criterion="pdr", first="gear_lite", second="arpees", p_raw=0.01, p_holm=0.02)])
    return reference, pairs


def test_only_the_two_message_sizes_change(small):
    before, after = setting_configs(small, "default")["arpees"], message_config(small, 64)
    settings = after.pop("arpees")
    assert settings == {**before.pop("arpees"), "request_bits": 64, "reply_bits": 64}
    assert after == before


def test_differences_are_paired_and_replace_one_test_in_the_family():
    result = compare(runs([130, 141, 149, 162]), *inputs([110, 120, 130, 140], [100, 111, 119, 131]))
    assert result["gear_small"]["mean_diff"] == pytest.approx(-20.5) and result["gear_small"]["higher"] == 0
    assert result["gear_large"]["mean_diff"] == pytest.approx(9.75) and result["gear_large"]["higher"] == 4
    assert result["small_large"]["mean_diff"] == pytest.approx(30.25)
    assert result["family"] == 2 and result["p_holm_large"] == 0.5
    assert result["p_holm"] == pytest.approx(2 * result["gear_small"]["p_raw"])
    assert "đổi chiều khi" in report(result, range(4))


def test_report_says_when_the_order_stays():
    result = compare(runs([104, 115, 124, 133]), *inputs([110, 120, 130, 140], [100, 111, 119, 131]))
    text = report(result, range(4))
    assert "không đổi khi" in text and "đổi chiều" not in text


def test_different_networks_or_seeds_are_rejected():
    reference = inputs([110, 120, 130], [100, 111, 119])
    with pytest.raises(ValueError, match="Unpaired"):
        compare(runs([130, 140, 151], topology="b"), *reference)
    with pytest.raises(ValueError, match="Unpaired"):
        compare(runs([130, 140]), *reference)


def test_publish_needs_the_matching_five_protocol_results(small, tmp_path):
    folder, output, checkpoints = tmp_path / "extended", tmp_path / "out", tmp_path / ".checkpoints"
    identity = code_identity()
    rows, skipped, _ = extended.run_all(["default"], SEEDS, small, checkpoints, 2, identity["engine"])
    extended.publish(rows, skipped, small, SEEDS, folder, extended.code_identity())
    cfg = message_config(small, 64)
    rows = [_measure((cfg, seed, checkpoints, identity["engine"]["arpees"])) for seed in SEEDS]
    assert all((row["request_bits"], row["reply_bits"]) == (64, 64) for row in rows)

    with pytest.raises(RuntimeError, match="changed during the run"):
        publish(rows, small, SEEDS, folder, output, dict(identity, files={}))
    with pytest.raises(RuntimeError, match="different simulator code"):
        load_reference(folder, dict(identity["engine"], arpees="other"), small, SEEDS)
    retuned = dict(small, arpees={"relay_frames": 5})
    with pytest.raises(RuntimeError, match="different scenario or seeds"):
        publish(rows, retuned, SEEDS, folder, output, identity)
    with pytest.raises(RuntimeError, match="different scenario or seeds"):
        load_reference(folder, identity["engine"], small, SEEDS[:2])
    assert not output.exists()

    publish(rows, small, SEEDS, folder, output, identity)
    manifest = json.loads((output / "manifest.json").read_bytes())
    assert manifest["config"] == cfg and "src/arpees_message_size.py" in manifest["files"]
    assert set(manifest["tables"]) == {"README.md", "runs.csv"}
    assert all(file_hash(output / name) == value for name, value in manifest["tables"].items())
    assert list(pd.read_csv(output / "runs.csv").seed) == list(SEEDS)

    with (folder / "runs.csv").open("a", encoding="utf-8") as stream:
        stream.write("\n")
    with pytest.raises(RuntimeError, match="does not match its manifest"):
        load_reference(folder, identity["engine"], small, SEEDS)
