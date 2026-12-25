"""Cross-domain correlation (Algorithm 3).

An event of one domain (network/host) that has a counterpart of the other
domain within tau seconds is escalated to Critical, and the pair is linked.
Otherwise it stays Medium.
"""
from __future__ import annotations
from collections import deque
from .models import Event


class Correlator:
    def __init__(self, tau_s: float):
        self.tau = tau_s
        self._recent: deque = deque()

    def add(self, event: Event) -> list:
        """Register an event. Returns every event whose level/links changed
        (always includes `event`; may include earlier counterparts)."""
        self._prune(event.ts)
        changed = [event]
        for other in self._recent:
            if other.domain != event.domain and abs(other.ts - event.ts) <= self.tau:
                event.level = "Critical"
                if other.id not in event.correlated_with:
                    event.correlated_with.append(other.id)
                if event.id not in other.correlated_with:
                    other.correlated_with.append(event.id)
                if other.level != "Critical":
                    other.level = "Critical"
                if other not in changed:
                    changed.append(other)
        self._recent.append(event)
        return changed

    def _prune(self, now: float) -> None:
        while self._recent and now - self._recent[0].ts > self.tau:
            self._recent.popleft()
