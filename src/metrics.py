"""Record measurements for a single simulation run."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from statistics import mean
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from .network import Packet

EnergyKind = Literal["data", "ctrl"]
DROP_REASONS = ("hole", "ttl", "dead", "no_route")


@dataclass
class Metrics:
    generated: int = 0
    delays_s: list[float] = field(default_factory=list)
    hops: list[int] = field(default_factory=list)
    drops: Counter[str] = field(default_factory=Counter)
    energy_j: dict[EnergyKind, float] = field(
        default_factory=lambda: {"data": 0.0, "ctrl": 0.0}
    )
    deaths: int = 0
    fnd_s: float | None = None
    hnd_s: float | None = None

    def on_generate(self, pkt: Packet) -> None:
        self.generated += 1

    def on_deliver(self, pkt: Packet, now: float) -> None:
        self.delays_s.append(now - pkt.generated_at)
        self.hops.append(len(pkt.path) - 1)

    def on_drop(self, reason: str) -> None:
        self.drops[reason] += 1

    def on_node_death(self, now: float, sensor_count: int) -> None:
        self.deaths += 1
        if self.fnd_s is None:
            self.fnd_s = now
        if self.hnd_s is None and 2 * self.deaths >= sensor_count:
            self.hnd_s = now

    @property
    def delivered(self) -> int:
        return len(self.delays_s)

    @property
    def pdr(self) -> float | None:
        return self.delivered / self.generated if self.generated else None

    @property
    def delay_mean_s(self) -> float | None:
        return mean(self.delays_s) if self.delivered else None

    @property
    def hops_mean(self) -> float | None:
        return mean(self.hops) if self.delivered else None

    @property
    def total_energy_j(self) -> float:
        return sum(self.energy_j.values())
