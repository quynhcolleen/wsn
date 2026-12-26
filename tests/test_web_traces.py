import gzip
import json
from itertools import accumulate

import pandas as pd
import pytest

from src.extended import PROTOCOLS
from src.sprint7_batch import ROOT
from src.web_traces import (
    DATA, ENERGY_STEPS, LIFETIME_SCENARIOS, LIFETIME_SEEDS, LOOP_SEED, NAMES, OFF_AT_S, OUTPUT, QUERY, REFUSED, REPLY,
    example_run, jobs, large_layout, lifetime_name, outcomes, write_bundle,
)

EXAMPLE_FND = {"shortest_hop": 2365.032, "mte": 2400.016, "aodv": 2395.048, "gear_lite": 3895.032, "arpees": 3745.0816}
S, B, A = (NAMES.index(name) for name in "SBA")


def recorded():
    if not OUTPUT.is_dir():
        pytest.skip(f"the web project is not at {OUTPUT}")
    return OUTPUT


def load(name):
    return json.loads(gzip.decompress((recorded() / f"{name}.json.gz").read_bytes()))


@pytest.fixture(scope="module", params=[(name, seed) for name in LIFETIME_SCENARIOS for seed in LIFETIME_SEEDS],
                ids=lambda item: lifetime_name(*item))
def lifetime(request):
    scenario, seed = request.param
    return scenario, seed, load(lifetime_name(scenario, seed))


@pytest.fixture(scope="module")
def loop():
    return load("loop")


@pytest.fixture(scope="module")
def off():
    return load("off")


@pytest.fixture(scope="module", params=PROTOCOLS)
def example(request):
    return request.param, example_run(request.param)


def events(run, index):
    columns = run["patterns"][run["rounds"][index - 1]]
    if not columns:
        return []
    start = accumulate(columns["at"])
    return list(zip(start, *(columns[name] for name in ("from", "to", "kind", "owner"))))


def measured(scenario, seed, protocol):
    rows = pd.read_csv(ROOT / "results/final/measurements.csv")
    rows = rows[(rows.scenario == scenario) & (rows.run_kind == "lifetime") & (rows.seed == seed)]
    return rows.set_index("protocol").loc[protocol]


def test_example_runs_match_the_slides_and_the_published_bundle(example):
    name, run = example
    assert run["fnd"] == pytest.approx(EXAMPLE_FND[name])
    assert json.loads(json.dumps(run)) == load("example")["runs"][name]


def test_choices_follow_the_recorded_scores(example):
    name, run = example
    choices = run["choices"]
    if name not in ("gear_lite", "arpees"):
        assert not choices["scores"]
        return
    best = min if name == "gear_lite" else max
    for n, chosen in enumerate(choices["chosen"]):
        scores = {int(j): column[n] for j, column in choices["scores"].items()
                  if column[n] >= 0 and n not in choices["barred"][j]}
        assert scores[chosen] == best(scores.values())


def test_route_of_s_changes_when_the_slides_say():
    runs = load("example")["runs"]
    for name, second in (("gear_lite", 155), ("arpees", 1090)):
        choices = runs[name]["choices"]
        rounds = list(accumulate(choices["round"]))
        changed = next(n for n, chosen in enumerate(choices["chosen"]) if chosen == A)
        assert rounds[changed] * 5 == second
        assert set(choices["chosen"][:changed]) == {B}


def test_events_explain_the_energy_and_the_deliveries(example):
    name, run = example
    cfg = load("example")["network"]
    cost = {frozenset((link["a"], link["b"])): link["uj"] for link in cfg["links"]}
    data = [event for index in range(1, len(run["rounds"]) + 1) for event in events(run, index) if event[3] == DATA]
    into_sink = sum(event[2] == cfg["sink"] for event in data)
    assert into_sink == run["delivered"]
    left = sum(sum(column) for column in run["energy"]) / ENERGY_STEPS * cfg["e0"]
    spent = 7 * cfg["e0"] - left
    transmitted = (sum(cost[frozenset(event[1:3])] for event in data) - 200 * into_sink) / 1e6
    assert transmitted <= spent + 1e-3
    if name in ("shortest_hop", "mte"):
        assert transmitted == pytest.approx(spent, abs=2e-3)


def test_control_messages_keep_the_node_that_asked():
    runs = load("example")["runs"]
    first = [event for event in events(runs["aodv"], 1) if event[4] == S]
    kinds = [event[3] for event in sorted(first)]
    assert kinds.index(QUERY) < kinds.index(REPLY) < kinds.index(DATA)
    assert {event[1] for event in first if event[3] == QUERY} > {S, A, B}
    asked = [event for event in events(runs["arpees"], 1) if event[4] == S and event[3] != DATA]
    assert [event[1] for event in asked if event[3] == QUERY] == [S]
    assert {event[1] for event in asked if event[3] == REPLY} == {A, B}


def test_a_node_that_is_off_no_longer_sends_or_receives(off):
    assert len(off["runs"]) == 7 * len(PROTOCOLS)
    for key, run in off["runs"].items():
        node = int(key.split(":")[1])
        for index in range(OFF_AT_S // 5, len(run["rounds"]) + 1):
            assert all(node not in event[1:3] for event in events(run, index) if event[3] != REFUSED), key


def test_lifetime_bundle_matches_the_final_results(lifetime):
    scenario, seed, bundle = lifetime
    after = pd.read_csv(ROOT / "results/final/after_fnd.csv")
    after = after[after.seed == seed].set_index("protocol")
    for protocol in PROTOCOLS:
        run, row = bundle["runs"][protocol], measured(scenario, seed, protocol)
        first_death = int(row.fnd_s // bundle["network"]["interval"])
        assert run["fnd"] == row.fnd_s
        assert sum(run["counts"][0][:first_death + 1]) == row.generated
        assert run["fnd"] <= run["partition"] < (len(run["rounds"]) + 1) * bundle["network"]["interval"]
        if scenario == "default":
            assert run["partition"] == after.partition_s[protocol]


def test_lifetime_layout_and_energy(lifetime):
    scenario, seed, bundle = lifetime
    assert bundle["network"] == large_layout(scenario, seed)
    for run in bundle["runs"].values():
        check_energy(run)


def test_lifetime_packets_travel_in_unbroken_routes(lifetime):
    sink = lifetime[2]["network"]["sink"]
    for run in lifetime[2]["runs"].values():
        for index in range(1, len(run["rounds"]) + 1):
            holders = {}
            for _, sender, receiver, kind, owner in events(run, index):
                if kind != DATA:
                    continue
                assert sender == holders.get(owner, owner) != sink
                holders[owner] = receiver


def test_the_results_table_matches_the_measurements_and_the_traces():
    table = json.loads((recorded() / "results.json").read_text())
    assert table == outcomes()
    assert set(table) == {name for name in jobs() if name == "example" or name.startswith("lifetime")}
    for name, runs in table.items():
        assert set(runs) == set(PROTOCOLS)
        for protocol, run in load(name)["runs"].items():
            assert runs[protocol]["fnd"] == run["fnd"]
            assert runs[protocol]["dropped"] <= runs[protocol]["generated"] - runs[protocol]["delivered"]
    for protocol, found in table["lifetime-battery2-112"].items():
        row = measured("battery2", 112, protocol)
        assert found["delivered"] / found["generated"] == pytest.approx(row.pdr, rel=1e-12)
        assert found["energy"] / found["delivered"] == pytest.approx(row.e_per_pkt_j)
        assert found["delay"] == pytest.approx(row.delay_mean_s, rel=1e-12)


def test_loop_bundle_matches_the_final_results(loop):
    run, row = loop["runs"]["arpees"], measured("outside", LOOP_SEED, "arpees")
    assert (run["fnd"], run["generated"], run["delivered"]) == (row.fnd_s, row.generated, row.delivered)
    assert run["dropped"] == row.drops_no_route
    refused = [(index * 5, event[1], event[2]) for index in range(1, len(run["rounds"]) + 1)
               for event in events(run, index) if event[3] == REFUSED]
    assert len(refused) == run["dropped"]
    assert refused[0][0] == 155 and {refused[0][1:], refused[1][1:]} == {(31, 79), (79, 31)}


def check_energy(run):
    assert all(change <= 0 for column in run["energy"] for change in column[1:])
    assert all(sum(run["energy"][node]) == 0 for _, node in run["deaths"])
    assert len(run["energy"][0]) == len(run["rounds"]) + 1


def test_loop_layout_and_energy(loop):
    assert loop["network"] == large_layout("outside", LOOP_SEED)
    check_energy(loop["runs"]["arpees"])


def test_bundles_are_reproducible(tmp_path):
    data = {"value": [1, 2, 3]}
    write_bundle(tmp_path / "a.json.gz", data)
    write_bundle(tmp_path / "b.json.gz", data)
    assert (tmp_path / "a.json.gz").read_bytes() == (tmp_path / "b.json.gz").read_bytes()


def test_every_bundle_is_recorded():
    assert {path.name.removesuffix(".json.gz") for path in recorded().glob("*.json.gz")} == set(jobs())
