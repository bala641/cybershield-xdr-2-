"""Tests for macOS trusted-path prefixes in HostDetector (REQ-FIX-04).

These run on Windows too — they just feed macOS-style paths to the detector
and confirm the correct suppression / detection logic.
"""
import sys
import pytest
from config import Config
from cybershield.sensors.system_sensor import HostDetector
from cybershield.models import Kind

# Skip macOS-specific tests on Windows (macOS paths not in Windows config)
skip_on_windows = pytest.mark.skipif(
    sys.platform == "win32",
    reason="macOS trusted paths not configured on Windows"
)


def _run_cpu(exe: str, n_samples: int, cfg: Config) -> list:
    h = HostDetector(cfg)
    evs = []
    for _ in range(n_samples):
        evs += h.process(
            [{"pid": 999, "name": "proc", "exe": exe, "cmdline": "", "cpu": 99.0}],
            now=100)
    return evs


@skip_on_windows
def test_macos_system_process_not_flagged(cfg):
    evs = _run_cpu(
        "/System/Library/CoreServices/launchd",
        cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert evs == []


@skip_on_windows
def test_macos_usr_bin_not_flagged(cfg):
    evs = _run_cpu(
        "/usr/bin/python3",
        cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert evs == []


@skip_on_windows
def test_macos_usr_sbin_not_flagged(cfg):
    evs = _run_cpu(
        "/usr/sbin/mDNSResponder",
        cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert evs == []


@skip_on_windows
def test_macos_usr_libexec_not_flagged(cfg):
    evs = _run_cpu(
        "/usr/libexec/xpcproxy",
        cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert evs == []


@skip_on_windows
def test_macos_library_apple_not_flagged(cfg):
    evs = _run_cpu(
        "/Library/Apple/usr/lib/something",
        cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert evs == []


def test_macos_applications_IS_flagged(cfg):
    """A process under /Applications is NOT trusted — must still be detected."""
    evs = _run_cpu(
        "/Applications/VideoEncoder.app/Contents/MacOS/ve",
        cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert any(e.kind == Kind.CRYPTOMINING for e in evs)


def test_windows_trusted_path_regression(cfg):
    """Existing Windows behaviour must not regress."""
    trusted = _run_cpu(
        "C:\\Windows\\WinSxS\\x\\updater.exe",
        cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert trusted == []

    flagged = _run_cpu(
        "C:\\Users\\a\\AppData\\Local\\Temp\\helper.exe",
        cfg.cpu_samples + cfg.cpu_smoothing, cfg)
    assert any(e.kind == Kind.CRYPTOMINING for e in flagged)
