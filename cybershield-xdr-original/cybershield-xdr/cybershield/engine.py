"""Pipeline orchestrator: correlate -> enrich -> score -> respond -> persist."""
from __future__ import annotations
import queue
import threading
import time
from .correlation import Correlator
from .models import Event, Domain
from . import risk


class Engine:
    def __init__(self, cfg, db, cve, response, mode: str = "simulate", services_provider=None):
        self.cfg, self.db, self.cve, self.response = cfg, db, cve, response
        self.mode = mode
        self.services_provider = services_provider or (lambda: {})
        self.correlator = Correlator(cfg.tau_s)
        self._q: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="engine")
        self.processed = 0
        self.last_error: str | None = None
        self.started = time.time()

    # ---- lifecycle -------------------------------------------------------
    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._q.put(None)
        self._thread.join(timeout=5)

    def submit(self, event: Event) -> None:
        self._q.put(event)

    def drain(self, timeout: float = 10.0) -> bool:
        """Block until all queued events are processed (used by tests/demos)."""
        end = time.time() + timeout
        while time.time() < end:
            if self._q.unfinished_tasks == 0:
                return True
            time.sleep(0.02)
        return False

    def _loop(self) -> None:
        while not self._stop.is_set():
            ev = self._q.get()
            try:
                if ev is not None:
                    self.process(ev)
            except Exception as exc:      # keep the pipeline alive
                self.last_error = f"{type(exc).__name__}: {exc}"
            finally:
                self._q.task_done()

    # ---- core ------------------------------------------------------------
    def process(self, event: Event) -> list:
        before = {}
        changed = self.correlator.add(event)
        for e in changed:
            before[e.id] = e.risk if e is not event else None
        for e in changed:
            self._enrich(e)
            old = before.get(e.id)
            e.risk, e.band, e.breakdown = risk.score(e.level, e.cves, self.cfg)
            if old is None or abs(e.risk - old) > 1e-9:
                self.response.respond(e)
            self.db.upsert_event(e)
        self.processed += 1
        return changed

    def _enrich(self, e: Event) -> None:
        software = list(e.software)
        if e.domain == Domain.NETWORK:
            services = self.services_provider() or {}
            seen = {(s.vendor, s.product, s.version) for s in software}
            for port in e.detail.get("ports", []):
                sw = services.get(port)
                if sw and (sw.vendor, sw.product, sw.version) not in seen:
                    software.append(sw)
                    seen.add((sw.vendor, sw.product, sw.version))
            e.software = software
        e.cves, e.enrichment = self.cve.lookup(software)
