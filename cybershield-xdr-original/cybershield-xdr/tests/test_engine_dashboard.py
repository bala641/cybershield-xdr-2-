import json
from cybershield.engine import Engine
from cybershield.cve.lookup import CVEIntelligence
from cybershield.response import ResponseEngine
from cybershield.simulator import Simulator
from cybershield.dashboard.app import create_app


def build(cfg, db):
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "simulate", Simulator.services)
    sim = Simulator(cfg, eng.submit, seed=1)
    eng.start()
    return eng, sim


def test_multistage_attack_is_corroborated_enriched_and_logged(cfg, db):
    eng, sim = build(cfg, db)
    try:
        sim.run("multistage")
        assert eng.drain(10)
        evs = {e["kind"]: e for e in db.list_events()}
        scan, proc = evs["PORT_SCAN"], evs["MALICIOUS_PROC"]
        assert scan["level"] == proc["level"] == "Critical"        # corroborated both ways
        assert proc["id"] in scan["correlated_with"] and scan["id"] in proc["correlated_with"]
        ids = {c["cve_id"] for c in scan["cves"]}
        assert "CVE-2021-41773" in ids and "CVE-2018-15473" in ids  # CVEs of the services the scan touched
        assert scan["band"] in ("High", "Critical") and scan["action"] == "dry-run"
        assert db.list_actions()                                    # decision was written to the audit log
    finally:
        eng.stop()


def test_noise_produces_no_events(cfg, db):
    eng, sim = build(cfg, db)
    try:
        for _ in range(5):
            sim.noise()
        assert eng.drain(5) and db.list_events() == []              # no false positives on benign activity
    finally:
        eng.stop()


def test_every_scenario_detected(cfg, db):
    eng, sim = build(cfg, db)
    try:
        for name, kind in [("port_scan", "PORT_SCAN"), ("flood", "DDOS"),
                           ("malicious_process", "MALICIOUS_PROC"), ("cryptominer", "CRYPTOMINING")]:
            assert sim.run(name) == 1, name
        assert eng.drain(10)
        assert {e["kind"] for e in db.list_events()} == {"PORT_SCAN", "DDOS", "MALICIOUS_PROC", "CRYPTOMINING"}
    finally:
        eng.stop()


def test_dashboard_api(cfg, db):
    eng, sim = build(cfg, db)
    try:
        client = create_app(eng, cfg, sim).test_client()
        r = client.post("/api/simulate/multistage")
        assert r.status_code == 200
        assert client.post("/api/simulate/nope").status_code == 404
        st = client.get("/api/status").get_json()
        assert st["mode"] == "simulate" and st["dry_run"] is True and "multistage" in st["scenarios"]
        evs = client.get("/api/events").get_json()
        assert len(evs) >= 2
        one = client.get(f"/api/events/{evs[0]['id']}")
        assert one.status_code == 200 and client.get("/api/events/missing").status_code == 404
        assert client.get("/api/actions").status_code == 200
        csv = client.get("/api/export/events.csv")
        assert csv.mimetype == "text/csv" and b"PORT_SCAN" in csv.data
        assert client.get("/").status_code == 200
        assert client.get("/").headers["X-Frame-Options"] == "DENY"
    finally:
        eng.stop()


def test_simulation_endpoint_forbidden_in_live_mode(cfg, db):
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "live")
    eng.start()
    try:
        assert create_app(eng, cfg, None).test_client().post("/api/simulate/port_scan").status_code == 403
    finally:
        eng.stop()
