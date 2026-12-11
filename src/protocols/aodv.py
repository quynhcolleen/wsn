"""Simplified reactive AODV routing protocol."""

from __future__ import annotations

from collections.abc import Callable
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

import simpy

from ..config import RADIO_FIELDS
from ..network import Network, Node, Packet
from ..radio import E_ELEC, EPS_FS, EPS_MP
from ..timing import RECORD_OUTCOME, ScheduledEvent, SimulationEnvironment
from .base import ControlSender, DiscoveryOutcome, Protocol

DEFAULT_RREQ_BITS = 192
DEFAULT_RREP_BITS = 160
DEFAULT_ROUTE_TIMEOUT_S = 300.0


@dataclass(frozen=True)
class RouteEntry:
    next_hop: int
    hop_count: int
    expire_at: Fraction
    path: tuple[int, ...]
    next_hops: dict[int, int]


class AODV(Protocol):
    def __init__(
        self,
        *,
        rreq_bits: int | None = None,
        rrep_bits: int | None = None,
        route_timeout_s: float | None = None,
        radio: dict | None = None,
    ) -> None:
        self._override_rreq_bits = rreq_bits
        self._override_rrep_bits = rrep_bits
        self._override_timeout_s = route_timeout_s
        self._override_radio = radio
        self.routes: dict[int, RouteEntry] = {}
        self._pending_discoveries: dict[int, simpy.Process] = {}
        self.rreq_seq = 0
        self.discoveries = 0
        self.discoveries_by_source: Counter[int] = Counter()
        self.rreq_broadcasts = 0

    def setup(self, net: Network) -> None:
        self.network = net
        cfg = net.config or {}
        aodv_cfg = cfg.get("aodv", {})
        self.rreq_bits = (
            self._override_rreq_bits
            if self._override_rreq_bits is not None
            else int(aodv_cfg.get("rreq_bits", DEFAULT_RREQ_BITS))
        )
        self.rrep_bits = (
            self._override_rrep_bits
            if self._override_rrep_bits is not None
            else int(aodv_cfg.get("rrep_bits", DEFAULT_RREP_BITS))
        )
        self.route_timeout_s = (
            self._override_timeout_s
            if self._override_timeout_s is not None
            else float(aodv_cfg.get("route_timeout_s", DEFAULT_ROUTE_TIMEOUT_S))
        )
        for name, size in (("rreq_bits", self.rreq_bits), ("rrep_bits", self.rrep_bits)):
            if type(size) is not int or size <= 0:
                raise ValueError(f"aodv.{name} must be a positive integer")
        if not isfinite(self.route_timeout_s) or self.route_timeout_s <= 0:
            raise ValueError("aodv.route_timeout_s must be finite and positive")
        self._route_timeout = Fraction(str(self.route_timeout_s))
        if self._override_radio is not None:
            self.radio = dict(self._override_radio)
        elif "radio" in cfg:
            self.radio = {key: cfg["radio"][key] for key in RADIO_FIELDS}
        else:
            self.radio = {"e_elec": E_ELEC, "eps_fs": EPS_FS, "eps_mp": EPS_MP}

        self.routes = {}
        self._pending_discoveries.clear()
        self.rreq_seq = 0
        self.discoveries = 0
        self.discoveries_by_source.clear()
        self.rreq_broadcasts = 0

    def _find_path(
        self, src: int, env: SimulationEnvironment, send_control: ControlSender, stopped: Callable[[], bool],
    ):
        net = self.network
        parents = {src: src}
        arrivals: dict[int, tuple[float, int]] = {}
        arrived = env.event()
        outstanding = 0
        interrupted = False

        def finish_if_exhausted() -> None:
            if outstanding == 0 and not arrivals and not arrived.triggered:
                if interrupted or stopped():
                    arrived.succeed(DiscoveryOutcome.INTERRUPTED)
                else:
                    arrived.succeed(DiscoveryOutcome.UNREACHABLE)

        def relay(node_id: int) -> None:
            nonlocal outstanding
            outstanding += 1
            env.process(broadcast(node_id))

        def resolve_arrivals(_event: simpy.Event) -> None:
            if not stopped():
                for receiver_id, (_, sender_id) in arrivals.items():
                    if not net.nodes[receiver_id].alive:
                        continue
                    parents[receiver_id] = sender_id
                    if receiver_id == net.sink_id:
                        arrived.succeed(DiscoveryOutcome.READY)
                    else:
                        relay(receiver_id)
            arrivals.clear()
            finish_if_exhausted()

        def broadcast(node_id: int):
            nonlocal outstanding, interrupted
            node = net.nodes[node_id]
            sent = yield from send_control(node, None, self.rreq_bits, self.radio)
            if sent:
                self.rreq_broadcasts += 1
                if not stopped():
                    batch_scheduled = bool(arrivals)
                    neighbors = sorted(node.neighbors, key=lambda i: (net.graph[node_id][i]["d"], i))
                    for neighbor in neighbors:
                        if neighbor in parents or not net.nodes[neighbor].alive:
                            continue
                        rank = (net.graph[node_id][neighbor]["d"], node_id)
                        if neighbor not in arrivals or rank < arrivals[neighbor]:
                            arrivals[neighbor] = rank
                    if arrivals and not batch_scheduled:
                        ScheduledEvent(env, RECORD_OUTCOME).callbacks.append(resolve_arrivals)
            else:
                interrupted = True
            outstanding -= 1
            finish_if_exhausted()

        relay(src)
        outcome = yield arrived
        if outcome is not DiscoveryOutcome.READY:
            return outcome
        path = [net.sink_id]
        while path[-1] != src:
            path.append(parents[path[-1]])
        return tuple(reversed(path))

    def _discover(
        self, src: int, env: SimulationEnvironment, send_control: ControlSender, *, stop_on_death: bool = True,
    ):
        net = self.network
        if src == net.sink_id or not net.nodes[src].alive:
            return DiscoveryOutcome.INTERRUPTED

        def stopped() -> bool:
            return stop_on_death and net.metrics.fnd_s is not None

        self.rreq_seq += 1
        self.discoveries += 1
        self.discoveries_by_source[src] += 1
        path = yield from self._find_path(src, env, send_control, stopped)
        if isinstance(path, DiscoveryOutcome):
            return path

        next_hops = dict(zip(path, path[1:]))
        for receiver_id, sender_id in reversed(tuple(next_hops.items())):
            sent = yield from send_control(net.nodes[sender_id], net.nodes[receiver_id], self.rrep_bits, self.radio)
            if not sent:
                return DiscoveryOutcome.INTERRUPTED
            yield ScheduledEvent(env, RECORD_OUTCOME)
            if stopped() or not net.nodes[receiver_id].alive:
                return DiscoveryOutcome.INTERRUPTED

        if any(not net.nodes[node_id].alive for node_id in path[:-1]):
            return DiscoveryOutcome.INTERRUPTED

        self.routes[src] = RouteEntry(
            next_hop=path[1],
            hop_count=len(path) - 1,
            expire_at=env.now + self._route_timeout,
            path=path,
            next_hops=next_hops,
        )
        return DiscoveryOutcome.READY

    def discover(self, src: int) -> RouteEntry | None:
        """Resolve a route synchronously for callers outside the simulator."""
        env = SimulationEnvironment(Fraction(str(self.network.now)))

        def send_immediately(sender: Node, receiver: Node | None, size: int, radio: dict):
            net = self.network
            if not sender.alive or (receiver is not None and not receiver.alive):
                return False
            yield env.timeout(0)
            for dead in net.spend_control(sender, receiver, size, radio=radio, now=net.now):
                self.on_node_death(net, dead)
            return True

        process = env.process(self._discover(src, env, send_immediately, stop_on_death=False))
        env.run()
        return self.routes[src] if process.value is DiscoveryOutcome.READY else None

    def _cached_route(self, src: int, now: Fraction) -> RouteEntry | None:
        route = self.routes.get(src)
        if route is not None and now >= route.expire_at:
            del self.routes[src]
            return None
        return route

    def prepare_route(
        self, node: Node, pkt: Packet, env: SimulationEnvironment, send_control: ControlSender,
    ) -> simpy.Event | None:
        src = pkt.source_id
        if node.id != src or self._cached_route(src, env.now) is not None:
            return None
        pending = self._pending_discoveries.get(src)
        if pending is None:
            pending = env.process(self._discover(src, env, send_control))
            self._pending_discoveries[src] = pending
            pending.callbacks.append(lambda _: self._pending_discoveries.pop(src, None))
        return pending

    def next_hop(self, node: Node, pkt: Packet) -> int | None:
        if not node.alive or node.id == self.network.sink_id:
            return None
        route = self._cached_route(pkt.source_id, Fraction(str(self.network.now)))
        if route is None and node.id == pkt.source_id:
            route = self.discover(node.id)
        return self._hop_on_route(node, pkt, route)

    def forwarding_hop(self, node: Node, pkt: Packet, now: Fraction) -> int | None:
        return self._hop_on_route(node, pkt, self._cached_route(pkt.source_id, now))

    def _hop_on_route(self, node: Node, pkt: Packet, route: RouteEntry | None) -> int | None:
        if route is None:
            return None
        nxt = route.next_hops.get(node.id)
        if nxt is None or not self.network.nodes[nxt].alive:
            self.routes.pop(pkt.source_id, None)
            return None
        return nxt

    def on_node_death(self, net: Network, node: Node) -> None:
        if node.id == net.sink_id:
            return
        invalidated = [
            src for src, route in self.routes.items()
            if node.id in route.path
        ]
        for src in invalidated:
            del self.routes[src]
