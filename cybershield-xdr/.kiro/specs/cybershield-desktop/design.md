# CyberShield Desktop — Design

Spec name: `cybershield-desktop`  
Companion: `requirements.md` (authoritative).  
Status: **approved for implementation**.

---

## 1. Guiding principles

1. **Reuse, don't rewrite.** Every existing module is kept or modified in-place. No module is deleted.
2. **Minimal surface changes.** Each fix touches the smallest possible scope.
3. **Existing tests stay green.** All 43 tests pass after every task. New tests are additive only.
4. **Engine never acts automatically.** `ResponseEngine.respond` queues a `pending_confirmation` action; nothing is executed until `confirm_action` is called by user interaction.
5. **Dry-run is the default forever** unless an admin explicitly clicks "Enable real actions" in the tray.
6. **Privilege boundary.** Engine runs as SYSTEM/root. Tray and browser run as the logged-in user. They communicate only over `127.0.0.1` with an HMAC token.

---

## 2. Component map

```
┌─────────────────────────────────────────────────────────────────────┐
│                         User session                                │
│                                                                     │
│  ┌────────────────┐   HMAC API   ┌──────────────────────────────┐  │
│  │ Tray / menu-bar│◄────────────►│ Flask dashboard 127.0.0.1    │  │
│  │  pystray/rumps │              │ dashboard/app.py :5000        │  │
│  │                │  one-time    └──────────────┬───────────────┘  │
│  │ [Enable real   │  login link                 │ read DB           │
│  │  actions]      │◄──browser opens─────────────┘                  │
│  └───────┬────────┘                                                 │
│          │ OS notification                                          │
│          ▼                                                          │
│  ┌────────────────┐                                                 │
│  │  Alert window  │── confirm_action() ──►  engine API             │
│  │  (tkinter)     │                                                 │
│  └────────────────┘                                                 │
└─────────────────────────────────────────────────────────────────────┘
                              ▲ 127.0.0.1 HMAC
┌─────────────────────────────┴───────────────────────────────────────┐
│                     Privileged engine (SYSTEM/root)                 │
│                                                                     │
│  sensors/                       engine.py                           │
│  ┌─────────────────┐            ┌──────────────────────────────┐   │
│  │NetworkDetector  │──events──► │ Engine._loop                 │   │
│  │LiveNetworkSensor│            │  correlator.add(ev)          │   │
│  │ConnectionTracker│            │  lookup_cached → score       │   │
│  └─────────────────┘            │  respond (→pending_confirm)  │   │
│  ┌─────────────────┐            │  db.upsert_event             │   │
│  │HostDetector     │──events──► │  AlertManager.should_alert?  │   │
│  │LiveSystemSensor │            │  ThreadPool: _bg_enrich      │   │
│  └─────────────────┘            └──────────────────────────────┘   │
│                                                                     │
│  cybershield/paths.py   cybershield/auth.py   cybershield/notify.py │
│  cybershield/tray.py    cybershield/response.py                     │
│                                                                     │
│  %PROGRAMDATA%\CyberShield\cybershield.db  (SQLite)                 │
│  %PROGRAMDATA%\CyberShield\.token          (NTFS ACL restricted)    │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3. Module-by-module changes

### 3.1 `cybershield/paths.py` — new

```python
class AppPaths:
    @staticmethod
    def data_dir() -> Path:
        # Windows: %PROGRAMDATA%\CyberShield
        # macOS:   /Library/Application Support/CyberShield
        # Linux:   /var/lib/cybershield  (fallback)

    @staticmethod
    def bin_dir() -> Path:
        # Windows: C:\Program Files\CyberShield
        # macOS:   /Library/CyberShield
        # Linux:   /usr/local/lib/cybershield

    @staticmethod
    def db_path(name: str = "cybershield.db") -> Path:
        return AppPaths.data_dir() / name

    @staticmethod
    def log_dir() -> Path:
        return AppPaths.data_dir() / "logs"

    @staticmethod
    def token_path() -> Path:
        return AppPaths.data_dir() / ".token"

    @staticmethod
    def ensure_dirs() -> None:
        # Creates data_dir() and log_dir(); does not create bin_dir() (installer does that)
```

`Config.__post_init__` sets `db_path`, `software_inventory_path`, `sample_cve_path` to paths under `AppPaths.data_dir()` **only when those fields still hold their dataclass default strings**. The `cfg` fixture in `conftest.py` overrides `db_path` with `tmp_path / "t.db"` before `__post_init__` runs — that override is kept because it differs from the default string.

### 3.2 `cybershield/models.py` — CRYPTOMINING kind unchanged, label added

The `Kind.CRYPTOMINING` value stays `"CRYPTOMINING"`. No rename. The only change:

`system_sensor.py` adds `"label": "High CPU (possible cryptomining)"` to the `detail` dict of every `CRYPTOMINING` event. The `Kind` enum, `KIND_DOMAIN`, and all test assertions referencing `Kind.CRYPTOMINING` are untouched.

### 3.3 `cybershield/database.py` — two new tables

```sql
CREATE TABLE IF NOT EXISTS path_allowlist (
    path TEXT PRIMARY KEY,
    added_ts REAL,
    note TEXT
);

CREATE TABLE IF NOT EXISTS alerted_incidents (
    incident_id TEXT PRIMARY KEY,
    ts REAL
);
```

New methods: `add_path_allowlist(path, note)`, `is_path_allowlisted(path) -> bool`, `mark_alerted(incident_id)`, `was_alerted(incident_id) -> bool`.

### 3.4 `cybershield/auth.py` — new

```python
class AuthManager:
    TOKEN_PATH: Path = AppPaths.token_path()   # resolved at import time

    @staticmethod
    def generate_and_save(token_path: Path | None = None) -> str:
        """Called once at install. Writes token with restricted permissions."""
        tok = secrets.token_hex(32)
        p = token_path or AuthManager.TOKEN_PATH
        p.write_text(tok)
        # Windows: icacls to set SYSTEM:F, Administrators:R, <installing user>:R
        # macOS:   chmod 0640, chown root:admin
        return tok

    @staticmethod
    def load(token_path: Path | None = None) -> str:
        p = token_path or AuthManager.TOKEN_PATH
        return p.read_text().strip()

    @staticmethod
    def sign(payload: str, token: str) -> str:
        return hmac.new(token.encode(), payload.encode(), "sha256").hexdigest()

    @staticmethod
    def verify(payload: str, sig: str, token: str) -> bool:
        return hmac.compare_digest(AuthManager.sign(payload, token), sig)

    @staticmethod
    def make_one_time_link(base_url: str, token: str) -> str:
        """Returns a URL with a short-lived signed nonce usable exactly once."""
        nonce = secrets.token_hex(16)
        ts = str(int(time.time()))
        sig = AuthManager.sign(f"{nonce}:{ts}", token)
        return f"{base_url}/auth/login?nonce={nonce}&ts={ts}&sig={sig}"
```

**One-time login link flow:**
1. Tray app calls `AuthManager.make_one_time_link("http://127.0.0.1:5000", token)`.
2. Browser opens the URL; Flask validates nonce + timestamp (< 60 s old) + HMAC, marks nonce used in a small in-memory set, sets a session cookie.
3. Any second use of the same nonce returns HTTP 403.

**CSRF:** a `@app.before_request` hook requires `X-CSRF-Token` on all POST/DELETE requests. In `app.config["TESTING"] = True` mode, auth and CSRF are disabled.

**`require_auth` decorator:** checks `X-CyberShield-Token` header against the loaded master token. Disabled in `TESTING` mode.

### 3.5 `cybershield/sensors/network_sensor.py` — `ConnectionTracker`

```python
class ConnectionTracker:
    """Tracks outbound 5-tuples so we can classify inbound packets as replies."""

    # Key: (proto, local_ip, local_port, remote_ip, remote_port)
    # Value: last-seen timestamp
    _table: dict[tuple, float]

    def record_outbound(self, proto: str, local_ip: str, local_port: int,
                        remote_ip: str, remote_port: int) -> None:
        self._table[(proto, local_ip, local_port, remote_ip, remote_port)] = time.monotonic()

    def is_reply(self, proto: str, src_ip: str, src_port: int,
                 dst_ip: str, dst_port: int) -> bool:
        """True iff we have a matching outbound record for this inbound packet.
        The inbound packet is: src=remote, dst=local.
        The outbound record is: local_ip=dst_ip, local_port=dst_port,
                                remote_ip=src_ip, remote_port=src_port.
        """
        return (proto, dst_ip, dst_port, src_ip, src_port) in self._table

    def prune(self, now: float, max_age: float = 120.0) -> None:
        cutoff = now - max_age
        dead = [k for k, t in self._table.items() if t < cutoff]
        for k in dead:
            del self._table[k]
```

**Protocol classification:**
- TCP: `proto = "tcp"` for all TCP packets.
- UDP standard DNS: `proto = "udp"`, `remote_port = 53`.
- QUIC: `proto = "udp"`, `remote_port = 443`.
- Video-call media (RTP over UDP, typically ports 1024–65535): `proto = "udp"` with any port — recorded as outbound when we see the outbound packet first.
- **Source port alone is never used.** A packet with `src_port == 53` but no matching 5-tuple is NOT treated as a reply.

`LiveNetworkSensor.handle(pkt)` is updated:
1. For packets where `src in own_addrs` (outbound): call `tracker.record_outbound(proto, src, sport, dst, dport)`, then return (do not feed to detector).
2. For inbound packets: call `tracker.is_reply(proto, src, sport, dst, dport)`. If True, skip (do not feed to detector). Otherwise feed as before.

`NetworkDetector.feed` signature and logic are **unchanged** — filtering is entirely in the sensor layer.

### 3.6 `cybershield/response.py` — macOS pf, start-time check, CRYPTOMINING guard, pending-confirmation model

**New action flow — the engine never executes automatically:**

```python
def respond(self, event: Event) -> None:
    action, detail = self._decide(event)
    event.action, event.action_detail = action, detail
    if action not in ("none", "logged", "skipped", "already-handled", "pending_confirmation"):
        target = self._target(event)
        self.db.add_action(event.id, action, target, "ok", detail)

def _decide(self, e: Event) -> tuple[str, str]:
    # 1. CRYPTOMINING: never act automatically
    if e.kind == Kind.CRYPTOMINING:
        return "logged", "High CPU events require manual confirmation"
    # 2. Below threshold
    if e.risk < self.cfg.response_threshold:
        return "logged", f"R={e.risk:.2f} below threshold {self.cfg.response_threshold}"
    # 3. Allowlist
    if self._allowlisted(e):
        return "skipped", f"{self._target(e)} is allowlisted"
    # 4. Already handled
    target = self._target(e)
    if (e.domain.value, target) in self._done:
        return "already-handled", f"{target} was already handled"
    # 5. Queue for confirmation — NEVER execute here
    return "pending_confirmation", f"awaiting user confirmation to act on {target}"

def confirm_action(self, event: Event) -> tuple[str, str]:
    """Called only after user confirms in the alert window."""
    if self.cfg.dry_run:
        return "dry-run", f"would {'block IP' if event.domain == Domain.NETWORK else 'terminate process'} {self._target(event)}"
    target = self._target(event)
    ok, msg = (self._block_ip(event.source) if event.domain == Domain.NETWORK
               else self._terminate(event))
    if ok:
        self._done.add((event.domain.value, target))
        action = "blocked" if event.domain == Domain.NETWORK else "terminated"
    else:
        action = "failed"
    event.action, event.action_detail = action, msg
    self.db.add_action(event.id, action, target, "ok" if ok else "error", msg)
    return action, msg
```

**macOS `pf` backend:**

```python
if self.platform == "darwin":
    anchor = "cybershield_xdr"
    if add:
        rule = f"block in quick from {ip} to any"
        return ["sh", "-c",
            f"echo '{rule}' | pfctl -a {anchor} -f - 2>/dev/null; pfctl -e 2>/dev/null"]
    return ["pfctl", "-a", anchor, "-F", "rules"]
```

**Start-time check in `_terminate`:**

```python
expected_start = e.detail.get("create_time")
if expected_start is not None:
    actual = proc.create_time()
    if abs(actual - expected_start) > 1.0:
        return False, f"refused: start time mismatch (expected {expected_start:.0f}, got {actual:.0f})"
```

`LiveSystemSensor` adds `"create_time": p.create_time()` to each process snapshot.

### 3.7 `config.py` — additions only

```python
# macOS trusted paths appended to existing Windows entries:
cpu_trusted_path_prefixes: tuple = (
    # Windows (existing)
    "c:\\windows\\", "c:\\program files\\", "c:\\program files (x86)\\",
    "c:\\programdata\\microsoft\\",
    # macOS (new)
    "/usr/libexec/", "/usr/sbin/", "/usr/bin/", "/system/", "/library/apple/",
)

# Engine-level flags
demo_mode: bool = False
```

### 3.8 `cybershield/sensors/system_sensor.py` — macOS paths, label, name+path allowlist

**Label:** `HostDetector.process` adds `"label": "High CPU (possible cryptomining)"` to the `detail` dict of every `CRYPTOMINING` event.

**macOS trusted paths:** no logic change needed — `HostDetector` already does `exe_l.startswith(self._trusted)`. The new prefixes in `Config` are picked up automatically.

**Name + path allowlist for all system names:**

The current logic is:
```python
if norm.replace(" ", "") in self._allow:
    continue   # suppress without checking path
```

New logic:
```python
if norm.replace(" ", "") in self._allow:
    if not exe_l or exe_l.startswith(self._trusted):
        continue   # name is allowlisted AND path is trusted (or no path given)
    # else: name matches allowlist but path is not trusted → do NOT suppress
```

This applies to every name on the allowlist, not only "ambiguous" names. Processes with no executable path (empty string) are still suppressed (kernel threads, etc.).

### 3.9 `cybershield/cve/lookup.py` — `lookup_cached`

```python
def lookup_cached(self, software_list: list) -> tuple[list, str]:
    """Return cached CVE records without any network call.
    Returns ([], "none") if no cache entry exists for any item."""
    if not software_list:
        return [], "none"
    merged = {}
    all_hit = True
    for sw in software_list:
        key = ("nvd:" + sw.cpe()) if self.cfg.cve_mode == "online" else ("offline:" + sw.cpe())
        cached = self.db.cache_get(key, self.cfg.cve_cache_ttl_s)
        if cached is None:
            all_hit = False
        else:
            for rec in cached:
                merged.setdefault(rec["id"] if isinstance(rec, dict) else rec.cve_id, rec)
    if not all_hit and not merged:
        return [], "none"
    # Convert cached dicts to CVERecord objects
    records = []
    for v in merged.values():
        if isinstance(v, dict):
            records.append(CVERecord(v["id"], v.get("cvss"), v.get("severity"),
                                     v.get("epss"), bool(v.get("kev")), v.get("description", "")))
        else:
            records.append(v)
    return records, "ok"
```

For offline mode, the sample data is small enough that `_load_sample` is fast; `lookup_cached` calls `_offline` directly (which reads from the in-memory list, not the network).

### 3.10 `cybershield/engine.py` — async enrichment, alert hook

```python
class Engine:
    def __init__(self, cfg, db, cve, response, mode="simulate",
                 services_provider=None, alert_manager=None):
        ...
        self._alert_manager = alert_manager   # None in existing tests → no change
        self._bg_pool = concurrent.futures.ThreadPoolExecutor(
            max_workers=2, thread_name_prefix="cve-enrich")

    def process(self, event: Event) -> list:
        changed = self.correlator.add(event)
        for e in changed:
            # Sync path: use whatever is cached
            e.cves, e.enrichment = self.cve.lookup_cached(e.software)
            if e.domain == Domain.NETWORK:
                self._attach_services(e)
            e.risk, e.band, e.breakdown = risk.score(e.level, e.cves, self.cfg)
            self.response.respond(e)       # → pending_confirmation or logged
            self.db.upsert_event(e)
            # Alert check
            if self._alert_manager and self._alert_manager.should_alert(e, self.db):
                self._alert_manager.mark_alerted(e.id, self.db)
                self._alert_manager.fire(e)
        # Background enrichment for the trigger event only
        self._bg_pool.submit(self._bg_enrich, event)
        self.processed += 1
        return changed

    def _attach_services(self, e: Event) -> None:
        """Port→Software mapping (extracted from old _enrich)."""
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
            # Re-evaluate response (idempotent — won't re-fire if already pending)
            self.response.respond(e)
            self.db.upsert_event(e)
        except Exception as exc:
            self.last_error = f"bg_enrich: {type(exc).__name__}: {exc}"

    def stop(self) -> None:
        self._stop.set()
        self._q.put(None)
        self._thread.join(timeout=5)
        self._bg_pool.shutdown(wait=True, cancel_futures=True)
```

The `_enrich` method from the original `engine.py` is replaced by `_attach_services` (sync, services only) + `_bg_enrich` (background, CVE network). All existing tests pass `alert_manager=None` and are unaffected.

### 3.11 `cybershield/notify.py` — new

```python
class AlertManager:
    def should_alert(self, event: Event, db: Database) -> bool:
        """True iff (correlated OR Critical band) AND not already alerted."""
        if event.level != "Critical" and event.band != "Critical":
            return False
        incident_id = event.correlated_with[0] if event.correlated_with else event.id
        return not db.was_alerted(incident_id)

    def mark_alerted(self, event_id: str, db: Database) -> None:
        event = ...  # resolved by caller
        incident_id = event.correlated_with[0] if event.correlated_with else event.id
        db.mark_alerted(incident_id)

    def fire(self, event: Event) -> None:
        """Send native notification; schedule alert window on UI thread."""
        self._send_native(event)
        # Non-blocking: open tkinter window on a daemon thread
        threading.Thread(target=self._show_window, args=(event,),
                         daemon=True, name=f"alert-{event.id[:6]}").start()

    def _send_native(self, event: Event) -> None:
        try:
            import plyer
            plyer.notification.notify(
                title="CyberShield Alert",
                message=f"{event.kind.value} from {event.source}  risk {event.risk:.2f}",
                app_name="CyberShield XDR", timeout=10)
        except Exception:
            pass   # plyer not installed or platform not supported

    def _show_window(self, event: Event) -> None:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.title("CyberShield Alert")
        root.resizable(False, False)
        # Fields
        tk.Label(root, text=f"Detection: {event.kind.value}").pack(anchor="w", padx=12, pady=(10,2))
        tk.Label(root, text=f"Source:    {event.source}").pack(anchor="w", padx=12)
        if event.detail.get("pid"):
            tk.Label(root, text=f"PID:       {event.detail['pid']}").pack(anchor="w", padx=12)
            tk.Label(root, text=f"Path:      {event.detail.get('exe','')}").pack(anchor="w", padx=12)
        tk.Label(root, text=f"Risk:      {event.risk:.2f}  [{event.band}]").pack(anchor="w", padx=12)
        import time as _t
        tk.Label(root, text=f"Time:      {_t.strftime('%Y-%m-%d %H:%M:%S', _t.localtime(event.ts))}").pack(anchor="w", padx=12, pady=(2,10))
        # Buttons
        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=(0,10))
        from cybershield.response import ResponseEngine
        response = self._response_engine
        cfg = self._cfg

        def on_action():
            verb = "Block IP" if event.domain.value == "network" else "Kill Process"
            if not messagebox.askyesno("Confirm", f"{verb}?\n{event.source}"):
                return
            action, detail = response.confirm_action(event)
            if action == "dry-run":
                messagebox.showinfo("Dry Run", "Dry run — no change was made.")
            else:
                messagebox.showinfo("Done", detail)
            root.destroy()

        def on_always_allow():
            exe = event.detail.get("exe", "")
            if exe:
                self._db.add_path_allowlist(exe, note="user: always allow")
            root.destroy()

        action_label = "Block IP" if event.domain.value == "network" else "Kill Process"
        tk.Button(btn_frame, text=action_label, command=on_action).pack(side="left", padx=4)
        tk.Button(btn_frame, text="Ignore", command=root.destroy).pack(side="left", padx=4)
        if event.domain.value == "host":
            tk.Button(btn_frame, text="Always Allow", command=on_always_allow).pack(side="left", padx=4)
        import webbrowser
        tk.Button(btn_frame, text="Details",
                  command=lambda: webbrowser.open(
                      f"http://127.0.0.1:{cfg.port}/#event-{event.id}")).pack(side="left", padx=4)
        root.mainloop()
```

`AlertManager.__init__` takes `response_engine`, `cfg`, and `db` so the window can call `confirm_action` and write to the allowlist.

### 3.12 `cybershield/tray.py` — new

Uses `pystray` on Windows, `rumps` on macOS, graceful no-op if neither installed.

```python
class CyberShieldTray:
    def __init__(self, cfg, auth_token: str):
        self.cfg = cfg
        self._token = auth_token
        self._paused = False
        self._real_actions = False

    def _api(self, method: str, path: str, json: dict | None = None):
        """Authenticated request to the engine dashboard."""
        import requests as req
        ts = str(int(time.time()))
        sig = AuthManager.sign(ts, self._token)
        headers = {"X-CyberShield-Token": sig, "X-Token-Ts": ts,
                   "X-CSRF-Token": sig}  # same sig reused as CSRF token
        url = f"http://{self.cfg.host}:{self.cfg.port}{path}"
        r = getattr(req, method)(url, headers=headers, json=json, timeout=5)
        return r.json()

    def on_open_dashboard(self):
        link = AuthManager.make_one_time_link(
            f"http://{self.cfg.host}:{self.cfg.port}", self._token)
        import webbrowser
        webbrowser.open(link)

    def on_pause(self):
        self._api("post", "/api/engine/pause")
        self._paused = True

    def on_resume(self):
        self._api("post", "/api/engine/resume")
        self._paused = False

    def on_enable_real_actions(self):
        """Admin only. Disables dry-run for the current engine session."""
        self._api("post", "/api/engine/real-actions")
        self._real_actions = True

    def _is_admin(self) -> bool:
        try:
            if os.name == "nt":
                import ctypes
                return bool(ctypes.windll.shell32.IsUserAnAdmin())
            return os.geteuid() == 0
        except Exception:
            return False
```

`tray_main.py` is the entry point: initialises `AppPaths`, loads `AuthManager.load()`, starts `CyberShieldTray`, runs the platform event loop.

### 3.13 `engine_main.py` — new

Thin wrapper for the packaged engine binary:
- Calls `AppPaths.ensure_dirs()`.
- Builds `Config` with defaults (live mode, `dry_run=True`, offline CVE).
- Accepts `--demo`, `--no-dry-run --i-understand-risks` flags.
- Starts sensors, engine, Flask dashboard, `AlertManager`.
- Logs to `AppPaths.log_dir() / "engine.log"` (no console output — runs as SYSTEM).
- Handles `SIGTERM` / Windows service stop signal for clean shutdown.

### 3.14 `cybershield/dashboard/app.py` — auth, pause/resume, unblock, demo gate

New endpoints:
```python
POST /api/engine/pause          → engine.pause()
POST /api/engine/resume         → engine.resume()
POST /api/engine/real-actions   → cfg.dry_run = False  (admin guard in tray)
POST /api/unblock               → response.unblock_ip(ip)
GET  /auth/login?nonce=...      → validate one-time link, set session cookie
```

`Engine.pause()` / `Engine.resume()`: set `self._paused` flag; `_loop` checks flag before processing each event (discards while paused with a log warning).

Demo gate: `POST /api/simulate/<name>` returns 403 unless `engine.mode == "demo"`. `/api/status` includes `scenarios` only when `engine.mode == "demo"`.

---

## 4. File layout after implementation

```
cybershield-xdr/
├── config.py                           (modified: macOS paths, demo_mode)
├── main.py                             (unchanged: CLI tool)
├── engine_main.py                      (new: packaged engine entry point)
├── tray_main.py                        (new: packaged tray entry point)
├── requirements.txt                    (unchanged)
├── requirements-pinned.txt             (new)
├── requirements-dev.txt                (new)
├── install.bat / uninstall.bat         (new)
├── install.command / uninstall.command (new)
│
├── cybershield/
│   ├── models.py          (unchanged — CRYPTOMINING kind preserved)
│   ├── correlation.py     (unchanged)
│   ├── risk.py            (unchanged)
│   ├── engine.py          (modified: async enrichment, alert hook, pause flag)
│   ├── database.py        (modified: two new tables + four methods)
│   ├── response.py        (modified: pending-confirmation model, macOS pf,
│   │                                 start-time check, CRYPTOMINING guard)
│   ├── paths.py           (new)
│   ├── auth.py            (new)
│   ├── notify.py          (new)
│   ├── tray.py            (new)
│   ├── simulator.py       (unchanged)
│   ├── cve/lookup.py      (modified: lookup_cached)
│   ├── dashboard/app.py   (modified: auth, pause/resume, unblock, demo gate,
│   │                                 one-time login endpoint)
│   ├── dashboard/templates/index.html  (unchanged)
│   └── sensors/
│       ├── network_sensor.py  (modified: ConnectionTracker, reply filtering)
│       ├── system_sensor.py   (modified: label, macOS paths, path allowlist)
│       └── software.py        (unchanged)
│
├── tests/
│   ├── conftest.py                   (unchanged — cfg fixture already overrides db_path)
│   ├── test_correlation_risk.py      (unchanged)
│   ├── test_cve.py                   (unchanged)
│   ├── test_detectors.py             (modified: add label assertion to CRYPTOMINING test)
│   ├── test_engine_dashboard.py      (modified: demo mode, pause/resume, unblock)
│   ├── test_response.py              (modified: pending-confirmation, macOS, start-time)
│   ├── test_paths.py                 (new)
│   ├── test_auth.py                  (new)
│   ├── test_notify.py                (new)
│   ├── test_network_reply_filter.py  (new)
│   ├── test_host_macos_paths.py      (new)
│   └── test_async_enrichment.py      (new)
│
└── docs/
    ├── paper_corrections.md       (new)
    └── manual_test_checklist.md   (new)
```

---

## 5. Installer design

### 5.1 Windows — `install.bat`

```
1.  Require admin (net session; UAC re-launch if needed)
2.  Open log: %TEMP%\cybershield_install.log
3.  Detect Python ≥3.11 (py -3.11 --version); install via winget if missing
4.  Download Npcap; verify SHA-256; launch silent installer
5.  mkdir "C:\Program Files\CyberShield" (icacls SYSTEM:F, Admins:F, Users:RX)
6.  mkdir "%PROGRAMDATA%\CyberShield" (icacls SYSTEM:F, Admins:F, Users:R)
7.  py -3.11 -m venv "%PROGRAMDATA%\CyberShield\venv"
8.  pip install -r requirements-pinned.txt
9.  pyinstaller builds for engine + tray
10. Copy binaries to "C:\Program Files\CyberShield\"
11. schtasks /Create /TN CyberShieldEngine /SC ONSTART /RL HIGHEST /RU SYSTEM
           /TR "\"C:\Program Files\CyberShield\CyberShieldEngine.exe\""
12. Generate token; write to %PROGRAMDATA%\CyberShield\.token;
    icacls: SYSTEM:F, Administrators:R, %USERNAME%:R
13. schtasks /Run /TN CyberShieldEngine
14. Wait ≤30 s for /api/status to show sensor_errors==[]
15. Create shortcuts; register tray in HKCU Run
Idempotent: each step checks before acting.
```

### 5.2 macOS — `install.command`

```
1.  Require sudo (osascript prompt)
2.  Log to /tmp/cybershield_install.log
3.  Detect Python ≥3.11; install via brew if missing
4.  mkdir /Library/CyberShield (chmod 755, chown root:wheel)
5.  mkdir /Library/Application\ Support/CyberShield (chmod 750, chown root:admin)
6.  python3 -m venv /Library/Application\ Support/CyberShield/venv
7.  pip install -r requirements-pinned.txt
8.  pyinstaller builds
9.  Copy engine binary to /Library/CyberShield/
10. Write token to /Library/Application Support/CyberShield/.token
    (chmod 0640, chown root:admin)
11. Write + load /Library/LaunchDaemons/com.cybershield.engine.plist
12. cp -r CyberShieldTray.app /Applications/
13. Write ~/Library/LaunchAgents/com.cybershield.tray.plist; launchctl load
14. Wait ≤30 s for /api/status sensor_errors==[]
Idempotent: check before each step.
```

---

## 6. Key design decisions

### 6.1 `pending_confirmation` replaces automatic action
`ResponseEngine.respond` now returns `"pending_confirmation"` instead of immediately executing. `confirm_action` is the only path to execution. This is not a dry-run wrapper — it is a structural change: the engine has no code path that executes a kill or block without an explicit external call.

### 6.2 Full 5-tuple tracking, never source-port alone
UDP source port 53 on its own would suppress any inbound UDP from port 53, regardless of whether we made a DNS query. The 5-tuple `(proto, local_ip, local_port, remote_ip, remote_port)` requires a matching outbound record. QUIC over UDP/443 uses the same mechanism: we record the outbound connection and classify the reply exactly.

### 6.3 `CRYPTOMINING` kind string preserved
Renaming the `Kind` enum value would break existing database rows, the JS `KIND` map, and 43 tests. The requirement (correction 8) says keep the kind, change only the label. The label lives in `detail["label"]` and is set by `HostDetector`.

### 6.4 Path check for all allowlisted names (not just "ambiguous" ones)
The original design checked paths only for a hand-picked "ambiguous" set. Correction 9 says check every allowlisted name. The implementation wraps the existing `continue` with a path guard. Processes with no path (empty exe string) are still suppressed (kernel threads, daemons without a file path).

### 6.5 Token file, not OS credential store
A SYSTEM-account service cannot access a user's credential store (Windows Credential Manager or macOS Keychain are per-user). The token is stored in a file under `%PROGRAMDATA%\CyberShield\.token` with NTFS ACL restricting read to SYSTEM, Administrators, and the installing user. The browser gets access via a one-time login link, not the master token.

### 6.6 Scheduled Task, not Windows Service
Windows Services require a service control binary structure. A Scheduled Task with SYSTEM account, `Run whether user is logged on or not`, and `At Startup` trigger achieves the same behaviour with no additional code. Verification: `schtasks /Query /TN CyberShieldEngine`.

---

## 7. What cannot be verified in this environment

The following are designed from documentation and require real hardware to test:

| Item | Reason untestable here |
|------|------------------------|
| `pf` anchor on macOS | Windows development environment |
| LaunchDaemon auto-start after reboot | No Mac available |
| macOS Keychain / token file permissions | No Mac |
| `rumps` menu-bar integration | macOS only |
| macOS trusted-path CPU suppression | Relies on macOS path conventions |
| `install.command` end-to-end | No Mac |
| Npcap packet capture on Windows | Requires Npcap install + admin rights |
| Scheduled Task creation | Requires admin rights; not run during dev |
| Alert window rendering (tkinter) | No display server in CI |
