"""Tests for cybershield/paths.py and Config.__post_init__ path resolution."""
import os
import sys
import pytest
from pathlib import Path
from unittest.mock import patch


# ---------------------------------------------------------------------------
# AppPaths unit tests
# ---------------------------------------------------------------------------

def test_data_dir_contains_cybershield_on_windows():
    with patch("sys.platform", "win32"):
        with patch.dict(os.environ, {"PROGRAMDATA": r"C:\ProgramData"}, clear=False):
            # Re-import to pick up the patch
            import importlib
            import cybershield.paths as _p
            importlib.reload(_p)
            d = _p.AppPaths.data_dir()
    assert "CyberShield" in str(d)
    assert "ProgramData" in str(d) or "programdata" in str(d).lower()


def test_data_dir_is_under_library_on_macos():
    with patch("sys.platform", "darwin"):
        import importlib
        import cybershield.paths as _p
        importlib.reload(_p)
        d = _p.AppPaths.data_dir()
    # Use forward-slash form so the assertion works on Windows builds too
    d_str = str(d).replace("\\", "/")
    assert d_str.startswith("/Library"), f"Expected /Library prefix, got: {d_str}"
    assert "CyberShield" in d_str


def test_db_path_under_data_dir():
    from cybershield.paths import AppPaths
    assert AppPaths.db_path("x.db") == AppPaths.data_dir() / "x.db"


def test_log_dir_under_data_dir():
    from cybershield.paths import AppPaths
    assert AppPaths.log_dir() == AppPaths.data_dir() / "logs"


def test_token_path_under_data_dir():
    from cybershield.paths import AppPaths
    assert AppPaths.token_path() == AppPaths.data_dir() / ".token"


def test_ensure_dirs_creates_directories(tmp_path, monkeypatch):
    """Redirect data_dir() to tmp_path and confirm directories are created."""
    import cybershield.paths as _p
    monkeypatch.setattr(_p.AppPaths, "data_dir",
                        staticmethod(lambda: tmp_path / "cs"))
    monkeypatch.setattr(_p.AppPaths, "log_dir",
                        staticmethod(lambda: tmp_path / "cs" / "logs"))
    _p.AppPaths.ensure_dirs()
    assert (tmp_path / "cs").is_dir()
    assert (tmp_path / "cs" / "logs").is_dir()


def test_ensure_dirs_idempotent(tmp_path, monkeypatch):
    import cybershield.paths as _p
    monkeypatch.setattr(_p.AppPaths, "data_dir",
                        staticmethod(lambda: tmp_path / "cs2"))
    monkeypatch.setattr(_p.AppPaths, "log_dir",
                        staticmethod(lambda: tmp_path / "cs2" / "logs"))
    _p.AppPaths.ensure_dirs()
    _p.AppPaths.ensure_dirs()   # second call must not raise


# ---------------------------------------------------------------------------
# Config.__post_init__ tests
# ---------------------------------------------------------------------------

def test_config_fixture_override_survives(cfg):
    """The cfg fixture sets db_path to tmp_path/t.db; that override must survive."""
    assert cfg.db_path.endswith("t.db")


def test_config_default_db_path_is_under_programdata():
    """A fresh Config() without fixture overrides should use AppPaths.db_path()."""
    from cybershield.paths import AppPaths
    from config import Config
    c = Config()
    expected = str(AppPaths.db_path())
    assert c.db_path == expected


def test_config_explicit_db_path_not_overridden():
    from config import Config
    c = Config()
    c.db_path = "/explicit/path.db"   # simulate post-construction override
    assert c.db_path == "/explicit/path.db"


# ---------------------------------------------------------------------------
# Database extra tables (task 1.3 — appended here)
# ---------------------------------------------------------------------------

def test_path_allowlist_roundtrip(cfg, db):
    db.add_path_allowlist("/usr/bin/ffmpeg")
    assert db.is_path_allowlisted("/usr/bin/ffmpeg") is True
    assert db.is_path_allowlisted("/tmp/ffmpeg") is False


def test_path_allowlist_idempotent(cfg, db):
    db.add_path_allowlist("/usr/bin/vlc")
    db.add_path_allowlist("/usr/bin/vlc")   # second call must not raise
    # Still only one entry
    with db._lock:
        count = db._conn.execute(
            "SELECT COUNT(*) FROM path_allowlist WHERE path=?",
            ("/usr/bin/vlc",)).fetchone()[0]
    assert count == 1


def test_alerted_incidents_roundtrip(cfg, db):
    db.mark_alerted("incident-abc")
    assert db.was_alerted("incident-abc") is True
    assert db.was_alerted("incident-xyz") is False


def test_alerted_incidents_idempotent(cfg, db):
    db.mark_alerted("ev1")
    db.mark_alerted("ev1")   # second call must not raise
    with db._lock:
        count = db._conn.execute(
            "SELECT COUNT(*) FROM alerted_incidents WHERE incident_id=?",
            ("ev1",)).fetchone()[0]
    assert count == 1
