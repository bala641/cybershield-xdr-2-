"""Simulation mode: synthetic attacks pushed through the REAL detectors.

Nothing is sent over the network and no process is created. The simulator
feeds fabricated packets and process snapshots to the same NetworkDetector and
HostDetector used in live mode, so detection thresholds are genuinely exercised.
Documentation address ranges (RFC 5737) are used for fake IPs.
"""
from __future__ import annotations
import random
import threading
import time
from .models import Software
from .sensors.network_sensor import NetworkDetector
from .sensors.system_sensor import HostDetector
from .sensors.software import SoftwareResolver

SIM_SERVICES = {
    22: Software("openbsd", "openssh", "7.4"),
    80: Software("apache", "http_server", "2.4.49"),
    443: Software("nginx", "nginx", "1.18.0"),
    8080: Software("apache", "http_server", "2.4.50"),
}
SIM_INVENTORY = {
    "httpd": {"vendor": "apache", "product": "http_server", "version": "2.4.49"},
}
SCENARIOS = {
    "port_scan": "S1  Port scan from an external address",
    "flood": "S2  Packet flood (DDoS-like)",
    "malicious_process": "S3  Known-malicious process on the host",
    "cryptominer": "S4  Sustained CPU load on the vulnerable web server",
    "multistage": "S5  Port scan followed by a malicious process",
}


class Simulator:
    def __init__(self, cfg, emit, seed: int | None = None):
        self.cfg, self.emit = cfg, emit
        self.rng = random.Random(seed)
        self.net = NetworkDetector(cfg)
        self.host = HostDetector(cfg, SoftwareResolver(inventory=SIM_INVENTORY))
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._pid = 4000

    @staticmethod
    def services() -> dict:
        return dict(SIM_SERVICES)

    # ---- helpers ---------------------------------------------------------
    def _ip(self) -> str:
        return self.rng.choice(["203.0.113.", "198.51.100."]) + str(self.rng.randint(2, 250))

    def _emit_all(self, events) -> int:
        for e in events:
            self.emit(e)
        return len(events)

    def _next_pid(self) -> int:
        self._pid += self.rng.randint(1, 40)
        return self._pid

    # ---- scenarios -------------------------------------------------------
    def run(self, name: str) -> int:
        if name not in SCENARIOS:
            raise ValueError(f"unknown scenario {name!r}")
        return getattr(self, "_" + name)()

    def _port_scan(self) -> int:
        src, now, n = self._ip(), time.time(), 0
        # Scanners probe the most common service ports first, then a wider range.
        extra = self.rng.sample(range(1000, 1100), self.cfg.port_scan_threshold + 12 - len(SIM_SERVICES))
        ports = list(SIM_SERVICES) + extra
        for i, p in enumerate(ports):
            n += self._emit_all(self.net.feed(now + i * 0.05, src, p, syn=True))
        return n

    def _flood(self) -> int:
        src, now = self._ip(), time.time()
        total = int(self.cfg.ddos_rate * self.cfg.window_s) + 800
        n = 0
        for i in range(total):
            n += self._emit_all(self.net.feed(now - 1.0 + i * (1.0 / total), src, 80, syn=True))
        return n

    def _malicious_process(self) -> int:
        name = self.rng.choice(["mimikatz.exe", "xmrig.exe", "meterpreter"])
        snap = [{"pid": self._next_pid(), "name": name, "exe": "C:\\Users\\Public\\" + name, "cmdline": "", "cpu": 12.0}]
        return self._emit_all(self.host.process(snap))

    def _cryptominer(self) -> int:
        pid, n = self._next_pid(), 0
        for _ in range(self.cfg.cpu_samples + self.cfg.cpu_smoothing - 1):
            # Use a non-trusted path so the CPU rule applies (REQ-FIX-05)
            snap = [{"pid": pid, "name": "httpd", "exe": "/home/www/httpd", "cmdline": "httpd -k start", "cpu": 96.0}]
            n += self._emit_all(self.host.process(snap))
        return n

    def _multistage(self) -> int:
        n = self._port_scan()
        time.sleep(1.0)
        return n + self._malicious_process()

    def noise(self) -> None:
        """Benign activity that must NOT raise events (checks false positives)."""
        now = time.time()
        for i in range(6):
            self._emit_all(self.net.feed(now + i * 0.2, "192.0.2." + str(self.rng.randint(2, 50)),
                                         self.rng.choice([80, 443])))
        pid = self._next_pid()
        for cpu in (91.0, 94.0):          # a short spike: fewer than k samples
            self._emit_all(self.host.process([{"pid": pid, "name": "backup-job", "exe": "", "cmdline": "", "cpu": cpu}]))

    # ---- background loop -------------------------------------------------
    def start(self, interval=(6.0, 14.0)) -> None:
        def loop():
            names = list(SCENARIOS)
            while not self._stop.wait(self.rng.uniform(*interval)):
                self.noise()
                self.run(self.rng.choice(names))
        self._thread = threading.Thread(target=loop, daemon=True, name="simulator")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
