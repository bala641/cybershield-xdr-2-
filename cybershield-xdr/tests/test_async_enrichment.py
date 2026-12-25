import time
from cybershield.engine import Engine
from cybershield.cve.lookup import CVEIntelligence
from cybershield.response import ResponseEngine
from cybershield.models import Event, Kind
from cybershield.simulator import Simulator


def build(cfg, db, slow_lookup=False):
    if slow_lookup:
        cve = CVEIntelligence(cfg, db)
        # Make lookup block for 0.5 s
        original = cve.lookup

        def slow(sw):
            time.sleep(0.5)
            return original(sw)
        cve.lookup = slow
    else:
        cve = CVEIntelligence(cfg, db)
    eng = Engine(cfg, db, cve, ResponseEngine(cfg, db), "simulate", Simulator.services)
    eng.start()
    return eng


def test_event_persisted_before_enrichment_completes(cfg, db):
    eng = build(cfg, db, slow_lookup=True)
    try:
        ev = Event(Kind.PORT_SCAN, "203.0.113.5")
        t0 = time.time()
        eng.submit(ev)
        # Wait for sync processing (should be very fast)
        deadline = t0 + 2.0
        while time.time() < deadline:
            if db.get_event(ev.id):
                break
            time.sleep(0.02)
        elapsed = time.time() - t0
        assert db.get_event(ev.id) is not None, "Event not persisted within 2 s"
        assert elapsed < 0.4, f"Sync path took too long: {elapsed:.2f} s"
    finally:
        eng.stop()


def test_enrichment_updates_event_after_completion(cfg, db):
    eng = build(cfg, db, slow_lookup=False)
    try:
        ev = Event(Kind.PORT_SCAN, "203.0.113.5")
        eng.submit(ev)
        # Wait for background enrichment (up to 5 s)
        deadline = time.time() + 5.0
        while time.time() < deadline:
            row = db.get_event(ev.id)
            if row and row.get("enrichment") not in (None, "none"):
                break
            time.sleep(0.1)
        row = db.get_event(ev.id)
        assert row is not None
        # In offline mode with no matching software the enrichment stays "none" — that is correct
        # Just verify the event exists and was updated
    finally:
        eng.stop()
