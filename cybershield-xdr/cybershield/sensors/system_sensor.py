"""System sensor: malicious processes and cryptomining-like CPU load (Algorithm 2)."""
from __future__ import annotations
from collections import defaultdict, deque
import os
import threading
import time
from ..models import Event, Kind
from .software import SoftwareResolver


class HostDetector:
    """Pure logic. `snapshot` is a list of dicts: pid, name, exe, cmdline, cpu."""

    def __init__(self, cfg, resolver: SoftwareResolver | None = None):
        self.cfg = cfg
        self.resolver = resolver or SoftwareResolver()
        self._cpu = defaultdict(lambda: deque(maxlen=cfg.cpu_smoothing))
        self._streak = defaultdict(int)
        self._emitted = {}                 # (kind, pid, name) -> ts
        self._malware = {m.lower() for m in cfg.malware_names}
        # compared without spaces, so "Memory Compression" and "MemCompression" both match
        self._allow = {a.lower().replace(" ", "") for a in cfg.allowlist_processes}
        self._trusted = tuple(t.lower() for t in getattr(cfg, "cpu_trusted_path_prefixes", ()))

    def process(self, snapshot: list, now: float | None = None) -> list:
        now = now if now is not None else time.time()
        events, alive = [], set()
        for p in snapshot:
            pid, name = p["pid"], p.get("name", "")
            norm = SoftwareResolver.normalize(name)
            alive.add(pid)
            # PID 0 is the Windows "System Idle Process": its CPU% is *idle* time, not load.
            if pid in (0, 4):
                continue
            if norm.replace(" ", "") in self._allow:
                # REQ-FIX-05: for every allowlisted name, also verify the exe path
                # is in a trusted prefix. Processes with no exe path (kernel threads,
                # daemons without a file) are still suppressed unconditionally.
                exe_l_check = (p.get("exe", "") or "").lower()
                exe_fwd_check = exe_l_check.replace("\\", "/")
                exe_bwd_check = exe_l_check.replace("/", "\\")
                path_trusted = (not exe_l_check) or any(
                    exe_fwd_check.startswith(t.replace("\\", "/")) or
                    exe_bwd_check.startswith(t.replace("/", "\\"))
                    for t in self._trusted
                )
                if path_trusted:
                    continue
                # Path is not trusted → do NOT suppress; fall through to detection
            sw = self.resolver.resolve(name, p.get("exe", ""), p.get("cmdline", ""))

            if norm in self._malware and self._once(Kind.MALICIOUS_PROC, pid, norm, now):
                events.append(Event(Kind.MALICIOUS_PROC, norm, ts=now,
                                    software=[sw] if sw else [],
                                    detail={"pid": pid, "exe": p.get("exe", ""), "matched": "blocklist"}))

            exe_l = (p.get("exe", "") or "").lower()
            # Normalise to forward-slash for cross-platform trusted-prefix matching,
            # but keep a backslash copy for Windows-style paths.
            exe_fwd = exe_l.replace("\\", "/")
            exe_bwd = exe_l.replace("/", "\\")
            trusted_hit = any(
                exe_fwd.startswith(t.replace("\\", "/")) or
                exe_bwd.startswith(t.replace("/", "\\"))
                for t in self._trusted
            )
            if exe_l and trusted_hit:   # system-owned folder: skip the CPU rule
                continue

            hist = self._cpu[pid]
            hist.append(float(p.get("cpu", 0.0)))
            smoothed = sum(hist) / len(hist)
            if len(hist) == hist.maxlen and smoothed > self.cfg.cpu_threshold:
                self._streak[pid] += 1
            else:
                self._streak[pid] = 0
            if self._streak[pid] >= self.cfg.cpu_samples and self._once(Kind.CRYPTOMINING, pid, norm, now):
                events.append(Event(Kind.CRYPTOMINING, norm, ts=now,
                                    software=[sw] if sw else [],
                                    detail={"pid": pid, "exe": p.get("exe", ""),
                                            "smoothed_cpu": round(smoothed, 1),
                                            "threshold": self.cfg.cpu_threshold,
                                            "consecutive_samples": self._streak[pid],
                                            "label": "High CPU (possible cryptomining)"}))
        for pid in [k for k in self._cpu if k not in alive]:   # forget exited processes
            self._cpu.pop(pid, None)
            self._streak.pop(pid, None)
        return events

    def _once(self, kind, pid, name, now) -> bool:
        key = (kind, pid, name)
        last = self._emitted.get(key)
        if last is not None and now - last < 300:     # re-alert at most every 5 minutes
            return False
        self._emitted[key] = now
        return True


def listening_services(resolver: SoftwareResolver) -> dict:
    """Map listening port -> Software, for enriching network events with the
    software that a scan actually touched. Best-effort; may need privileges."""
    import psutil
    out = {}
    try:
        conns = psutil.net_connections(kind="inet")
    except (psutil.AccessDenied, OSError):
        return out
    for c in conns:
        if c.status != psutil.CONN_LISTEN or not c.pid or not c.laddr:
            continue
        try:
            proc = psutil.Process(c.pid)
            sw = resolver.resolve(proc.name(), proc.exe() if proc.exe() else "", " ".join(proc.cmdline()))
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            continue
        if sw:
            out[c.laddr.port] = sw
    return out


class LiveSystemSensor(threading.Thread):
    def __init__(self, cfg, emit, resolver: SoftwareResolver):
        super().__init__(daemon=True, name="system-sensor")
        self.cfg, self.emit = cfg, emit
        self.detector = HostDetector(cfg, resolver)
        self._stop_evt = threading.Event()

    def run(self) -> None:
        import psutil
        me = os.getpid()
        for p in psutil.process_iter():        # prime cpu_percent counters
            try:
                p.cpu_percent(None)
            except Exception:
                pass
        while not self._stop_evt.wait(self.cfg.poll_interval_s):
            snap = []
            for p in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
                try:
                    if p.info["pid"] == me:
                        continue
                    snap.append({"pid": p.info["pid"], "name": p.info["name"] or "",
                                 "exe": p.info["exe"] or "", "cmdline": " ".join(p.info["cmdline"] or []),
                                 "cpu": p.cpu_percent(None)})   # 100 = one full core
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            for ev in self.detector.process(snap):
                self.emit(ev)

    def stop(self) -> None:
        self._stop_evt.set()
