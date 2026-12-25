import csv
import errno
from pathlib import Path

import pytest

from fractions import Fraction

from src import aodv_tuning
from src.aodv_tuning import (
    REFERENCE, SETTINGS, _follow_up, check_reference, extended_text, select, summarize, tune,
)
from src.config import load_config

BASE = Path(__file__).resolve().parents[1] / "configs" / "base.yaml"


class SerialPool:
    def map(self, function, jobs, chunksize=1):
        return [function(job) for job in jobs]


def separate_disks(monkeypatch, folder):
    move = Path.replace

    def replace(source, target):
        if source.is_relative_to(folder) != Path(target).is_relative_to(folder):
            raise OSError(errno.EXDEV, "Invalid cross-device link")
        return move(source, target)

    monkeypatch.setattr(Path, "replace", replace)


def setting(timeout, refresh, fnd, pdr):
    return dict(timeout_s=timeout, refresh=refresh, fnd_mean_s=fnd, pdr_mean=pdr)


def test_pdr_threshold_comes_before_lifetime():
    best_pdr = setting(150, False, 400, 0.99)
    inside, outside = setting(300, False, 450, 0.981), setting(600, False, 500, 0.979)
    assert select([best_pdr, inside, outside]) is inside


def test_ties_use_pdr_then_shorter_lifetime_then_no_refresh():
    low, high = setting(150, False, 400, 0.98), setting(600, False, 400, 0.985)
    assert select([low, high]) is high
    longer, shorter = setting(600, True, 400, 0.98), setting(150, True, 400, 0.98)
    assert select([longer, shorter]) is shorter
    assert select([shorter, low]) is low


def test_every_setting_shares_the_earliest_death_as_its_window():
    base = dict(load_config(BASE), n_nodes=10, area=[40, 40], sink=[20, 20], e0_joule=0.004)
    rows = tune(base, (0, 1), SerialPool())

    assert len(rows) == 2 * 2 * len(SETTINGS)
    for seed in (0, 1):
        own = [r["fnd_s"] for r in rows if r["seed"] == seed and r["run_kind"] == "lifetime"]
        assert {r["cutoff_s"] for r in rows if r["seed"] == seed and r["run_kind"] == "common_window"} == {min(own)}
    table = summarize(rows)
    assert [(row["timeout_s"], row["refresh"]) for row in table] == list(SETTINGS)
    assert sum(row["selected"] for row in table) == 1


def test_window_ends_at_the_earliest_death_and_supplies_the_pdr(monkeypatch):
    def measured(job):
        _, timeout, refresh, seed, cutoff = job
        fnd = Fraction(timeout + 10 * refresh + 100 * seed)
        return dict(timeout_s=timeout, refresh=refresh, seed=seed, fnd_s=float(fnd) if cutoff is None else None,
                    run_kind="lifetime" if cutoff is None else "common_window", cutoff_s=float(cutoff or fnd),
                    pdr=0.5 if cutoff is None else 0.9, delay_mean_s=1, e_ctrl_j=1, aodv_discoveries=1,
                    drops_no_route=0), fnd

    monkeypatch.setattr(aodv_tuning, "_measure", measured)
    rows = tune({}, (0, 1), SerialPool())

    assert {r["cutoff_s"] for r in rows if r["seed"] == 0 and r["run_kind"] == "common_window"} == {150}
    assert {r["cutoff_s"] for r in rows if r["seed"] == 1 and r["run_kind"] == "common_window"} == {250}
    table = summarize(rows)
    assert {row["pdr_mean"] for row in table} == {0.9}
    assert [row["fnd_mean_s"] for row in table] == [200, 350, 650, 1250, 210, 360, 660, 1260]
    chosen, = (row for row in table if row["selected"])
    assert (chosen["timeout_s"], chosen["refresh"]) == (1200, True)


def test_changed_aodv_behavior_is_rejected():
    with REFERENCE.open(encoding="utf-8", newline="") as stream:
        published = next(r for r in csv.DictReader(stream) if r["protocol"] == "aodv" and r["run_kind"] == "lifetime")
    row = dict(published, seed=int(published["seed"]), timeout_s=300, refresh=False, run_kind="lifetime")
    assert check_reference([row]) == 1
    with pytest.raises(ValueError, match="aodv_discoveries"):
        check_reference([dict(row, aodv_discoveries=1)])
    with pytest.raises(ValueError, match="not measured"):
        check_reference([])


def test_chosen_scenario_only_adds_aodv_settings(tmp_path):
    path = tmp_path / "extended.yaml"
    path.write_text(extended_text(BASE.read_text(encoding="utf-8"), setting(150, True, 1, 1)), encoding="utf-8")
    cfg = load_config(path, protocol_override="aodv")
    assert cfg.pop("aodv") == {"route_timeout_s": 150, "refresh_on_use": True}
    assert cfg == dict(load_config(BASE), protocol="aodv")


def test_follow_up_continues_past_the_first_death():
    base = dict(load_config(BASE), n_nodes=10, area=[40, 40], sink=[20, 20], e0_joule=0.004)
    row = _follow_up((base, {"route_timeout_s": 150, "refresh_on_use": True}, "aodv", 0))
    assert row["deaths"] > 1 and row["end_s"] > row["fnd_s"]
    assert row["generated"] == row["delivered"] + row["pending"] + sum(
        row[f"drops_{reason}"] for reason in ("hole", "ttl", "dead", "no_route"))


def tuned(folder):
    base = dict(load_config(BASE), n_nodes=10, area=[40, 40], sink=[20, 20], e0_joule=0.004)
    rows = tune(base, (0,), SerialPool())
    after = [_follow_up((base, {"route_timeout_s": 150, "refresh_on_use": True}, "aodv", 0))]
    config, output = folder / "configs" / "extended.yaml", folder / "out"
    config.parent.mkdir()
    return rows, summarize(rows), after, (0,), output, config, aodv_tuning.code_identity()


def test_retuning_keeps_the_chosen_arpees_setting(tmp_path):
    job = tuned(tmp_path)
    config = job[5]
    config.write_text(BASE.read_text(encoding="utf-8") + "\narpees:\n  relay_frames: 5\n", encoding="utf-8")

    aodv_tuning.publish(*job)

    cfg = load_config(config)
    assert cfg["arpees"] == {"relay_frames": 5} and "route_timeout_s" in cfg["aodv"]


def test_tables_and_scenario_can_be_on_different_disks(tmp_path, monkeypatch):
    job = tuned(tmp_path)
    output, config = job[4:6]
    separate_disks(monkeypatch, output)

    aodv_tuning.publish(*job)

    assert load_config(config)["aodv"] and (output / "manifest.json").exists()
    assert [path.name for path in config.parent.iterdir()] == ["extended.yaml"]


def test_folder_that_cannot_be_written_is_found_before_the_runs(tmp_path):
    blocked = tmp_path / "file"
    blocked.write_text("", encoding="utf-8")
    with pytest.raises(OSError):
        aodv_tuning.check_writable(tmp_path / "out", blocked)
