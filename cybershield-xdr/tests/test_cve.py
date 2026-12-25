import json
from cybershield.cve.lookup import CVEIntelligence, extract_cvss
from cybershield.models import Software

APACHE = Software("apache", "http_server", "2.4.49")

NVD = {"resultsPerPage": 1, "totalResults": 1, "vulnerabilities": [{"cve": {
    "id": "CVE-2021-41773",
    "descriptions": [{"lang": "es", "value": "x"}, {"lang": "en", "value": "Path traversal"}],
    "metrics": {"cvssMetricV2": [{"baseSeverity": "MEDIUM", "cvssData": {"baseScore": 4.3}}],
                "cvssMetricV31": [{"cvssData": {"baseScore": 7.5, "baseSeverity": "HIGH"}}]}}}]}
EPSS = {"data": [{"cve": "CVE-2021-41773", "epss": "0.94321", "percentile": "0.99"}]}
KEV = {"vulnerabilities": [{"cveID": "CVE-2021-41773"}]}


def make_http(calls, fail=False):
    def get(url, params, headers):
        calls.append(url)
        if fail:
            raise ConnectionError("no network")
        if "nvd.nist.gov" in url:
            assert params["cpeName"].startswith("cpe:2.3:a:apache:http_server:2.4.49")
            return NVD
        if "first.org" in url:
            return EPSS
        return KEV
    return get


def test_cvss_prefers_v31_over_v2():
    assert extract_cvss(NVD["vulnerabilities"][0]["cve"]["metrics"]) == (7.5, "HIGH")
    assert extract_cvss({}) == (None, None)


def test_online_lookup_merges_nvd_epss_kev_and_caches(cfg, db):
    cfg.cve_mode = "online"
    calls = []
    intel = CVEIntelligence(cfg, db, http_get=make_http(calls), sleep=lambda s: None)
    recs, status = intel.lookup([APACHE])
    assert status == "ok" and len(recs) == 1
    r = recs[0]
    assert (r.cve_id, r.cvss, r.severity, r.kev) == ("CVE-2021-41773", 7.5, "HIGH", True)
    assert abs(r.epss - 0.94321) < 1e-9 and r.description == "Path traversal"
    first = len(calls)
    intel.lookup([APACHE])                                     # second call must be served from cache
    assert len(calls) == first


def test_cache_expires_after_ttl(cfg, db):
    cfg.cve_mode, cfg.cve_cache_ttl_s = "online", -1           # everything is already stale
    calls = []
    intel = CVEIntelligence(cfg, db, http_get=make_http(calls), sleep=lambda s: None)
    intel.lookup([APACHE]); n = len(calls)
    intel.lookup([APACHE])
    assert len(calls) > n


def test_api_failure_degrades_gracefully(cfg, db):
    cfg.cve_mode = "online"
    intel = CVEIntelligence(cfg, db, http_get=make_http([], fail=True), sleep=lambda s: None)
    recs, status = intel.lookup([APACHE])
    assert recs == [] and status == "unavailable" and "ConnectionError" in intel.last_error


def test_rate_limit_spacing_without_key(cfg, db):
    cfg.cve_mode = "online"
    waits = []
    intel = CVEIntelligence(cfg, db, http_get=lambda u, p, h: {"vulnerabilities": [], "totalResults": 0}
                            if "nvd" in u else {"data": [], "vulnerabilities": []}, sleep=waits.append)
    intel.lookup([Software("a", "one", "1.0"), Software("b", "two", "2.0")])   # two NVD requests
    assert any(w > 5 for w in waits)                           # honours the 5 requests / 30 s limit


def test_nvd_key_raises_the_rate(cfg, db):
    cfg.cve_mode, cfg.nvd_api_key = "online", "k"
    waits = []
    intel = CVEIntelligence(cfg, db, http_get=lambda u, p, h: {"vulnerabilities": [], "totalResults": 0}
                            if "nvd" in u else {"data": [], "vulnerabilities": []}, sleep=waits.append)
    intel.lookup([Software("a", "one", "1.0"), Software("b", "two", "2.0")])
    assert waits and max(waits) < 1


def test_offline_sample(cfg, db):
    intel = CVEIntelligence(cfg, db)
    recs, status = intel.lookup([APACHE, Software("nginx", "nginx", "9.9.9")])
    assert status == "ok" and [r.cve_id for r in recs] == ["CVE-2021-41773"]
    assert intel.lookup([]) == ([], "none")


def test_lookup_cached_returns_empty_when_no_cache(cfg, db):
    cfg.cve_mode = "online"
    intel = CVEIntelligence(cfg, db, http_get=make_http([]), sleep=lambda s: None)
    recs, status = intel.lookup_cached([APACHE])
    assert recs == [] and status == "none"


def test_lookup_cached_returns_data_after_warm_cache(cfg, db):
    cfg.cve_mode = "online"
    calls = []
    intel = CVEIntelligence(cfg, db, http_get=make_http(calls), sleep=lambda s: None)
    intel.lookup([APACHE])          # warms the cache
    n_calls = len(calls)
    recs, status = intel.lookup_cached([APACHE])
    assert status == "ok" and len(recs) >= 1
    assert len(calls) == n_calls    # no additional HTTP calls


def test_lookup_cached_offline_is_nonblocking(cfg, db):
    # Offline mode: lookup_cached calls lookup (in-memory, never blocks)
    intel = CVEIntelligence(cfg, db)
    recs, status = intel.lookup_cached([APACHE])
    assert status == "ok" and len(recs) >= 1
