"""Run a single WSN scenario and export its measurements."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from fractions import Fraction
from functools import partial
from math import inf, isfinite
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
from .protocols.base import ControlReceipt, DiscoveryOutcome, Protocol
from .protocols.mte import MTE
from .protocols.shortest_hop import ShortestHop
from .protocols.gear_lite import GearLite
from .timing import RECORD_OUTCOME, START_WORK, ScheduledEvent, SimulationEnvironment

SUPPORTED_PROTOCOLS = ("shortest_hop", "mte", "aodv", "gear_lite")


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
    if name == "gear_lite":
        return GearLite()
    raise ValueError(f"Unsupported protocol: {name}")


def simulate(
    cfg: dict, net: Network, protocol: Protocol, *, until_s: float | Fraction | None = None,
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
    if until_s is None:
        if not any(node.alive and isfinite(node.e_res) for node in sensors):
            raise ValueError("until_s is required without a live sensor with finite energy")
        time_limit = inf
    elif isinstance(until_s, Fraction):
        if until_s <= 0:
            raise ValueError("until_s must be a finite, positive number")
        time_limit = until_s
    else:
        _positive_number("until_s", until_s)
        time_limit = Fraction(str(until_s))

    env = SimulationEnvironment()
    metrics = net.metrics
    round_interval = Fraction(str(interval))
    radio_bitrate = Fraction(str(bitrate))
    data_airtime = bits / radio_bitrate
    radio = {key: cfg["radio"][key] for key in RADIO_FIELDS}
    for node in net.nodes.values():
        node.radio = simpy.Resource(env, capacity=1)
    if net.config is None:
        net.config = cfg
    net.now = 0.0
    protocol.setup(net)

    def at_cutoff() -> bool:
        return metrics.fnd_s is not None or env.now >= time_limit

    def record_outcome(receiver: Node, pkt: Packet, _event: simpy.Event) -> None:
        if receiver.id == net.sink_id:
            metrics.on_deliver(pkt, float(env.now))
        elif not receiver.alive:
            metrics.on_drop("dead")
        elif pkt.ttl == 0:
            metrics.on_drop("ttl")

    def send_control(sender: Node, receiver: Node | None, size: int, control_radio: dict):
        if at_cutoff():
            return False
        with sender.radio.request() as request:
            yield request
            completion_order = env.reserve_order()
            yield ScheduledEvent(env, START_WORK)
            if at_cutoff() or not sender.alive or (receiver is not None and not receiver.alive):
                return False
            yield ScheduledEvent(
                env, simpy.events.NORMAL, delay=size / radio_bitrate, order=completion_order,
            )
            net.now = float(env.now)
            metrics.control_tx_bits += size
            received = tuple(
                i for i in (sender.neighbors if receiver is None else [receiver.id])
                if net.nodes[i].alive
            )
            for dead in net.spend_control(sender, receiver, size, radio=control_radio, now=env.now):
                protocol.on_node_death(net, dead)
        return ControlReceipt(received)

    def send_data(node: Node, pkt: Packet, completion_order: int):
        net.now = float(env.now)
        next_id = protocol.forwarding_hop(node, pkt, env.now)
        if at_cutoff():
            return None
        if next_id is None or next_id in pkt.visited:
            metrics.on_drop(pkt.drop_reason or "no_route")
            return None
        receiver = net.nodes[next_id]
        if not receiver.alive:
            metrics.on_drop("dead")
            return None

        yield ScheduledEvent(env, simpy.events.NORMAL, delay=data_airtime, order=completion_order)

        now = env.now
        net.now = float(now)
        metrics.data_tx_bits += pkt.bits
        sender_died = net.spend_tx(node, receiver, pkt.bits, radio=radio, kind="data", now=now)
        receiver_died = net.spend_rx(receiver, pkt.bits, e_elec=radio["e_elec"], kind="data", now=now)
        if sender_died:
            protocol.on_node_death(net, node)
        if receiver_died:
            protocol.on_node_death(net, receiver)
        return receiver

    def forward(node: Node, pkt: Packet):
        while not at_cutoff():
            with node.radio.request() as request:
                yield request
                if at_cutoff():
                    return
                completion_order = env.reserve_order()
                yield ScheduledEvent(env, START_WORK)
                if at_cutoff():
                    return
                if not node.alive:
                    metrics.on_drop("dead")
                    return

                discovery = protocol.prepare_route(node, pkt, env, send_control)
                if discovery is None:
                    receiver = yield from send_data(node, pkt, completion_order)

            if discovery is not None:
                result = yield discovery
                if result is DiscoveryOutcome.UNREACHABLE:
                    metrics.on_drop("no_route")
                    return
                if result is DiscoveryOutcome.INTERRUPTED:
                    return
                continue
            if receiver is None:
                return

            pkt.ttl -= 1
            pkt.path.append(receiver.id)
            pkt.visited.add(receiver.id)
            outcome = ScheduledEvent(env, RECORD_OUTCOME)
            outcome.callbacks.append(partial(record_outcome, receiver, pkt))
            if receiver.id == net.sink_id or not receiver.alive or pkt.ttl == 0:
                return
            node = receiver

    def start_round(
        round_index: int, packets: list[tuple[Node, Packet]], _event: simpy.Event,
    ) -> None:
        if at_cutoff():
            return
        now = float(env.now)
        net.now = now
        protocol.on_round(net, now, round_index=round_index, env=env, send_control=send_control)
        if at_cutoff():
            return
        for node, pkt in packets:
            if node.alive:
                metrics.on_generate(pkt)

    def generate_rounds():
        round_index = 0
        while not at_cutoff():
            yield env.timeout(round_interval)
            if at_cutoff():
                return
            round_index += 1
            now = float(env.now)
            packets = [(node, Packet(node.id, now, bits, ttl)) for node in sensors if node.alive]
            start = ScheduledEvent(env, START_WORK)
            start.callbacks.append(partial(start_round, round_index, packets))
            for node, pkt in packets:
                env.process(forward(node, pkt))

    env.process(generate_rounds())
    deadline = time_limit
    while (next_time := env.peek()) < inf and next_time <= deadline:
        env.step()
        if metrics.fnd_s is not None:
            deadline = min(deadline, env.now)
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
        "alpha": cfg["gear_lite"]["alpha"] if cfg["protocol"] == "gear_lite" else None,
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


def write_results(path: Path, rows: list[dict]) -> None:
    """Atomically publish the complete set of result rows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", dir=path.parent, encoding="utf-8", newline="", delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            if rows:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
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
        cfg = load_config(args.config, protocol_override=args.protocol)
        if cfg["protocol"] not in SUPPORTED_PROTOCOLS:
            parser.error(f"Supported protocols: {', '.join(SUPPORTED_PROTOCOLS)}")
        _positive_number("e0_joule", cfg["e0_joule"])
        net, _, _ = build(cfg, SeedSequence(args.seed))
        protocol = create_protocol(cfg["protocol"])
        simulate(cfg, net, protocol)
        if isinstance(protocol, AODV):
            aodv = dict(
                cfg.get("aodv", {}),
                rreq_bits=protocol.rreq_bits,
                rrep_bits=protocol.rrep_bits,
                route_timeout_s=protocol.route_timeout_s,
            )
            cfg = dict(cfg, aodv=aodv)
        write_results(args.output, [_result_row(cfg, args.seed, net)])
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))

    print(f"Wrote {args.output} in {perf_counter() - started:.3f} s")


if __name__ == "__main__":
    main()
