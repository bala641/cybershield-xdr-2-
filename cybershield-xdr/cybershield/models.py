from __future__ import annotations
from dataclasses import dataclass, field, asdict
from enum import Enum
import time
import uuid


class Domain(str, Enum):
    NETWORK = "network"
    HOST = "host"


class Kind(str, Enum):
    PORT_SCAN = "PORT_SCAN"
    DDOS = "DDOS"
    MALICIOUS_PROC = "MALICIOUS_PROC"
    CRYPTOMINING = "CRYPTOMINING"


KIND_DOMAIN = {
    Kind.PORT_SCAN: Domain.NETWORK,
    Kind.DDOS: Domain.NETWORK,
    Kind.MALICIOUS_PROC: Domain.HOST,
    Kind.CRYPTOMINING: Domain.HOST,
}


@dataclass
class Software:
    vendor: str
    product: str
    version: str

    def cpe(self) -> str:
        return f"cpe:2.3:a:{self.vendor}:{self.product}:{self.version}:*:*:*:*:*:*:*"

    def label(self) -> str:
        return f"{self.product} {self.version}"


@dataclass
class CVERecord:
    cve_id: str
    cvss: float | None = None
    severity: str | None = None
    epss: float | None = None
    kev: bool = False
    description: str = ""

    def to_dict(self):
        return asdict(self)


@dataclass
class Event:
    kind: Kind
    source: str                      # attacker IP (network) or process name (host)
    detail: dict = field(default_factory=dict)
    ts: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    software: list = field(default_factory=list)      # list[Software]
    level: str = "Medium"            # Medium | Critical (correlation level)
    correlated_with: list = field(default_factory=list)
    cves: list = field(default_factory=list)          # list[CVERecord]
    enrichment: str = "none"         # none | ok | unavailable
    risk: float = 0.0
    band: str = "Low"
    breakdown: dict = field(default_factory=dict)
    action: str = "none"
    action_detail: str = ""

    @property
    def domain(self) -> Domain:
        return KIND_DOMAIN[self.kind]

    def to_dict(self) -> dict:
        return {
            "id": self.id, "ts": self.ts, "domain": self.domain.value,
            "kind": self.kind.value, "source": self.source, "detail": self.detail,
            "software": [s.label() for s in self.software],
            "level": self.level, "correlated_with": list(self.correlated_with),
            "cves": [c.to_dict() for c in self.cves], "enrichment": self.enrichment,
            "risk": round(self.risk, 3), "band": self.band, "breakdown": self.breakdown,
            "action": self.action, "action_detail": self.action_detail,
        }
