# Manual Test Checklist

This document provides the manual testing procedure for CyberShield XDR before any release. Each test should be executed, results recorded, and signed off by the tester.

---

## ⚠️ Pre-Test Safety Note

**ALWAYS test with dry-run mode enabled first** (the default). Only disable dry-run (`--no-dry-run --i-understand-risks` flags) for tests M6 and M7, and **only on a spare PC or VM** where process termination and firewall changes are acceptable.

### Dry-Run Verification Procedure (M6 Prerequisite)

Before attempting M6, verify dry-run safety:

1. Start engine in dry-run mode (default): `python engine_main.py`
2. Trigger a detection (e.g., rename `notepad.exe` to `mimikatz.exe` and run it)
3. Click **Kill Process** in the alert window (or confirm via tray/dashboard if available)
4. Verify dialog says **"Dry run — no change was made"**
5. Verify the test process is **still running** (check Task Manager / Activity Monitor)
6. If the process was killed, **STOP** — do not proceed to real-action tests until dry-run is fixed

---

## Manual Test Table

| # | Test | Expected Outcome | Pass/Fail | Tester | Date | Notes |
|---|------|------------------|-----------|--------|------|-------|
| **M1** | Port scan from a second machine (nmap) | `PORT_SCAN` appears on dashboard; **no pop-up** (not Critical band, not correlated) | ☐ | | | |
| **M2** | Packet flood from a second machine (hping3, LOIC) | `DDOS` appears on dashboard; **no pop-up** (not Critical band, not correlated) | ☐ | | | |
| **M3** | Rename harmless binary to `mimikatz.exe`, run it | `MALICIOUS_PROC` appears on dashboard; **no pop-up** (Medium band, not correlated) | ☐ | | | |
| **M4** | CPU-load process (stress, prime95) for >30 seconds | `CRYPTOMINING` event in dashboard with label "Resource Hog"; no pop-up (Medium band) | ☐ | | | |
| **M5** | Correlated attack: scan + malicious process within 30s | Single alert window showing correlated incident (Critical band); both events listed | ☐ | | | |
| **M6** | Confirm kill test process (**spare VM, dry-run off**) | Process terminated; incident log shows action executed; "would kill" in dry-run mode | ☐ | | | ⚠️ Requires `--no-dry-run --i-understand-risks` |
| **M7** | Block and unblock an IP (**spare VM, real-actions enabled**) | Firewall rule added; traffic blocked; unblock removes rule; "would block" in dry-run | ☐ | | | ⚠️ Requires Enable-real-actions in tray |
| **M8** | Reboot system | Engine and tray restart automatically on boot | ☐ | | | |
| **M9** | Uninstall (install.bat → uninstall.bat) | No Scheduled Task, no firewall rules, no shortcuts; database directory preserved | ☐ | | | |
| **M10** | 30-minute normal use (browse, download, video call) | Zero false-positive alerts | ☐ | | | |

---

## Test Descriptions

### M1 — Port Scan Detection

**Procedure:**
1. Install CyberShield on target machine (Machine A)
2. From a second machine (Machine B) on the same network, run: `nmap -sS <Machine_A_IP>`
3. Observe the CyberShield dashboard on Machine A

**Expected:**
- `PORT_SCAN` incident appears in the dashboard incident list
- Severity band: **High** (not Critical, so no alert window)
- **No pop-up window** appears (not correlated, not Critical)
- Event details show source IP of Machine B and detected ports

**Pass Criteria:** Incident logged, no alert window.

---

### M2 — Packet Flood Detection

**Procedure:**
1. CyberShield running on Machine A
2. From Machine B, run a packet flood: `hping3 --flood -S <Machine_A_IP>` or use LOIC
3. Observe the CyberShield dashboard on Machine A

**Expected:**
- `DDOS` incident appears on dashboard
- Severity band: **High** (not Critical)
- **No pop-up window** appears
- Event details show source IP and packet count or rate

**Pass Criteria:** Incident logged, no alert window.

---

### M3 — Malicious Process Name Detection

**Procedure:**
1. Copy a harmless executable (e.g., `notepad.exe`, `calc.exe`) to a temporary directory
2. Rename it to `mimikatz.exe`
3. Run the renamed binary
4. Observe the CyberShield dashboard

**Expected:**
- `MALICIOUS_PROC` incident appears on dashboard
- Severity band: **Medium** (not Critical)
- **No pop-up window** appears (not correlated)
- Event details show process name `mimikatz.exe` and path

**Pass Criteria:** Incident logged, no alert window.

---

### M4 — CPU Hog / Cryptomining Detection

**Procedure:**
1. Install a CPU stress tool (Windows: Prime95, Linux/macOS: `stress` or `yes > /dev/null`)
2. Run the tool to generate sustained high CPU usage (>80%) for more than 30 seconds
3. Observe the CyberShield dashboard

**Expected:**
- `CRYPTOMINING` kind incident appears on dashboard
- Event `detail["label"]` contains **"Resource Hog"** (not "Cryptominer")
- Severity band: **Medium**
- **No pop-up window** appears
- Event details show process name, PID, CPU percentage

**Pass Criteria:** Incident logged with correct label, no alert window.

---

### M5 — Correlated Attack (Critical Alert)

**Procedure:**
1. CyberShield running on Machine A
2. Within a 30-second window:
   a. From Machine B, start a port scan: `nmap -sS <Machine_A_IP>`
   b. On Machine A, rename a harmless binary to `mimikatz.exe` and run it
3. Observe CyberShield on Machine A

**Expected:**
- Both `PORT_SCAN` and `MALICIOUS_PROC` incidents appear on dashboard
- Incidents are **correlated** (linked by time proximity)
- Severity band: **Critical**
- **Alert window appears** with:
  - Title: "Critical Threat Detected"
  - List of correlated events (PORT_SCAN, MALICIOUS_PROC)
  - Action buttons: Block, Kill, Ignore, Always Allow, Details
- Native notification also fires (system tray notification)

**Pass Criteria:** Alert window appears, shows both events, provides action buttons.

---

### M6 — Confirm Kill Test Process (Real Action Test)

**⚠️ WARNING:** This test executes real process termination. **Use a spare PC or VM only.**

**Procedure:**
1. **First, verify dry-run safety (see Pre-Test section above)**
2. On a spare VM, start CyberShield with **dry-run disabled**:
   ```
   python engine_main.py --no-dry-run --i-understand-risks
   ```
3. Trigger a detection (e.g., run `mimikatz.exe` renamed binary, or use simulator)
4. In the tray, enable **Enable-real-actions** (admin-only toggle)
5. When an alert window appears, click **Kill Process**
6. Verify the test process is terminated (check Task Manager / Activity Monitor)
7. Check the incident log in the database for action execution record

**Expected (dry-run mode):**
- Clicking **Kill Process** shows dialog: **"Dry run — no change was made"**
- Process remains running

**Expected (real-action mode):**
- Process is terminated immediately
- Incident log shows `action_taken="kill_process"`, `confirmed=True`
- Dashboard shows action status

**Pass Criteria:** Dry-run shows warning and does nothing; real-action mode terminates process and logs action.

---

### M7 — Block and Unblock IP

**⚠️ WARNING:** This test modifies firewall rules. **Use a spare PC or VM only.**

**Procedure:**
1. On a spare VM, start CyberShield with **dry-run disabled** and enable **Enable-real-actions** in tray
2. Trigger a network-based detection (e.g., port scan from Machine B)
3. When alert appears, click **Block IP**
4. Verify firewall rule is added:
   - Windows: `netsh advfirewall firewall show rule name=all | findstr <IP>`
   - macOS: `sudo pfctl -sr | grep <IP>` (if pf is loaded)
5. Attempt to ping or connect to the blocked IP from the protected machine — connection should fail
6. In the dashboard, click **Unblock IP** for that incident
7. Verify firewall rule is removed (re-run step 4 command)
8. Verify connection is restored

**Expected (dry-run mode):**
- Clicking **Block IP** shows: **"Would block IP <IP> (dry run)"**
- No firewall rule added

**Expected (real-action mode):**
- Firewall rule added immediately
- Traffic blocked
- Unblock removes rule
- Dashboard shows action status

**Pass Criteria:** Dry-run shows warning; real-action mode adds/removes firewall rule and logs action.

---

### M8 — Reboot Persistence

**Procedure:**
1. Install CyberShield using the installer (`install.bat` on Windows, `install.command` on macOS)
2. Verify engine and tray are running (check Task Manager / Activity Monitor, system tray)
3. Reboot the system
4. After reboot, verify:
   - Engine is running (Scheduled Task / LaunchDaemon started it)
   - Tray app is running (startup registry entry / LaunchAgent started it)
   - Dashboard is accessible at `http://127.0.0.1:5000`

**Expected:**
- Engine and tray auto-start on boot
- No manual intervention required

**Pass Criteria:** Both components running after reboot.

---

### M9 — Uninstall Clean-Up

**Procedure:**
1. Run the uninstaller (`uninstall.bat` on Windows, `uninstall.command` on macOS)
2. When prompted about data directory, choose **No** (preserve database)
3. After uninstall, verify:
   - Windows: Scheduled Task removed (`schtasks /Query /TN CyberShieldEngine` returns error)
   - macOS: LaunchDaemon removed (`sudo launchctl list | grep cybershield` returns nothing)
   - Tray app removed from startup (registry / LaunchAgent removed)
   - Firewall rules removed (no rules named "CyberShield")
   - Shortcuts removed (if any were created)
   - Database directory **still exists** at `%PROGRAMDATA%\CyberShield` (Windows) or `/Library/Application Support/CyberShield` (macOS)

**Expected:**
- All system integration removed (no auto-start, no firewall rules)
- Database preserved (can be manually deleted later)

**Pass Criteria:** Clean system state, database directory preserved.

---

### M10 — False Positive Check (30-Minute Normal Use)

**Procedure:**
1. Start CyberShield in default mode (dry-run enabled)
2. Perform normal activities for 30 minutes:
   - Web browsing (news sites, social media, video streaming)
   - File download (PDF, ZIP, installer)
   - Video call (Zoom, Teams, Google Meet)
   - Email client usage
   - Office applications (Word, Excel, text editor)
3. After 30 minutes, check the dashboard for incidents

**Expected:**
- **Zero false-positive alerts** (no alert windows)
- Dashboard may show low-band events (e.g., benign network activity logged), but nothing at Critical band
- No legitimate processes flagged as malicious

**Pass Criteria:** No alert windows, no Critical incidents for benign activities.

---

## Platform-Specific Notes

### macOS-Only Tests

The following tests require a macOS system:

- **M7 (Block IP — macOS pf backend):** Firewall blocking on macOS uses `pf` (Packet Filter). Ensure System Integrity Protection (SIP) is properly configured. If pf is not loaded, the test will show a warning and fall back to dry-run behavior.
- **M8 (LaunchDaemon persistence):** Verify `/Library/LaunchDaemons/com.cybershield.engine.plist` is loaded with `sudo launchctl list | grep cybershield`.
- **Trusted paths (background validation):** macOS uses `/Applications`, `/usr/bin`, `/usr/sbin`, `/System`, `/Library` as trusted prefixes. Processes from these paths should not trigger alerts unless they exhibit extreme anomalies.

### Windows-Only Tests

- **M7 (Block IP — Windows Firewall):** Uses `netsh advfirewall` commands. Requires Administrator privileges.
- **M8 (Scheduled Task persistence):** Verify with `schtasks /Query /TN CyberShieldEngine`.
- **Trusted paths (background validation):** Windows uses `C:\Windows\System32`, `C:\Program Files`, `C:\Program Files (x86)` as trusted prefixes.

---

## Sign-Off

After completing all tests, fill in the results:

| Tester Name | Date | Overall Result | Signature |
|-------------|------|----------------|-----------|
| | | ☐ All Pass ☐ Failures (see notes) | |

**Notes / Failures:**

(Record any test failures, blockers, or deviations here)

---

**Last updated:** December 22, 2026
