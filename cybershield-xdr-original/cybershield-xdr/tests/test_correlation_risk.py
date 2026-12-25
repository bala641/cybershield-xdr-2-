from cybershield.correlation import Correlator
from cybershield.models import Event, Kind, CVERecord
from cybershield import risk


def test_cross_domain_pair_is_critical_and_linked():
    c = Correlator(30)
    n = Event(Kind.PORT_SCAN, "203.0.113.5", ts=100)
    h = Event(Kind.MALICIOUS_PROC, "mimikatz", ts=110)
    c.add(n)
    assert n.level == "Medium"
    changed = c.add(h)
    assert h.level == "Critical" and n.level == "Critical"     # earlier event is upgraded too
    assert n in changed and h.id in n.correlated_with and n.id in h.correlated_with


def test_same_domain_does_not_corroborate():
    c = Correlator(30)
    a, b = Event(Kind.PORT_SCAN, "a", ts=100), Event(Kind.DDOS, "b", ts=105)
    c.add(a); c.add(b)
    assert a.level == b.level == "Medium"


def test_outside_tau_stays_medium():
    c = Correlator(30)
    n, h = Event(Kind.DDOS, "x", ts=100), Event(Kind.CRYPTOMINING, "y", ts=131)
    c.add(n); c.add(h)
    assert n.level == h.level == "Medium"


def test_score_formula(cfg):
    cve = CVERecord("CVE-X", cvss=9.8, epss=0.9, kev=True)
    r, band, b = risk.score("Critical", [cve], cfg)
    assert r == round(0.4 * 1.0 + 0.3 * 0.98 + 0.2 * 0.9 + 0.1 * 1.0, 4)
    assert band == "Critical" and b["cve"] == "CVE-X"


def test_worst_cve_wins(cfg):
    low = CVERecord("L", cvss=2.0, epss=0.0, kev=False)
    high = CVERecord("H", cvss=9.0, epss=0.5, kev=True)
    _, _, b = risk.score("Medium", [low, high], cfg)
    assert b["cve"] == "H"


def test_bands(cfg):
    assert [risk.band_for(x, cfg) for x in (0.1, 0.4, 0.6, 0.8, 1.0)] == ["Low", "Medium", "High", "Critical", "Critical"]


def test_degraded_modes(cfg):
    r, band, _ = risk.score("Critical", [], cfg)               # default: correlation-only
    assert (r, band) == (1.0, "Critical")
    cfg.no_cve_scoring = "zero"                                # literal Eq. 1
    r, band, _ = risk.score("Critical", [], cfg)
    assert r == 0.4 and band == "Medium"
