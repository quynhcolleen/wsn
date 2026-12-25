import pytest

from src.config import load_config
from src.replay_check import PUBLISHED, differences, load_published, main, replay
from src.sprint7_batch import ROOT


def test_differences_skip_run_id_and_tolerate_only_delay_roundoff():
    expected = {"run_id": "old", "delay_mean_s": "0.1", "pdr": "0.9", "hnd_round": ""}
    same = {"run_id": "new", "delay_mean_s": 0.1 + 1e-14, "pdr": 0.9, "hnd_round": None}

    assert differences(expected, same) == []
    assert len(differences(expected, dict(same, delay_mean_s=0.1 + 1e-9))) == 1
    assert len(differences(expected, dict(same, pdr=0.9 + 1e-14))) == 1
    assert len(differences(expected, dict(same, hnd_round=3.0))) == 1
    assert differences(expected, dict(same, extra=1)) == ["extra: not in the published table"]


def test_columns_missing_from_a_new_measurement_are_reported():
    expected = {"pdr": "0.9", "run_id": "old", "family": "main", "cutoff_s": "5"}
    assert differences(expected, {}) == ["pdr: missing from the new measurement"]


def test_regenerated_reference_is_rejected(tmp_path, monkeypatch, capsys):
    text = PUBLISHED.read_text(encoding="utf-8")
    header, first, rest = text.split("\n", 2)
    fields = first.split(",")
    seed = header.split(",").index("seed")
    fields[seed] = str(int(fields[seed]) + 1000)
    altered = tmp_path / "measurements.csv"
    altered.write_text("\n".join([header, ",".join(fields), rest]), encoding="utf-8")
    with pytest.raises(ValueError, match="not the published"):
        load_published(altered, ["outside"], [100])

    monkeypatch.setattr("src.replay_check.PUBLISHED", altered)
    monkeypatch.setattr("sys.argv", ["replay_check", "--seeds", "100", "--scenarios", "outside"])
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code != 0 and "not the published" in capsys.readouterr().err


def test_missing_published_measurements_are_rejected():
    with pytest.raises(ValueError, match="missing"):
        load_published(PUBLISHED, ["default"], [999])


def test_replay_reports_only_the_altered_measurement():
    rows = load_published(PUBLISHED, ["outside"], [100])
    rows = {key: row for key, row in rows.items() if key[2] == "shortest_hop"}
    altered = ("outside", 100, "shortest_hop", "common_window")
    rows[altered] = dict(rows[altered], generated="1")

    results = replay(rows, load_config(ROOT / "configs/base.yaml"), workers=1)

    assert results[("outside", 100, "shortest_hop", "lifetime")] == []
    assert [problem.split(":")[0] for problem in results[altered]] == ["generated"]
