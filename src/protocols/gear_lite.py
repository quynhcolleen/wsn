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