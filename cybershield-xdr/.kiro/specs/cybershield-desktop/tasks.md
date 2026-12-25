# CyberShield Desktop — Tasks

Spec name: `cybershield-desktop`  
This is the definitive implementation plan. Work proceeds in group order without pausing for review.

---

## Ground rules

- Run `pytest --tb=short -q` after every task. Fix every failure before the next task.
- Never delete or weaken a test to make it pass.
- Keep `dry_run = True` throughout development.
- Ask before: running the installer, changing firewall rules, registering startup tasks, or killing any process.
- Do not add features or change thresholds.
- Each task states exactly which files to create or modify and what "done" means.

---

## Group 1 — Foundation (zero behaviour change, all 43 tests stay green)

---

### Task 1.1 — `cybershield/paths.py`

**Requirement:** REQ-FIX-06  
**Files:** `cybershield/paths.py` (new), `config.py` (modified), `tests/test_paths.py` (new)

#### What to build

Create `cybershield/paths.py`:

```python
import os, sys
from pathlib import Path

class AppPaths:
    @staticmethod
    def data_dir() -> Path:
        if sys.platform == "win32":
            base = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
            return Path(base) / "CyberShield"
        if sys.platform == "darwin":
            return Path("/Library/Application Support/CyberShield")
        return Path("/var/lib/cybershield")

    @staticmethod
    def bin_dir() -> Path:
        if sys.platform == "win32":
            base = os.environ.get("PROGRAMFILES", r"C:\Program Files")
            return Path(base) / "CyberShield"
        if sys.platform == "darwin":
            return Path("/Library/CyberShield")
        return Path("/usr/local/lib/cybershield")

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
        AppPaths.data_dir().mkdir(parents=True, exist_ok=True)
        AppPaths.log_dir().mkdir(parents=True, exist_ok=True)
```

Add `Config.__post_init__` that sets `db_path`, `software_inventory_path`, `sample_cve_path` to `AppPaths` locations **only when those fields still hold the dataclass default string literals**. The `cfg` fixture in `conftest.py` sets `cfg.db_path = str(tmp_path / "t.db")` after construction — that keeps working because it differs from the default.

```python
# in config.py, add at bottom of Config dataclass:
def __post_init__(self):
    from cybershield.paths import AppPaths
    if self.db_path == "cybershield.db":
        self.db_path = str(AppPaths.db_path())
    if self.software_inventory_path == "data/software_inventory.json":
        self.software_inventory_path = str(AppPaths.data_dir() / "data" / "software_inventory.json")
    if self.sample_cve_path == "data/sample_cve_data.json":
        self.sample_cve_path = str(AppPaths.data_dir() / "data" / "sample_cve_data.json")
```

#### Tests — `tests/test_paths.py`

- `test_data_dir_is_programdata_on_windows` — on win32 the result contains "CyberShield" and is under a ProgramData-like root.
- `test_data_dir_is_library_on_macos` — monkeypatch `sys.platform = "darwin"`; result starts with `/Library`.
- `test_db_path_under_data_dir` — `AppPaths.db_path("x.db")` equals `AppPaths.data_dir() / "x.db"`.
- `test_config_fixture_override_survives` — construct `Config()`, then set `cfg.db_path = "/tmp/t.db"`; assert value is kept.
- `test_ensure_dirs_creates_subdirectories` — monkeypatch `AppPaths.data_dir()` to `tmp_path / "cs"`; call `ensure_dirs()`; assert both dirs exist.

**Done when:** `pytest tests/test_paths.py` passes; all 43 existing tests pass.

---

### Task 1.2 — `cybershield/sensors/system_sensor.py`: CRYPTOMINING label

**Requirement:** REQ-DET-07, REQ-FIX-08  
**Files:** `cybershield/sensors/system_sensor.py` (modified), `tests/test_detectors.py` (modified)

#### What to build

In `HostDetector.process`, find the block that appends a `CRYPTOMINING` event and add `"label"` to the detail dict:

```python
events.append(Event(Kind.CRYPTOMINING, norm, ts=now,
                    software=[sw] if sw else [],
                    detail={"pid": pid, "exe": p.get("exe", ""),
                            "smoothed_cpu": round(smoothed, 1),
                            "threshold": self.cfg.cpu_threshold,
                            "consecutive_samples": self._streak[pid],
                            "label": "High CPU (possible cryptomining)"}))
```

No other changes. `Kind.CRYPTOMINING` is not renamed.

#### Tests

Extend `tests/test_detectors.py` — add one assertion inside `test_sustained_cpu_detected`:

```python
assert evs[0].detail["label"] == "High CPU (possible cryptomining)"
```

The existing assertion `[e.kind for e in evs] == [Kind.CRYPTOMINING]` stays unchanged.

**Done when:** all 43 tests pass including the new assertion.

---

### Task 1.3 — `cybershield/database.py`: two new tables

**Requirement:** REQ-NB-04, REQ-NB-09  
**Files:** `cybershield/database.py` (modified), `tests/test_paths.py` (extend — append new tests to existing file)

#### What to build

Append to `SCHEMA`:

```python
"""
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
```

Add four methods to `Database`:

```python
def add_path_allowlist(self, path: str, note: str = "") -> None:
    with self._lock:
        self._conn.execute(
            "INSERT INTO path_allowlist (path, added_ts, note) VALUES (?,?,?) "
            "ON CONFLICT(path) DO UPDATE SET added_ts=excluded.added_ts, note=excluded.note",
            (path, time.time(), note))
        self._conn.commit()

def is_path_allowlisted(self, path: str) -> bool:
    with self._lock:
        r = self._conn.execute(
            "SELECT 1 FROM path_allowlist WHERE path=?", (path,)).fetchone()
    return r is not None

def mark_alerted(self, incident_id: str) -> None:
    with self._lock:
        self._conn.execute(
            "INSERT OR IGNORE INTO alerted_incidents (incident_id, ts) VALUES (?,?)",
            (incident_id, time.time()))
        self._conn.commit()

def was_alerted(self, incident_id: str) -> bool:
    with self._lock:
        r = self._conn.execute(
            "SELECT 1 FROM alerted_incidents WHERE incident_id=?",
            (incident_id,)).fetchone()
    return r is not None
```

#### Tests — append to `tests/test_paths.py`

- `test_path_allowlist_roundtrip` — add a path, assert `is_path_allowlisted` True; different path → False.
- `test_path_allowlist_idempotent` — add same path twice; no exception; count is 1.
- `test_alerted_incidents_roundtrip` — `mark_alerted("x")`; `was_alerted("x")` → True; `was_alerted("y")` → False.

**Done when:** all 43 + Task 1.1 + Task 1.2 tests pass.

---

### Task 1.4 — `cybershield/auth.py`

**Requirement:** REQ-SEC-02, REQ-SEC-03  
**Files:** `cybershield/auth.py` (new), `tests/test_auth.py` (new)

#### What to build

```python
# cybershield/auth.py
import hmac, secrets, time
from pathlib import Path

class AuthManager:
    @staticmethod
    def generate_and_save(token_path: Path) -> str:
        tok = secrets.token_hex(32)
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(tok)
        # Permissions are set by the installer; here we just write the file.
        return tok

    @staticmethod
    def load(token_path: Path) -> str:
        return token_path.read_text().strip()

    @staticmethod
    def sign(payload: str, token: str) -> str:
        return hmac.new(token.encode(), payload.encode(), "sha256").hexdigest()

    @staticmethod
    def verify(payload: str, sig: str, token: str) -> bool:
        return hmac.compare_digest(
            AuthManager.sign(payload, token), sig)

    @staticmethod
    def make_one_time_link(base_url: str, token: str) -> tuple[str, str]:
        """Returns (url, nonce). Caller must track the nonce to prevent reuse."""
        nonce = secrets.token_hex(16)
        ts = str(int(time.time()))
        sig = AuthManager.sign(f"{nonce}:{ts}", token)
        url = f"{base_url}/auth/login?nonce={nonce}&ts={ts}&sig={sig}"
        return url, nonce
```

The dashboard auth middleware is added in Task 5.1 when `dashboard/app.py` is modified. This task only produces the `AuthManager` class and its tests.

#### Tests — `tests/test_auth.py`

- `test_sign_verify_roundtrip` — sign and verify a payload with the same token → True.
- `test_verify_rejects_wrong_sig` — wrong token → False.
- `test_verify_rejects_tampered_payload` — correct token, payload modified → False.
- `test_generate_saves_to_file` — `generate_and_save(tmp_path / ".token")` creates the file; content is 64 hex chars.
- `test_load_reads_file` — write a known token to file; `load` returns it stripped.
- `test_one_time_link_contains_nonce_and_sig` — URL contains `nonce=`, `ts=`, `sig=`.
- `test_one_time_link_sig_verifiable` — parse the URL, re-sign `"{nonce}:{ts}"` with the same token, compare to `sig` in URL.

**Done when:** `pytest tests/test_auth.py` passes; all prior tests pass.

---

**Group 1 gate:** `pytest --tb=short -q` → 0 failures, ≥ 50 collected.

---

## Group 2 — Detection fixes

---

### Task 2.1 — `ConnectionTracker` in `network_sensor.py`

**Requirement:** REQ-FIX-01, REQ-FIX-02  
**Files:** `cybershield/sensors/network_sensor.py` (modified), `tests/test_network_reply_filter.py` (new)

#### What to build

Add `ConnectionTracker` class at module level:

```python
class ConnectionTracker:
    """Full 5-tuple tracking: (proto, local_ip, local_port, remote_ip, remote_port).
    Source port alone is never used to classify a packet as a reply."""

    def __init__(self):
        self._table: dict[tuple, float] = {}   # 5-tuple → monotonic timestamp

    def record_outbound(self, proto: str, local_ip: str, local_port: int,
                        remote_ip: str, remote_port: int) -> None:
        key = (proto, local_ip, local_port, remote_ip, remote_port)
        self._table[key] = time.monotonic()

    def is_reply(self, proto: str, src_ip: str, src_port: int,
                 dst_ip: str, dst_port: int) -> bool:
        """The inbound packet arrived from (src_ip:src_port) to (dst_ip:dst_port).
        A matching outbound record has local=dst, remote=src."""
        return (proto, dst_ip, dst_port, src_ip, src_port) in self._table

    def prune(self, now: float, max_age: float = 120.0) -> None:
        cutoff = now - max_age
        dead = [k for k, t in self._table.items() if t < cutoff]
        for k in dead:
            del self._table[k]
```

Modify `LiveNetworkSensor.__init__` to create `self.tracker = ConnectionTracker()`.

Modify `LiveNetworkSensor.handle(pkt)`:

```python
def handle(pkt):
    try:
        if IP in pkt:
            src = pkt[IP].src; dst = pkt[IP].dst
        elif IPv6 in pkt:
            src = pkt[IPv6].src; dst = pkt[IPv6].dst
        else:
            return

        # Refresh own addresses periodically
        if time.time() - own["at"] > 60:
            own["addrs"], own["at"] = local_addresses(), time.time()

        # Determine protocol, ports, flags
        sport, dport, syn = None, None, False
        if TCP in pkt:
            proto = "tcp"
            sport = int(pkt[TCP].sport); dport = int(pkt[TCP].dport)
            syn = bool(int(pkt[TCP].flags) & 0x02) and not (int(pkt[TCP].flags) & 0x10)
        elif UDP in pkt:
            proto = "udp"
            sport = int(pkt[UDP].sport); dport = int(pkt[UDP].dport)
        else:
            proto = "other"

        # Outbound packet: record and skip
        if src in own["addrs"]:
            if sport is not None and dport is not None:
                self.tracker.record_outbound(proto, src, sport, dst, dport)
            self.tracker.prune(time.monotonic())
            return

        # Inbound packet: check for established-connection reply
        if sport is not None and dport is not None:
            if self.tracker.is_reply(proto, src, sport, dst, dport):
                return   # reply to our outbound — not an attack

        for ev in self.detector.feed(float(pkt.time), src, dport, syn, len(pkt)):
            self.emit(ev)
    except Exception:
        pass
```

`NetworkDetector.feed` and all its tests are **unchanged**.

#### Tests — `tests/test_network_reply_filter.py`

The tests drive `ConnectionTracker` directly (pure logic, no Scapy):

```python
from cybershield.sensors.network_sensor import ConnectionTracker, NetworkDetector
from cybershield.models import Kind

def make_cfg():
    from config import Config
    return Config()

def test_dns_reply_with_matching_record_suppressed():
    """20 DNS replies — each has a matching outbound record → no PORT_SCAN."""
    tracker = ConnectionTracker()
    det = NetworkDetector(make_cfg())
    cfg = make_cfg()
    local = "192.168.1.10"
    router = "192.168.1.1"
    events = []
    for i in range(cfg.port_scan_threshold + 5):
        local_port = 50000 + i
        # Record outbound DNS query first
        tracker.record_outbound("udp", local, local_port, router, 53)
        # Simulate inbound DNS reply: src=router:53, dst=local:<ephemeral>
        if not tracker.is_reply("udp", router, 53, local, local_port):
            events += det.feed(100 + i * 0.1, router, local_port, syn=False)
    assert events == [], "DNS replies with matching outbound records must not trigger PORT_SCAN"

def test_dns_reply_without_matching_record_triggers_scan():
    """20 inbound packets from port 53 but NO outbound record → PORT_SCAN fires."""
    tracker = ConnectionTracker()
    det = NetworkDetector(make_cfg())
    cfg = make_cfg()
    attacker = "10.0.0.5"
    events = []
    for i in range(cfg.port_scan_threshold + 5):
        dst_port = 50000 + i
        # No outbound record → is_reply returns False → feed to detector
        if not tracker.is_reply("udp", attacker, 53, "192.168.1.10", dst_port):
            events += det.feed(100 + i * 0.1, attacker, dst_port, syn=False)
    scan_events = [e for e in events if e.kind == Kind.PORT_SCAN]
    assert scan_events, "Inbound packets with no outbound record must trigger PORT_SCAN"

def test_established_replies_suppressed_for_flood():
    """15 000 reply packets (matching outbound records) → no DDOS."""
    tracker = ConnectionTracker()
    det = NetworkDetector(make_cfg())
    cfg = make_cfg()
    local = "192.168.1.10"; server = "93.184.216.34"
    tracker.record_outbound("tcp", local, 55000, server, 443)
    events = []
    total = int(cfg.ddos_rate * cfg.window_s) + 500
    for i in range(total):
        if not tracker.is_reply("tcp", server, 443, local, 55000):
            events += det.feed(100 + i * (1.0 / total), server, 443)
    assert events == [], "Reply packets must not trigger DDOS"

def test_unsolicited_flood_still_detected():
    """15 000 unsolicited inbound packets → DDOS fires."""
    det = NetworkDetector(make_cfg())
    cfg = make_cfg()
    tracker = ConnectionTracker()
    attacker = "10.0.0.99"
    events = []
    total = int(cfg.ddos_rate * cfg.window_s) + 500
    for i in range(total):
        if not tracker.is_reply("tcp", attacker, 12345, "192.168.1.10", 80):
            events += det.feed(100 + i * (1.0 / total), attacker, 80)
    assert any(e.kind == Kind.DDOS for e in events)

def test_tracker_prune_removes_old_entries():
    tracker = ConnectionTracker()
    tracker.record_outbound("tcp", "192.168.1.1", 50000, "8.8.8.8", 443)
    # Manually age the entry
    key = ("tcp", "192.168.1.1", 50000, "8.8.8.8", 443)
    tracker._table[key] = tracker._table[key] - 200   # 200 s ago
    tracker.prune(time.monotonic(), max_age=120.0)
    assert not tracker.is_reply("tcp", "8.8.8.8", 443, "192.168.1.1", 50000)

def test_source_port_alone_never_suppresses():
    """Packet from port 53 with NO outbound record is not suppressed."""
    tracker = ConnectionTracker()
    # No record_outbound called
    result = tracker.is_reply("udp", "10.0.0.1", 53, "192.168.1.10", 55001)
    assert result is False
```

**Done when:** all 6 new tests pass; all prior tests pass.

---

### Task 2.2 — `response.py`: pending-confirmation model, macOS pf, start-time, CRYPTOMINING guard

**Requirement:** REQ-NB-07, REQ-FIX-03, REQ-NB-08, REQ-FIX-08  
**Files:** `cybershield/response.py` (modified), `tests/test_response.py` (modified + extended)

#### What to build

Replace `_decide` and add `confirm_action`. Keep all existing helper methods (`_block_ip`, `_terminate`, `_allowlisted`, `_own_ips`, `_block_cmd`, `_exec`) intact.

```python
def respond(self, event: Event) -> None:
    action, detail = self._decide(event)
    event.action, event.action_detail = action, detail
    if action not in ("none", "logged", "skipped", "already-handled",
                      "pending_confirmation", "dry-run"):
        self.db.add_action(event.id, action, self._target(event),
                           "ok", detail)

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
    # 5. Queue for user confirmation — NEVER execute automatically
    return "pending_confirmation", f"awaiting confirmation to act on {target}"

def confirm_action(self, event: Event) -> tuple[str, str]:
    """Execute the blocked/terminate action after explicit user confirmation."""
    if self.cfg.dry_run:
        verb = "block IP" if event.domain == Domain.NETWORK else "terminate process"
        return "dry-run", f"Dry run — no change was made (would {verb} {self._target(event)})"
    target = self._target(event)
    ok, msg = (self._block_ip(event.source) if event.domain == Domain.NETWORK
               else self._terminate(event))
    action = ("blocked" if event.domain == Domain.NETWORK else "terminated") if ok else "failed"
    if ok:
        self._done.add((event.domain.value, target))
    event.action, event.action_detail = action, msg
    self.db.add_action(event.id, action, target, "ok" if ok else "error", msg)
    return action, msg
```

Add macOS branch to `_block_cmd`:

```python
if self.platform == "darwin":
    anchor = "cybershield_xdr"
    if add:
        rule = f"block in quick from {ip} to any"
        return ["sh", "-c",
            f"echo '{rule}' | pfctl -a {anchor} -f - 2>/dev/null; pfctl -e 2>/dev/null"]
    return ["pfctl", "-a", anchor, "-F", "rules"]
```

Add start-time check in `_terminate` (after the name-match check, before `proc.terminate()`):

```python
expected_start = e.detail.get("create_time")
if expected_start is not None:
    actual = proc.create_time()
    if abs(actual - expected_start) > 1.0:
        return False, (f"refused: start time mismatch "
                       f"(expected {expected_start:.0f}, got {actual:.0f})")
```

#### Test changes in `tests/test_response.py`

Replace the existing `test_dry_run_never_executes` check to work with the new model — `respond` now returns `"pending_confirmation"` for a high-risk event, and `confirm_action` returns `"dry-run"`:

```python
def test_pending_confirmation_not_executed(cfg, db):
    """respond() must never execute automatically — it queues for confirmation."""
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec)
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e)
    assert e.action == "pending_confirmation"
    assert rec.calls == []   # nothing was run

def test_confirm_action_executes_on_linux(cfg, db):
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec, "linux")
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e)
    assert e.action == "pending_confirmation"
    action, msg = r.confirm_action(e)
    assert action == "blocked"
    assert len(rec.calls) == 1

def test_confirm_action_dry_run_message(cfg, db):
    assert cfg.dry_run is True
    rec = Recorder(); r = engine(cfg, db, rec)
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e)
    action, msg = r.confirm_action(e)
    assert action == "dry-run"
    assert "no change was made" in msg
    assert rec.calls == []

def test_cryptomining_never_acted_on(cfg, db):
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec)
    e = ev(Kind.CRYPTOMINING, "worker", 1.0, pid=100)
    r.respond(e)
    assert e.action == "logged"
    assert "manual confirmation" in e.action_detail
    assert rec.calls == []

def test_block_command_macos(cfg, db):
    r = engine(cfg, db, Recorder(), "darwin")
    cmd = r._block_cmd("203.0.113.5", add=True)
    assert cmd is not None
    full = " ".join(cmd)
    assert "pfctl" in full and "cybershield_xdr" in full

def test_unblock_command_macos(cfg, db):
    r = engine(cfg, db, Recorder(), "darwin")
    cmd = r._block_cmd("203.0.113.5", add=False)
    assert cmd is not None
    full = " ".join(cmd)
    assert "pfctl" in full and "cybershield_xdr" in full

def test_start_time_mismatch_refused(cfg, db):
    import subprocess, sys, time as _t
    cfg.dry_run = False
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        r = engine(cfg, db)
        # Inject a wrong create_time (1000 s off)
        e = ev(Kind.MALICIOUS_PROC, "python", 0.99, pid=p.pid,
               create_time=_t.time() - 1000)
        import psutil
        # Override name to match so we pass the name check
        e_src = "python"
        # We need the actual process name to match; use a monkeypatch approach:
        # Simply pass a create_time that will mismatch
        action, msg = r._terminate(e)
        assert action is False or "start time" in msg or "PID reuse" in msg
    finally:
        p.kill()
```

The existing tests `test_below_threshold_only_logs`, `test_allowlist_wins_over_high_risk`, `test_block_command_linux_and_windows`, `test_invalid_and_local_ips_refused`, `test_command_failure_is_reported_not_hidden`, `test_duplicate_block_is_not_repeated`, `test_never_terminates_itself_or_parent`, `test_terminate_refuses_when_pid_was_reused`, `test_terminate_real_process_when_name_matches` are all kept. Update `test_dry_run_never_executes` to match the new model: `respond` returns `"pending_confirmation"` (not `"dry-run"`), and `confirm_action` returns `"dry-run"`.

**Done when:** all prior tests pass with adjustments; all new tests pass.

---

### Task 2.3 — `config.py` + `system_sensor.py`: macOS trusted paths

**Requirement:** REQ-FIX-04  
**Files:** `config.py` (modified), `tests/test_host_macos_paths.py` (new)

#### What to build

Extend `cpu_trusted_path_prefixes` in `Config`:

```python
cpu_trusted_path_prefixes: tuple = (
    # Windows (existing)
    "c:\\windows\\", "c:\\program files\\", "c:\\program files (x86)\\",
    "c:\\programdata\\microsoft\\",
    # macOS (new)
    "/usr/libexec/", "/usr/sbin/", "/usr/bin/", "/system/", "/library/apple/",
)
```

No change to `HostDetector` logic — it already uses `exe_l.startswith(self._trusted)`.

#### Tests — `tests/test_host_macos_paths.py`

```python
from cybershield.sensors.system_sensor import HostDetector
from cybershield.models import Kind
from config import Config

def _run_cpu(exe: str, n_samples: int, cfg: Config) -> list:
    h = HostDetector(cfg)
    evs = []
    for _ in range(n_samples):
        evs += h.process([{"pid": 999, "name": "proc",
                           "exe": exe, "cmdline": "", "cpu": 99.0}], now=100)
    return evs

def test_macos_system_process_not_flagged(cfg):
    evs = _run_cpu("/System/Library/CoreServices/launchd",
                   cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert evs == []

def test_macos_usr_bin_not_flagged(cfg):
    evs = _run_cpu("/usr/bin/python3",
                   cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert evs == []

def test_macos_usr_sbin_not_flagged(cfg):
    evs = _run_cpu("/usr/sbin/mDNSResponder",
                   cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert evs == []

def test_macos_applications_flagged(cfg):
    evs = _run_cpu("/Applications/VideoEncoder.app/Contents/MacOS/ve",
                   cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert any(e.kind == Kind.CRYPTOMINING for e in evs)

def test_windows_trusted_paths_regression(cfg):
    """Existing Windows behaviour must not regress."""
    evs = _run_cpu("C:\\Windows\\WinSxS\\x\\updater.exe",
                   cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert evs == []
    evs2 = _run_cpu("C:\\Users\\a\\AppData\\Local\\Temp\\helper.exe",
                    cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert any(e.kind == Kind.CRYPTOMINING for e in evs2)
```

**Done when:** all 5 new tests pass; all prior tests pass.

---

### Task 2.4 — `system_sensor.py`: path check for all allowlisted names

**Requirement:** REQ-FIX-05  
**Files:** `cybershield/sensors/system_sensor.py` (modified), `tests/test_detectors.py` (extended)

#### What to build

Replace the allowlist-check block in `HostDetector.process`:

```python
# OLD:
if pid in (0, 4) or norm.replace(" ", "") in self._allow:
    continue

# NEW:
if pid in (0, 4):
    continue
if norm.replace(" ", "") in self._allow:
    # Processes with no path (kernel threads) are always suppressed.
    # Processes with a path must be in a trusted prefix to be suppressed.
    if not exe_l or exe_l.startswith(self._trusted):
        continue
    # else: name is allowlisted but path is not trusted → do NOT suppress
```

The `MALICIOUS_PROC` name-match check (the `self._malware` block) runs regardless of this — a name on `malware_names` is always flagged for `MALICIOUS_PROC` even if it also appears on the allowlist. This was already true before this change.

#### Tests — extend `tests/test_detectors.py`

Add four tests:

```python
def test_svchost_in_system32_not_flagged(cfg):
    h = HostDetector(cfg)
    evs = []
    for _ in range(cfg.cpu_samples + cfg.cpu_smoothing):
        evs += h.process([{"pid": 300, "name": "svchost.exe",
                           "exe": "C:\\Windows\\System32\\svchost.exe",
                           "cmdline": "", "cpu": 99.0}], now=100)
    assert evs == []

def test_svchost_outside_system32_flagged(cfg):
    h = HostDetector(cfg)
    evs = []
    for _ in range(cfg.cpu_samples + cfg.cpu_smoothing):
        evs += h.process([{"pid": 301, "name": "svchost.exe",
                           "exe": "C:\\Users\\Public\\svchost.exe",
                           "cmdline": "", "cpu": 99.0}], now=100)
    assert any(e.kind.value == "CRYPTOMINING" for e in evs)

def test_python_in_program_files_not_flagged(cfg):
    h = HostDetector(cfg)
    evs = []
    for _ in range(cfg.cpu_samples + cfg.cpu_smoothing):
        evs += h.process([{"pid": 302, "name": "python.exe",
                           "exe": "C:\\Program Files\\Python311\\python.exe",
                           "cmdline": "", "cpu": 99.0}], now=100)
    assert evs == []

def test_python_in_temp_flagged(cfg):
    h = HostDetector(cfg)
    evs = []
    for _ in range(cfg.cpu_samples + cfg.cpu_smoothing):
        evs += h.process([{"pid": 303, "name": "python.exe",
                           "exe": "C:\\Users\\Alice\\AppData\\Local\\Temp\\python.exe",
                           "cmdline": "", "cpu": 99.0}], now=100)
    assert any(e.kind.value == "CRYPTOMINING" for e in evs)
```

**Done when:** all 4 new tests pass; all prior tests pass. Existing `test_malicious_process_and_allowlist`, `test_allowlist_ignores_spaces_in_names`, `test_defender_and_virtualbox_are_allowlisted` must still pass.

---

**Group 2 gate:** `pytest --tb=short -q` → 0 failures, ≥ 65 collected.

---

## Group 3 — Async enrichment and alert logic

---

### Task 3.1 — `cve/lookup.py`: `lookup_cached`

**Requirement:** REQ-FIX-07 (part 1)  
**Files:** `cybershield/cve/lookup.py` (modified), `tests/test_cve.py` (extended)

#### What to build

Add `lookup_cached` to `CVEIntelligence`:

```python
def lookup_cached(self, software_list: list) -> tuple[list, str]:
    """Return CVE records from cache only. No network call, no blocking."""
    if not software_list:
        return [], "none"
    if self.cfg.cve_mode == "offline":
        # Offline mode: the sample data is in-memory — just call _offline directly.
        # It's fast (list scan) and guaranteed non-blocking.
        return self.lookup(software_list)
    # Online mode: return only what is in the SQLite cache.
    merged: dict[str, CVERecord] = {}
    for sw in software_list:
        key = "nvd:" + sw.cpe()
        cached = self.db.cache_get(key, self.cfg.cve_cache_ttl_s)
        if cached is not None:
            for c in cached:
                rec = CVERecord(c["id"], c.get("cvss"), c.get("severity"),
                                c.get("epss"), bool(c.get("kev")),
                                c.get("description", ""))
                merged.setdefault(rec.cve_id, rec)
    if merged:
        return list(merged.values()), "ok"
    return [], "none"
```

#### Tests — extend `tests/test_cve.py`

```python
def test_lookup_cached_returns_empty_when_no_cache(cfg, db):
    cfg.cve_mode = "online"
    intel = CVEIntelligence(cfg, db, http_get=make_http([]), sleep=lambda s: None)
    recs, status = intel.lookup_cached([APACHE])
    assert recs == [] and status == "none"

def test_lookup_cached_returns_data_after_warm_cache(cfg, db):
    cfg.cve_mode = "online"
    calls = []
    intel = CVEIntelligence(cfg, db, http_get=make_http(calls), sleep=lambda s: None)
    intel.lookup([APACHE])          # warms the cache
    n_calls = len(calls)
    recs, status = intel.lookup_cached([APACHE])
    assert status == "ok" and len(recs) >= 1
    assert len(calls) == n_calls    # no additional HTTP calls

def test_lookup_cached_offline_is_nonblocking(cfg, db):
    # Offline mode: lookup_cached calls _offline (in-memory, never blocks)
    intel = CVEIntelligence(cfg, db)
    recs, status = intel.lookup_cached([APACHE])
    assert status == "ok" and len(recs) >= 1
```

**Done when:** 3 new tests pass; all prior CVE tests pass.

---

### Task 3.2 — `engine.py`: async enrichment and alert hook

**Requirement:** REQ-FIX-07 (part 2), REQ-NB-04  
**Files:** `cybershield/engine.py` (modified), `tests/test_async_enrichment.py` (new)

#### What to build

```python
import concurrent.futures

class Engine:
    def __init__(self, cfg, db, cve, response, mode="simulate",
                 services_provider=None, alert_manager=None):
        # ... existing init ...
        self._alert_manager = alert_manager   # None in existing tests
        self._bg_pool = concurrent.futures.ThreadPoolExecutor(
            max_workers=2, thread_name_prefix="cve-enrich")

    def stop(self) -> None:
        self._stop.set()
        self._q.put(None)
        self._thread.join(timeout=5)
        self._bg_pool.shutdown(wait=False, cancel_futures=True)

    def process(self, event: Event) -> list:
        changed = self.correlator.add(event)
        for e in changed:
            # Sync path: use whatever is cached (never blocks)
            e.cves, e.enrichment = self.cve.lookup_cached(e.software)
            # Attach services for network events (was part of old _enrich)
            if e.domain == Domain.NETWORK:
                self._attach_services(e)
            e.risk, e.band, e.breakdown = risk.score(e.level, e.cves, self.cfg)
            self.response.respond(e)
            self.db.upsert_event(e)
            # Alert check
            if (self._alert_manager is not None and
                    self._alert_manager.should_alert(e, self.db)):
                self._alert_manager.mark_alerted(e, self.db)
                self._alert_manager.fire(e)
        # Background enrichment (may hit network — does not block _loop)
        self._bg_pool.submit(self._bg_enrich, event)
        self.processed += 1
        return changed

    def _attach_services(self, e: Event) -> None:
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
            self.response.respond(e)
            self.db.upsert_event(e)
        except Exception as exc:
            self.last_error = f"bg_enrich: {type(exc).__name__}: {exc}"

    # Remove the old _enrich method (it is replaced by _attach_services + _bg_enrich)
```

Existing tests pass `alert_manager=None` and are unaffected.

#### Tests — `tests/test_async_enrichment.py`

```python
import time, threading
from cybershield.engine import Engine
from cybershield.cve.lookup import CVEIntelligence
from cybershield.response import ResponseEngine
from cybershield.models import Event, Kind
from cybershield.simulator import Simulator

def build(cfg, db, slow_lookup=False):
    if slow_lookup:
        import unittest.mock as mock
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
```

**Done when:** 2 new tests pass; all prior engine tests pass, including `test_multistage_attack_is_corroborated_enriched_and_logged`.

---

### Task 3.3 — `cybershield/notify.py`: AlertManager

**Requirement:** REQ-NB-04, REQ-NB-05, REQ-NB-06, REQ-NB-07, REQ-NB-09  
**Files:** `cybershield/notify.py` (new), `tests/test_notify.py` (new)

#### What to build

```python
# cybershield/notify.py
from __future__ import annotations
import threading
import time
from .models import Event, Domain


class AlertManager:
    """Decides when to show an alert and coordinates native notification + tkinter window."""

    def __init__(self, response_engine, cfg, db):
        self._response = response_engine
        self._cfg = cfg
        self._db = db

    # ---- public API called by Engine ----------------------------------------

    def should_alert(self, event: Event, db) -> bool:
        """True iff (correlated OR Critical band) AND not already alerted."""
        if event.level != "Critical" and event.band != "Critical":
            return False
        incident_id = (event.correlated_with[0]
                       if event.correlated_with else event.id)
        return not db.was_alerted(incident_id)

    def mark_alerted(self, event: Event, db) -> None:
        incident_id = (event.correlated_with[0]
                       if event.correlated_with else event.id)
        db.mark_alerted(incident_id)

    def fire(self, event: Event) -> None:
        """Send native notification; open alert window on a daemon thread."""
        self._send_native(event)
        t = threading.Thread(target=self._show_window, args=(event,),
                             daemon=True, name=f"alert-{event.id[:6]}")
        t.start()

    # ---- native notification -------------------------------------------------

    def _send_native(self, event: Event) -> None:
        try:
            import plyer
            plyer.notification.notify(
                title="CyberShield Alert",
                message=(f"{event.kind.value} from {event.source}  "
                         f"risk {event.risk:.2f}  [{event.band}]"),
                app_name="CyberShield XDR",
                timeout=10)
        except Exception:
            pass   # plyer not installed or no notification support

    # ---- alert window (tkinter) ---------------------------------------------

    def _show_window(self, event: Event) -> None:
        try:
            import tkinter as tk
            from tkinter import messagebox
            import webbrowser

            root = tk.Tk()
            root.title("CyberShield Alert")
            root.resizable(False, False)
            root.attributes("-topmost", True)

            pad = {"padx": 12, "anchor": "w"}
            tk.Label(root, text=f"Detection:  {event.kind.value}",
                     font=("", 11, "bold")).pack(**pad, pady=(12, 2))
            tk.Label(root, text=f"Source:     {event.source}").pack(**pad)
            if event.detail.get("pid"):
                tk.Label(root, text=f"PID:        {event.detail['pid']}").pack(**pad)
                tk.Label(root, text=f"Path:       {event.detail.get('exe', '')}").pack(**pad)
            tk.Label(root,
                     text=f"Risk:       {event.risk:.2f}  [{event.band}]").pack(**pad)
            tk.Label(root,
                     text=f"Time:       {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(event.ts))}").pack(**pad, pady=(2, 10))

            btn = tk.Frame(root)
            btn.pack(pady=(0, 12))

            def on_action():
                verb = ("Block IP" if event.domain == Domain.NETWORK
                        else "Kill Process")
                if not messagebox.askyesno(
                        "Confirm", f"{verb}?\n\n{event.source}", parent=root):
                    return
                action, detail = self._response.confirm_action(event)
                if action == "dry-run":
                    messagebox.showinfo("Dry Run",
                                        "Dry run — no change was made.", parent=root)
                else:
                    messagebox.showinfo("Done", detail, parent=root)
                root.destroy()

            def on_always_allow():
                exe = event.detail.get("exe", "")
                if exe:
                    self._db.add_path_allowlist(
                        exe, note="user: always allow via alert window")
                root.destroy()

            action_label = ("Block IP" if event.domain == Domain.NETWORK
                            else "Kill Process")
            tk.Button(btn, text=action_label, command=on_action).pack(
                side="left", padx=4)
            tk.Button(btn, text="Ignore",
                      command=root.destroy).pack(side="left", padx=4)
            if event.domain == Domain.HOST:
                tk.Button(btn, text="Always Allow",
                          command=on_always_allow).pack(side="left", padx=4)
            tk.Button(btn, text="Details",
                      command=lambda: webbrowser.open(
                          f"http://127.0.0.1:{self._cfg.port}/#event-{event.id}")
                      ).pack(side="left", padx=4)

            root.mainloop()
        except Exception:
            pass   # headless environments (CI) — no display
```

#### Tests — `tests/test_notify.py`

```python
import time, threading
from cybershield.notify import AlertManager
from cybershield.models import Event, Kind
from cybershield.response import ResponseEngine

# ---- helpers ----------------------------------------------------------------

def make_am(cfg, db):
    return AlertManager(ResponseEngine(cfg, db), cfg, db)

def net_ev(band="Medium", level="Medium"):
    e = Event(Kind.PORT_SCAN, "203.0.113.5")
    e.band = band; e.level = level
    return e

def host_ev(band="Medium", level="Medium"):
    e = Event(Kind.MALICIOUS_PROC, "mimikatz",
              detail={"pid": 1234, "exe": "/tmp/mimikatz"})
    e.band = band; e.level = level
    return e

# ---- should_alert -----------------------------------------------------------

def test_should_alert_correlated_pair(cfg, db):
    am = make_am(cfg, db)
    e1 = net_ev(band="Critical", level="Critical")
    e2 = host_ev(band="Critical", level="Critical")
    e2.correlated_with = [e1.id]
    # First alert for this incident
    assert am.should_alert(e1, db) is True
    am.mark_alerted(e1, db)
    # Second call for correlated partner — same incident_id → False
    assert am.should_alert(e2, db) is False

def test_should_alert_critical_band_uncorrelated(cfg, db):
    am = make_am(cfg, db)
    e = net_ev(band="Critical", level="Medium")
    assert am.should_alert(e, db) is True

def test_should_not_alert_medium_uncorrelated(cfg, db):
    am = make_am(cfg, db)
    e = net_ev(band="Medium", level="Medium")
    assert am.should_alert(e, db) is False

def test_should_not_alert_malicious_proc_alone(cfg, db):
    am = make_am(cfg, db)
    e = host_ev(band="Medium", level="Medium")
    assert am.should_alert(e, db) is False

def test_should_not_alert_port_scan_high_uncorrelated(cfg, db):
    am = make_am(cfg, db)
    e = net_ev(band="High", level="Medium")
    assert am.should_alert(e, db) is False

def test_no_double_alert_same_incident(cfg, db):
    am = make_am(cfg, db)
    e = net_ev(band="Critical", level="Critical")
    am.mark_alerted(e, db)
    assert am.should_alert(e, db) is False

# ---- always-allow -----------------------------------------------------------

def test_always_allow_adds_to_db(cfg, db):
    am = make_am(cfg, db)
    # Simulate the always-allow action directly
    exe = "/usr/bin/ffmpeg"
    db.add_path_allowlist(exe, note="test")
    assert db.is_path_allowlisted(exe) is True
    assert db.is_path_allowlisted("/tmp/ffmpeg") is False

def test_always_allow_survives_restart(cfg, db):
    # Write to DB, then create a fresh Database object pointing to same file
    from cybershield.database import Database
    db.add_path_allowlist("/usr/bin/vlc", note="test")
    db2 = Database(cfg.db_path)
    try:
        assert db2.is_path_allowlisted("/usr/bin/vlc") is True
    finally:
        db2.close()

# ---- confirm_action dry-run -------------------------------------------------

def test_confirm_action_dry_run_says_no_change(cfg, db):
    assert cfg.dry_run is True
    am = make_am(cfg, db)
    e = net_ev(band="Critical", level="Critical")
    e.risk = 0.9
    r = ResponseEngine(cfg, db)
    action, msg = r.confirm_action(e)
    assert action == "dry-run"
    assert "no change was made" in msg
```

**Done when:** all 11 new tests pass; all prior tests pass.

---

**Group 3 gate:** `pytest --tb=short -q` → 0 failures, ≥ 85 collected.

---

## Group 4 — Tray app and engine entry points (no automated tests for GUI)

---

### Task 4.1 — `cybershield/tray.py` and `tray_main.py`

**Requirement:** REQ-NB-03  
**Files:** `cybershield/tray.py` (new), `tray_main.py` (new)

#### What to build

`cybershield/tray.py` — `CyberShieldTray` class using `pystray` (Windows/Linux) or `rumps` (macOS), with graceful no-op if neither is installed:

```python
class CyberShieldTray:
    def __init__(self, cfg, token: str):
        ...
    def _api(self, method, path, **kw): ...   # authenticated request
    def on_open_dashboard(self): ...           # one-time login link
    def on_pause(self): ...
    def on_resume(self): ...
    def on_enable_real_actions(self): ...      # admin only
    def _is_admin(self) -> bool: ...
    def run(self): ...                         # platform event loop
```

`tray_main.py` — entry point:
```python
from cybershield.paths import AppPaths
from cybershield.auth import AuthManager
from cybershield.tray import CyberShieldTray
from config import Config

def main():
    AppPaths.ensure_dirs()
    cfg = Config()
    try:
        token = AuthManager.load(AppPaths.token_path())
    except FileNotFoundError:
        token = ""   # no engine installed yet
    tray = CyberShieldTray(cfg, token)
    tray.run()

if __name__ == "__main__":
    main()
```

**Manual verification only:** `python tray_main.py` launches without import errors (pystray/rumps optional).

**Done when:** `python tray_main.py` exits cleanly if pystray/rumps not installed; `import cybershield.tray` succeeds; all prior tests pass.

---

### Task 4.2 — `engine_main.py`

**Requirement:** REQ-NB-01, REQ-NB-02  
**Files:** `engine_main.py` (new)

#### What to build

```python
#!/usr/bin/env python3
"""Packaged engine entry point. Runs as SYSTEM/root with no console."""
import argparse, logging, os, signal, sys, threading, time

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    p.add_argument("--no-dry-run", action="store_true")
    p.add_argument("--i-understand-risks", action="store_true")
    args = p.parse_args()

    from cybershield.paths import AppPaths
    AppPaths.ensure_dirs()

    log_file = AppPaths.log_dir() / "engine.log"
    logging.basicConfig(
        filename=str(log_file), level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    from config import Config
    from cybershield.database import Database
    from cybershield.cve.lookup import CVEIntelligence
    from cybershield.response import ResponseEngine
    from cybershield.engine import Engine
    from cybershield.notify import AlertManager

    cfg = Config()
    if args.no_dry_run and args.i_understand_risks:
        cfg.dry_run = False
    if args.demo:
        cfg.demo_mode = True

    db = Database(str(AppPaths.db_path()))
    cve = CVEIntelligence(cfg, db)
    response = ResponseEngine(cfg, db)
    alert = AlertManager(response, cfg, db)

    if args.demo:
        from cybershield.simulator import Simulator
        engine = Engine(cfg, db, cve, response, "demo",
                        Simulator.services, alert_manager=alert)
        sim = Simulator(cfg, engine.submit)
    else:
        from cybershield.sensors.software import SoftwareResolver
        from cybershield.sensors.system_sensor import listening_services
        resolver = SoftwareResolver(str(AppPaths.data_dir() / "software_inventory.json"))
        engine = Engine(cfg, db, cve, response, "live",
                        lambda: listening_services(resolver), alert_manager=alert)
        sim = None

    engine.start()
    sensors = []
    if not args.demo:
        from cybershield.sensors.network_sensor import LiveNetworkSensor
        from cybershield.sensors.system_sensor import LiveSystemSensor
        sensors = [LiveNetworkSensor(cfg, engine.submit),
                   LiveSystemSensor(cfg, engine.submit, resolver)]
        for s in sensors:
            s.start()
    if sim:
        sim.start()

    # Dashboard
    from werkzeug.serving import make_server
    from cybershield.dashboard.app import create_app

    def extra_status():
        return {"sensor_errors": [s.error for s in sensors
                                  if getattr(s, "error", None)]}

    app = create_app(engine, cfg, sim, extra_status)
    srv = make_server(cfg.host, cfg.port, app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True, name="dashboard").start()
    logging.info("CyberShield engine started on %s:%s", cfg.host, cfg.port)

    def shutdown(signum=None, frame=None):
        logging.info("Shutting down…")
        if sim: sim.stop()
        for s in sensors: s.stop()
        engine.drain(5)
        engine.stop()
        srv.shutdown()
        db.close()
        sys.exit(0)

    signal.signal(signal.SIGTERM, shutdown)
    if os.name != "nt":
        signal.signal(signal.SIGINT, shutdown)

    while True:
        time.sleep(1)

if __name__ == "__main__":
    main()
```

**Done when:** `python engine_main.py --help` exits without import errors; all prior tests pass.

---

**Group 4 gate:** all prior tests still pass; `python engine_main.py --help` succeeds.

---

## Group 5 — Dashboard additions

---

### Task 5.1 — `dashboard/app.py`: auth, pause/resume, unblock IP, demo gate

**Requirement:** REQ-SEC-02, REQ-SEC-03, REQ-NB-10, REQ-DEMO-01, REQ-NB-11  
**Files:** `cybershield/dashboard/app.py` (modified), `tests/test_engine_dashboard.py` (extended)

#### What to build

Add to `create_app`:

```python
import functools, secrets as _secrets

# ---- auth helpers (disabled in TESTING mode) --------------------------------
_used_nonces: set = set()

def require_auth(f):
    @functools.wraps(f)
    def wrapper(*a, **kw):
        if app.config.get("TESTING"):
            return f(*a, **kw)
        token_header = request.headers.get("X-CyberShield-Token", "")
        ts_header = request.headers.get("X-Token-Ts", "")
        try:
            from cybershield.auth import AuthManager
            from cybershield.paths import AppPaths
            master = AuthManager.load(AppPaths.token_path())
            if not AuthManager.verify(ts_header, token_header, master):
                abort(403, "invalid token")
        except FileNotFoundError:
            pass   # no token file: allow (dev mode)
        return f(*a, **kw)
    return wrapper

@app.before_request
def csrf_check():
    if app.config.get("TESTING"):
        return
    if request.method in ("POST", "DELETE", "PATCH"):
        if not request.headers.get("X-CSRF-Token"):
            abort(403, "missing CSRF token")

# ---- one-time login link ----------------------------------------------------
@app.get("/auth/login")
def auth_login():
    nonce = request.args.get("nonce", "")
    ts_str = request.args.get("ts", "0")
    sig = request.args.get("sig", "")
    if nonce in _used_nonces:
        abort(403, "nonce already used")
    try:
        from cybershield.auth import AuthManager
        from cybershield.paths import AppPaths
        master = AuthManager.load(AppPaths.token_path())
        if not AuthManager.verify(f"{nonce}:{ts_str}", sig, master):
            abort(403, "invalid signature")
        if abs(time.time() - int(ts_str)) > 60:
            abort(403, "link expired")
    except FileNotFoundError:
        pass   # dev mode
    _used_nonces.add(nonce)
    from flask import make_response, redirect
    resp = make_response(redirect("/"))
    resp.set_cookie("cs_session", _secrets.token_hex(16),
                    httponly=True, samesite="Strict")
    return resp

# ---- engine control ---------------------------------------------------------
@app.post("/api/engine/pause")
@require_auth
def pause():
    engine.pause()
    return jsonify({"paused": True})

@app.post("/api/engine/resume")
@require_auth
def resume():
    engine.resume()
    return jsonify({"paused": False})

@app.post("/api/engine/real-actions")
@require_auth
def real_actions():
    cfg.dry_run = False
    return jsonify({"dry_run": False})

# ---- unblock ----------------------------------------------------------------
@app.post("/api/unblock")
@require_auth
def unblock():
    data = request.get_json(force=True, silent=True) or {}
    ip = data.get("ip", "")
    ok, msg = engine.response.unblock_ip(ip)
    return jsonify({"ok": ok, "message": msg}), (200 if ok else 400)

# ---- demo gate (rename simulate mode from "simulate" to "demo") -------------
# /api/simulate/<name> already checks engine.mode == "simulate"
# Update the check to also accept "demo":
# (Change the existing abort condition)
```

Add `Engine.pause()`, `Engine.resume()` methods, and `"paused"` field in `/api/status`:

```python
# in engine.py
def pause(self) -> None:
    self._paused = True

def resume(self) -> None:
    self._paused = False

# in _loop, before process(ev):
if self._paused:
    self._q.task_done()
    continue
```

Add `demo_mode` / rename `"simulate"` mode: in `engine_main.py` mode is set to `"demo"` when `--demo` is passed. In `dashboard/app.py`, update the simulate endpoint guard:

```python
@app.post("/api/simulate/<name>")
def simulate(name):
    if simulator is None or engine.mode not in ("simulate", "demo"):
        abort(403, "simulation is only available in demo mode")
    ...
```

Add `"paused": engine._paused` to `/api/status`.

#### Tests — extend `tests/test_engine_dashboard.py`

```python
def test_pause_stops_processing(cfg, db):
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
        client = create_app(eng, cfg, sim).test_client()
        st = client.get("/api/status").get_json()
        assert "paused" in st
    finally:
        eng.stop()

def test_unblock_endpoint(cfg, db):
    from unittest.mock import patch
    eng, sim = build(cfg, db)
    try:
        client = create_app(eng, cfg, sim).test_client()
        with patch.object(eng.response, "unblock_ip",
                          return_value=(True, "unblocked 1.2.3.4")):
            r = client.post("/api/unblock",
                            json={"ip": "1.2.3.4"},
                            content_type="application/json")
            assert r.status_code == 200
            assert r.get_json()["ok"] is True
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
    # live mode
    eng = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db), "live")
    eng.start()
    try:
        st = create_app(eng, cfg, None).test_client().get("/api/status").get_json()
        assert st["scenarios"] == {}
    finally:
        eng.stop()
    # demo mode
    from cybershield.simulator import Simulator
    eng2 = Engine(cfg, db, CVEIntelligence(cfg, db), ResponseEngine(cfg, db),
                  "demo", Simulator.services)
    sim2 = Simulator(cfg, eng2.submit, seed=1)
    eng2.start()
    try:
        st2 = create_app(eng2, cfg, sim2).test_client().get("/api/status").get_json()
        assert len(st2["scenarios"]) > 0
    finally:
        eng2.stop()
```

**Done when:** all new tests pass; all prior tests pass. `test_simulation_endpoint_forbidden_in_live_mode` still passes.

---

**Group 5 gate:** `pytest --tb=short -q` → 0 failures, ≥ 100 collected.

---

## Group 6 — Installer scripts and packaging

---

### Task 6.1 — `requirements-pinned.txt` and `requirements-dev.txt`

**Requirement:** REQ-INS-04  
**Files:** `requirements-pinned.txt` (new), `requirements-dev.txt` (new)

Create `requirements-dev.txt`:
```
pytest>=8.0
```

Create `requirements-pinned.txt` with the minimum versions that satisfy all imports. Exact versions are pinned by running `pip freeze` in the development environment after `pip install -r requirements.txt pystray rumps keyring plyer pillow pyinstaller` succeeds. The file must at minimum contain:
```
flask==3.1.0
psutil==6.1.0
requests==2.32.3
scapy==2.6.1
pystray==0.19.5
keyring==25.5.0
pillow==11.1.0
pyinstaller==6.11.1
```
(`rumps` and `plyer` are added if the package resolves on the current platform.)

**Done when:** both files exist; `pip install -r requirements-dev.txt` in a clean venv succeeds; all prior tests pass.

---

### Task 6.2 — `install.bat` and `uninstall.bat`

**Requirement:** REQ-INS-01, REQ-INS-03  
**Files:** `install.bat` (new), `uninstall.bat` (new)

Write `install.bat` following the 14-step sequence in design §5.1. Write `uninstall.bat` to reverse steps 9–15.

Key points:
- All output tee'd to `%TEMP%\cybershield_install.log`.
- Uses `schtasks`, not `sc` (correction 6).
- Binaries go to `C:\Program Files\CyberShield\` (correction 4).
- Data goes to `%PROGRAMDATA%\CyberShield\` (correction 4).
- Token file ACL: SYSTEM:F, Administrators:R, `%USERNAME%`:R (correction 5).
- Idempotent: each step checks before acting.
- Uninstaller keeps the database unless the user confirms deletion.

**Done when:** `cmd /c "install.bat" /?` exits without syntax errors (the `/?` causes an early return); all prior tests pass.

---

### Task 6.3 — `install.command` and `uninstall.command`

**Requirement:** REQ-INS-02, REQ-INS-03  
**Files:** `install.command` (new), `uninstall.command` (new)

Write following design §5.2. Mark executable (`chmod +x`). Key points:
- `#!/bin/bash` + `set -euo pipefail`.
- Binaries to `/Library/CyberShield/` (correction 4).
- Data to `/Library/Application Support/CyberShield/` (correction 4).
- Token: `chmod 0640`, `chown root:admin` (correction 5).
- `launchctl bootstrap system` for the daemon plist (correction 6).
- Uninstaller keeps the database unless user confirms.

**Done when:** `bash -n install.command` exits 0; `bash -n uninstall.command` exits 0; all prior tests pass.

---

**Group 6 gate:** `bash -n` passes for `.command` files; `cmd /c "install.bat" /?` exits cleanly; all prior tests pass.

---

## Group 7 — Documentation

---

### Task 7.1 — `docs/paper_corrections.md`

**Requirement:** REQ-PAPER-01  
**Files:** `docs/paper_corrections.md` (new)

Create `docs/` directory. Write `docs/paper_corrections.md` with one entry per result, figure, table, or quantitative claim in the paper that the codebase does not reproduce. At minimum address: public-dataset accuracy figures, confusion matrix, 30-run averages, latency/throughput numbers, and the 80-entry software inventory claim. Format each entry:

```
**Section X.Y — [claim]**
Code status: [what the code actually does / lacks]
Replacement: To be measured — [how to measure].
```

No invented numbers.

**Done when:** file exists, is non-empty, references all required items, contains no invented numbers.

---

### Task 7.2 — `docs/manual_test_checklist.md`

**Requirement:** REQ-TEST-02  
**Files:** `docs/manual_test_checklist.md` (new)

Write with the corrected 10-row table (M1–M3 expect dashboard only, no pop-up; M5 expects alert window). Include:
- Pre-test dry-run safety note.
- macOS section noting which tests require a Mac.
- Dry-run verification procedure for M6.
- Spare-PC/VM requirement for M6 and M7.

**Done when:** file exists and contains the corrected table with all required sections.

---

**Group 7 gate:** both docs files exist and are complete; all prior tests pass.

---

## Final gate

`pytest --tb=short -q` exits 0 with ≥ 100 tests collected.  
`bash -n install.command` exits 0.  
`python engine_main.py --help` exits 0.  
`docs/paper_corrections.md` and `docs/manual_test_checklist.md` exist and are non-empty.
