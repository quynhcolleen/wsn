import errno
import json
from fractions import Fraction
from pathlib import Path

import pytest

from src import arpees_tuning
from src.arpees_tuning import FRAMES, PUBLISHED, code_identity, extended_text, publish, select, summarize, tune
from src.config import load_config
from src.sprint7_batch import file_hash

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


class SerialPool:
    def map(self, function, jobs, chunksize=1):
        return [function(job) for job in jobs]


@pytest.fixture
def small():
    return dict(load_config(CONFIGS / "base.yaml"), n_nodes=15, area=[60, 60], sink=[30, 30], e0_joule=0.004)


def level(frames, fnd, pdr):
    return dict(relay_frames=frames, fnd_mean_s=fnd, pdr_mean=pdr)


def test_pdr_threshold_comes_before_lifetime():
    best_pdr, inside, outside = level(1, 400, 0.99), level(5, 450, 0.981), level(10, 500, 0.979)
    assert select([best_pdr, inside, outside]) is inside


def test_ties_use_pdr_then_more_frames():
    low, high = level(30, 400, 0.98), level(5, 400, 0.985)
    assert select([low, high]) is high
    shorter, longer = level(5, 400, 0.98), level(30, 400, 0.98)
    assert select([shorter, longer]) is longer


def test_window_ends_at_the_earliest_death_and_supplies_the_pdr(monkeypatch):
    def measured(job):
        _, frames, seed, cutoff = job
        fnd = Fraction(frames + 100 * seed)
        return dict(relay_frames=frames, seed=seed, fnd_s=float(fnd) if cutoff is None else None,
                    run_kind="lifetime" if cutoff is None else "common_window", cutoff_s=float(cutoff or fnd),
                    pdr=0.5 if cutoff is None else 0.9, delay_mean_s=1, hops_mean=1, e_ctrl_j=1, e_per_pkt_j=1,
                    requests=1), fnd

    monkeypatch.setattr(arpees_tuning, "_measure", measured)
    rows = tune({}, (1, 2), SerialPool())

    for seed in (1, 2):
        assert {r["cutoff_s"] for r in rows if r["seed"] == seed and r["run_kind"] == "common_window"} == {
            min(FRAMES) + 100 * seed}
    table = summarize(rows)
    assert {row["pdr_mean"] for row in table} == {0.9}
    assert [row["fnd_mean_s"] for row in table] == [frames + 150 for frames in FRAMES]
    assert [row["relay_frames"] for row in table if row["selected"]] == [max(FRAMES)]


def test_published_level_is_always_compared():
    assert PUBLISHED == 30 and PUBLISHED in FRAMES


def test_scenario_file_only_changes_the_arpees_section(tmp_path):
    original = (CONFIGS / "extended.yaml").read_text(encoding="utf-8")
    path = tmp_path / "extended.yaml"
    path.write_text(extended_text(extended_text(original, 5), 10), encoding="utf-8")
    cfg, before = load_config(path), load_config(CONFIGS / "extended.yaml")
    assert cfg.pop("arpees") == {"relay_frames": 10}
    before.pop("arpees")
    assert cfg == before and cfg["aodv"] == {"route_timeout_s": 150, "refresh_on_use": True}


def test_publish_writes_the_tables_and_the_chosen_level(small, tmp_path):
    rows = tune(small, (0, 1), SerialPool())
    assert len(rows) == 2 * 2 * len(FRAMES)
    table = summarize(rows)
    config, output = tmp_path / "extended.yaml", tmp_path / "out"
    config.write_bytes((CONFIGS / "extended.yaml").read_bytes())

    with pytest.raises(RuntimeError, match="changed during the run"):
        publish(rows, table, (0, 1), output, config, dict(code_identity(), engine={}))
    assert not output.exists()
    publish(rows, table, (0, 1), output, config, code_identity())

    chosen, = (row["relay_frames"] for row in table if row["selected"])
    assert load_config(config)["arpees"] == {"relay_frames": chosen}
    manifest = json.loads((output / "manifest.json").read_bytes())
    assert manifest["config"]["sha256"] == file_hash(config)
    assert all(file_hash(output / name) == value for name, value in manifest["tables"].items())


def test_settings_after_the_arpees_section_are_not_lost(small, tmp_path):
    table = summarize(tune(small, (0,), SerialPool()))
    config = tmp_path / "extended.yaml"
    config.write_text((CONFIGS / "extended.yaml").read_text(encoding="utf-8") + "\nmodel:\n  overhearing: true\n",
                      encoding="utf-8")
    text = config.read_text(encoding="utf-8")
    rows = tune(small, (0,), SerialPool())
    with pytest.raises(RuntimeError, match="after the arpees section"):
        publish(rows, table, (0,), tmp_path / "out", config, code_identity())
    assert config.read_text(encoding="utf-8") == text


def test_tables_and_scenario_can_be_on_different_disks(small, tmp_path, monkeypatch):
    rows = tune(small, (0,), SerialPool())
    config, output = tmp_path / "configs" / "extended.yaml", tmp_path / "out"
    config.parent.mkdir()
    config.write_bytes((CONFIGS / "extended.yaml").read_bytes())
    move = Path.replace

    def replace(source, target):
        if source.is_relative_to(output) != Path(target).is_relative_to(output):
            raise OSError(errno.EXDEV, "Invalid cross-device link")
        return move(source, target)

    monkeypatch.setattr(Path, "replace", replace)

    publish(rows, summarize(rows), (0,), output, config, code_identity())

    assert load_config(config)["arpees"] and (output / "manifest.json").exists()
    assert [path.name for path in config.parent.iterdir()] == ["extended.yaml"]
