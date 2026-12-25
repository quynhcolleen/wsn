from __future__ import annotations

from collections import Counter
from math import dist

import simpy

from ..config import RADIO_FIELDS
from ..network import Network, Node, Packet
from ..timing import SimulationEnvironment
from .base import ControlSender, DiscoveryOutcome, Protocol

DEFAULTS = {"relay_frames": 30, "request_bits": 200, "reply_bits": 200}


def arpees_settings(config: dict) -> dict[str, int]:
    settings = config.get("arpees", {})
    if not isinstance(settings, dict):
        raise ValueError("arpees must be a mapping")
    unknown = sorted(set(settings) - set(DEFAULTS))
    if unknown:
        raise ValueError(f"unknown field arpees.{unknown[0]}")
    for key, value in settings.items():
        if type(value) is not int or value <= 0:
            raise ValueError(f"arpees.{key} must be a positive integer")
    return {**DEFAULTS, **settings}


class Arpees(Protocol):
    def setup(self, net: Network) -> None:
        self.network = net
        cfg = net.config or {}
        settings = arpees_settings(cfg)
        self.relay_frames = settings["relay_frames"]
        self.request_bits = settings["request_bits"]
        self.reply_bits = settings["reply_bits"]
        self.radio = {key: cfg["radio"][key] for key in RADIO_FIELDS}
        sink = net.nodes[net.sink_id].position
        self.d_sink = {i: dist(node.position, sink) for i, node in net.nodes.items()}
        self.relays: dict[int, int] = {}
        self.requests: Counter[int] = Counter()
        self._pending: dict[int, simpy.Process] = {}

    def on_round(
        self, net: Network, now: float, *, round_index: int,
        env: SimulationEnvironment, send_control: ControlSender,
    ) -> None:
        if (round_index - 1) % self.relay_frames == 0:
            self.relays.clear()

    def score(self, i: int, j: int, energy: float) -> float:
        to_sink, from_relay = self.d_sink[i], self.d_sink[j]
        progress = self.network.graph[i][j]["d"]**2 + to_sink**2 - from_relay**2
        return energy * progress / (2 * to_sink * from_relay)

    def choose(self, i: int, replies: dict[int, float]) -> int:
        links = self.network.graph[i]
        return min(replies, key=lambda j: (-self.score(i, j, replies[j]), links[j]["d"], j))

    def prepare_route(
        self, node: Node, pkt: Packet, env: SimulationEnvironment, send_control: ControlSender,
    ) -> simpy.Event | None:
        i = node.id
        if self.next_hop(node, pkt) is not None:
            return None
        if i not in self._pending:
            self._pending[i] = env.process(self._select(node, env, send_control))
            self._pending[i].callbacks.append(lambda _: self._pending.pop(i))
        return self._pending[i]

    def _select(self, node: Node, env: SimulationEnvironment, send_control: ControlSender):
        net = self.network
        self.requests[node.id] += 1
        sent = yield from send_control(node, None, self.request_bits, self.radio)
        if not sent:
            return DiscoveryOutcome.INTERRUPTED

        replies: dict[int, float] = {}
        refused = False

        def reply(neighbor: Node):
            nonlocal refused
            energy = neighbor.e_res
            answered = yield from send_control(neighbor, node, self.reply_bits, self.radio)
            if answered:
                replies[neighbor.id] = energy
            elif env.now >= net.time_limit:
                refused = True

        yield env.all_of([env.process(reply(net.nodes[j])) for j in sent.receivers])
        if net.stopped or refused or not node.alive:
            return DiscoveryOutcome.INTERRUPTED
        usable = {j: energy for j, energy in replies.items() if net.nodes[j].alive}
        if not usable:
            return DiscoveryOutcome.UNREACHABLE
        self.relays[node.id] = self.choose(node.id, usable)
        return DiscoveryOutcome.READY

    def next_hop(self, node: Node, pkt: Packet) -> int | None:
        if self.network.sink_id in node.neighbors:
            return self.network.sink_id
        return self.relays.get(node.id)

    def on_node_death(self, net: Network, node: Node) -> None:
        self.relays = {i: j for i, j in self.relays.items() if j != node.id}
