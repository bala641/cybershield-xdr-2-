"""CVE intelligence: NVD API 2.0 + EPSS + CISA KEV, with a SQLite cache.

Modes
  offline  uses the bundled sample file (data/sample_cve_data.json). No network.
  online   queries NVD by CPE name, EPSS (FIRST.org) and the CISA KEV feed.

Design rules (from the paper)
  * results are cached with a TTL so NVD rate limits are respected
  * any failure degrades gracefully: the event is simply not enriched
"""
from __future__ import annotations
import json
import os
import threading
import time
from ..models import Software, CVERecord

NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
EPSS_URL = "https://api.first.org/data/v1/epss"
KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def extract_cvss(metrics: dict):
    """Prefer CVSS v3.1, then v3.0, then v2. Returns (score, severity) or (None, None)."""
    for key in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
        arr = metrics.get(key) or []
        if arr:
            m = arr[0]
            data = m.get("cvssData", {})
            score = data.get("baseScore")
            sev = data.get("baseSeverity") or m.get("baseSeverity")
            if score is not None:
                return float(score), (sev or "").upper() or None
    return None, None


class CVEIntelligence:
    def __init__(self, cfg, db, http_get=None, sleep=time.sleep):
        self.cfg, self.db = cfg, db
        self._get = http_get or self._default_get
        self._sleep = sleep
        self._last_call: dict = {}          # per-host, so NVD spacing is independent of EPSS/KEV
        self._lock = threading.Lock()
        self._sample = None
        self.last_error: str | None = None

    # ---- public ----------------------------------------------------------
    def lookup(self, software_list: list) -> tuple[list, str]:
        """Return (records, status) with status in {'ok', 'unavailable', 'none'}."""
        if not software_list:
            return [], "none"
        merged: dict[str, CVERecord] = {}
        status = "ok"
        for sw in software_list:
            try:
                recs = self._offline(sw) if self.cfg.cve_mode == "offline" else self._online(sw)
                for r in recs:
                    merged.setdefault(r.cve_id, r)
            except Exception as exc:          # graceful degradation
                self.last_error = f"{type(exc).__name__}: {exc}"
                status = "unavailable"
        if status == "unavailable" and merged:
            status = "ok"
        return list(merged.values()), status

    def lookup_cached(self, software_list: list) -> tuple[list, str]:
        """Return CVE records from cache only. No network call, no blocking."""
        if not software_list:
            return [], "none"
        if self.cfg.cve_mode == "offline":
            # Offline mode: the sample data is in-memory — just call lookup directly.
            # It's fast (list scan) and guaranteed non-blocking.
            return self.lookup(software_list)
        # Online mode: return only what is in the SQLite cache.
        merged: dict[str, CVERecord] = {}
        for sw in software_list:
            key = "nvd:" + sw.cpe()
            cached = self.db.cache_get(key, self.cfg.cve_cache_ttl_s)
            if cached is not None:
                for c in cached:
                    rec = CVERecord(c["id"], c.get("cvss"), c.get("severity"),
                                    c.get("epss"), bool(c.get("kev")),
                                    c.get("description", ""))
                    merged.setdefault(rec.cve_id, rec)
        if merged:
            return list(merged.values()), "ok"
        return [], "none"

    # ---- offline ---------------------------------------------------------
    def _load_sample(self) -> list:
        if self._sample is None:
            for path in (self.cfg.sample_cve_path, os.path.join(_ROOT, "data", "sample_cve_data.json")):
                if os.path.exists(path):
                    with open(path, encoding="utf-8") as fh:
                        self._sample = json.load(fh).get("entries", [])
                    break
            else:
                self._sample = []
        return self._sample

    def _offline(self, sw: Software) -> list:
        out = []
        for e in self._load_sample():
            if e["vendor"] == sw.vendor and e["product"] == sw.product and sw.version in e["versions"]:
                for c in e["cves"]:
                    out.append(CVERecord(c["id"], c.get("cvss"), (c.get("severity") or "").upper() or None,
                                         c.get("epss"), bool(c.get("kev")), c.get("description", "")))
        return out

    # ---- online ----------------------------------------------------------
    def _online(self, sw: Software) -> list:
        cpe = sw.cpe()
        key = "nvd:" + cpe
        cached = self.db.cache_get(key, self.cfg.cve_cache_ttl_s)
        if cached is None:
            cached = self._fetch_nvd(cpe)
            self.db.cache_set(key, cached)
        ids = [c["id"] for c in cached]
        epss = self._epss(ids)
        kev = self._kev()
        return [CVERecord(c["id"], c.get("cvss"), c.get("severity"), epss.get(c["id"]),
                          c["id"] in kev, c.get("description", "")) for c in cached]

    def _fetch_nvd(self, cpe: str) -> list:
        out, start = [], 0
        while True:
            params = {"cpeName": cpe, "startIndex": start, "resultsPerPage": 200}
            headers = {"apiKey": self.cfg.nvd_api_key} if self.cfg.nvd_api_key else {}
            data = self._throttled_json(NVD_URL, params, headers)
            for v in data.get("vulnerabilities", []):
                cve = v.get("cve", {})
                score, sev = extract_cvss(cve.get("metrics", {}))
                desc = next((d["value"] for d in cve.get("descriptions", []) if d.get("lang") == "en"), "")
                out.append({"id": cve.get("id"), "cvss": score, "severity": sev, "description": desc[:300]})
            start += data.get("resultsPerPage", 0) or 0
            if start >= data.get("totalResults", 0) or not data.get("resultsPerPage"):
                break
        return out

    def _epss(self, ids: list) -> dict:
        result, missing = {}, []
        for cid in ids:
            c = self.db.cache_get("epss:" + cid, self.cfg.cve_cache_ttl_s)
            if c is None:
                missing.append(cid)
            else:
                result[cid] = c["epss"]
        for i in range(0, len(missing), 50):
            batch = missing[i:i + 50]
            data = self._throttled_json(EPSS_URL, {"cve": ",".join(batch)}, {}, min_gap=0.0)
            got = {d["cve"]: float(d["epss"]) for d in data.get("data", [])}
            for cid in batch:
                val = got.get(cid)
                self.db.cache_set("epss:" + cid, {"epss": val})
                result[cid] = val
        return result

    def _kev(self) -> set:
        cached = self.db.cache_get("kev", self.cfg.cve_cache_ttl_s)
        if cached is None:
            data = self._throttled_json(KEV_URL, {}, {}, min_gap=0.0)
            cached = [v["cveID"] for v in data.get("vulnerabilities", [])]
            self.db.cache_set("kev", cached)
        return set(cached)

    # ---- http ------------------------------------------------------------
    def _throttled_json(self, url, params, headers, min_gap: float | None = None) -> dict:
        """NVD allows 5 requests / 30 s without a key, 50 with one."""
        if min_gap is None:
            min_gap = 0.7 if self.cfg.nvd_api_key else 6.5
        host = url.split("/")[2]
        with self._lock:
            last = self._last_call.get(host)
            if last is not None:
                wait = min_gap - (time.monotonic() - last)
                if wait > 0:
                    self._sleep(wait)
            try:
                return self._get(url, params, headers)
            finally:
                self._last_call[host] = time.monotonic()

    def _default_get(self, url, params, headers) -> dict:
        import requests
        r = requests.get(url, params=params, headers=headers, timeout=self.cfg.http_timeout_s)
        r.raise_for_status()
        return r.json()
