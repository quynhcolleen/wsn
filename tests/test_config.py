import csv
import json
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from src.config import load_config
from src.radio import e_tx


ROOT = Path(__file__).resolve().parents[1]
BASE_CONFIG = ROOT / "configs" / "base.yaml"


@pytest.fixture
def scenario():
    return yaml.safe_load(BASE_CONFIG.read_text(encoding="utf-8"))


def test_base_scenario():
    config = load_config(BASE_CONFIG)
    assert config["seed_list"] == [0, 1, 2]
    assert config["protocol"] == "gear_lite"
    assert config["packet_bits"] == 4000
    assert config["radio"] == {"e_elec": 5e-8, "eps_fs": 1e-11, "eps_mp": 1.3e-15}


@pytest.mark.parametrize("key", ["packet_bits", "radio.eps_fs", "gear_lite.hello_bits"])
def test_missing_key_names_file_and_field(tmp_path, scenario, key):
    section, _, field = key.rpartition(".")
    del (scenario[section] if section else scenario)[field]
    path = tmp_path / "missing.yaml"
    path.write_text(yaml.safe_dump(scenario), encoding="utf-8")
    with pytest.raises(ValueError) as error:
        load_config(path)
    assert str(path) in str(error.value)
    assert key in str(error.value)


@pytest.mark.parametrize("value", ["50e-9", True, 0, -1, float("nan"), float("inf")])
def test_invalid_radio_coefficient(tmp_path, scenario, value):
    scenario["radio"]["e_elec"] = value
    path = tmp_path / "invalid.yaml"
    path.write_text(yaml.safe_dump(scenario), encoding="utf-8")
    with pytest.raises(ValueError) as error:
        load_config(path)
    assert str(path) in str(error.value)
    assert "radio.e_elec" in str(error.value)


def test_baseline_can_use_custom_radio_without_gear_settings(tmp_path, scenario):
    scenario["protocol"] = "shortest_hop"
    del scenario["gear_lite"]
    scenario["radio"]["e_elec"] = 1e-7
    path = tmp_path / "baseline.yaml"
    path.write_text(yaml.safe_dump(scenario), encoding="utf-8")
    config = load_config(path)
    assert e_tx(config["packet_bits"], 30, **config["radio"]) == pytest.approx(436e-6)


def _run_with_protocol(tmp_path, scenario, protocol):
    config_path = tmp_path / "scenario.yaml"
    config = dict(scenario, n_nodes=1, area=[1, 1], sink=[0, 0], e0_joule=0.0001)
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    output = tmp_path / "result.csv"
    result = subprocess.run(
        [sys.executable, "-m", "src.run", "--config", str(config_path),
         "--protocol", protocol, "--seed", "7", "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, timeout=15,
    )
    return result, config_path, output


@pytest.mark.parametrize(("key", "value"), [("rreq_bits", 192.9), ("rrep_bits", True)])
def test_aodv_override_names_invalid_control_size_and_file(tmp_path, scenario, key, value):
    scenario["aodv"] = {key: value}
    result, config_path, output = _run_with_protocol(tmp_path, scenario, "aodv")
    assert result.returncode == 2
    assert f"aodv.{key}" in result.stderr
    assert str(config_path) in result.stderr
    assert not output.exists()


def test_aodv_refresh_must_be_boolean(tmp_path, scenario):
    scenario.update(protocol="aodv", aodv={"refresh_on_use": 1})
    path = tmp_path / "scenario.yaml"
    path.write_text(yaml.safe_dump(scenario), encoding="utf-8")
    with pytest.raises(ValueError, match="scenario.yaml: aodv.refresh_on_use"):
        load_config(path)


@pytest.mark.parametrize(
    ("field", "alpha"),
    [
        pytest.param("gear_lite", None, id="missing-section"),
        pytest.param("gear_lite.alpha", 2.0, id="above-one"),
        pytest.param("gear_lite.alpha", -0.01, id="below-zero"),
        pytest.param("gear_lite.alpha", float("nan"), id="nan"),
        pytest.param("gear_lite.alpha", "0.5", id="string"),
    ],
)
def test_gear_override_rejects_invalid_config(tmp_path, scenario, field, alpha):
    scenario["protocol"] = "shortest_hop"
    if field == "gear_lite":
        del scenario["gear_lite"]
    else:
        scenario["gear_lite"]["alpha"] = alpha

    result, config_path, output = _run_with_protocol(tmp_path, scenario, "gear_lite")

    assert result.returncode == 2, result.stderr
    assert str(config_path) in result.stderr
    assert field in result.stderr
    assert not output.exists()


@pytest.mark.parametrize("alpha", [0, 0.35, 1])
def test_gear_override_exports_validated_alpha(tmp_path, scenario, alpha):
    scenario["protocol"] = "shortest_hop"
    scenario["gear_lite"]["alpha"] = alpha

    result, _, output = _run_with_protocol(tmp_path, scenario, "gear_lite")

    assert result.returncode == 0, result.stderr
    row, = csv.DictReader(output.read_text(encoding="utf-8").splitlines())
    recorded = json.loads(row["config_json"])
    assert row["protocol"] == recorded["protocol"] == "gear_lite"
    assert float(row["alpha"]) == recorded["gear_lite"]["alpha"] == alpha


def test_baseline_override_does_not_require_gear_settings(tmp_path, scenario):
    del scenario["gear_lite"]

    result, _, output = _run_with_protocol(tmp_path, scenario, "shortest_hop")

    assert result.returncode == 0, result.stderr
    row, = csv.DictReader(output.read_text(encoding="utf-8").splitlines())
    assert row["protocol"] == "shortest_hop"
    assert row["alpha"] == ""
