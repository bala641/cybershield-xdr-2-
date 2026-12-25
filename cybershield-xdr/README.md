# CyberShield XDR

Cross-domain extended detection and response: network and host sensors, time-window
correlation, CVE/CVSS/EPSS/KEV-aware risk scoring, and a safety-gated response engine,
with a SQLite audit log and a Flask dashboard.

Saveetha Engineering College, Project Work 1. Team: Saravana Kumar S, Bala B, Mohanraj S.
Mentor: Berlin Magthalin R.

---

## 🖥️ Windows Desktop Application

**NEW:** CyberShield XDR is now available as a standalone Windows desktop application!

### 🎯 ONE-STEP INSTALLATION

```batch
# Right-click and "Run as administrator":
install.bat
```

**What it does automatically:**
- ✅ Checks for Python (builds if available)
- ✅ Builds the application if needed
- ✅ Installs to Program Files
- ✅ Creates shortcuts
- ✅ Registers in Windows
- ✅ Ready to use in 2-3 minutes!

**No technical knowledge needed!**

---

### 📦 Installation Modes

The single installer supports multiple modes:

| Command | Mode | Behavior |
|---------|------|----------|
| `install.bat` | Interactive | Asks questions, auto-builds |
| `install.bat /auto` | Automated | No prompts, creates all shortcuts |
| `install.bat /silent` | Silent | No prompts, minimal shortcuts |

**Features:**
- ✅ Single EXE application (no Python required)
- ✅ Interactive dashboard in native window
- ✅ Automatic secure login
- ✅ Professional installer with Windows integration
- ✅ Demo mode for safe testing

**📖 Complete Desktop Documentation:** See [`docs/desktop/`](docs/desktop/README.md)

**Quick Links:**
- [Installation Guide](docs/desktop/DESKTOP_APP_GUIDE.md#installation)
- [Build from Source](docs/desktop/DESKTOP_APP_GUIDE.md#building-from-source)
- [Automated Deployment](docs/desktop/AUTOMATED_INSTALL.md)
- [Troubleshooting](docs/desktop/DESKTOP_APP_GUIDE.md#troubleshooting)

---

## 🚀 CLI/Development Quick Start

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py --simulate                               # safe demo
```

Open http://127.0.0.1:5000. In simulation mode attacks are generated automatically, and the
**Run a scenario** buttons trigger one immediately. Simulation sends nothing over the network,
starts no processes and changes nothing on your system.

```bash
python -m pytest -q                                     # 37 tests
```

## Modes

| Command | What it does |
|---|---|
| `python main.py --simulate` | Synthetic attacks through the real detectors. No privileges needed. |
| `python main.py --live` | Real packet capture (Scapy) and real process monitoring. **Dry-run: logs only.** Needs admin/root; on Windows install [Npcap](https://npcap.com). |
| `python main.py --live --no-dry-run --i-understand-risks` | Really blocks IPs (iptables / netsh) and terminates processes. |
| `--online-cve` | Use live NVD API 2.0 + EPSS + CISA KEV instead of the bundled sample. Add `--nvd-api-key KEY` (or env `NVD_API_KEY`) for a higher rate limit. |
| `--unblock IP` | Remove a firewall rule CyberShield added. |
| `--duration 60 --no-dashboard` | Headless run for N seconds, then exit. |

The dashboard binds to `127.0.0.1` and has **no login**. Do not expose it to a network
without adding authentication and HTTPS in front of it.

## How it maps to the paper

| Paper | Code |
|---|---|
| Algorithm 1, network detection | `cybershield/sensors/network_sensor.py` (`NetworkDetector`) |
| Algorithm 2, host detection | `cybershield/sensors/system_sensor.py` (`HostDetector`) |
| Algorithm 3, correlation | `cybershield/correlation.py` |
| Algorithm 4, CVE enrichment | `cybershield/cve/lookup.py`, `cybershield/engine.py` |
| Algorithm 5, risk score (Eq. 1) | `cybershield/risk.py` |
| Algorithm 6, safe response | `cybershield/response.py` |
| Audit log | `cybershield/database.py` (SQLite) |
| Dashboard | `cybershield/dashboard/` |
| Simulation mode | `cybershield/simulator.py` |
| Parameters (Table III) | `config.py` |

## Things to know before you rely on it

**CVE matching.** A CVE lookup needs the software *name and version*. psutil cannot read versions,
so CyberShield resolves them from (1) an optional inventory file `data/software_inventory.json`
(copy `data/software_inventory.example.json` and edit it, most reliable), then (2) a version in the
executable path or command line. **If no version is found, nothing is matched**, because guessing
produces misleading CVEs. For a network event (scan or flood), the matched software is whatever is
listening on the ports the scan touched at the moment of detection.

**Bundled sample data is illustrative.** `data/sample_cve_data.json` has real CVE IDs but
approximate CVSS values and example EPSS figures. Do not report results from it as measured
vulnerability intelligence. Use `--online-cve` for real data.

**Online mode.** NVD, EPSS and KEV parsing is covered by tests that use responses shaped like the
real APIs, but the online path was not run against the live services in the build environment (no
access to those hosts). Run it once on your own network and check the dashboard shows CVEs.

**No vulnerability data.** The paper says CVE terms are set to zero, which makes a correlation-only
Critical score just 0.4 and so never triggers a response at R_min = 0.6. The default here,
`no_cve_scoring = "correlation_only"`, uses R = C instead. Set `"zero"` in `config.py` for the
literal Eq. 1. **Update the paper's text to match whichever you use.** Note also that a CVE with
low CVSS and EPSS can give a lower R than having no CVE data at all; this is a property of Eq. 1.

**Correlation is by time only.** Any network event and any host event within tau seconds
(default 30 s) are linked, even if unrelated. That is the paper's rule, and it is why simulated
events are spaced out. A longer tau means more false corroboration.

**Safety.** Dry-run is the default. Active response needs both `--no-dry-run` and
`--i-understand-risks`. Before acting it checks the risk threshold, the allowlist, and sanity
guards: it never blocks loopback/own/invalid addresses, never terminates itself, its parent or
PID 0/1/4, and refuses if the PID now belongs to a differently named process (PID reuse).
Commands are argument lists (no shell). Real `iptables`/`netsh` execution was verified only through
tests that capture the command; firewall changes were not run here, and Windows was not tested.
Try it on a lab VM first.

## Databases

By default each mode writes to its own file (`cybershield_simulate.db`, `cybershield_live.db`) so
simulated and real events never mix. Use `--db name.db` to choose a file, and delete the file to
start clean. **Never mix simulated and live events in results you report.**

## Tuning

Everything is in `config.py`. Calibrate the thresholds (`port_scan_threshold`, `ddos_rate`,
`cpu_threshold`, `tau_s`, `weights`, `response_threshold`) on CIC-IDS2017 and on your own testbed,
then report the final values in the paper's parameter table. The defaults are starting points,
not tuned values.

## Collecting results for the paper

Every event, score and decision is in `cybershield.db` (tables `events`, `actions`).
Export with the dashboard's **Download CSV** or `GET /api/export/events.csv`. Event timestamps and
action timestamps give detection and response timing. The paper's result tables still need to be
filled from repeated, measured runs; this repository does not contain any results.

## Layout

```
main.py                 command line
config.py               all thresholds and switches
cybershield/            models, database, engine, correlation, risk, response, simulator
  sensors/              network (Scapy), system (psutil), software resolver
  cve/lookup.py         NVD API 2.0, EPSS, CISA KEV, SQLite cache, offline sample
  dashboard/            Flask app and single-page UI
data/                   offline CVE sample, example software inventory
tests/                  37 tests
```
