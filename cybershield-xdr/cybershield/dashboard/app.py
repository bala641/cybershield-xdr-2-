"""Flask dashboard with authentication and engine control endpoints."""
from __future__ import annotations
import csv
import functools
import hmac
import io
import secrets as _secrets
import time
from flask import Flask, jsonify, render_template, request, Response, abort, session
from .. import __version__
from ..simulator import SCENARIOS


def create_app(engine, cfg, simulator=None, extra_status=None) -> Flask:
    app = Flask(__name__)
    app.secret_key = _secrets.token_bytes(32)
    db = engine.db

    # ---- auth storage ----------------------------
    _used_nonces: set = set()
    _csrf_tokens: dict[str, tuple[str, float]] = {}  # session_id -> (token, timestamp)
    _one_time_codes: dict[str, float] = {}  # code -> expiry_timestamp

    def require_session(f):
        """Require valid session cookie OR master token header."""
        @functools.wraps(f)
        def wrapper(*a, **kw):
            # Check session cookie first
            if session.get("logged_in"):
                return f(*a, **kw)
            
            # Fall back to master token header (for programmatic access)
            token_header = request.headers.get("X-CyberShield-Token", "")
            ts_header = request.headers.get("X-Token-Ts", "")
            if token_header and ts_header:
                try:
                    from cybershield.auth import AuthManager
                    from cybershield.paths import AppPaths
                    from pathlib import Path
                    master = AuthManager.load(Path(AppPaths.token_path()))
                    if AuthManager.verify(ts_header, token_header, master):
                        return f(*a, **kw)
                except FileNotFoundError:
                    pass
            
            abort(403, "login required")
        return wrapper

    @app.before_request
    def csrf_check():
        if request.method in ("POST", "DELETE", "PATCH"):
            # Skip CSRF for login endpoints
            if request.path in ("/auth/login", "/api/login-code"):
                return
                
            csrf_header = request.headers.get("X-CSRF-Token", "")
            if not csrf_header:
                abort(403, "missing CSRF token")
            
            # Get session ID
            session_id = session.get("session_id")
            if not session_id or session_id not in _csrf_tokens:
                abort(403, "invalid session")
            
            # Validate CSRF token using constant-time comparison
            expected_token, token_ts = _csrf_tokens[session_id]
            if not hmac.compare_digest(csrf_header, expected_token):
                abort(403, "invalid CSRF token")
            
            # Check token age (30 minutes)
            if time.time() - token_ts > 1800:
                del _csrf_tokens[session_id]
                abort(403, "CSRF token expired")

    @app.after_request
    def headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:")
        return resp

    @app.get("/")
    def index():
        # Redirect to login if not logged in
        if not session.get("logged_in"):
            return render_template("login.html")
        return render_template("index.html")

    @app.get("/api/csrf-token")
    @require_session
    def get_csrf_token():
        """Issue a new CSRF token for the current session."""
        session_id = session.get("session_id")
        if not session_id:
            session_id = _secrets.token_hex(16)
            session["session_id"] = session_id
        
        # Generate new CSRF token
        csrf_token = _secrets.token_hex(32)
        _csrf_tokens[session_id] = (csrf_token, time.time())
        
        return jsonify({"csrf_token": csrf_token})

    @app.get("/api/status")
    @require_session
    def status():
        s = {
            "version": __version__, "mode": engine.mode, "dry_run": cfg.dry_run,
            "cve_mode": cfg.cve_mode, "tau_s": cfg.tau_s,
            "response_threshold": cfg.response_threshold,
            "weights": list(cfg.weights), "processed": engine.processed,
            "engine_error": engine.last_error, "cve_error": engine.cve.last_error,
            "uptime_s": round(time.time() - engine.started), "now": time.time(),
            "paused": engine._paused,
            "scenarios": SCENARIOS if (simulator and engine.mode in ("simulate", "demo")) else {},
        }
        if extra_status:
            s.update(extra_status())
        return jsonify(s)

    @app.get("/api/events")
    @require_session
    def events():
        limit = max(1, min(request.args.get("limit", 200, type=int), 1000))
        since = request.args.get("since", type=float)
        return jsonify(db.list_events(limit=limit, since=since))

    @app.get("/api/events/<event_id>")
    @require_session
    def event(event_id):
        e = db.get_event(event_id)
        if not e:
            abort(404)
        return jsonify(e)

    @app.get("/api/actions")
    @require_session
    def actions():
        limit = max(1, min(request.args.get("limit", 100, type=int), 500))
        return jsonify(db.list_actions(limit=limit))

    @app.get("/api/stats")
    @require_session
    def stats():
        return jsonify(db.stats())

    @app.post("/api/simulate/<name>")
    @require_session
    def simulate(name):
        if simulator is None or engine.mode not in ("simulate", "demo"):
            abort(403, "simulation is only available in demo mode")
        if name not in SCENARIOS:
            abort(404, "unknown scenario")
        n = simulator.run(name)
        engine.drain(5)
        return jsonify({"scenario": name, "events": n})

    # ---- one-time login link ------------------------------------------------
    @app.get("/auth/login")
    def auth_login():
        code = request.args.get("code", "")
        
        # Check if code exists and is not expired
        if code not in _one_time_codes:
            abort(403, "invalid or expired code")
        
        expiry = _one_time_codes[code]
        if time.time() > expiry:
            del _one_time_codes[code]
            abort(403, "code expired")
        
        # Code is valid and not expired - consume it
        del _one_time_codes[code]
        
        # Create session
        session["logged_in"] = True
        session["session_id"] = _secrets.token_hex(16)
        session["login_time"] = time.time()
        
        # Issue CSRF token
        csrf_token = _secrets.token_hex(32)
        _csrf_tokens[session["session_id"]] = (csrf_token, time.time())
        
        from flask import redirect
        return redirect("/")
    
    @app.post("/api/login-code")
    def create_login_code():
        """Create a one-time login code - requires master token."""
        # Verify master token
        token_header = request.headers.get("X-CyberShield-Token", "")
        ts_header = request.headers.get("X-Token-Ts", "")
        
        if not token_header or not ts_header:
            abort(403, "master token required")
        
        try:
            from cybershield.auth import AuthManager
            from cybershield.paths import AppPaths
            from pathlib import Path
            master = AuthManager.load(Path(AppPaths.token_path()))
            if not AuthManager.verify(ts_header, token_header, master):
                abort(403, "invalid master token")
        except FileNotFoundError:
            abort(403, "no master token file")
        except Exception as e:
            abort(403, f"auth error: {type(e).__name__}")
        
        # Create one-time code
        code = _secrets.token_urlsafe(32)
        _one_time_codes[code] = time.time() + 60  # 60 second expiry
        return jsonify({"code": code, "url": f"/auth/login?code={code}"})

    # ---- engine control -----------------------------------------------------
    @app.post("/api/engine/pause")
    @require_session
    def pause():
        engine.pause()
        return jsonify({"paused": True})

    @app.post("/api/engine/resume")
    @require_session
    def resume():
        engine.resume()
        return jsonify({"paused": False})

    @app.post("/api/engine/real-actions")
    @require_session
    def real_actions():
        cfg.dry_run = False
        return jsonify({"dry_run": False})

    # ---- unblock ------------------------------------------------------------
    @app.post("/api/unblock")
    @require_session
    def unblock():
        data = request.get_json(force=True, silent=True) or {}
        ip = data.get("ip", "")
        ok, msg = engine.response.unblock_ip(ip)
        return jsonify({"ok": ok, "message": msg}), (200 if ok else 400)

    @app.get("/api/export/events.csv")
    @require_session
    def export_csv():
        rows = db.list_events(limit=100000)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["id", "time", "domain", "kind", "source", "level", "risk", "band",
                    "enrichment", "software", "cves", "action", "action_detail"])
        for r in rows:
            w.writerow([r["id"], time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r["ts"])),
                        r["domain"], r["kind"], r["source"], r["level"], r["risk"], r["band"],
                        r["enrichment"], ";".join(r["software"]),
                        ";".join(c["cve_id"] for c in r["cves"]), r["action"], r["action_detail"]])
        return Response(buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=cybershield_events.csv"})

    return app
