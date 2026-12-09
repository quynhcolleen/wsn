"""GEAR-based routing: greedy progress to the sink weighted by residual energy."""

from __future__ import annotations

from math import dist, inf, isfinite

from ..network import Network, Node, Packet
from .base import Protocol

DEFAULTS = {"alpha": 0.5, "energy_threshold": 0.2, "penalty": 0.2}


class GearLite(Protocol):
    def __init__(self, *, alpha=None, energy_threshold=None, penalty=None, e0=None) -> None:
        self._overrides = {"alpha": alpha, "energy_threshold": energy_threshold, "penalty": penalty}
        self._override_e0 = e0
        self.learned: dict[int, float] = {}

    def setup(self, net: Network) -> None:
        self.network = net
        cfg = net.config or {}
        gear = cfg.get("gear_lite", {})
        for key, default in DEFAULTS.items():
            value = self._overrides[key]
            setattr(self, key, float(value if value is not None else 
    gear.get(key, default)))
        self.e0 = float(self._override_e0 if self._override_e0 is not None else cfg.get("e0_joule", 0.5))
        sink = net.nodes[net.sink_id].position
        self.d_sink = {i: dist(node.position, sink) for i, node in net.nodes.items()}
        self.learned = {i: 0.0 for i in net.nodes}
    def _energy_fraction(self, j: int) -> float:
        e_res = self.network.nodes[j].e_res
        return 1.0 if not isfinite(e_res) else e_res / self.e0

    def _cost(self, i: int, j: int) -> float:
        return (self.alpha * self.d_sink[j] / self.d_sink[i]
                + (1 - self.alpha) * (1 - self._energy_fraction(j))
                + self.learned[j])