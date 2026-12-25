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


def test_dry_run_never_executes(cfg, db):
    assert cfg.dry_run is True                                 # safe by default
    rec = Recorder(); r = engine(cfg, db, rec)
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e)
    assert e.action == "dry-run" and "would block IP" in e.action_detail and rec.calls == []


def test_block_command_linux_and_windows(cfg, db):
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec, "linux")
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e)
    assert e.action == "blocked" and rec.calls[0][:6] == ["iptables", "-I", "INPUT", "-s", "203.0.113.5", "-j"]
    rec2 = Recorder(); r2 = engine(cfg, db, rec2, "win32")
    e2 = ev(Kind.PORT_SCAN, "203.0.113.6", 0.9)
    r2.respond(e2)
    assert rec2.calls[0][:3] == ["netsh", "advfirewall", "firewall"] and "remoteip=203.0.113.6" in rec2.calls[0]


def test_invalid_and_local_ips_refused(cfg, db):
    cfg.dry_run, cfg.allowlist_ips = False, ()
    rec = Recorder(); r = engine(cfg, db, rec)
    for src in ("not-an-ip; rm -rf /", "127.0.0.1", "0.0.0.0", "224.0.0.1"):
        e = ev(Kind.DDOS, src, 0.99)
        r.respond(e)
        assert e.action in ("failed", "skipped"), src
    assert rec.calls == []                                     # nothing was ever executed


def test_command_failure_is_reported_not_hidden(cfg, db):
    cfg.dry_run = False
    r = engine(cfg, db, Recorder(rc=1))
    e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9)
    r.respond(e)
    assert e.action == "failed" and "boom" in e.action_detail


def test_duplicate_block_is_not_repeated(cfg, db):
    cfg.dry_run = False
    rec = Recorder(); r = engine(cfg, db, rec)
    for _ in range(2):
        e = ev(Kind.PORT_SCAN, "203.0.113.5", 0.9); r.respond(e)
    assert len(rec.calls) == 1 and e.action == "already-handled"


def test_never_terminates_itself_or_parent(cfg, db):
    cfg.dry_run = False
    r = engine(cfg, db)
    for pid in (os.getpid(), os.getppid(), 1, 4):
        e = ev(Kind.MALICIOUS_PROC, "badproc", 0.99, pid=pid)
        r.respond(e)
        assert e.action == "failed" and "protected" in e.action_detail


def test_terminate_refuses_when_pid_was_reused(cfg, db):
    import subprocess, sys
    cfg.dry_run = False
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        r = engine(cfg, db)
        e = ev(Kind.MALICIOUS_PROC, "mimikatz", 0.99, pid=p.pid)     # name does not match the real process
        r.respond(e)
        assert e.action == "failed" and "PID reuse" in e.action_detail and p.poll() is None
    finally:
        p.kill()


def test_terminate_real_process_when_name_matches(cfg, db):
    import shutil, subprocess, time
    from cybershield.sensors.software import SoftwareResolver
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
        assert e.action == "terminated"
        assert p.wait(5) is not None
    finally:
        if p.poll() is None:
            p.kill()
