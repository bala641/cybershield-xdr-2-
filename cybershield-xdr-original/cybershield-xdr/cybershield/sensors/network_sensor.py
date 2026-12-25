"""Network sensor: sliding-window detection of port scans and floods (Algorithm 1).

NetworkDetector is pure logic (no I/O) so it can be unit-tested and driven by
the simulator. LiveNetworkSensor feeds it real packets captured with Scapy.
"""
from __future__ import annotations
from collections import deque, defaultdict
import threading
import time
from ..models import Event, Kind


class NetworkDetector:
    def __init__(self, cfg):
        self.cfg = cfg
        self._win = defaultdict(deque)       # src -> deque[(ts, dport, syn)]
        self._all = deque()                  # (ts,) for host-level rate
        self._cooldown = {}                  # (kind, src) -> last emit ts

    def feed(self, ts: float, src: str, dport: int | None, syn: bool = False, size: int = 0) -> list:
        cfg = self.cfg
        w = self._win[src]
        w.append((ts, dport, syn))
        self._all.append(ts)
        self._evict(ts, w)
        events = []

        ports = {p for _, p, _ in w if p is not None}
        if len(ports) > cfg.port_scan_threshold and self._ready(Kind.PORT_SCAN, src, ts):
            events.append(Event(Kind.PORT_SCAN, src, ts=ts, detail={
                "unique_ports": len(ports), "ports": sorted(ports)[:50],
                "window_s": cfg.window_s, "threshold": cfg.port_scan_threshold,
                "syn_packets": sum(1 for _, _, s in w if s)}))

        rate = len(w) / cfg.window_s
        host_rate = len(self._all) / cfg.window_s
        if (rate > cfg.ddos_rate or host_rate > cfg.ddos_host_rate) and self._ready(Kind.DDOS, src, ts):
            events.append(Event(Kind.DDOS, src, ts=ts, detail={
                "packets_per_s": round(rate, 1), "host_packets_per_s": round(host_rate, 1),
                "threshold": cfg.ddos_rate, "window_s": cfg.window_s}))
        return events

    def _evict(self, now: float, w: deque) -> None:
        cut = now - self.cfg.window_s
        while w and w[0][0] < cut:
            w.popleft()
        while self._all and self._all[0] < cut:
            self._all.popleft()

    def _ready(self, kind: Kind, src: str, ts: float) -> bool:
        """At most one event per (kind, source) per window, to avoid alert storms."""
        last = self._cooldown.get((kind, src))
        if last is not None and ts - last < self.cfg.window_s:
            return False
        self._cooldown[(kind, src)] = ts
        return True


def local_addresses() -> set:
    """IP addresses that belong to this machine. Traffic *from* these is our own
    outbound traffic (browsing, DNS, updates) and must never be treated as an attack."""
    out = {"127.0.0.1", "::1"}
    try:
        import psutil
        for addrs in psutil.net_if_addrs().values():
            out.update(a.address.split("%")[0] for a in addrs)
    except Exception:
        pass
    return out


class LiveNetworkSensor(threading.Thread):
    """Captures real packets with Scapy. Needs Npcap (Windows) or libpcap and
    administrator/root privileges."""

    def __init__(self, cfg, emit):
        super().__init__(daemon=True, name="network-sensor")
        self.cfg, self.emit = cfg, emit
        self.detector = NetworkDetector(cfg)
        self._stop_evt = threading.Event()
        self.error: str | None = None

    def run(self) -> None:
        try:
            from scapy.all import sniff, IP, IPv6, TCP, UDP  # noqa
        except Exception as exc:  # pragma: no cover - depends on host setup
            self.error = f"Scapy unavailable: {exc}"
            return

        own = {"addrs": local_addresses(), "at": time.time()}

        def handle(pkt):
            try:
                if IP in pkt:
                    src = pkt[IP].src
                elif IPv6 in pkt:
                    src = pkt[IPv6].src
                else:
                    return
                if time.time() - own["at"] > 60:          # addresses change (Wi-Fi roaming, VPN)
                    own["addrs"], own["at"] = local_addresses(), time.time()
                if src in own["addrs"]:                    # our own outbound traffic is not an attack
                    return
                dport, syn = None, False
                if TCP in pkt:
                    dport = int(pkt[TCP].dport)
                    syn = bool(int(pkt[TCP].flags) & 0x02) and not (int(pkt[TCP].flags) & 0x10)
                elif UDP in pkt:
                    dport = int(pkt[UDP].dport)
                for ev in self.detector.feed(float(pkt.time), src, dport, syn, len(pkt)):
                    self.emit(ev)
            except Exception:  # never let one bad packet kill the sensor
                pass

        try:  # pragma: no cover
            sniff(prn=handle, store=False, iface=self.cfg.interface,
                  stop_filter=lambda _p: self._stop_evt.is_set())
        except Exception as exc:  # pragma: no cover
            self.error = f"Capture failed (run as admin/root? Npcap installed?): {exc}"

    def stop(self) -> None:
        self._stop_evt.set()
