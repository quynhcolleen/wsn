"""Simplified reactive AODV routing protocol."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from ..config import RADIO_FIELDS
from ..network import Network, Node, Packet
from ..radio import E_ELEC, EPS_FS, EPS_MP
from .base import Protocol

DEFAULT_RREQ_BITS = 192   # 24 bytes (RFC 3561)
DEFAULT_RREP_BITS = 160   # 20 bytes (RFC 3561)
DEFAULT_ROUTE_TIMEOUT_S = 300.0


@dataclass(frozen=True)
class RouteEntry:
    next_hop: int
    hop_count: int
    expire_at: float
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
        self.rreq_seq = 0
        self.discoveries = 0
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
        if self._override_radio is not None:
            self.radio = dict(self._override_radio)
        elif "radio" in cfg:
            self.radio = {key: cfg["radio"][key] for key in RADIO_FIELDS}
        else:
            self.radio = {"e_elec": E_ELEC, "eps_fs": EPS_FS, "eps_mp": EPS_MP}

        self.routes = {}
        self.rreq_seq = 0
        self.discoveries = 0
        self.rreq_broadcasts = 0

    def discover(self, src: int) -> RouteEntry | None:
        """Flood an RREQ from src and unicast an RREP back along the first path to sink."""
        src_node = self.network.nodes[src]
        if not src_node.alive or src == self.network.sink_id:
            return None

        now = self.network.now
        self.rreq_seq += 1
        self.discoveries += 1

        parent: dict[int, int] = {}
        seen: set[int] = {src}
        queue: deque[int] = deque([src])

        while queue:
            u = queue.popleft()
            u_node = self.network.nodes[u]
            if not u_node.alive:
                continue

            self.rreq_broadcasts += 1
            died = self.network.spend_broadcast(
                u_node, self.rreq_bits, radio=self.radio, kind="ctrl", now=now,
            )
            for dead_node in died:
                self.on_node_death(self.network, dead_node)

            edges = self.network.graph[u]
            ordered_neighbors = sorted(u_node.neighbors, key=lambda v: (edges[v]["d"], v))
            for v in ordered_neighbors:
                v_node = self.network.nodes[v]
                if not v_node.alive or v in seen:
                    continue
                seen.add(v)
                parent[v] = u
                if v != self.network.sink_id:
                    queue.append(v)

        if self.network.sink_id not in parent:
            return None

        path = [self.network.sink_id]
        curr = self.network.sink_id
        while curr != src:
            curr = parent[curr]
            path.append(curr)
        path.reverse()

        for idx in range(len(path) - 1, 0, -1):
            sender = self.network.nodes[path[idx]]
            receiver = self.network.nodes[path[idx - 1]]
            if (sender.id != self.network.sink_id and not sender.alive) or not receiver.alive:
                return None
            sender_died = self.network.spend_tx(
                sender, receiver, self.rrep_bits, radio=self.radio, kind="ctrl", now=now,
            )
            receiver_died = self.network.spend_rx(
                receiver, self.rrep_bits, e_elec=self.radio["e_elec"], kind="ctrl", now=now,
            )
            if sender_died:
                self.on_node_death(self.network, sender)
            if receiver_died:
                self.on_node_death(self.network, receiver)
            if not receiver.alive:
                return None

        if any(not self.network.nodes[node_id].alive for node_id in path[:-1]):
            return None

        next_hops = {path[i]: path[i + 1] for i in range(len(path) - 1)}
        entry = RouteEntry(
            next_hop=path[1],
            hop_count=len(path) - 1,
            expire_at=now + self.route_timeout_s,
            path=tuple(path),
            next_hops=next_hops,
        )
        self.routes[src] = entry
        return entry

    def next_hop(self, node: Node, pkt: Packet) -> int | None:
        if not node.alive or node.id == self.network.sink_id:
            return None

        now = self.network.now
        route = self.routes.get(pkt.source_id)
        if route is not None and now >= route.expire_at:
            del self.routes[pkt.source_id]
            route = None

        if route is None:
            if node.id != pkt.source_id:
                return None
            route = self.discover(node.id)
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