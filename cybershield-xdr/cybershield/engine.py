"""Pipeline orchestrator: correlate -> enrich -> score -> respond -> persist."""
from __future__ import annotations
import concurrent.futures
import queue
import threading
import time
from .correlation import Correlator
from .models import Event, Domain
from . import risk


class Engine:
    def __init__(self, cfg, db, cve, response, mode: str = "simulate", services_provider=None, alert_manager=None):
        self.cfg, self.db, self.cve, self.response = cfg, db, cve, response
        self.mode = mode
        self.services_provider = services_provider or (lambda: {})
        self.correlator = Correlator(cfg.tau_s)
        self._alert_manager = alert_manager   # None in existing tests
        self._bg_pool = concurrent.futures.ThreadPoolExecutor(
            max_workers=2, thread_name_prefix="cve-enrich")
        self._q: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._paused = False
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
        self._bg_pool.shutdown(wait=False, cancel_futures=True)

    def submit(self, event: Event) -> None:
        self._q.put(event)

    def pause(self) -> None:
        """Pause processing — events are discarded while paused."""
        self._paused = True

    def resume(self) -> None:
        """Resume processing."""
        self._paused = False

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
                    if self._paused:
                        pass  # discard events while paused
                    else:
                        self.process(ev)
            except Exception as exc:      # keep the pipeline alive
                self.last_error = f"{type(exc).__name__}: {exc}"
            finally:
                self._q.task_done()

    # ---- core ------------------------------------------------------------
    def process(self, event: Event) -> list:
        changed = self.correlator.add(event)
        for e in changed:
            # Sync path: use whatever is cached (never blocks)
            e.cves, e.enrichment = self.cve.lookup_cached(e.software)
            # Attach services for network events
            if e.domain == Domain.NETWORK:
                self._attach_services(e)
            e.risk, e.band, e.breakdown = risk.score(e.level, e.cves, self.cfg)
            self.response.respond(e)
            self.db.upsert_event(e)
            # Alert check
            if (self._alert_manager is not None and
                    self._alert_manager.should_alert(e, self.db)):
                self._alert_manager.mark_alerted(e, self.db)
                self._alert_manager.fire(e)
        # Background enrichment (may hit network — does not block _loop)
        self._bg_pool.submit(self._bg_enrich, event)
        self.processed += 1
        return changed

    def _attach_services(self, e: Event) -> None:
        services = self.services_provider() or {}
        seen = {(s.vendor, s.product, s.version) for s in e.software}
        for port in e.detail.get("ports", []):
            sw = services.get(port)
            if sw and (sw.vendor, sw.product, sw.version) not in seen:
                e.software.append(sw)
                seen.add((sw.vendor, sw.product, sw.version))

    def _bg_enrich(self, e: Event) -> None:
        try:
            cves, enrichment = self.cve.lookup(e.software)
            if enrichment == e.enrichment and cves == e.cves:
                return
            e.cves, e.enrichment = cves, enrichment
            e.risk, e.band, e.breakdown = risk.score(e.level, e.cves, self.cfg)
            self.response.respond(e)
            self.db.upsert_event(e)
        except Exception as exc:
            self.last_error = f"bg_enrich: {type(exc).__name__}: {exc}"
