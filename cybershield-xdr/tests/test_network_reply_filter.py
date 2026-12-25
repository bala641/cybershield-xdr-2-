"""Tests for ConnectionTracker and reply-packet filtering (REQ-FIX-01, REQ-FIX-02).

All tests drive ConnectionTracker and NetworkDetector directly — no Scapy, no
network, no admin rights required.
"""
import time
from config import Config
from cybershield.sensors.network_sensor import ConnectionTracker, NetworkDetector
from cybershield.models import Kind


def _cfg():
    c = Config()
    # Use a fresh tmp path so __post_init__ doesn't create dirs during tests
    import tempfile, os
    c.db_path = os.path.join(tempfile.mkdtemp(), "t.db")
    return c


# ---------------------------------------------------------------------------
# ConnectionTracker unit tests
# ---------------------------------------------------------------------------

def test_matching_outbound_record_is_reply():
    t = ConnectionTracker()
    local, remote = "192.168.1.10", "8.8.8.8"
    t.record_outbound("udp", local, 55000, remote, 53)
    # Inbound DNS reply: src=remote:53 → dst=local:55000
    assert t.is_reply("udp", remote, 53, local, 55000) is True


def test_no_outbound_record_not_reply():
    t = ConnectionTracker()
    # No record_outbound — source port 53 alone must NOT classify as reply
    assert t.is_reply("udp", "192.168.1.1", 53, "192.168.1.10", 55001) is False


def test_wrong_remote_port_not_reply():
    """Different remote port → not the same connection."""
    t = ConnectionTracker()
    t.record_outbound("tcp", "192.168.1.10", 55000, "93.184.216.34", 443)
    # src_port=80 ≠ 443 → not a reply to our connection
    assert t.is_reply("tcp", "93.184.216.34", 80, "192.168.1.10", 55000) is False


def test_wrong_remote_ip_not_reply():
    t = ConnectionTracker()
    t.record_outbound("tcp", "192.168.1.10", 55000, "93.184.216.34", 443)
    # Different src_ip → not a reply
    assert t.is_reply("tcp", "10.0.0.1", 443, "192.168.1.10", 55000) is False


def test_wrong_proto_not_reply():
    t = ConnectionTracker()
    t.record_outbound("tcp", "192.168.1.10", 55000, "93.184.216.34", 443)
    assert t.is_reply("udp", "93.184.216.34", 443, "192.168.1.10", 55000) is False


def test_prune_removes_old_entries():
    t = ConnectionTracker()
    t.record_outbound("tcp", "192.168.1.1", 50000, "8.8.8.8", 443)
    key = ("tcp", "192.168.1.1", 50000, "8.8.8.8", 443)
    # Age the entry artificially
    t._table[key] = time.monotonic() - 200
    t.prune(time.monotonic(), max_age=120.0)
    assert t.is_reply("tcp", "8.8.8.8", 443, "192.168.1.1", 50000) is False


def test_prune_keeps_fresh_entries():
    t = ConnectionTracker()
    t.record_outbound("tcp", "192.168.1.1", 50001, "8.8.8.8", 443)
    t.prune(time.monotonic(), max_age=120.0)
    assert t.is_reply("tcp", "8.8.8.8", 443, "192.168.1.1", 50001) is True


# ---------------------------------------------------------------------------
# Integration: tracker + NetworkDetector
# ---------------------------------------------------------------------------

def test_dns_replies_with_matching_records_not_port_scan():
    """20 inbound DNS-reply packets, each with a matching outbound record → no PORT_SCAN."""
    cfg = _cfg()
    tracker = ConnectionTracker()
    det = NetworkDetector(cfg)
    local, router = "192.168.1.10", "192.168.1.1"
    events = []
    for i in range(cfg.port_scan_threshold + 5):
        local_port = 50000 + i
        tracker.record_outbound("udp", local, local_port, router, 53)
        # Inbound reply: src=router:53 → dst=local:<ephemeral>
        if not tracker.is_reply("udp", router, 53, local, local_port):
            events += det.feed(100 + i * 0.1, router, local_port, syn=False)
    assert events == [], "DNS replies with outbound records must not trigger PORT_SCAN"


def test_inbound_port53_without_record_triggers_scan():
    """Packets with src_port=53 but NO outbound record → not suppressed → PORT_SCAN fires."""
    cfg = _cfg()
    tracker = ConnectionTracker()
    det = NetworkDetector(cfg)
    attacker = "10.0.0.5"
    events = []
    for i in range(cfg.port_scan_threshold + 5):
        dst_port = 50000 + i
        if not tracker.is_reply("udp", attacker, 53, "192.168.1.10", dst_port):
            events += det.feed(100 + i * 0.1, attacker, dst_port, syn=False)
    assert any(e.kind == Kind.PORT_SCAN for e in events), \
        "Packets with src_port=53 but no outbound record must still trigger PORT_SCAN"


def test_established_replies_not_counted_as_flood():
    """15 000 reply packets (each has a matching outbound record) → no DDOS."""
    cfg = _cfg()
    tracker = ConnectionTracker()
    det = NetworkDetector(cfg)
    local, server = "192.168.1.10", "93.184.216.34"
    tracker.record_outbound("tcp", local, 55000, server, 443)
    total = int(cfg.ddos_rate * cfg.window_s) + 500
    events = []
    for i in range(total):
        ts = 100 + i * (cfg.window_s / total)
        if not tracker.is_reply("tcp", server, 443, local, 55000):
            events += det.feed(ts, server, 443)
    assert events == [], "Reply packets must not trigger DDOS"


def test_unsolicited_flood_still_detected():
    """15 000 unsolicited inbound packets with no outbound record → DDOS fires."""
    cfg = _cfg()
    tracker = ConnectionTracker()
    det = NetworkDetector(cfg)
    attacker = "10.0.0.99"
    total = int(cfg.ddos_rate * cfg.window_s) + 500
    events = []
    for i in range(total):
        ts = 100 + i * (cfg.window_s / total)
        if not tracker.is_reply("tcp", attacker, 12345, "192.168.1.10", 80):
            events += det.feed(ts, attacker, 80)
    assert any(e.kind == Kind.DDOS for e in events), \
        "Unsolicited flood must still trigger DDOS"


def test_quic_reply_suppressed():
    """QUIC (UDP/443) reply is suppressed when outbound record exists."""
    t = ConnectionTracker()
    local, server = "192.168.1.10", "142.250.80.46"
    t.record_outbound("udp", local, 56789, server, 443)
    assert t.is_reply("udp", server, 443, local, 56789) is True


def test_source_port_alone_never_suppresses():
    """Packet from port 53 with NO outbound record is not a reply."""
    t = ConnectionTracker()
    assert t.is_reply("udp", "10.0.0.1", 53, "192.168.1.10", 55001) is False
