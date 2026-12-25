"""CyberShield XDR configuration.

Every threshold here is an *initial* value. Tune them on your own data
(see README, "Tuning") and record the final values in your paper's
parameter table.
"""
from dataclasses import dataclass, field
import os
from cybershield.paths import AppPaths


@dataclass
class Config:
    # ---- network detection (Algorithm 1) ---------------------------------
    window_s: float = 10.0            # W: sliding window length (seconds)
    port_scan_threshold: int = 15     # Tp: unique destination ports per window
    ddos_rate: float = 1000.0         # Tr: packets/s from one source
    ddos_host_rate: float = 5000.0    # Tr_host: packets/s at the monitored host
    # ---- host detection (Algorithm 2) ------------------------------------
    poll_interval_s: float = 2.0      # dt
    cpu_threshold: float = 80.0       # Tc (percent, smoothed)
    cpu_samples: int = 3              # k consecutive smoothed samples
    cpu_smoothing: int = 3            # moving-average length
    malware_names: tuple = (
        "mimikatz", "xmrig", "minerd", "cpuminer", "wannacry", "meterpreter",
        "cobaltstrike", "beacon", "lazagne", "njrat", "darkcomet",
    )
    # CPU rule only: programs installed in these (system-owned) folders are not flagged for
    # high CPU. Windows Update, Defender and Office updaters live here; miners usually run from
    # user-writable folders (AppData, Temp, Downloads). Trade-off: a legitimate program in these
    # folders that has been hijacked to mine will be missed by the CPU rule. Set () to disable.
    cpu_trusted_path_prefixes: tuple = (
        "c:\\windows\\", "c:\\program files\\", "c:\\program files (x86)\\",
        "c:\\programdata\\microsoft\\",
    )
    # ---- correlation (Algorithm 3) ---------------------------------------
    tau_s: float = 30.0               # correlation window (seconds)
    # ---- risk scoring (Eq. 1) --------------------------------------------
    weights: tuple = (0.4, 0.3, 0.2, 0.1)   # w1..w4 : C, CVSS/10, EPSS, KEV
    band_medium: float = 0.4
    band_high: float = 0.6
    band_critical: float = 0.8
    # What to do when no vulnerability data is available:
    #   "correlation_only": R = C (weights renormalised over available terms)
    #   "zero":             CVE terms = 0, so R = w1*C  (literal Eq. 1)
    no_cve_scoring: str = "correlation_only"
    # ---- response (Algorithm 6) ------------------------------------------
    response_threshold: float = 0.6   # R_min
    dry_run: bool = True              # SAFE BY DEFAULT: log only, never act
    allowlist_ips: tuple = ("127.0.0.1", "::1")
    allowlist_processes: tuple = (
        "system", "systemd", "init", "explorer", "svchost", "lsass", "csrss",
        "winlogon", "services", "sshd", "python", "python3", "code", "chrome",
        "firefox", "msedge",
        # Windows pseudo/system processes and normal heavy workloads. Add your own
        # heavy-but-legitimate programs here (games, compilers, video editors).
        "system idle process", "idle", "registry", "memory compression", "dwm",
        "msmpeng", "searchindexer", "vmmem", "virtualboxvm", "vboxheadless", "vboxsvc",
        # Windows Update / Defender maintenance jobs (high CPU for minutes, legitimate)
        "tiworker", "trustedinstaller", "mpsigstub", "mpcmdrun", "compattelrunner",
        "memcompression", "officeclicktorun", "onedrive", "microsoftedgeupdate", "wsappx",
    )
    # ---- CVE intelligence -------------------------------------------------
    cve_mode: str = "offline"         # "offline" (bundled sample) | "online" (NVD+EPSS+KEV)
    nvd_api_key: str = field(default_factory=lambda: os.environ.get("NVD_API_KEY", ""))
    cve_cache_ttl_s: float = 24 * 3600
    http_timeout_s: float = 20.0
    # ---- storage / dashboard ---------------------------------------------
    db_path: str = field(default_factory=lambda: str(AppPaths.db_path()))
    host: str = "127.0.0.1"           # keep loopback: the dashboard has no login
    port: int = 5000
    interface: str | None = None      # scapy interface (live mode)
    software_inventory_path: str = "data/software_inventory.json"
    sample_cve_path: str = "data/sample_cve_data.json"
