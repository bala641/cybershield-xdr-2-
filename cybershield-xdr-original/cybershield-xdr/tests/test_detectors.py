from cybershield.sensors.network_sensor import NetworkDetector
from cybershield.sensors.system_sensor import HostDetector
from cybershield.sensors.software import SoftwareResolver
from cybershield.models import Kind


def test_port_scan_detected(cfg):
    d = NetworkDetector(cfg)
    evs = []
    for i in range(cfg.port_scan_threshold + 3):
        evs += d.feed(100 + i * 0.1, "203.0.113.5", 1000 + i, syn=True)
    assert [e.kind for e in evs] == [Kind.PORT_SCAN]
    assert evs[0].detail["unique_ports"] > cfg.port_scan_threshold


def test_few_ports_is_benign(cfg):
    d = NetworkDetector(cfg)
    evs = []
    for i in range(cfg.port_scan_threshold):          # exactly at the threshold: no event
        evs += d.feed(100 + i * 0.1, "192.0.2.10", 2000 + i)
    assert evs == []


def test_scan_spread_beyond_window_is_not_a_scan(cfg):
    d = NetworkDetector(cfg)
    evs = []
    for i in range(40):                                # one port every 5 s: window never fills
        evs += d.feed(100 + i * 5.0, "192.0.2.11", 3000 + i)
    assert evs == []


def test_flood_detected_and_deduplicated(cfg):
    d = NetworkDetector(cfg)
    n = int(cfg.ddos_rate * cfg.window_s) + 50
    evs = []
    for i in range(n):
        evs += d.feed(100 + i * 0.0005, "198.51.100.7", 80)
    assert [e.kind for e in evs] == [Kind.DDOS]        # one alert, not thousands


def test_malicious_process_and_allowlist(cfg):
    h = HostDetector(cfg)
    snap = [{"pid": 10, "name": "Mimikatz.exe", "cpu": 1}, {"pid": 11, "name": "python.exe", "cpu": 1}]
    evs = h.process(snap, now=100)
    assert [(e.kind, e.source) for e in evs] == [(Kind.MALICIOUS_PROC, "mimikatz")]
    assert h.process(snap, now=101) == []              # no repeat alert


def test_cpu_requires_sustained_load(cfg):
    h = HostDetector(cfg)
    evs = []
    for cpu in (95, 95, 20, 95, 95, 20, 95):           # never 3 smoothed samples in a row
        evs += h.process([{"pid": 5, "name": "worker", "cpu": cpu}], now=100)
    assert evs == []


def test_sustained_cpu_detected(cfg):
    h = HostDetector(cfg)
    evs = []
    for _ in range(cfg.cpu_samples + cfg.cpu_smoothing - 1):
        evs += h.process([{"pid": 6, "name": "worker", "cpu": 97}], now=100)
    assert [e.kind for e in evs] == [Kind.CRYPTOMINING]


def test_software_resolution_needs_a_version():
    r = SoftwareResolver(inventory={"httpd": {"vendor": "apache", "product": "http_server", "version": "2.4.49"}})
    assert r.resolve("httpd").label() == "http_server 2.4.49"
    assert r.resolve("nginx", "/opt/nginx-1.18.0/sbin/nginx").version == "1.18.0"
    assert r.resolve("nginx", "/usr/sbin/nginx") is None       # no version: do not guess
    assert r.resolve("unknownproc") is None


def test_local_addresses_include_loopback():
    from cybershield.sensors.network_sensor import local_addresses
    assert "127.0.0.1" in local_addresses()


def test_windows_idle_process_is_not_cryptomining(cfg):
    h = HostDetector(cfg)
    evs = []
    for _ in range(10):                      # idle "load" of 800% on an 8-thread CPU
        evs += h.process([{"pid": 0, "name": "System Idle Process", "cpu": 800.0}], now=100)
    assert evs == []


def test_defender_and_virtualbox_are_allowlisted(cfg):
    h = HostDetector(cfg)
    evs = []
    for _ in range(10):
        evs += h.process([{"pid": 9, "name": "MsMpEng.exe", "cpu": 99.0},
                          {"pid": 10, "name": "VirtualBoxVM.exe", "cpu": 99.0}], now=100)
    assert evs == []


def test_allowlist_ignores_spaces_in_names(cfg):
    h = HostDetector(cfg)
    evs = []
    for _ in range(10):
        evs += h.process([{"pid": 20, "name": "MemCompression", "cpu": 99.0},
                          {"pid": 21, "name": "OfficeClickToRun.exe", "cpu": 99.0}], now=100)
    assert evs == []


def test_cpu_rule_skips_system_folders_but_not_user_folders(cfg):
    h = HostDetector(cfg)
    evs = []
    for _ in range(cfg.cpu_samples + cfg.cpu_smoothing):
        evs += h.process([
            {"pid": 30, "name": "updater", "exe": "C:\\Windows\\WinSxS\\x\\updater.exe", "cpu": 99.0},
            {"pid": 31, "name": "svc", "exe": "C:\\Program Files\\Vendor\\svc.exe", "cpu": 99.0},
            {"pid": 32, "name": "helper", "exe": "C:\\Users\\a\\AppData\\Local\\Temp\\helper.exe", "cpu": 99.0}], now=100)
    assert [e.source for e in evs] == ["helper"]            # only the user-folder program is flagged


def test_blocklist_name_is_flagged_even_in_a_system_folder(cfg):
    h = HostDetector(cfg)
    evs = h.process([{"pid": 40, "name": "mimikatz.exe", "exe": "C:\\Windows\\Temp\\mimikatz.exe", "cpu": 1}], now=100)
    assert [e.kind.value for e in evs] == ["MALICIOUS_PROC"]
