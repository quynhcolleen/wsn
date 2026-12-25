"""Reproduce the five-seed Sprint 6 trials with paired measurement windows."""

from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from fractions import Fraction
from math import fsum
from pathlib import Path
from statistics import mean

import networkx as nx
from numpy.random import SeedSequence

from .config import load_config, validate_config
from .metrics import EnergyKind, Metrics
from .network import Network, build
from .protocols.aodv import AODV
from .protocols.base import Protocol
from .radio import e_rx, e_tx
from .run import _result_row, create_protocol, simulate, write_results

ALPHAS = (0, 0.25, 0.5, 0.75, 1)
BASELINES = ("shortest_hop", "mte", "aodv")


class _Sprint6Metrics(Metrics):
    """Reproduce the floating-point additions used in the published Sprint 6 CSVs."""

    def record_energy(self, kind: EnergyKind, joules: float) -> None:
        self.energy_j[kind] += joules


def configurations(base: dict, stage: str, *, alpha=0.5, hello=10, theta=0.2,
                   penalty=0.2, ttl=20) -> dict[str, dict]:
    """Build a comparison set; every tuning variant changes one factor only."""
    reference = deepcopy(base)
    reference["protocol"] = "gear_lite"
    reference["ttl"] = ttl
    gear = reference.setdefault("gear_lite", {})
    if not isinstance(gear, dict):
        raise ValueError("Sprint 6 reference: expected a mapping for gear_lite")
    gear.update(
        alpha=alpha, hello_every_rounds=hello, energy_threshold=theta,
        penalty=penalty, hello_bits=64,
    )
    validate_config(reference, "Sprint 6 reference")
    result = {name: dict(deepcopy(reference), protocol=name) for name in BASELINES}

    def add(label, **changes):
        cfg = deepcopy(reference)
        cfg["ttl"] = changes.pop("ttl", ttl)
        cfg["gear_lite"].update(changes)
        result[label] = validate_config(cfg, label)

    if stage in ("initial", "resweep"):
        for value in ALPHAS:
            add(f"alpha={value:g}", alpha=value)
    elif stage == "tune":
        add("reference")
        for key, values in (
            ("hello_every_rounds", (5, 10, 20)),
            ("energy_threshold", (0.1, 0.2, 0.3)),
            ("penalty", (0.1, 0.2, 0.4)), ("ttl", (15, 20, 25)),
        ):
            for value in values:
                reference_value = reference["ttl"] if key == "ttl" else reference["gear_lite"][key]
                if value != reference_value:
                    add(f"{key}={value:g}", **{key: value})
    elif stage == "final":
        add("gear_lite")
    else:
        raise ValueError(f"Unknown stage: {stage}")
    return result


def measure_network(
    cfg: dict, seed: int, *, cutoff: float | Fraction | None = None,
    metrics: Metrics | None = None, stop_at: str = "first_death",
    protocol: Protocol | None = None,
) -> tuple[dict, Network]:
    """Always start with a fresh SeedSequence, network and protocol instance."""
    cfg = validate_config(deepcopy(cfg), "measurement")
    net, _, traffic_rng = build(cfg, SeedSequence(seed))
    if metrics is not None:
        net.metrics = metrics
    if protocol is None:
        protocol = create_protocol(cfg["protocol"])
    metrics = simulate(cfg, net, protocol, until_s=cutoff, stop_at=stop_at, rng=traffic_rng)
    if isinstance(protocol, AODV):
        cfg["aodv"] = dict(
            cfg.get("aodv", {}), rreq_bits=protocol.rreq_bits,
            rrep_bits=protocol.rrep_bits, route_timeout_s=protocol.route_timeout_s,
        )
    # fsum is exact; the rounding of built-in sum() changed in Python 3.12.
    spent = fsum(cfg["e0_joule"] - node.e_res for i, node in net.nodes.items() if i != net.sink_id)
    if abs(spent - metrics.total_energy_j) > 1e-9:
        raise RuntimeError(f"Energy ledger mismatch at seed {seed}: {spent} vs {metrics.total_energy_j}")
    pending = metrics.generated - metrics.delivered - sum(metrics.drops.values())
    if pending < 0:
        raise RuntimeError("Packet outcomes exceed generated packets")
    gear = cfg["gear_lite"] if cfg["protocol"] == "gear_lite" else None
    aodv = isinstance(protocol, AODV)
    flood = None
    if aodv:
        # Each source floods its initial sensor component. The sink never rebroadcasts.
        sensors = net.graph.subgraph(net.graph.nodes - {net.sink_id})
        tx = e_tx(protocol.rreq_bits, cfg["radius_m"], **cfg["radio"])
        rx = e_rx(protocol.rreq_bits, e_elec=cfg["radio"]["e_elec"])
        flood = fsum(
            (len(component) / len(sensors)) * fsum(tx + sensors.degree[i] * rx for i in component)
            for component in nx.connected_components(sensors)
        )
    row = dict(
        _result_row(cfg, seed, net), generated=metrics.generated, delivered=metrics.delivered,
        pending=pending, e_data_j=metrics.energy_j["data"], energy_balance_error_j=spent-metrics.total_energy_j,
        hello_every_rounds=gear["hello_every_rounds"] if gear is not None else None,
        energy_threshold=gear["energy_threshold"] if gear is not None else None,
        penalty=gear["penalty"] if gear is not None else None,
        ttl=cfg["ttl"], aodv_discoveries=protocol.discoveries if aodv else None,
        aodv_rreq_broadcasts=protocol.rreq_broadcasts if aodv else None,
        aodv_discoveries_by_source_json=json.dumps(protocol.discoveries_by_source, sort_keys=True) if aodv else None,
        aodv_one_flood_j=flood,
    )
    return row, net


def measure(cfg: dict, seed: int, *, cutoff: float | Fraction | None = None) -> dict:
    """Return one measurement in the CSV schema."""
    row, _ = measure_network(cfg, seed, cutoff=cutoff, metrics=_Sprint6Metrics())
    return row


def run_comparison(configs: dict[str, dict], seeds, *, stage: str, output: Path) -> list[dict]:
    """Write own-FND rows, then rerun the full set at its earliest FND per seed."""
    seeds = tuple(seeds)
    if not seeds or len(set(seeds)) != len(seeds) or min(seeds) < 0:
        raise ValueError("Supply distinct, non-negative seeds")
    for label, cfg in configs.items():
        validate_config(cfg, label)
    rows = []
    for seed in seeds:
        lifetime = {}
        death_times = []
        for label, cfg in configs.items():
            row, net = measure_network(cfg, seed, metrics=_Sprint6Metrics())
            fnd_time = net.metrics.fnd_time
            if fnd_time is None:
                raise RuntimeError("Lifetime run did not observe FND")
            lifetime[label] = row
            death_times.append(fnd_time)

        cutoff = min(death_times)
        cutoff_s = float(cutoff)
        for kind in ("lifetime", "common_window"):
            for label, cfg in configs.items():
                row = dict(lifetime[label]) if kind == "lifetime" else measure(cfg, seed, cutoff=cutoff)
                row.update(
                    stage=stage, configuration=label, run_kind=kind,
                    cutoff_s=row["fnd_s"] if kind == "lifetime" else cutoff_s,
                    common_cutoff_s=cutoff_s, lifetime_fnd_s=lifetime[label]["fnd_s"],
                )
                row["run_id"] = hashlib.sha256(
                    f"{row['run_id']}:{kind}:{row['cutoff_s']}".encode("utf-8")
                ).hexdigest()
                rows.append(row)
        print(f"{stage}: seed {seed}, shared cutoff {cutoff_s:g} s", flush=True)
    write_results(output, rows)
    return rows


def summarize(rows: list[dict]) -> dict[str, dict]:
    summary = {}
    labels = dict.fromkeys(row["configuration"] for row in rows)
    for label in labels:
        window = [row for row in rows if row["configuration"] == label and row["run_kind"] == "common_window"]
        summary[label] = {
            key: mean(row[key] for row in window) if all(row[key] is not None for row in window) else None
            for key in ("lifetime_fnd_s", "pdr", "delay_mean_s", "hops_mean", "e_total_j", "e_ctrl_j", "e_per_pkt_j")
        }
    return summary


def select_gear(rows: list[dict]) -> tuple[str | None, float]:
    """Maximize mean FND subject to PDR within one percentage point of the best baseline."""
    summary = summarize(rows)
    threshold = max(summary[name]["pdr"] for name in BASELINES) - 0.01
    eligible = [label for label in summary if label not in BASELINES
                and summary[label]["pdr"] is not None and summary[label]["pdr"] >= threshold]
    return (max(eligible, key=lambda label: summary[label]["lifetime_fnd_s"]) if eligible else None, threshold)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/base.yaml"))
    parser.add_argument("--stage", choices=("initial", "tune", "resweep", "final"), required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(range(5)))
    parser.add_argument("--alpha", type=float, default=0.5)
    parser.add_argument("--hello", type=int, default=10)
    parser.add_argument("--theta", type=float, default=0.2)
    parser.add_argument("--penalty", type=float, default=0.2)
    parser.add_argument("--ttl", type=int, default=20)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        cfg = load_config(args.config)
        configs = configurations(cfg, args.stage, alpha=args.alpha, hello=args.hello,
                                 theta=args.theta, penalty=args.penalty, ttl=args.ttl)
        rows = run_comparison(configs, args.seeds, stage=args.stage, output=args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(summarize(rows), indent=2, allow_nan=False))
    selected, threshold = select_gear(rows)
    print(f"Eligible choice: {selected}; minimum mean PDR: {threshold:.6%}")


if __name__ == "__main__":
    main()
