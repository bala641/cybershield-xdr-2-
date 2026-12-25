import time
import threading
from cybershield.notify import AlertManager
from cybershield.models import Event, Kind
from cybershield.response import ResponseEngine


# ---- helpers ----------------------------------------------------------------

def make_am(cfg, db):
    return AlertManager(ResponseEngine(cfg, db), cfg, db)


def net_ev(band="Medium", level="Medium"):
    e = Event(Kind.PORT_SCAN, "203.0.113.5")
    e.band = band
    e.level = level
    return e


def host_ev(band="Medium", level="Medium"):
    e = Event(Kind.MALICIOUS_PROC, "mimikatz",
              detail={"pid": 1234, "exe": "/tmp/mimikatz"})
    e.band = band
    e.level = level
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
