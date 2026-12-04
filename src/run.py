"""Run a single WSN scenario and export its measurements."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from math import isfinite
from pathlib import Path
from statistics import pstdev
from tempfile import NamedTemporaryFile
from time import perf_counter

import simpy
from numpy.random import SeedSequence

from .config import RADIO_FIELDS, load_config
from .metrics import DROP_REASONS, Metrics
from .network import Network, Node, Packet, build
from .protocols.aodv import AODV
from .protocols.base import Protocol
from .protocols.mte import MTE
from .protocols.shortest_hop import ShortestHop

SUPPORTED_PROTOCOLS = ("shortest_hop", "mte", "aodv")


def _positive_number(name: str, value: object) -> None:
    if type(value) not in (int, float) or not isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite, positive number")


def create_protocol(name: str) -> Protocol:
    if name == "shortest_hop":
        return ShortestHop()
    if name == "mte":
        return MTE()
    if name == "aodv":
        return AODV()
    raise ValueError(f"Unsupported protocol: {name}")


def simulate(
    cfg: dict, net: Network, protocol: Protocol, *, until_s: float | None = None,
) -> Metrics:
    """Advance a fresh network until the first death or an optional time limit."""
    interval = cfg["send_interval_s"]
    bitrate = cfg["bitrate_bps"]
    bits = cfg["packet_bits"]
    ttl = cfg["ttl"]
    _positive_number("send_interval_s", interval)
    _positive_number("bitrate_bps", bitrate)
    for name, value in (("packet_bits", bits), ("ttl", ttl)):
        if type(value) is not int or value <= 0:
            raise ValueError(f"{name} must be a positive integer")

    sensors = [node for node in net.nodes.values() if node.id != net.sink_id]
    if until_s is not None:
        _positive_number("until_s", until_s)
    elif not any(node.alive and isfinite(node.e_res) for node in sensors):
        raise ValueError("until_s is required without a live sensor with finite energy")

    env = simpy.Environment()
    stop = env.event()
    metrics = net.metrics
    radio = {key: cfg["radio"][key] for key in RADIO_FIELDS}
    for node in sensors:
        node.radio = simpy.Resource(env, capacity=1)
    net.now = 0.0
    protocol.setup(net)

    def forward(node: Node, pkt: Packet):
        while not stop.triggered:
            with node.radio.request() as request:
                yield request
                if stop.triggered:
                    return
                if not node.alive:
                    metrics.on_drop("dead")
                    return

                net.now = env.now
                next_id = protocol.next_hop(node, pkt)
                if metrics.fnd_s is not None:
                    stop.succeed()
                if next_id is None or next_id in pkt.visited:
                    metrics.on_drop("no_route")
                    return
                receiver = net.nodes[next_id]
                if not receiver.alive:
                    metrics.on_drop("dead")
                    return

                yield env.timeout(pkt.bits / bitrate)
                if stop.triggered:
                    return

                net.now = env.now
                sender_died = net.spend_tx(
                    node, receiver, pkt.bits, radio=radio, kind="data", now=env.now,
                )
                receiver_died = net.spend_rx(
                    receiver, pkt.bits, e_elec=radio["e_elec"], kind="data", now=env.now,
                )
                if sender_died:
                    protocol.on_node_death(net, node)
                if receiver_died:
                    protocol.on_node_death(net, receiver)

                pkt.ttl -= 1
                pkt.path.append(next_id)
                pkt.visited.add(next_id)
                if receiver.id == net.sink_id:
                    metrics.on_deliver(pkt, env.now)
                    finished = True
                elif not receiver.alive:
                    metrics.on_drop("dead")
                    finished = True
                elif pkt.ttl == 0:
                    metrics.on_drop("ttl")
                    finished = True
                else:
                    finished = False

                if metrics.fnd_s is not None:
                    stop.succeed()
                if finished:
                    return
                node = receiver

    def generate_rounds():
        while not stop.triggered:
            yield env.timeout(interval)
            if stop.triggered:
                return
            net.now = env.now
            protocol.on_round(net, env.now)
            if metrics.fnd_s is not None:
                stop.succeed()
                return
            for node in sensors:
                if node.alive:
                    pkt = Packet(node.id, env.now, bits, ttl)
                    metrics.on_generate(pkt)
                    env.process(forward(node, pkt))

    env.process(generate_rounds())
    env.run(until=stop if until_s is None else stop | env.timeout(until_s))
    return metrics


def _result_row(cfg: dict, seed: int, net: Network) -> dict:
    metrics = net.metrics
    interval = cfg["send_interval_s"]
    remaining = [node.e_res for node in net.nodes.values() if node.id != net.sink_id]
    spent = [cfg["e0_joule"] - energy for energy in remaining]
    spent_squared = sum(energy**2 for energy in spent)
    config_json = json.dumps(cfg, sort_keys=True, separators=(",", ":"), allow_nan=False)
    run_id = hashlib.sha256(f"{seed}:{config_json}".encode("utf-8")).hexdigest()
    return {
        "run_id": run_id,
        "protocol": cfg["protocol"],
        "seed": seed,
        "n_nodes": cfg["n_nodes"],
        "sink_pos": json.dumps(cfg["sink"], separators=(",", ":")),
        "T": interval,
        "e0": cfg["e0_joule"],
        "radius": cfg["radius_m"],
        "alpha": None,
        "pdr": metrics.pdr,
        "delay_mean_s": metrics.delay_mean_s,
        "hops_mean": metrics.hops_mean,
        "e_total_j": metrics.total_energy_j,
        "e_per_pkt_j": metrics.total_energy_j / metrics.delivered if metrics.delivered else None,
        "e_ctrl_j": metrics.energy_j["ctrl"],
        "fnd_round": metrics.fnd_s / interval if metrics.fnd_s is not None else None,
        "fnd_s": metrics.fnd_s,
        "hnd_round": metrics.hnd_s / interval if metrics.hnd_s is not None else None,
        "jain_energy": sum(spent)**2 / (len(spent) * spent_squared) if spent_squared else None,
        "std_eres": pstdev(remaining),
        **{f"drops_{reason}": metrics.drops[reason] for reason in DROP_REASONS},
        "config_json": config_json,
    }


def _write_result(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", dir=path.parent, encoding="utf-8", newline="", delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            writer = csv.DictWriter(stream, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument(
        "--protocol",
        choices=SUPPORTED_PROTOCOLS,
        help="Override the protocol in the YAML file",
    )
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    started = perf_counter()
    try:
        cfg = load_config(args.config)
        if args.protocol is not None:
            cfg["protocol"] = args.protocol
        if cfg["protocol"] not in SUPPORTED_PROTOCOLS:
            parser.error(f"Supported protocols: {', '.join(SUPPORTED_PROTOCOLS)}")
        _positive_number("e0_joule", cfg["e0_joule"])
        net, _, _ = build(cfg, SeedSequence(args.seed))
        simulate(cfg, net, create_protocol(cfg["protocol"]))
        _write_result(args.output, _result_row(cfg, args.seed, net))
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))

    print(f"Wrote {args.output} in {perf_counter() - started:.3f} s")


if __name__ == "__main__":
    main()