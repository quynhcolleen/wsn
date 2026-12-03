"""Shared interface for routing protocols."""

from abc import ABC, abstractmethod

from ..network import Network, Node, Packet


class Protocol(ABC):
    def setup(self, net: Network) -> None:
        """Initialize per-run routing state."""

    @abstractmethod
    def next_hop(self, node: Node, pkt: Packet) -> int | None:
        """Return a neighboring node ID, or None if the packet has no route."""

    def on_node_death(self, net: Network, node: Node) -> None:
        """Update routing state after a battery is depleted."""

    def on_round(self, net: Network, now: float) -> None:
        """Run any periodic protocol work."""
