"""Response engine tests.

Design: respond() NEVER executes automatically. It records one of:
  "logged"               — below threshold or CRYPTOMINING
  "skipped"              — allowlisted
  "pending_confirmation" — above threshold, not allowlisted, awaiting click
  "already-handled"      — already acted upon

confirm_action() is the only code path that executes a real block/terminate.
Tests verify both the queuing behaviour and the execution behaviour.
"""
import os
from types import SimpleNamespace
from cybershield.response import ResponseEngine
from cybershield.models import Event, Kind


def ev(kind, source, risk, **detail):
    e = Event(kind, source, detail=detail)
    e.risk = risk
    return e


class Recorder:
    def __init__(self, rc=0):
        self.calls, self.rc = [], rc

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        return SimpleNamespace(returncode=self.rc, stdout="", stderr="boom")


def engine(cfg, db, rec=None, platform="linux"):
    return ResponseEngine(cfg, db, runner=rec or Recorder(), platform=platform)


# ---------------------------------------------------------------------------
# respond() — queueing behaviour
# ---------------------------------------------------------------------------

def test_below_threshold_only_logs(cfg, db):
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec)
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.3)
    r.respond(e)
    assert e.action == "logged" and rec.calls == []


def test_allowlist_wins_over_high_risk(cfg, db):
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec)
    e = ev(Kind.DDOS, "127.0.0.1", 0.99)
    r.respond(e)
    assert e.action == "skipped" and rec.calls == []
    p = ev(Kind.MALICIOUS_PROC, "explorer.exe", 0.99, pid=999)
    r.respond(p)
    assert p.action == "skipped"


def test_respond_queues_pending_confirmation_not_executes(cfg, db):
    """respond() must NEVER execute — high-risk event gets pending_confirmation."""
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec)
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e)
    assert e.action == "pending_confirmation"
    assert rec.calls == []  # nothing was run


def test_cryptomining_never_queued(cfg, db):
    """CRYPTOMINING events are always logged, never queued, regardless of risk."""
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec)
    e = ev(Kind.CRYPTOMINING, "worker", 1.0, pid=100)
    r.respond(e)
    assert e.action == "logged"
    assert "manual confirmation" in e.action_detail
    assert rec.calls == []


# ---------------------------------------------------------------------------
# confirm_action() — execution behaviour (dry-run=True)
# ---------------------------------------------------------------------------

def test_dry_run_never_executes(cfg, db):
    """With dry_run=True, confirm_action() must say so and not run anything."""
    assert cfg.dry_run is True  # safe by default
    rec = Recorder(); r = engine(cfg, db, rec)
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e)
    assert e.action == "pending_confirmation" and rec.calls == []
    # Now confirm — still dry-run
    action, detail = r.confirm_action(e)
    assert action == "dry-run"
    assert "no change was made" in detail
    assert "would block IP" in detail
    assert rec.calls == []


# ---------------------------------------------------------------------------
# confirm_action() — execution behaviour (dry-run=False)
# ---------------------------------------------------------------------------

def test_block_command_linux_and_windows(cfg, db):
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec, "linux")
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e)
    assert e.action == "pending_confirmation"
    action, _ = r.confirm_action(e)
    assert action == "blocked"
    assert rec.calls[0][:6] == [
        "iptables", "-I", "INPUT", "-s", "203.0.113.5", "-j"]

    rec2 = Recorder(); r2 = engine(cfg, db, rec2, "win32")
    e2 = ev(Kind.PORT_SCAN, "203.0.113.6", 0.9)
    r2.respond(e2)
    r2.confirm_action(e2)
    assert rec2.calls[0][:3] == ["netsh", "advfirewall", "firewall"]
    assert "remoteip=203.0.113.6" in rec2.calls[0]


def test_invalid_and_local_ips_refused(cfg, db):
    """Invalid/local IPs must never reach the firewall command."""
    cfg.dry_run, cfg.allowlist_ips = False, ()
    rec = Recorder(); r = engine(cfg, db, rec)
    for src in ("not-an-ip; rm -rf /", "127.0.0.1", "0.0.0.0", "224.0.0.1"):
        e = ev(Kind.DDOS, src, 0.99)
        r.respond(e)
        # 127.0.0.1 is in the default allowlist_ips → "skipped"
        # others may be pending_confirmation but confirm_action will refuse them
        if e.action == "pending_confirmation":
            action, msg = r.confirm_action(e)
            assert action == "failed", f"expected failed for {src}, got {action}: {msg}"
        else:
            assert e.action in ("failed", "skipped"), src
    assert rec.calls == []  # nothing was ever executed


def test_command_failure_is_reported_not_hidden(cfg, db):
    cfg.dry_run = False
    r = engine(cfg, db, Recorder(rc=1))
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e)
    action, detail = r.confirm_action(e)
    assert action == "failed" and "boom" in detail


def test_duplicate_block_is_not_repeated(cfg, db):
    """confirm_action() on the same target twice → second is already-handled."""
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec)
    e1 = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e1)
    r.confirm_action(e1)   # first: blocked
    e2 = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e2)          # same target → already-handled
    assert e2.action == "already-handled"
    assert len(rec.calls) == 1  # firewall command ran only once


def test_never_terminates_itself_or_parent(cfg, db):
    cfg.dry_run = False
    r = engine(cfg, db)
    for pid in (os.getpid(), os.getppid(), 1, 4):
        e = ev(Kind.MALICIOUS_PROC, "badproc", 0.99, pid=pid)
        r.respond(e)
        action, detail = r.confirm_action(e)
        assert action == "failed" and "protected" in detail


def test_terminate_refuses_when_pid_was_reused(cfg, db):
    import subprocess, sys
    cfg.dry_run = False
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        r = engine(cfg, db)
        # name "mimikatz" does not match the actual process name
        e = ev(Kind.MALICIOUS_PROC, "mimikatz", 0.99, pid=p.pid)
        r.respond(e)
        action, detail = r.confirm_action(e)
        assert action == "failed" and "PID reuse" in detail
        assert p.poll() is None  # process still alive
    finally:
        p.kill()


def test_terminate_real_process_when_name_matches(cfg, db):
    import shutil, subprocess, time
    cfg.dry_run = False
    sleep_bin = shutil.which("sleep")
    if not sleep_bin:
        return
    p = subprocess.Popen([sleep_bin, "30"])
    try:
        time.sleep(0.2)
        r = engine(cfg, db)
        e = ev(Kind.MALICIOUS_PROC, "sleep", 0.99, pid=p.pid)
        r.respond(e)
        action, _ = r.confirm_action(e)
        assert action == "terminated"
        assert p.wait(5) is not None
    finally:
        if p.poll() is None:
            p.kill()


# ---------------------------------------------------------------------------
# macOS pf backend (unit test — no real pfctl execution)
# ---------------------------------------------------------------------------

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


def test_unsupported_platform_returns_none(cfg, db):
    r = engine(cfg, db, Recorder(), "freebsd")
    assert r._block_cmd("203.0.113.5", add=True) is None
