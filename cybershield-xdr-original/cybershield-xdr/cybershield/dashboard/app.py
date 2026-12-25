"""Flask dashboard. Read-only except for the simulation trigger.

There is no authentication, so the server binds to 127.0.0.1 by default.
Do not expose it to a network without adding a login and HTTPS in front of it.
"""
from __future__ import annotations
import csv
import io
import time
from flask import Flask, jsonify, render_template, request, Response, abort
from .. import __version__
from ..simulator import SCENARIOS


def create_app(engine, cfg, simulator=None, extra_status=None) -> Flask:
    app = Flask(__name__)
    db = engine.db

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
        return render_template("index.html")

    @app.get("/api/status")
    def status():
        s = {
            "version": __version__, "mode": engine.mode, "dry_run": cfg.dry_run,
            "cve_mode": cfg.cve_mode, "tau_s": cfg.tau_s,
            "response_threshold": cfg.response_threshold,
            "weights": list(cfg.weights), "processed": engine.processed,
            "engine_error": engine.last_error, "cve_error": engine.cve.last_error,
            "uptime_s": round(time.time() - engine.started), "now": time.time(),
            "scenarios": SCENARIOS if (simulator and engine.mode == "simulate") else {},
        }
        if extra_status:
            s.update(extra_status())
        return jsonify(s)

    @app.get("/api/events")
    def events():
        limit = max(1, min(request.args.get("limit", 200, type=int), 1000))
        since = request.args.get("since", type=float)
        return jsonify(db.list_events(limit=limit, since=since))

    @app.get("/api/events/<event_id>")
    def event(event_id):
        e = db.get_event(event_id)
        if not e:
            abort(404)
        return jsonify(e)

    @app.get("/api/actions")
    def actions():
        limit = max(1, min(request.args.get("limit", 100, type=int), 500))
        return jsonify(db.list_actions(limit=limit))

    @app.get("/api/stats")
    def stats():
        return jsonify(db.stats())

    @app.post("/api/simulate/<name>")
    def simulate(name):
        if simulator is None or engine.mode != "simulate":
            abort(403, "simulation is only available in simulation mode")
        if name not in SCENARIOS:
            abort(404, "unknown scenario")
        n = simulator.run(name)
        engine.drain(5)
        return jsonify({"scenario": name, "events": n})

    @app.get("/api/export/events.csv")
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
