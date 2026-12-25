"""Configuration dataclass for the detection engine."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple


@dataclass
class Config:
    """Runtime configuration for detection thresholds and behavior."""
    
    # Detection thresholds
    window_s: float = 10.0
    port_scan_threshold: int = 15
    ddos_rate: float = 1000.0
    ddos_host_rate: float = 5000.0
    poll_interval_s: float = 2.0
    cpu_thresh: float = 50.0
    cpu_window_s: float = 60.0
    
    # Correlation and risk
    tau_s: float = 15.0
    response_threshold: float = 70.0
    weights: Tuple[float, float, float] = (0.5, 0.3, 0.2)
    
    # CVE intelligence
    cve_mode: str = "offline"
    cve_cache_ttl_s: float = 86400.0
    sample_cve_path: str = "data/sample_cve_data.json"
    nvd_key: str | None = None
    
    # Response
    dry_run: bool = True
    allowlist_ips: Tuple[str, ...] = ()
    allowlist_processes: Tuple[str, ...] = ()
    
    # Database
    db_path: str = ""
    
    # Demo mode
    demo_mode: bool = False
