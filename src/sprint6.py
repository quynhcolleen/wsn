"""Reproduce the five-seed Sprint 6 trials with paired measurement windows."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from statistics import mean

from numpy.random import SeedSequence

from .config import load_config
from .network import build
from .protocols.aodv import AODV
from .radio import e_rx, e_tx
from .run import _result_row, create_protocol, simulate

ALPHAS = (0, 0.25, 0.5, 0.75, 1)
BASELINES = ("shortest_hop", "mte", "aodv")


def configurations(base: dict, stage: str, *, alpha=0.5, hello=10, theta=0.2,
                   penalty=0.2, ttl=20) -> dict[str, dict]:
    """Build a comparison set; every tuning variant changes one factor only."""
    reference = deepcopy(base)
    reference["ttl"] = ttl
    reference["gear_lite"].update(
        alpha=alpha, hello_every_rounds=hello, energy_threshold=theta,
        penalty=penalty, hello_bits=64,
    )
    result = {name: dict(deepcopy(reference), protocol=name) for name in BASELINES}

    def add(label, **changes):
        cfg = deepcopy(reference)
        cfg["protocol"] = "gear_lite"
        cfg["ttl"] = changes.pop("ttl", ttl)
        cfg["gear_lite"].update(changes)
        result[label] = cfg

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


def measure(cfg: dict, seed: int, *, cutoff: float | None = None) -> dict:
    """Always start with a fresh SeedSequence, network and protocol instance."""
    cfg = deepcopy(cfg)
    net, _, _ = build(cfg, SeedSequence(seed))
    protocol = create_protocol(cfg["protocol"])
    metrics = simulate(cfg, net, protocol, until_s=cutoff)
    if isinstance(protocol, AODV):
        cfg["aodv"] = dict(
            cfg.get("aodv", {}), rreq_bits=protocol.rreq_bits,
            rrep_bits=protocol.rrep_bits, route_timeout_s=protocol.route_timeout_s,
        )
    spent = sum(cfg["e0_joule"] - node.e_res for i, node in net.nodes.items() if i != net.sink_id)
    if abs(spent - metrics.total_energy_j) > 1e-9:
        raise RuntimeError(f"Energy ledger mismatch at seed {seed}: {spent} vs {metrics.total_energy_j}")
    pending = metrics.generated - metrics.delivered - sum(metrics.drops.values())
    if pending < 0:
        raise RuntimeError("Packet outcomes exceed generated packets")
    gear = cfg["gear_lite"]
    aodv = isinstance(protocol, AODV)
    # One complete RREQ flood: every sensor transmits; the sink neither relays nor pays RX.
    flood = (
        sum(e_tx(protocol.rreq_bits, cfg["radius_m"], **cfg["radio"])
            + sum(e_rx(protocol.rreq_bits, e_elec=cfg["radio"]["e_elec"])
                  for j in node.neighbors if j != net.sink_id)
            for i, node in net.nodes.items() if i != net.sink_id)
        if aodv else None
    )
    return dict(
        _result_row(cfg, seed, net), generated=metrics.generated, delivered=metrics.delivered,
        pending=pending, e_data_j=metrics.energy_j["data"], energy_balance_error_j=spent-metrics.total_energy_j,
        hello_every_rounds=gear["hello_every_rounds"] if cfg["protocol"] == "gear_lite" else None,
        energy_threshold=gear["energy_threshold"] if cfg["protocol"] == "gear_lite" else None,
        penalty=gear["penalty"] if cfg["protocol"] == "gear_lite" else None,
        ttl=cfg["ttl"], aodv_discoveries=protocol.discoveries if aodv else None,
        aodv_rreq_broadcasts=protocol.rreq_broadcasts if aodv else None,
        aodv_discoveries_by_source_json=json.dumps(protocol.discoveries_by_source, sort_keys=True) if aodv else None,
        aodv_one_flood_j=flood,
    )


def run_comparison(configs: dict[str, dict], seeds, *, stage: str, output: Path) -> list[dict]:
    """Write own-FND rows, then rerun the full set at its earliest FND per seed."""
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = None
        for seed in seeds:
            lifetime = {label: measure(cfg, seed) for label, cfg in configs.items()}
            if any(row["fnd_s"] is None for row in lifetime.values()):
                raise RuntimeError("Lifetime run did not observe FND")
            cutoff = min(row["fnd_s"] for row in lifetime.values())
            for kind in ("lifetime", "common_window"):
                for label, cfg in configs.items():
                    row = dict(lifetime[label]) if kind == "lifetime" else measure(cfg, seed, cutoff=cutoff)
                    row.update(
                        stage=stage, configuration=label, run_kind=kind,
                        cutoff_s=row["fnd_s"] if kind == "lifetime" else cutoff,
                        common_cutoff_s=cutoff, lifetime_fnd_s=lifetime[label]["fnd_s"],
                    )
                    row["run_id"] = hashlib.sha256(
                        f"{row['run_id']}:{kind}:{row['cutoff_s']}".encode("utf-8")
                    ).hexdigest()
                    if writer is None:
                        writer = csv.DictWriter(stream, fieldnames=list(row), lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(row)
                    stream.flush()
                    rows.append(row)
            print(f"{stage}: seed {seed}, shared cutoff {cutoff:g} s", flush=True)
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
    cfg = load_config(args.config)
    configs = configurations(cfg, args.stage, alpha=args.alpha, hello=args.hello,
                             theta=args.theta, penalty=args.penalty, ttl=args.ttl)
    rows = run_comparison(configs, args.seeds, stage=args.stage, output=args.output)
    print(json.dumps(summarize(rows), indent=2, allow_nan=False))
    selected, threshold = select_gear(rows)
    print(f"Eligible choice: {selected}; minimum mean PDR: {threshold:.6%}")


if __name__ == "__main__":
    main()
