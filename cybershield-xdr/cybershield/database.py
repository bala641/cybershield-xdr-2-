"""SQLite audit log and CVE cache (thread-safe)."""
from __future__ import annotations
import json
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  id TEXT PRIMARY KEY, ts REAL, domain TEXT, kind TEXT, source TEXT,
  level TEXT, risk REAL, band TEXT, enrichment TEXT,
  detail TEXT, software TEXT, cves TEXT, correlated TEXT, breakdown TEXT,
  action TEXT, action_detail TEXT, updated REAL
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);
CREATE TABLE IF NOT EXISTS actions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, event_id TEXT,
  action TEXT, target TEXT, status TEXT, message TEXT
);
CREATE TABLE IF NOT EXISTS cache (
  key TEXT PRIMARY KEY, payload TEXT, fetched REAL
);
CREATE TABLE IF NOT EXISTS path_allowlist (
  path TEXT PRIMARY KEY,
  added_ts REAL,
  note TEXT
);
CREATE TABLE IF NOT EXISTS alerted_incidents (
  incident_id TEXT PRIMARY KEY,
  ts REAL
);
"""


class Database:
    def __init__(self, path: str = "cybershield.db"):
        self.path = path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    # ---- events -----------------------------------------------------------
    def upsert_event(self, e) -> None:
        d = e.to_dict()
        with self._lock:
            self._conn.execute(
                """INSERT INTO events (id, ts, domain, kind, source, level, risk, band,
                       enrichment, detail, software, cves, correlated, breakdown,
                       action, action_detail, updated)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET level=excluded.level, risk=excluded.risk,
                       band=excluded.band, enrichment=excluded.enrichment, cves=excluded.cves,
                       correlated=excluded.correlated, breakdown=excluded.breakdown,
                       action=excluded.action, action_detail=excluded.action_detail,
                       updated=excluded.updated""",
                (d["id"], d["ts"], d["domain"], d["kind"], d["source"], d["level"], d["risk"],
                 d["band"], d["enrichment"], json.dumps(d["detail"], default=str),
                 json.dumps(d["software"]), json.dumps(d["cves"]),
                 json.dumps(d["correlated_with"]), json.dumps(d["breakdown"]),
                 d["action"], d["action_detail"], time.time()))
            self._conn.commit()

    @staticmethod
    def _row_to_event(r) -> dict:
        return {
            "id": r["id"], "ts": r["ts"], "domain": r["domain"], "kind": r["kind"],
            "source": r["source"], "level": r["level"], "risk": r["risk"], "band": r["band"],
            "enrichment": r["enrichment"], "detail": json.loads(r["detail"] or "{}"),
            "software": json.loads(r["software"] or "[]"), "cves": json.loads(r["cves"] or "[]"),
            "correlated_with": json.loads(r["correlated"] or "[]"),
            "breakdown": json.loads(r["breakdown"] or "{}"),
            "action": r["action"], "action_detail": r["action_detail"],
        }

    def list_events(self, limit: int = 200, since: float | None = None) -> list:
        q, args = "SELECT * FROM events", []
        if since is not None:
            q += " WHERE ts >= ?"
            args.append(since)
        q += " ORDER BY ts DESC LIMIT ?"
        args.append(limit)
        with self._lock:
            return [self._row_to_event(r) for r in self._conn.execute(q, args).fetchall()]

    def get_event(self, event_id: str):
        with self._lock:
            r = self._conn.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
        return self._row_to_event(r) if r else None

    # ---- actions ----------------------------------------------------------
    def add_action(self, event_id: str, action: str, target: str, status: str, message: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO actions (ts, event_id, action, target, status, message) VALUES (?,?,?,?,?,?)",
                (time.time(), event_id, action, target, status, message))
            self._conn.commit()

    def list_actions(self, limit: int = 100) -> list:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM actions ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    # ---- stats ------------------------------------------------------------
    def stats(self) -> dict:
        with self._lock:
            c = self._conn
            total = c.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            by_band = {r[0]: r[1] for r in c.execute("SELECT band, COUNT(*) FROM events GROUP BY band")}
            by_kind = {r[0]: r[1] for r in c.execute("SELECT kind, COUNT(*) FROM events GROUP BY kind")}
            by_level = {r[0]: r[1] for r in c.execute("SELECT level, COUNT(*) FROM events GROUP BY level")}
            by_status = {r[0]: r[1] for r in c.execute("SELECT status, COUNT(*) FROM actions GROUP BY status")}
        return {"total": total, "by_band": by_band, "by_kind": by_kind,
                "by_level": by_level, "actions_by_status": by_status}

    # ---- cache ------------------------------------------------------------
    def cache_get(self, key: str, ttl: float):
        with self._lock:
            r = self._conn.execute("SELECT payload, fetched FROM cache WHERE key=?", (key,)).fetchone()
        if r and (time.time() - r["fetched"]) <= ttl:
            return json.loads(r["payload"])
        return None

    def cache_set(self, key: str, payload) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO cache (key, payload, fetched) VALUES (?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET payload=excluded.payload, fetched=excluded.fetched",
                (key, json.dumps(payload), time.time()))
            self._conn.commit()

    # ---- path allowlist ---------------------------------------------------
    def add_path_allowlist(self, path: str, note: str = "") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO path_allowlist (path, added_ts, note) VALUES (?,?,?) "
                "ON CONFLICT(path) DO UPDATE SET added_ts=excluded.added_ts, "
                "note=excluded.note",
                (path, time.time(), note))
            self._conn.commit()

    def is_path_allowlisted(self, path: str) -> bool:
        with self._lock:
            r = self._conn.execute(
                "SELECT 1 FROM path_allowlist WHERE path=?", (path,)).fetchone()
        return r is not None

    # ---- alert deduplication ----------------------------------------------
    def mark_alerted(self, incident_id: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR IGNORE INTO alerted_incidents (incident_id, ts) "
                "VALUES (?,?)",
                (incident_id, time.time()))
            self._conn.commit()

    def was_alerted(self, incident_id: str) -> bool:
        with self._lock:
            r = self._conn.execute(
                "SELECT 1 FROM alerted_incidents WHERE incident_id=?",
                (incident_id,)).fetchone()
        return r is not None

    def close(self) -> None:
        with self._lock:
            self._conn.close()
