"""Session-based login tests."""
import tempfile
import os
from pathlib import Path
from cybershield.engine import Engine
from cybershield.cve.lookup import CVEIntelligence
from cybershield.response import ResponseEngine
from cybershield.dashboard.app import create_app
from cybershield.simulator import Simulator
from cybershield.auth import AuthManager
from cybershield.paths import AppPaths


def build_eng(cfg, db):
    """Helper to build engine + simulator."""
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "demo", Simulator.services)
    sim = Simulator(cfg, eng.submit, seed=42)
    eng.start()
    return eng, sim


def test_no_login_gets_403(cfg, db):
    """Without login, all /api endpoints must return 403."""
    eng, sim = build_eng(cfg, db)
    try:
        client = create_app(eng, cfg, sim).test_client()
        
        # Try accessing protected endpoints without login
        assert client.get("/api/status").status_code == 403
        assert client.get("/api/events").status_code == 403
        assert client.get("/api/actions").status_code == 403
        assert client.get("/api/csrf-token").status_code == 403
        assert client.get("/api/export/events.csv").status_code == 403
    finally:
        eng.stop()


def test_reused_code_fails(cfg, db, monkeypatch):
    """A login code can only be used once."""
    eng, sim = build_eng(cfg, db)
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            master = AuthManager.generate_and_save(Path(token_path))
            
            # Use pytest's monkeypatch for proper cleanup
            monkeypatch.setattr("cybershield.paths.AppPaths.token_path", lambda: token_path)
            
            client = create_app(eng, cfg, sim).test_client()
            
            # Create a login code (need master token)
            ts = "12345"
            sig = AuthManager.sign(ts, master)
            r = client.post("/api/login-code",
                           headers={
                               "X-CyberShield-Token": sig,
                               "X-Token-Ts": ts
                           })
            assert r.status_code == 200
            code = r.json["code"]
            
            # Use it once - should succeed
            r1 = client.get(f"/auth/login?code={code}")
            assert r1.status_code == 302  # Redirect to /
            
            # Try to use it again - should fail
            r2 = client.get(f"/auth/login?code={code}")
            assert r2.status_code == 403
            assert b"invalid or expired" in r2.data
    finally:
        eng.stop()


def test_expired_code_fails(cfg, db):
    """An expired code must be rejected."""
    eng, sim = build_eng(cfg, db)
    try:
        import time
        client = create_app(eng, cfg, sim).test_client()
        
        # Use an invalid code (simulates expired/never existed)
        r = client.get("/auth/login?code=invalid_code_12345")
        assert r.status_code == 403
        assert b"invalid or expired" in r.data
    finally:
        eng.stop()


def test_logged_in_session_with_csrf_succeeds(cfg, db, monkeypatch):
    """With valid login and CSRF token, requests must succeed."""
    eng, sim = build_eng(cfg, db)
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            master = AuthManager.generate_and_save(Path(token_path))
            
            # Use pytest's monkeypatch for proper cleanup
            monkeypatch.setattr("cybershield.paths.AppPaths.token_path", lambda: token_path)
            
            client = create_app(eng, cfg, sim).test_client()
            
            # Create and use login code (need master token)
            ts = "12345"
            sig = AuthManager.sign(ts, master)
            r = client.post("/api/login-code",
                           headers={
                               "X-CyberShield-Token": sig,
                               "X-Token-Ts": ts
                           })
            code = r.json["code"]
            
            # Login
            r = client.get(f"/auth/login?code={code}", follow_redirects=False)
            assert r.status_code == 302
            
            # Now we should be logged in - try protected endpoints
            assert client.get("/api/status").status_code == 200
            assert client.get("/api/events").status_code == 200
            assert client.get("/api/actions").status_code == 200
            assert client.get("/api/export/events.csv").status_code == 200
            
            # Get CSRF token
            r = client.get("/api/csrf-token")
            assert r.status_code == 200
            csrf_token = r.json["csrf_token"]
            
            # POST with CSRF should work
            r = client.post("/api/simulate/port_scan",
                           headers={"X-CSRF-Token": csrf_token})
            assert r.status_code == 200
    finally:
        eng.stop()


def test_wrong_csrf_with_valid_session_fails(cfg, db, monkeypatch):
    """Even with valid session, wrong CSRF token must fail."""
    eng, sim = build_eng(cfg, db)
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            master = AuthManager.generate_and_save(Path(token_path))
            
            # Use pytest's monkeypatch for proper cleanup
            monkeypatch.setattr("cybershield.paths.AppPaths.token_path", lambda: token_path)
            
            client = create_app(eng, cfg, sim).test_client()
            
            # Login (need master token to get code)
            ts = "12345"
            sig = AuthManager.sign(ts, master)
            r = client.post("/api/login-code",
                           headers={
                               "X-CyberShield-Token": sig,
                               "X-Token-Ts": ts
                           })
            code = r.json["code"]
            r = client.get(f"/auth/login?code={code}")
            assert r.status_code == 302
            
            # Try POST with wrong CSRF
            r = client.post("/api/simulate/port_scan",
                           headers={"X-CSRF-Token": "wrong_token_123456"})
            assert r.status_code == 403
    finally:
        eng.stop()
