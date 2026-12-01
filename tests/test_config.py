from pathlib import Path

import pytest
import yaml

from src.config import load_config
from src.radio import e_tx


BASE_CONFIG = Path(__file__).resolve().parents[1] / "configs" / "base.yaml"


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
