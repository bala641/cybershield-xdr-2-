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
        assert scan["band"] in ("High", "Critical")
        assert scan["action"] in ("dry-run", "pending_confirmation")  # dry_run=True → queued, never executed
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
    import tempfile
    import os
    from pathlib import Path
    from cybershield.auth import AuthManager
    from cybershield.paths import AppPaths
    
    eng, sim = build(cfg, db)
    try:
        # Create temporary token file for auth
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            master = AuthManager.generate_and_save(Path(token_path))
            
            original_token_path = AppPaths.token_path
            AppPaths.token_path = lambda: token_path
            
            try:
                client = create_app(eng, cfg, sim).test_client()
                
                # Log in through one-time code (need master token to get code)
                ts = "12345"
                sig = AuthManager.sign(ts, master)
                r = client.post("/api/login-code",
                               headers={
                                   "X-CyberShield-Token": sig,
                                   "X-Token-Ts": ts
                               })
                assert r.status_code == 200
                code = r.json["code"]
                
                r = client.get(f"/auth/login?code={code}")
                assert r.status_code == 302
                
                # Get CSRF token
                csrf_resp = client.get("/api/csrf-token")
                assert csrf_resp.status_code == 200
                csrf_token = csrf_resp.json["csrf_token"]
                
                # Test endpoints with CSRF
                r = client.post("/api/simulate/multistage", headers={"X-CSRF-Token": csrf_token})
                assert r.status_code == 200
                assert client.post("/api/simulate/nope", headers={"X-CSRF-Token": csrf_token}).status_code == 404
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
                AppPaths.token_path = original_token_path
    finally:
        eng.stop()


def test_simulation_endpoint_forbidden_in_live_mode(cfg, db):
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "live")
    eng.start()
    try:
        assert create_app(eng, cfg, None).test_client().post("/api/simulate/port_scan").status_code == 403
    finally:
        eng.stop()


def test_pause_stops_processing(cfg, db):
    import time
    eng, sim = build(cfg, db)
    try:
        eng.pause()
        assert eng._paused is True
        # Events submitted while paused are discarded
        sim.run("port_scan")
        time.sleep(0.5)
        assert db.list_events() == []
    finally:
        eng.resume()
        eng.stop()


def test_resume_restores_processing(cfg, db):
    eng, sim = build(cfg, db)
    try:
        eng.pause()
        eng.resume()
        sim.run("port_scan")
        assert eng.drain(5)
        assert len(db.list_events()) >= 1
    finally:
        eng.stop()


def test_status_includes_paused_flag(cfg, db):
    eng, sim = build(cfg, db)
    try:
        import tempfile
        import os
        from pathlib import Path
        from cybershield.auth import AuthManager
        from cybershield.paths import AppPaths
        
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            master = AuthManager.generate_and_save(Path(token_path))
            
            original_token_path = AppPaths.token_path
            AppPaths.token_path = lambda: token_path
            
            try:
                client = create_app(eng, cfg, sim).test_client()
                
                # Log in through one-time code (need master token to get code)
                ts = "12345"
                sig = AuthManager.sign(ts, master)
                r = client.post("/api/login-code",
                               headers={
                                   "X-CyberShield-Token": sig,
                                   "X-Token-Ts": ts
                               })
                assert r.status_code == 200
                code = r.json["code"]
                
                r = client.get(f"/auth/login?code={code}")
                assert r.status_code == 302
                
                st = client.get("/api/status").get_json()
                assert "paused" in st
            finally:
                AppPaths.token_path = original_token_path
    finally:
        eng.stop()


def test_unblock_endpoint(cfg, db):
    import tempfile
    import os
    from pathlib import Path
    from cybershield.auth import AuthManager
    from cybershield.paths import AppPaths
    from unittest.mock import patch
    
    eng, sim = build(cfg, db)
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            master = AuthManager.generate_and_save(Path(token_path))
            
            original_token_path = AppPaths.token_path
            AppPaths.token_path = lambda: token_path
            
            try:
                client = create_app(eng, cfg, sim).test_client()
                
                # Log in through one-time code (need master token to get code)
                ts = "12345"
                sig = AuthManager.sign(ts, master)
                r = client.post("/api/login-code",
                               headers={
                                   "X-CyberShield-Token": sig,
                                   "X-Token-Ts": ts
                               })
                assert r.status_code == 200
                code = r.json["code"]
                
                r = client.get(f"/auth/login?code={code}")
                assert r.status_code == 302
                
                # Get CSRF token
                csrf_resp = client.get("/api/csrf-token")
                assert csrf_resp.status_code == 200
                csrf_token = csrf_resp.json["csrf_token"]
                
                with patch.object(eng.response, "unblock_ip",
                                  return_value=(True, "unblocked 1.2.3.4")):
                    r = client.post("/api/unblock",
                                    json={"ip": "1.2.3.4"},
                                    content_type="application/json",
                                    headers={"X-CSRF-Token": csrf_token})
                    assert r.status_code == 200
                    assert r.get_json()["ok"] is True
            finally:
                AppPaths.token_path = original_token_path
    finally:
        eng.stop()


def test_simulate_endpoint_forbidden_outside_demo(cfg, db):
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "live")
    eng.start()
    try:
        assert create_app(eng, cfg, None).test_client().post(
            "/api/simulate/port_scan").status_code == 403
    finally:
        eng.stop()


def test_status_scenarios_only_in_demo(cfg, db):
    import tempfile
    import os
    from pathlib import Path
    from cybershield.auth import AuthManager
    from cybershield.paths import AppPaths
    
    # live mode
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "live")
    eng.start()
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            master = AuthManager.generate_and_save(Path(token_path))
            
            original_token_path = AppPaths.token_path
            AppPaths.token_path = lambda: token_path
            
            try:
                client = create_app(eng, cfg, None).test_client()
                
                # Log in (need master token)
                ts = "12345"
                sig = AuthManager.sign(ts, master)
                r = client.post("/api/login-code",
                               headers={
                                   "X-CyberShield-Token": sig,
                                   "X-Token-Ts": ts
                               })
                assert r.status_code == 200
                code = r.json["code"]
                r = client.get(f"/auth/login?code={code}")
                assert r.status_code == 302
                
                st = client.get("/api/status").get_json()
                assert st["scenarios"] == {}
            finally:
                AppPaths.token_path = original_token_path
    finally:
        eng.stop()
    
    # demo mode
    from cybershield.simulator import Simulator
    eng2 = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db),
                  "demo", Simulator.services)
    sim2 = Simulator(cfg, eng2.submit, seed=1)
    eng2.start()
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            master = AuthManager.generate_and_save(Path(token_path))
            
            original_token_path = AppPaths.token_path
            AppPaths.token_path = lambda: token_path
            
            try:
                client2 = create_app(eng2, cfg, sim2).test_client()
                
                # Log in (need master token)
                ts = "12345"
                sig = AuthManager.sign(ts, master)
                r = client2.post("/api/login-code",
                                headers={
                                    "X-CyberShield-Token": sig,
                                    "X-Token-Ts": ts
                                })
                assert r.status_code == 200
                code = r.json["code"]
                r = client2.get(f"/auth/login?code={code}")
                assert r.status_code == 302
                
                st2 = client2.get("/api/status").get_json()
                assert len(st2["scenarios"]) > 0
            finally:
                AppPaths.token_path = original_token_path
    finally:
        eng2.stop()

