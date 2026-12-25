"""Dashboard authentication and CSRF tests."""
import tempfile
import os
from cybershield.engine import Engine
from cybershield.cve.lookup import CVEIntelligence
from cybershield.response import ResponseEngine
from cybershield.dashboard.app import create_app
from cybershield.auth import AuthManager
from cybershield.paths import AppPaths


def test_missing_token_file_denies_request(cfg, db):
    """When no token file exists, all protected endpoints must return 403."""
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "simulate")
    eng.start()
    try:
        client = create_app(eng, cfg, None).test_client()
        
        # Try without login - should get 403
        r = client.get("/api/status")
        assert r.status_code == 403
        
        # Try CSRF token endpoint without login - should get 403
        r = client.get("/api/csrf-token")
        assert r.status_code == 403
        
        # Try to pause without login - should get 403
        r = client.post("/api/engine/pause")
        assert r.status_code == 403
    finally:
        eng.stop()


def test_wrong_token_denied(cfg, db):
    """Wrong master token header must be rejected with 403."""
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "simulate")
    eng.start()
    try:
        # Create a temporary token file
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            from pathlib import Path
            master = AuthManager.generate_and_save(Path(token_path))
            
            # Monkey-patch AppPaths to use temp token
            original_token_path = AppPaths.token_path
            AppPaths.token_path = lambda: token_path
            
            try:
                client = create_app(eng, cfg, None).test_client()
                
                # Try with wrong master token header - should get 403
                r = client.get("/api/status",
                               headers={
                                   "X-CyberShield-Token": "wrong_token",
                                   "X-Token-Ts": "nope"
                               })
                assert r.status_code == 403
            finally:
                AppPaths.token_path = original_token_path
    finally:
        eng.stop()


def test_missing_csrf_token_denied(cfg, db):
    """POST without CSRF token must be rejected."""
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "simulate")
    eng.start()
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            from pathlib import Path
            master = AuthManager.generate_and_save(Path(token_path))
            
            original_token_path = AppPaths.token_path
            AppPaths.token_path = lambda: token_path
            
            try:
                client = create_app(eng, cfg, None).test_client()
                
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
                assert r.status_code == 302  # Redirect after login
                
                # Now logged in, but try POST without CSRF token
                r = client.post("/api/engine/pause")
                assert r.status_code == 403
            finally:
                AppPaths.token_path = original_token_path
    finally:
        eng.stop()


def test_wrong_csrf_token_denied(cfg, db):
    """Well-formed but wrong CSRF token must be rejected with 403."""
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "simulate")
    eng.start()
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            from pathlib import Path
            master = AuthManager.generate_and_save(Path(token_path))
            
            original_token_path = AppPaths.token_path
            AppPaths.token_path = lambda: token_path
            
            try:
                client = create_app(eng, cfg, None).test_client()
                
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
                
                # Get real CSRF token
                r = client.get("/api/csrf-token")
                assert r.status_code == 200
                real_csrf = r.json["csrf_token"]
                
                # Send wrong CSRF token (well-formed hex, but not the issued one)
                wrong_csrf = "b" * 64
                r = client.post("/api/engine/pause",
                               headers={"X-CSRF-Token": wrong_csrf})
                assert r.status_code == 403
            finally:
                AppPaths.token_path = original_token_path
    finally:
        eng.stop()


def test_valid_auth_and_csrf_allowed(cfg, db):
    """With valid session and CSRF, request must succeed."""
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "simulate")
    eng.start()
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = os.path.join(tmpdir, ".token")
            from pathlib import Path
            master = AuthManager.generate_and_save(Path(token_path))
            
            original_token_path = AppPaths.token_path
            AppPaths.token_path = lambda: token_path
            
            try:
                client = create_app(eng, cfg, None).test_client()
                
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
                r = client.get("/api/csrf-token")
                assert r.status_code == 200
                csrf_token = r.json["csrf_token"]
                
                # Send valid session and valid CSRF
                r = client.post("/api/engine/pause",
                               headers={"X-CSRF-Token": csrf_token})
                assert r.status_code == 200
            finally:
                AppPaths.token_path = original_token_path
    finally:
        eng.stop()
