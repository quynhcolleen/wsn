"""Deterministic, resumable paired experiments for Sprint 7."""

from __future__ import annotations

import hashlib
import json
import multiprocessing
import os
import platform
from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic

from .config import validate_config
from .metrics import DROP_REASONS
from .run import SUPPORTED_PROTOCOLS, write_results
from .sprint6 import BASELINES, measure_network

SEEDS = tuple(range(100, 130))
ALPHAS = tuple(i / 10 for i in range(11))
SCENARIOS = {
    "default": {}, "nodes50": {"n_nodes": 50}, "nodes200": {"n_nodes": 200},
    "outside": {"sink": [110, 50]}, "fast": {"send_interval_s": 1},
    "slow": {"send_interval_s": 10}, "battery2": {"e0_joule": 2.0},
}
ROOT = Path(__file__).resolve().parents[1]


def digest(value) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def engine_identity() -> dict:
    src = ROOT / "src"
    paths = [src / f"{name}.py" for name in
             ("config", "metrics", "network", "radio", "run", "timing", "sprint6", "sprint7_batch")]
    paths.extend(sorted((src / "protocols").glob("*.py")))
    return dict(files={str(p.relative_to(ROOT)): file_hash(p) for p in paths},
                python=platform.python_version(),
                packages={p: version(p) for p in ("simpy", "networkx", "numpy")})


def atomic_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
            json.dump(data, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            stream.write("\n")
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def counts(n_scenarios, n_seeds, sweep):
    main = n_scenarios * len(SUPPORTED_PROTOCOLS) * n_seeds
    lifetime = len(ALPHAS) * n_seeds if sweep else 0
    replay = (len(ALPHAS) + len(BASELINES)) * n_seeds if sweep else 0
    return dict(main_lifetime=main, main_window=main, sweep_lifetime=lifetime,
                sweep_window=replay, total=2 * main + lifetime + replay)


def scenario_configs(base, overrides):
    reference = deepcopy(base)
    reference.update(overrides)
    reference["protocol"] = "gear_lite"
    reference["gear_lite"]["alpha"] = 0.25
    validate_config(reference, "Sprint 7")
    return {name: dict(reference, protocol=name) for name in SUPPORTED_PROTOCOLS}


@dataclass
class Group:
    scenario: str
    seed: int
    configs: dict
    cache: Path
    source: str


def checkpoint(group, cfg, cutoff=None, snapshot=False):
    key = digest([group.source, group.seed, cfg, str(cutoff), snapshot])
    path = group.cache / (key + ".json")
    if path.exists():
        try:
            entry = json.loads(path.read_bytes())
            if entry["key"] == key and digest([key, entry["data"]]) == entry["checksum"]:
                return entry["data"]
        except (ValueError, KeyError, TypeError, UnicodeError):
            pass

    row, net = measure_network(cfg, group.seed, cutoff=cutoff)
    metrics = net.metrics
    fnd = metrics.fnd_time
    if cutoff is None and fnd is None:
        raise ValueError("Lifetime measurement ended without FND")
    nodes = sorted(net.nodes.values(), key=lambda node: node.id)
    row.update(topology=digest([(n.id, n.position, n.neighbors) for n in nodes]),
               data_tx_bits=metrics.data_tx_bits, control_tx_bits=metrics.control_tx_bits,
               control_bit_ratio=(metrics.control_tx_bits / metrics.data_tx_bits
                                  if metrics.data_tx_bits else None),
               fnd_numerator=fnd.numerator if fnd is not None else None,
               fnd_denominator=fnd.denominator if fnd is not None else None)
    sensors = [[n.id, *n.position, n.e_res] for n in nodes if n.id != net.sink_id] if snapshot else []
    data = dict(row=row, sensors=sensors)
    atomic_json(path, dict(key=key, checksum=digest([key, data]), data=data))
    return data


def death_time(record):
    row = record["row"]
    return Fraction(row["fnd_numerator"], row["fnd_denominator"])


def measure_group(group: Group):
    rows, sensors = [], []
    own = {}
    main_windows = {}

    def get(label, cfg, cutoff=None, snapshot=False):
        try:
            return checkpoint(group, cfg, cutoff, snapshot)
        except Exception as exc:
            raise RuntimeError(f"{group.scenario} seed {group.seed} {label} cutoff {cutoff}: {exc}") from exc

    def comparison(family, configs):
        for label, cfg in configs.items():
            if label not in own:
                own[label] = get(label, cfg)
        cutoff = min(death_time(own[label]) for label in configs)
        for kind in ("lifetime", "common_window"):
            for label, cfg in configs.items():
                if kind == "lifetime" and family == "sweep" and label in BASELINES:
                    continue
                if kind == "lifetime":
                    sample = own[label]
                elif (label, cutoff) in main_windows:
                    sample = main_windows[label, cutoff]
                else:
                    snapshot = group.scenario == "default" and family == "main"
                    sample = get(label, cfg, cutoff, snapshot)
                    if snapshot:
                        main_windows[label, cutoff] = sample
                        for node, x, y, energy in sample["sensors"]:
                            sensors.append(dict(seed=group.seed, protocol=label, node=node, x=x, y=y,
                                                e0=cfg["e0_joule"], residual_j=energy,
                                                cutoff_numerator=cutoff.numerator,
                                                cutoff_denominator=cutoff.denominator))
                stamp = death_time(own[label]) if kind == "lifetime" else cutoff
                row = dict(sample["row"], family=family, scenario=group.scenario,
                           configuration=label, run_kind=kind, cutoff_s=float(stamp),
                           cutoff_numerator=stamp.numerator, cutoff_denominator=stamp.denominator,
                           lifetime_fnd_s=own[label]["row"]["fnd_s"])
                row["run_id"] = digest([group.source, row["run_id"], family, group.scenario,
                                        label, kind, str(stamp)])
                rows.append(row)

    comparison("main", group.configs)
    if group.scenario == "default":
        sweep = {p: group.configs[p] for p in BASELINES}
        for alpha in ALPHAS:
            cfg = deepcopy(group.configs["gear_lite"])
            cfg["gear_lite"]["alpha"] = alpha
            sweep[f"alpha={alpha:.1f}"] = cfg
        comparison("sweep", sweep)
    return rows, sensors


def check_group(group, rows, sensors):
    expected = counts(1, 1, group.scenario == "default")["total"]
    if len(rows) != expected or len({r["run_id"] for r in rows}) != expected:
        raise ValueError("Wrong group size or duplicate measurement")
    if len({r["topology"] for r in rows}) != 1:
        raise ValueError("Unpaired topology")
    for family in {r["family"] for r in rows}:
        lifetimes = {r["configuration"]: r for r in rows if r["run_kind"] == "lifetime"
                     and (r["family"] == family or (family == "sweep" and r["protocol"] in BASELINES))}
        cut = min(Fraction(r["fnd_numerator"], r["fnd_denominator"]) for r in lifetimes.values())
        windows = [r for r in rows if r["family"] == family and r["run_kind"] == "common_window"]
        if {r["configuration"] for r in windows} != lifetimes.keys():
            raise ValueError("Missing paired window")
        for row in windows:
            own = lifetimes[row["configuration"]]
            if Fraction(row["cutoff_numerator"], row["cutoff_denominator"]) != cut:
                raise ValueError("Incorrect common cutoff")
            earliest = Fraction(own["fnd_numerator"], own["fnd_denominator"]) == cut
            if earliest != (row["fnd_s"] is not None):
                raise ValueError("Incorrect FND observation at shared cutoff")
            if earliest and any(row[k] != own[k] for k in ("generated", "delivered", "pending", "e_total_j")):
                raise ValueError("Replay disagrees with lifetime measurement")
    for row in rows:
        lost = sum(row[f"drops_{reason}"] for reason in DROP_REASONS)
        if row["generated"] != row["delivered"] + row["pending"] + lost or row["pending"] < 0:
            raise ValueError("Packet-count mismatch")
        if row["e_total_j"] != row["e_data_j"] + row["e_ctrl_j"] or abs(row["energy_balance_error_j"]) > 1e-9:
            raise ValueError("Energy-ledger mismatch")
    expected_nodes = group.configs["gear_lite"]["n_nodes"] * 4 if group.scenario == "default" else 0
    if len(sensors) != expected_nodes:
        raise ValueError("Incomplete residual-energy snapshot")


def run_batch(base, scenarios, seeds, output, workers, *, verbose=True):
    if not scenarios or not seeds or len(set(seeds)) != len(seeds) or min(seeds) < 0 or workers < 1:
        raise ValueError("Supply scenarios, distinct nonnegative seeds, and positive workers")
    engine = engine_identity()
    source = digest(engine)
    groups = [Group(name, seed, scenario_configs(base, settings), output / ".checkpoints", source)
              for seed in seeds for name, settings in scenarios.items()]
    expected = counts(len(scenarios), len(seeds), "default" in scenarios)
    rows, sensors = [], []
    lookup = {(g.scenario, g.seed): g for g in groups}
    started = monotonic()

    def collect(results):
        for index, (part, nodes) in enumerate(results, 1):
            key = (part[0]["scenario"], part[0]["seed"])
            check_group(lookup[key], part, nodes)
            rows.extend(part)
            sensors.extend(nodes)
            if verbose:
                print(f"{index}/{len(groups)} groups, {len(rows)}/{expected['total']} rows, "
                      f"{key[0]} seed {key[1]}, {monotonic()-started:.0f} s", flush=True)

    if workers == 1:
        collect(map(measure_group, groups))
    else:
        with multiprocessing.Pool(min(workers, len(groups))) as pool:
            collect(pool.imap_unordered(measure_group, groups, chunksize=1))
    if len(rows) != expected["total"] or len({r["run_id"] for r in rows}) != len(rows):
        raise ValueError("Incomplete or duplicate production results")
    rows.sort(key=lambda r: (r["family"], r["scenario"], r["seed"], r["run_kind"], r["configuration"]))
    sensors.sort(key=lambda r: (r["seed"], r["protocol"], r["node"]))
    write_results(output / "measurements.csv", rows)
    write_results(output / "residual_energy.csv", sensors)
    tables = {name: file_hash(output / name) for name in ("measurements.csv", "residual_energy.csv")}
    manifest = dict(seeds=list(seeds), scenarios=scenarios, base=base, alphas=ALPHAS,
                    counts=expected, engine=engine, source_fingerprint=source, tables=tables)
    atomic_json(output / "manifest.json", manifest)
    return manifest
