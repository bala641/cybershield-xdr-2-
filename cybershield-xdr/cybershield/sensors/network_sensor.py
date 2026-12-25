"""Network sensor: sliding-window detection of port scans and floods (Algorithm 1).

NetworkDetector is pure logic (no I/O) so it can be unit-tested and driven by
the simulator. LiveNetworkSensor feeds it real packets captured with Scapy.
"""
from __future__ import annotations
from collections import deque, defaultdict
import threading
import time
from ..models import Event, Kind


class ConnectionTracker:
    """Tracks outbound 5-tuples so inbound reply packets can be identified.

    Key: (proto, local_ip, local_port, remote_ip, remote_port)
    An inbound packet (src_ip:src_port → dst_ip:dst_port) is a reply when
    the matching outbound record (proto, dst_ip, dst_port, src_ip, src_port)
    exists in the table.

    Source port alone is NEVER used to classify a packet as a reply.
    Protocols covered: "tcp", "udp" (DNS on port 53, QUIC on port 443,
    video-call media on any UDP port, and all other TCP/UDP traffic).
    """

    def __init__(self) -> None:
        self._table: dict[tuple, float] = {}  # 5-tuple → monotonic timestamp

    def record_outbound(self, proto: str, local_ip: str, local_port: int,
                        remote_ip: str, remote_port: int) -> None:
        key = (proto, local_ip, local_port, remote_ip, remote_port)
        self._table[key] = time.monotonic()

    def is_reply(self, proto: str, src_ip: str, src_port: int,
                 dst_ip: str, dst_port: int) -> bool:
        """Return True iff we have an outbound record matching this inbound packet."""
        # Inbound arrives: src=remote, dst=local
        # Matching outbound: local_ip=dst_ip, local_port=dst_port,
        #                    remote_ip=src_ip, remote_port=src_port
        return (proto, dst_ip, dst_port, src_ip, src_port) in self._table

    def prune(self, now: float, max_age: float = 120.0) -> None:
        """Remove connection records older than max_age seconds."""
        cutoff = now - max_age
        dead = [k for k, t in self._table.items() if t < cutoff]
        for k in dead:
            del self._table[k]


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
        self.tracker = ConnectionTracker()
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
                    dst = pkt[IP].dst
                elif IPv6 in pkt:
                    src = pkt[IPv6].src
                    dst = pkt[IPv6].dst
                else:
                    return

                # Refresh own addresses periodically (Wi-Fi roaming, VPN)
                if time.time() - own["at"] > 60:
                    own["addrs"], own["at"] = local_addresses(), time.time()

                # Determine protocol and ports
                sport, dport, syn, proto = None, None, False, "other"
                if TCP in pkt:
                    proto = "tcp"
                    sport = int(pkt[TCP].sport)
                    dport = int(pkt[TCP].dport)
                    syn = (bool(int(pkt[TCP].flags) & 0x02) and
                           not (int(pkt[TCP].flags) & 0x10))
                elif UDP in pkt:
                    proto = "udp"
                    sport = int(pkt[UDP].sport)
                    dport = int(pkt[UDP].dport)

                # Outbound packet: record connection and skip detection
                if src in own["addrs"]:
                    if sport is not None and dport is not None:
                        self.tracker.record_outbound(
                            proto, src, sport, dst, dport)
                        self.tracker.prune(time.monotonic())
                    return

                # Inbound packet: skip if it matches an outbound connection
                if (sport is not None and dport is not None and
                        self.tracker.is_reply(proto, src, sport, dst, dport)):
                    return  # reply to our outbound — not an attack

                for ev in self.detector.feed(
                        float(pkt.time), src, dport, syn, len(pkt)):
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
