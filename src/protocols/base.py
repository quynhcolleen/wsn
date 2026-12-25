"""Shared interface for routing protocols."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Generator
from dataclasses import dataclass
from enum import Enum, auto
from fractions import Fraction

import simpy

from ..network import Network, Node, Packet
from ..timing import SimulationEnvironment


@dataclass(frozen=True)
class ControlReceipt:
    """Receivers alive when a completed control transmission was charged."""

    receivers: tuple[int, ...]


ControlSender = Callable[
    [Node, Node | None, int, dict], Generator[simpy.Event, None, ControlReceipt | bool]
]


class DiscoveryOutcome(Enum):
    READY = auto()
    UNREACHABLE = auto()
    INTERRUPTED = auto()


class Protocol(ABC):
    uses_network_map = False

    def setup(self, net: Network) -> None:
        """Initialize per-run routing state."""

    @abstractmethod
    def next_hop(self, node: Node, pkt: Packet) -> int | None:
        """Return a neighboring node ID, or None if the packet has no route."""

    def prepare_route(
        self, node: Node, pkt: Packet, env: SimulationEnvironment, send_control: ControlSender,
    ) -> simpy.Event | None:
        """Return an event resolving to a DiscoveryOutcome, if discovery is needed."""
        return None

    def forwarding_hop(self, node: Node, pkt: Packet, now: Fraction) -> int | None:
        """Choose a data hop after any timed route discovery."""
        return self.next_hop(node, pkt)

    def on_node_death(self, net: Network, node: Node) -> None:
        """Update routing state after a battery is depleted."""

    def on_round(
        self, net: Network, now: float, *, round_index: int,
        env: SimulationEnvironment, send_control: ControlSender,
    ) -> None:
        """Run any periodic protocol work."""
