from __future__ import annotations

import argparse
import csv
import gzip
import json
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from math import dist, inf
from pathlib import Path

import networkx as nx
from numpy.random import SeedSequence

from .config import RADIO_FIELDS, load_config
from .extended import CONFIG, PROTOCOL_NAMES, PROTOCOLS, setting_configs
from .final import scenario_base
from .network import Network, Node, build
from .protocols.aodv import AODV
from .protocols.arpees import Arpees
from .protocols.gear_lite import GearLite
from .radio import e_rx, e_tx
from .run import simulate
from .sprint7_batch import ALPHAS, ROOT

OUTPUT = ROOT.parent / "mophongwsn/src/data"
MEASUREMENTS = ROOT / "results/final/measurements.csv"
RESULTS = "results"
EXAMPLE = {
    "S": (0, 20), "B": (23, 14), "A": (20, 32), "F": (47, 7), "C": (50, 38), "E": (41, 20), "D": (41, 31),
    "sink": (60, 20),
}
NAMES = list(EXAMPLE)
EXAMPLE_ALPHAS = tuple(sorted({*ALPHAS, 0.25}))
OFF_AT_S = 600
LIFETIME_SEEDS = (106, 112, 114)
LIFETIME_SCENARIOS = ("default", "nodes50", "nodes200", "battery2")
LOOP_SEED = 103
DATA, QUERY, REPLY, REFUSED = range(4)
ENERGY_STEPS = 10_000
SCORE_SCALE = 1_000_000
MICRO = 1_000_000


def example_network(cfg: dict) -> Network:
    positions = {i: tuple(map(float, EXAMPLE[name])) for i, name in enumerate(NAMES)}
    sink = NAMES.index("sink")
    graph = nx.Graph()
    graph.add_nodes_from(positions)
    for a, first in positions.items():
        for b, second in positions.items():
            if a < b and dist(first, second) <= cfg["radius_m"]:
                graph.add_edge(a, b, d=dist(first, second))
    nodes = {i: Node(i, position, inf if i == sink else cfg["e0_joule"], sorted(graph[i]))
             for i, position in positions.items()}
    return Network(nodes, graph, sink, radius_m=float(cfg["radius_m"]), config=cfg)


class Recorder:
    def __init__(self, cfg: dict, net: Network, protocol, *, control: bool, watch: int | None = None,
                 off: int | None = None, until_partition: bool = False) -> None:
        self.cfg, self.net, self.protocol = cfg, net, protocol
        self.control, self.watch, self.off = control, watch, off
        self.until_partition, self.closed = until_partition, False
        self.interval = cfg["send_interval_s"]
        self.sensors = [i for i in net.nodes if i != net.sink_id]
        self.events: dict[int, list[tuple[int, ...]]] = {}
        self.energy: list[list[int]] = []
        self.counts: list[tuple[int, int, int]] = []
        self.choices: list[dict] = []
        self.deaths: list[tuple[int, int]] = []
        self.carrying: dict[int, int] = {}
        self.owner: int | None = None
        self._watch_radio()
        self._watch_protocol()

    def _add(self, start: Fraction, bits: int, sender: int, receiver: int, kind: int, owner: int) -> None:
        index = int(start // self.interval)
        offset = round((start - index * self.interval) * MICRO)
        length = round(Fraction(bits, self.cfg["bitrate_bps"]) * MICRO)
        self.events.setdefault(index, []).append((offset, length, sender, receiver, kind, owner))

    def _watch_radio(self) -> None:
        net, spend = self.net, self.net._spend
        unicast, broadcast = net.spend_unicast, net.spend_broadcast
        bitrate = self.cfg["bitrate_bps"]

        def record_unicast(sender, receiver, bits, **options):
            start = Fraction(options["now"]) - Fraction(bits, bitrate)
            if options["kind"] == "data":
                self._add(start, bits, sender.id, receiver.id, DATA, self.carrying[sender.id])
            elif self.control:
                self._add(start, bits, sender.id, receiver.id, REPLY, self._owner(sender))
            return unicast(sender, receiver, bits, **options)

        def record_broadcast(sender, bits, **options):
            if self.control:
                start = Fraction(options["now"]) - Fraction(bits, bitrate)
                self._add(start, bits, sender.id, -1, QUERY, self._owner(sender))
            return broadcast(sender, bits, **options)

        def record_spend(node, cost, kind, now):
            died = spend(node, cost, kind, now)
            if died:
                self.deaths.append((round(Fraction(now) * MICRO), node.id))
            return died

        net.spend_unicast, net.spend_broadcast, net._spend = record_unicast, record_broadcast, record_spend

    def _owner(self, sender: Node) -> int:
        return sender.id if self.owner is None else self.owner

    def _owned(self, owner: int, send_control):
        def send(*args):
            steps, value = send_control(*args), None
            while True:
                self.owner = owner
                try:
                    event = steps.send(value)
                except StopIteration as finished:
                    return finished.value
                finally:
                    self.owner = None
                value = yield event
        return send

    def _watch_protocol(self) -> None:
        protocol, net = self.protocol, self.net
        on_round, forwarding_hop = protocol.on_round, protocol.forwarding_hop

        def record_round(network, now, *, round_index, env, send_control):
            self._sample()
            if self.until_partition and net.metrics.partition_s is not None:
                self.closed = net.stopped = True
                return
            if self.off is not None and now >= OFF_AT_S and net.nodes[self.off].alive:
                net.nodes[self.off].alive = False
                protocol.on_node_death(net, net.nodes[self.off])
            on_round(network, now, round_index=round_index, env=env, send_control=send_control)

        def record_hop(node, pkt, now):
            own = node.id == self.watch == pkt.source_id
            scores = self._scores(node.id) if own else {}
            chosen = forwarding_hop(node, pkt, now)
            self.carrying[node.id] = pkt.source_id
            if chosen is None or chosen in pkt.visited:
                self._add(Fraction(now), 0, node.id, -1 if chosen is None else chosen, REFUSED, pkt.source_id)
            if own:
                self.choices.append(dict(round=int(now // self.interval), chosen=chosen, scores=scores))
            return chosen

        protocol.on_round, protocol.forwarding_hop = record_round, record_hop
        if isinstance(protocol, AODV):
            discover = protocol._discover
            protocol._discover = lambda src, env, send: discover(src, env, self._owned(src, send))
        if isinstance(protocol, Arpees):
            select, choose = protocol._select, protocol.choose
            protocol._select = lambda node, env, send: select(node, env, self._owned(node.id, send))
            self.replies: dict[int, dict[int, float]] = {}

            def record_choice(i, replies):
                self.replies[i] = dict(replies)
                return choose(i, replies)

            protocol.choose = record_choice

    def _scores(self, i: int) -> dict[int, tuple[float, bool]]:
        protocol, nodes = self.protocol, self.net.nodes
        if isinstance(protocol, Arpees):
            return {j: (protocol.score(i, j, energy), True) for j, energy in self.replies.get(i, {}).items()}
        if not isinstance(protocol, GearLite):
            return {}
        closer = [j for j in nodes[i].neighbors if nodes[j].alive and protocol.d_sink[j] < protocol.d_sink[i]]
        strong = [j for j in closer if protocol._energy_fraction(i, j) >= protocol.energy_threshold]
        return {j: (protocol._cost(i, j), not strong or j in strong) for j in closer}

    def _sample(self) -> None:
        metrics, full = self.net.metrics, self.cfg["e0_joule"]
        self.energy.append([round(self.net.nodes[i].e_res / full * ENERGY_STEPS) for i in self.sensors])
        self.counts.append((metrics.generated, metrics.delivered, sum(metrics.drops.values())))

    def result(self) -> dict:
        if not self.closed:
            self._sample()
        metrics = self.net.metrics
        patterns: dict[tuple, int] = {}
        rounds = []
        for index in range(1, len(self.energy)):
            key = tuple(self._columns(sorted(self.events.get(index, []))))
            rounds.append(patterns.setdefault(key, len(patterns)))
        return dict(
            fnd=metrics.fnd_s, partition=metrics.partition_s,
            generated=metrics.generated, delivered=metrics.delivered,
            dropped=sum(metrics.drops.values()),
            deaths=[list(item) for item in self.deaths],
            patterns=[{name: list(column) for name, column in key} for key in patterns],
            rounds=rounds,
            energy=[steps(column) for column in zip(*self.energy)],
            counts=[steps(column) for column in zip(*self.counts)],
            choices=self._choice_columns(),
        )

    def _columns(self, events: list[tuple[int, ...]]):
        fields = ("at", "length", "from", "to", "kind", "owner")
        for name, column in zip(fields, zip(*events)):
            if name == "at":
                yield name, tuple(steps(column))
            elif name == "length" and not self.control:
                continue
            else:
                yield name, column

    def _choice_columns(self) -> dict:
        candidates = sorted({j for choice in self.choices for j in choice["scores"]})
        return dict(
            round=steps([choice["round"] for choice in self.choices]),
            chosen=[-1 if choice["chosen"] is None else choice["chosen"] for choice in self.choices],
            scores={str(j): [round(choice["scores"][j][0] * SCORE_SCALE) if j in choice["scores"] else -1
                             for choice in self.choices] for j in candidates},
            barred={str(j): [n for n, choice in enumerate(self.choices)
                             if j in choice["scores"] and not choice["scores"][j][1]] for j in candidates},
        )


def steps(values) -> list[int]:
    values = list(values)
    return [value - before for value, before in zip(values, [0, *values])]


def example_config(protocol: str, alpha: float = 0.25) -> dict:
    cfg = setting_configs(load_config(CONFIG), "default")[protocol]
    if protocol == "gear_lite":
        cfg["gear_lite"]["alpha"] = alpha
    return cfg


def example_run(protocol: str, alpha: float = 0.25, off: int | None = None) -> dict:
    cfg = example_config(protocol, alpha)
    net = example_network(cfg)
    recorder = Recorder(cfg, net, PROTOCOLS[protocol](), control=True, watch=NAMES.index("S"), off=off)
    simulate(cfg, net, recorder.protocol)
    return recorder.result()


def large_config(scenario: str, protocol: str) -> dict:
    return setting_configs(scenario_base(load_config(CONFIG), scenario), "default")[protocol]


def large_run(scenario: str, protocol: str, seed: int, until_partition: bool) -> dict:
    cfg = large_config(scenario, protocol)
    net, _, traffic = build(cfg, SeedSequence(seed))
    recorder = Recorder(cfg, net, PROTOCOLS[protocol](), control=False, until_partition=until_partition)
    simulate(cfg, net, recorder.protocol, stop_at="disconnected" if until_partition else "first_death", rng=traffic)
    return recorder.result()


def layout(cfg: dict, net: Network) -> dict:
    return dict(
        positions=[[round(value, 3) for value in net.nodes[i].position] for i in net.nodes],
        sink=net.sink_id, radius=cfg["radius_m"], interval=cfg["send_interval_s"], e0=cfg["e0_joule"],
        links=[dict(a=a, b=b) for a, b in net.graph.edges],
    )


def example_layout() -> dict:
    cfg = example_config("mte")
    net = example_network(cfg)
    radio = {key: cfg["radio"][key] for key in RADIO_FIELDS}
    received = e_rx(cfg["packet_bits"], e_elec=radio["e_elec"])
    links = [dict(a=a, b=b, d=round(data["d"], 2),
                  uj=round((e_tx(cfg["packet_bits"], data["d"], **radio) + received) * 1e6, 2))
             for a, b, data in net.graph.edges(data=True)]
    return dict(layout(cfg, net), links=links, names=NAMES, off_at=OFF_AT_S)


def large_layout(scenario: str, seed: int) -> dict:
    cfg = large_config(scenario, "mte")
    return layout(cfg, build(cfg, SeedSequence(seed))[0])


def lifetime_name(scenario: str, seed: int) -> str:
    return f"lifetime-{scenario}-{seed}"


def jobs() -> dict[str, dict[str, tuple]]:
    sensors = [i for i, name in enumerate(NAMES) if name != "sink"]
    return {
        "example": {name: (example_run, name) for name in PROTOCOLS},
        "alpha": {str(alpha): (example_run, "gear_lite", alpha) for alpha in EXAMPLE_ALPHAS},
        "off": {f"{name}:{i}": (example_run, name, 0.25, i) for name in PROTOCOLS for i in sensors},
        "loop": {"arpees": (large_run, "outside", "arpees", LOOP_SEED, False)},
        **{lifetime_name(scenario, seed): {name: (large_run, scenario, name, seed, True) for name in PROTOCOLS}
           for scenario in LIFETIME_SCENARIOS for seed in LIFETIME_SEEDS},
    }


def bundle_layout(name: str) -> dict:
    if name.startswith("lifetime"):
        _, scenario, seed = name.split("-")
        return large_layout(scenario, int(seed))
    return large_layout("outside", LOOP_SEED) if name == "loop" else example_layout()


def expected_cost(name: str, key: str) -> int:
    size = {"lifetime-battery2": 40, "lifetime-nodes200": 30, "lifetime-default": 10, "lifetime-nodes50": 5, "loop": 5}
    return size.get(name.rpartition("-")[0] or name, 1) * {"arpees": 8, "gear_lite": 2}.get(key, 1)


def outcome(row: dict) -> dict:
    return dict(
        fnd=float(row["fnd_s"]), generated=int(row["generated"]), delivered=int(row["delivered"]),
        dropped=int(row["dropped"]), delay=float(row["delay_mean_s"]), hops=float(row["hops_mean"]),
        energy=float(row["e_total_j"]), control=float(row["e_ctrl_j"]),
    )


def example_outcome(protocol: str) -> dict:
    cfg = example_config(protocol)
    net = example_network(cfg)
    simulate(cfg, net, PROTOCOLS[protocol]())
    metrics = net.metrics
    return outcome(dict(
        fnd_s=metrics.fnd_s, generated=metrics.generated, delivered=metrics.delivered,
        dropped=sum(metrics.drops.values()), delay_mean_s=metrics.delay_mean_s, hops_mean=metrics.hops_mean,
        e_total_j=metrics.total_energy_j, e_ctrl_j=metrics.energy_j["ctrl"],
    ))


def outcomes() -> dict[str, dict[str, dict]]:
    found = {lifetime_name(scenario, seed): {} for scenario in LIFETIME_SCENARIOS for seed in LIFETIME_SEEDS}
    with MEASUREMENTS.open(newline="") as file:
        for row in csv.DictReader(file):
            name = lifetime_name(row["scenario"], int(row["seed"]))
            if row["run_kind"] == "lifetime" and name in found:
                dropped = sum(int(row[key]) for key in row if key.startswith("drops_"))
                found[name][row["protocol"]] = outcome(dict(row, dropped=dropped))
    return {"example": {protocol: example_outcome(protocol) for protocol in PROTOCOLS}, **found}


def write_outcomes(path: Path) -> int:
    content = json.dumps(outcomes(), indent=1, allow_nan=False).encode() + b"\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return len(content)


def write_bundle(path: Path, data: dict) -> int:
    content = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    packed = gzip.compress(content, compresslevel=9, mtime=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(packed)
    return len(packed)


def export(output: Path, names: list[str], workers: int) -> dict[str, int]:
    selected = {name: jobs()[name] for name in names}
    order = sorted(((name, key) for name, runs in selected.items() for key in runs),
                   key=lambda item: -expected_cost(*item))
    context = multiprocessing.get_context("spawn")
    sizes = {}
    with ProcessPoolExecutor(workers, mp_context=context) as pool:
        waiting = {(name, key): pool.submit(*selected[name][key]) for name, key in order}
        for name, runs in selected.items():
            data = dict(network=bundle_layout(name), protocols=PROTOCOL_NAMES,
                        runs={key: waiting[name, key].result() for key in runs})
            sizes[name] = write_bundle(output / f"{name}.json.gz", data)
    return sizes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--only", nargs="+", choices=[*jobs(), RESULTS], default=[*jobs(), RESULTS])
    parser.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    args = parser.parse_args()
    sizes = export(args.output, [name for name in args.only if name != RESULTS], args.workers)
    if RESULTS in args.only:
        sizes[RESULTS] = write_outcomes(args.output / f"{RESULTS}.json")
    for name, size in sizes.items():
        print(f"{name}: {size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
