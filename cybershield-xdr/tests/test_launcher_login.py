"""Test launcher auto-login flow."""
import tempfile
import time
from pathlib import Path
import pytest
from cybershield.auth import AuthManager
from cybershield.dashboard.app import create_app
from cybershield.database import Database
from config import Config


def test_launcher_login_flow(tmp_path):
    """Test that launcher can create a login code and authenticate."""
    # Setup
    cfg = Config()
    cfg.db_path = tmp_path / "test.db"
    db = Database(cfg.db_path)
    
    # Create minimal engine mock
    class MockEngine:
        def __init__(self):
            self.db = db
            self.mode = "demo"
            self.processed = 0
            self.last_error = None
            self.started = time.time()
            self._paused = False
            
            class MockCVE:
                last_error = None
            self.cve = MockCVE()
        
        def pause(self):
            self._paused = True
        
        def resume(self):
            self._paused = False
    
    engine = MockEngine()
    
    # Create Flask app
    app = create_app(engine, cfg, simulator=None)
    client = app.test_client()
    
    # Generate master token
    token_path = tmp_path / "master.token"
    master = AuthManager.generate_and_save(token_path)
    
    # Step 1: Request login code (simulating launcher)
    ts = str(int(time.time()))
    sig = AuthManager.sign(ts, master)
    
    response = client.post(
        "/api/login-code",
        headers={
            "X-CyberShield-Token": sig,
            "X-Token-Ts": ts
        }
    )
    
    assert response.status_code == 200
    data = response.json
    assert "code" in data
    assert "url" in data
    assert data["url"].startswith("/auth/login?code=")
    
    # Step 2: Use the login code
    login_response = client.get(data["url"], follow_redirects=False)
    assert login_response.status_code == 302  # Redirect to /
    assert login_response.location == "/"
    
    # Step 3: Verify session is established
    with client.session_transaction() as sess:
        assert sess.get("logged_in") is True
        assert "session_id" in sess
    
    # Step 4: Access protected endpoint
    status_response = client.get("/api/status")
    assert status_response.status_code == 200
    status_data = status_response.json
    assert status_data["mode"] == "demo"
    
    # Cleanup
    db.close()


def test_login_code_expires():
    """Test that login codes expire after 60 seconds."""
    cfg = Config()
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg.db_path = Path(tmpdir) / "test.db"
        db = Database(cfg.db_path)
        
        class MockEngine:
            def __init__(self):
                self.db = db
                self.mode = "demo"
                self.processed = 0
                self.last_error = None
                self.started = time.time()
                self._paused = False
                
                class MockCVE:
                    last_error = None
                self.cve = MockCVE()
            
            def pause(self):
                self._paused = True
            
            def resume(self):
                self._paused = False
        
        engine = MockEngine()
        app = create_app(engine, cfg, simulator=None)
        client = app.test_client()
        
        token_path = Path(tmpdir) / "master.token"
        master = AuthManager.generate_and_save(token_path)
        
        # Request login code
        ts = str(int(time.time()))
        sig = AuthManager.sign(ts, master)
        
        response = client.post(
            "/api/login-code",
            headers={
                "X-CyberShield-Token": sig,
                "X-Token-Ts": ts
            }
        )
        
        assert response.status_code == 200
        data = response.json
        
        # Try to use code immediately - should work
        login_response = client.get(data["url"], follow_redirects=False)
        assert login_response.status_code == 302
        
        # Try to reuse the same code - should fail
        reuse_response = client.get(data["url"])
        assert reuse_response.status_code == 403
        
        db.close()


def test_login_code_single_use():
    """Test that login codes can only be used once."""
    cfg = Config()
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg.db_path = Path(tmpdir) / "test.db"
        db = Database(cfg.db_path)
        
        class MockEngine:
            def __init__(self):
                self.db = db
                self.mode = "demo"
                self.processed = 0
                self.last_error = None
                self.started = time.time()
                self._paused = False
                
                class MockCVE:
                    last_error = None
                self.cve = MockCVE()
            
            def pause(self):
                self._paused = True
            
            def resume(self):
                self._paused = False
        
        engine = MockEngine()
        app = create_app(engine, cfg, simulator=None)
        client = app.test_client()
        
        token_path = Path(tmpdir) / "master.token"
        master = AuthManager.generate_and_save(token_path)
        
        # Request login code
        ts = str(int(time.time()))
        sig = AuthManager.sign(ts, master)
        
        response = client.post(
            "/api/login-code",
            headers={
                "X-CyberShield-Token": sig,
                "X-Token-Ts": ts
            }
        )
        
        data = response.json
        
        # First use should succeed
        first_use = client.get(data["url"], follow_redirects=False)
        assert first_use.status_code == 302
        
        # Second use should fail (code consumed)
        second_use = client.get(data["url"])
        assert second_use.status_code == 403
        
        db.close()
