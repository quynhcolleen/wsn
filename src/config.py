from math import isfinite
from pathlib import Path

import yaml


SCENARIO_FIELDS = (
    "seed_list", "n_nodes", "area", "sink", "radius_m", "e0_joule",
    "packet_bits", "bitrate_bps", "send_interval_s", "ttl", "radio", "protocol",
)
RADIO_FIELDS = ("e_elec", "eps_fs", "eps_mp")
GEAR_FIELDS = ("alpha", "energy_threshold", "penalty", "hello_every_rounds", "hello_bits")

MODEL_DEFAULTS = {
    "staggered_sources": False, "loss_rate": 0.0, "overhearing": False,
    "idle_power_w": 0.0, "topology_updates": False,
}


def _require_fields(mapping, keys, path, section=""):
    if not isinstance(mapping, dict):
        raise ValueError(f"{path}: expected a mapping for {section or 'the scenario'}")
    for key in keys:
        if key not in mapping:
            name = f"{section}.{key}" if section else key
            raise ValueError(f"{path}: missing required field {name}")


def _is_number(value):
    return type(value) in (int, float) and isfinite(value)


def aodv_control_bits(field: str, value, *, path: str | Path | None = None) -> int:
    # Older YAML scenarios also store integral bit counts as decimal strings.
    if isinstance(value, str) and value.strip().isdecimal():
        value = int(value)
    if type(value) is not int or value <= 0:
        prefix = f"{path}: " if path is not None else ""
        raise ValueError(f"{prefix}aodv.{field} must be a positive integer")
    return value


def aodv_refresh(value, *, path: str | Path | None = None) -> bool:
    if type(value) is not bool:
        prefix = f"{path}: " if path is not None else ""
        raise ValueError(f"{prefix}aodv.refresh_on_use must be true or false")
    return value


def model_settings(config: dict, *, path: str | Path = "configuration") -> dict:
    settings = config.get("model", {})
    _require_fields(settings, (), path, "model")
    unknown = sorted(set(settings) - set(MODEL_DEFAULTS))
    if unknown:
        raise ValueError(f"{path}: unknown field model.{unknown[0]}")
    for key, value in settings.items():
        if type(MODEL_DEFAULTS[key]) is bool:
            if type(value) is not bool:
                raise ValueError(f"{path}: model.{key} must be true or false")
        elif not _is_number(value) or value < 0:
            raise ValueError(f"{path}: model.{key} must be finite and nonnegative")
    if settings.get("loss_rate", 0) >= 1:
        raise ValueError(f"{path}: model.loss_rate must be below 1")
    return {**MODEL_DEFAULTS, **settings}


def load_config(path: str | Path, *, protocol_override: str | None = None) -> dict:
    """Load the scenario and validate the settings for the selected protocol."""
    path = Path(path)
    with path.open(encoding="utf-8") as stream:
        config = yaml.safe_load(stream)
    return validate_config(config, path, protocol_override=protocol_override)


def validate_config(config: dict, path: str | Path, *, protocol_override: str | None = None) -> dict:
    """Validate a scenario from YAML or an experiment's effective settings."""
    _require_fields(config, SCENARIO_FIELDS, path)
    if not _is_number(config["e0_joule"]) or config["e0_joule"] <= 0:
        raise ValueError(f"{path}: e0_joule must be a finite, positive number")
    for key in ("packet_bits", "ttl"):
        if type(config[key]) is not int or config[key] <= 0:
            raise ValueError(f"{path}: {key} must be a positive integer")

    radio = config["radio"]
    _require_fields(radio, RADIO_FIELDS, path, "radio")
    for key in RADIO_FIELDS:
        if not _is_number(radio[key]) or radio[key] <= 0:
            raise ValueError(f"{path}: radio.{key} must be a finite, positive number")

    if "model" in config:
        model_settings(config, path=path)
    if protocol_override is not None:
        config["protocol"] = protocol_override
    if config["protocol"] == "aodv" and "aodv" in config:
        settings = config["aodv"]
        _require_fields(settings, (), path, "aodv")
        for key in ("rreq_bits", "rrep_bits"):
            if key in settings:
                aodv_control_bits(key, settings[key], path=path)
        if "refresh_on_use" in settings:
            aodv_refresh(settings["refresh_on_use"], path=path)
    if config["protocol"] == "gear_lite":
        _require_fields(config, ("gear_lite",), path)
        gear = config["gear_lite"]
        _require_fields(gear, GEAR_FIELDS, path, "gear_lite")
        for key in ("alpha", "energy_threshold"):
            if not _is_number(gear[key]) or not 0 <= gear[key] <= 1:
                raise ValueError(f"{path}: gear_lite.{key} must be a fraction from 0 to 1")
        if not _is_number(gear["penalty"]) or gear["penalty"] < 0:
            raise ValueError(f"{path}: gear_lite.penalty must be finite and nonnegative")
        for key in ("hello_every_rounds", "hello_bits"):
            if type(gear[key]) is not int or gear[key] <= 0:
                raise ValueError(f"{path}: gear_lite.{key} must be a positive integer")
    return config
