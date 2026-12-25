"""Vulnerability-aware risk scoring (Eq. 1).

R = w1*C + w2*(CVSS/10) + w3*EPSS + w4*KEV
C = 0.5 (Medium) or 1.0 (Critical). With several CVEs the maximum R is used.
"""
from __future__ import annotations

C_VALUE = {"Medium": 0.5, "Critical": 1.0}


def band_for(r: float, cfg) -> str:
    if r >= cfg.band_critical:
        return "Critical"
    if r >= cfg.band_high:
        return "High"
    if r >= cfg.band_medium:
        return "Medium"
    return "Low"


def score(level: str, cves: list, cfg) -> tuple[float, str, dict]:
    w1, w2, w3, w4 = cfg.weights
    c = C_VALUE.get(level, 0.5)
    if not cves:
        if cfg.no_cve_scoring == "correlation_only":
            r = c
            note = "no vulnerability data: correlation-only score (R = C)"
        else:
            r = w1 * c
            note = "no vulnerability data: CVE terms set to 0 (R = w1*C)"
        r = round(min(r, 1.0), 4)
        return r, band_for(r, cfg), {"C": c, "note": note}

    best_r, best = -1.0, None
    for cve in cves:
        cvss = (cve.cvss or 0.0) / 10.0
        epss = cve.epss or 0.0
        kev = 1.0 if cve.kev else 0.0
        r = w1 * c + w2 * cvss + w3 * epss + w4 * kev
        if r > best_r:
            best_r = r
            best = {"C": c, "CVSS/10": round(cvss, 3), "EPSS": round(epss, 4), "KEV": kev,
                    "cve": cve.cve_id,
                    "terms": [round(w1 * c, 3), round(w2 * cvss, 3), round(w3 * epss, 3), round(w4 * kev, 3)]}
    r = round(min(best_r, 1.0), 4)
    return r, band_for(r, cfg), best
