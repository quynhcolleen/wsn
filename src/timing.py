"""Event ordering shared by data and control transmissions."""

from itertools import count

import simpy


RECORD_OUTCOME = simpy.events.NORMAL + 1
START_WORK = RECORD_OUTCOME + 1


class SimulationEnvironment(simpy.Environment):
    """Allow an event to reserve its position before entering the calendar."""

    def __init__(self, initial_time=0) -> None:
        super().__init__(initial_time)
        self._event_order = count()

    def reserve_order(self) -> int:
        return next(self._event_order)

    def schedule(self, event, priority=simpy.events.NORMAL, delay=0, *, order=None):
        if order is None:
            order = self.reserve_order()
        # SimPy compares priorities within a timestamp. Keep the phase first.
        super().schedule(event, priority=(priority, order), delay=delay)


class ScheduledEvent(simpy.Event):
    """Schedule a successful event at a chosen phase and calendar position."""

    def __init__(self, env: SimulationEnvironment, priority: int, *, delay=0, order=None) -> None:
        super().__init__(env)
        self._ok = True
        self._value = None
        env.schedule(self, priority=priority, delay=delay, order=order)
