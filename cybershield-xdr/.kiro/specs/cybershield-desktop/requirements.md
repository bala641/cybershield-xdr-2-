# CyberShield Desktop — Requirements

Spec name: `cybershield-desktop`  
Base: existing Python project in `cybershield-xdr/` (43 passing tests must stay green).  
Target platforms: Windows 10/11 (primary, tested), macOS 12+ (implemented, **untested on a Mac**).

---

## How to read this document

Each requirement is written in EARS (Easy Approach to Requirements Syntax):

| Keyword | Pattern |
|---------|---------|
| Ubiquitous | The system shall … |
| Event-driven | WHEN \<trigger\> the system shall … |
| Unwanted behaviour | IF \<condition\> the system shall … |
| State-driven | WHILE \<state\> the system shall … |
| Optional feature | WHERE \<feature included\> the system shall … |

Acceptance criteria follow immediately after each requirement.

---

## 1. Detection — keep existing behaviour

### REQ-DET-01 Network window
The system shall evaluate inbound network traffic in a 10-second sliding window per source IP.

**Accept:** Unit test feeds packets spread over 9 s and over 11 s to `NetworkDetector`; only the 9 s window exceeds the threshold.

### REQ-DET-02 Port-scan detection
WHEN more than 15 unique destination ports are observed from a single source IP within the 10-second window, the system shall emit a `PORT_SCAN` event.

**Accept:** Existing `test_port_scan_detected` passes. A source sending exactly 15 unique ports produces no event.

### REQ-DET-03 Flood detection — per-source
WHEN a single source IP sends more than 1 000 packets per second within the window, the system shall emit a `DDOS` event.

**Accept:** Existing `test_flood_detected_and_deduplicated` passes.

### REQ-DET-04 Flood detection — host-level
WHEN total inbound packets from all sources exceeds 5 000 packets per second, the system shall emit a `DDOS` event.

**Accept:** Unit test injects packets from five distinct IPs each at 200 pps and asserts a `DDOS` event fires.

### REQ-DET-05 Host polling interval
The system shall sample running processes every 2 seconds.

**Accept:** `LiveSystemSensor` sleep interval is `cfg.poll_interval_s` (2.0 s default); config test asserts the default.

### REQ-DET-06 Malicious-process detection
WHEN a running process name matches any name in `cfg.malware_names`, the system shall emit a `MALICIOUS_PROC` event.

**Accept:** Existing `test_malicious_process_and_allowlist` passes.

### REQ-DET-07 High-CPU detection
WHEN a process's CPU usage exceeds 80 % for a 3-sample moving average sustained over 3 consecutive samples, the system shall emit a `CRYPTOMINING` event. The event's `detail` dict shall carry `"label": "High CPU (possible cryptomining)"`. The `kind` field value remains `"CRYPTOMINING"` for database and API compatibility.

**Accept:** Existing `test_sustained_cpu_detected` passes unchanged (kind is still `Kind.CRYPTOMINING`). `test_cpu_requires_sustained_load` passes. A new assertion checks `detail["label"] == "High CPU (possible cryptomining)"`.

### REQ-DET-08 Correlation window
WHEN a network event and a host event occur within 30 seconds of each other, the system shall escalate both events to level `Critical` and link them by ID.

**Accept:** Existing `test_cross_domain_pair_is_critical_and_linked` and `test_outside_tau_stays_medium` pass.

---

## 2. Detection — fixes

### REQ-FIX-01 Exclude established-connection replies from port-scan detection
WHEN a packet arrives whose full 5-tuple (protocol, source IP, source port, destination IP, destination port) matches a connection this computer initiated — for TCP, UDP, DNS (UDP to port 53), QUIC (UDP to port 443), and video-call media streams — the system shall not count it toward the port-scan threshold. Source port alone shall never be used as the matching criterion.

**Rationale:** 20 DNS replies from a router to different local ephemeral ports currently raise `PORT_SCAN`.

**Accept:**  
(a) Unit test: inject 20 synthetic DNS reply packets (src\_ip=`192.168.1.1`, src\_port=53, dst\_port varies); prior outbound DNS queries recorded with matching 5-tuples; assert no `PORT_SCAN` event.  
(b) Unit test: inject 20 packets with src\_port=53 but **no** prior outbound record; assert `PORT_SCAN` fires (source port alone does not suppress).  
(c) Unit test: inject 20 SYN packets with no outbound record; assert `PORT_SCAN` fires.

### REQ-FIX-02 Exclude established-connection replies from flood detection
WHEN a packet is classified as an established-connection reply per REQ-FIX-01, the system shall not count it toward either flood threshold.

**Rationale:** A normal download at 1 500 packets/s currently raises `DDOS`.

**Accept:**  
(a) Unit test: record outbound connections, then inject 15 000 matching reply packets within the window; assert no `DDOS` event.  
(b) Unit test: inject 15 000 unsolicited inbound packets with no outbound record; assert `DDOS` fires.

### REQ-FIX-03 macOS firewall backend
WHERE the host platform is macOS, the system shall block IPs by inserting a rule into a CyberShield-owned `pf` anchor (`cybershield_xdr`), and shall remove the rule on unblock.

**Accept:**  
(a) Unit test with `platform="darwin"`: `_block_cmd` returns a command list that includes `pfctl` and the anchor name `cybershield_xdr`.  
(b) Unit test: unblock returns a command that removes the rule from the same anchor.  
(c) Existing `test_block_command_linux_and_windows` still passes.

### REQ-FIX-04 macOS trusted paths for the CPU rule
The system shall skip the high-CPU rule for processes whose executable path starts with `/usr/libexec/`, `/usr/sbin/`, `/usr/bin/`, `/System/`, or `/Library/Apple/`. It shall **not** skip all of `/Applications/`.

**Accept:**  
(a) Unit test: a process at `/System/Library/CoreServices/launchd` sustaining >80% CPU does not produce a `CRYPTOMINING` event.  
(b) Unit test: a process at `/Applications/VideoEncoder.app/Contents/MacOS/ve` sustaining >80% CPU for the required samples does produce a `CRYPTOMINING` event.  
(c) Existing Windows trusted-path tests still pass.

### REQ-FIX-05 Allowlist by name and path for all system process names
IF a process name appears on the allowlist, the system shall also verify that the executable path starts with a trusted system prefix before suppressing the alert. This check applies to every allowlisted process name, not only names that could be impersonated.

**Accept:**  
(a) Unit test: a process named `svchost.exe` running from `C:\Windows\System32\svchost.exe` is not flagged for high CPU.  
(b) Unit test: a process named `svchost.exe` running from `C:\Users\Public\svchost.exe` at sustained high CPU is flagged (path is not trusted).  
(c) Unit test: a process named `python.exe` from `C:\Program Files\Python311\python.exe` (a trusted prefix) is not flagged.  
(d) Unit test: a process named `python.exe` from `C:\Users\Alice\AppData\Local\Temp\python.exe` at sustained high CPU is flagged.  
(e) Existing `test_malicious_process_and_allowlist` and `test_allowlist_ignores_spaces_in_names` still pass.

### REQ-FIX-06 Platform-independent and packaging-safe file paths
The system shall resolve file paths as follows:
- **Program binaries and venv**: `C:\Program Files\CyberShield\` (Windows) / `/Library/CyberShield/` (macOS).
- **Shared data** (database, config, software inventory, CVE data): `%PROGRAMDATA%\CyberShield\` (Windows) / `/Library/Application Support/CyberShield/` (macOS), with permissions restricted so standard users cannot write.
- **Logs**: a `logs/` subdirectory under the shared data folder.

Paths are resolved at runtime, not relative to the current working directory, so the app works identically when packaged and when run from source.

**Accept:**  
(a) Unit test: `AppPaths.data_dir()` returns a path under `%PROGRAMDATA%\CyberShield` on Windows and under `/Library/Application Support/CyberShield` on macOS, regardless of the working directory.  
(b) Unit test: the `cfg` fixture in tests overrides `db_path` to `tmp_path / "t.db"` and this override is respected (existing test infrastructure unchanged).

### REQ-FIX-07 Non-blocking CVE enrichment
WHEN a new event is submitted to the engine, the system shall persist and score the event immediately using whatever CVE data is already cached, then enrich the event with fresh CVE data in a background thread, and finally update the stored event and re-score it once enrichment completes.

**Accept:**  
(a) Unit test: mock the CVE lookup to block for 0.5 s; assert `db.get_event(id)` returns a scored record within 100 ms of `submit()`.  
(b) Unit test: after the background enrichment resolves, `db.get_event(id)` has `enrichment != "none"` and updated CVE fields.

### REQ-FIX-08 High-CPU label and no automatic action
Every `CRYPTOMINING` event shall carry `detail["label"] = "High CPU (possible cryptomining)"`. The response engine shall never automatically kill or block based on a `CRYPTOMINING` event alone, regardless of risk score or dry-run state.

**Accept:**  
(a) Unit test: a `CRYPTOMINING` event with `risk=1.0` and `dry_run=False` results in `action == "logged"` with detail noting "High CPU events require manual confirmation".  
(b) The always-allow path test (REQ-NB-09) covers the interactive case.

---

## 3. New behaviour

### REQ-NB-01 Live monitoring as default
The system shall start monitoring automatically at boot (without a console window or browser) using real packet capture and process inspection. It shall detect the active network adapter on startup and re-detect it when the adapter changes (e.g. Wi-Fi ↔ Ethernet, VPN connect/disconnect).

**Accept:**  
(a) After install, the privileged engine is registered as a Scheduled Task running as SYSTEM (Windows) or as a LaunchDaemon (macOS) and is shown as running.  
(b) **Manual check:** connect and disconnect a VPN; the dashboard chip shows "Live capture" throughout.

### REQ-NB-02 Privileged background engine
The system shall run the detection engine as a privileged background process:
- **Windows**: a Task Scheduler entry with SYSTEM account, `Run whether user is logged on or not`, trigger `At startup`.
- **macOS**: a LaunchDaemon owned by root at `/Library/LaunchDaemons/com.cybershield.engine.plist`.

**Accept:**  
(a) Post-install: task/daemon is present and running (Windows: `schtasks /Query /TN CyberShieldEngine`; macOS: `launchctl list | grep cybershield`).  
(b) After reboot: task/daemon restarts automatically without user action.  
(c) Task/daemon runs without an interactive session and without a terminal window.

### REQ-NB-03 Per-user tray / menu-bar application
The system shall provide a per-user tray icon (Windows) or menu-bar icon (macOS) with menu items: **Status**, **Open Dashboard**, **Pause monitoring**, **Resume monitoring**, **Enable real actions** (admin only, toggles dry-run off for the engine session), **Quit**.

**Accept:**  
(a) The tray app starts on user login.  
(b) "Open Dashboard" opens a one-time authenticated login link in the default browser (REQ-SEC-02).  
(c) "Pause" / "Resume" send authenticated API calls to the engine and the icon changes to reflect the state.  
(d) "Enable real actions" is visible only when the tray app is running with admin/root rights; it sends an authenticated API call to the engine to disable dry-run for the current session.  
(e) The tray app communicates with the engine over localhost only, using the shared token (REQ-SEC-02).

### REQ-NB-04 Alert threshold — correlated or Critical
The system shall show a native OS notification **and** an alert window WHEN a new incident is correlated (network + host event within the correlation window) OR the risk band is Critical, **whichever comes first**. The alert shall fire at most once per incident.

**Accept:**  
(a) Unit test: a correlated pair triggers exactly one alert callback.  
(b) Unit test: a single uncorrelated Critical-band event triggers exactly one alert callback.  
(c) Unit test: an uncorrelated non-Critical event triggers no alert callback.  
(d) Unit test: re-scoring the same incident does not fire a second alert callback.

### REQ-NB-05 Single-event no pop-up rule
IF a detection event is uncorrelated and its band is not Critical, the system shall record it in the database and display it on the dashboard without showing a native notification or an alert window. This includes a `MALICIOUS_PROC` event that has not been corroborated and a lone `PORT_SCAN`, `DDOS`, or `CRYPTOMINING` event.

**Accept:**  
(a) Unit test: a `MALICIOUS_PROC` event with band Medium and no correlation does not invoke the alert callback.  
(b) Unit test: a `PORT_SCAN` event with band High (not Critical) and no correlation does not invoke the alert callback.  
(c) **Manual check:** a lone port scan, flood, or test process (M1–M3 from the manual checklist) appears on the dashboard but produces no pop-up.

### REQ-NB-06 Alert window content
WHEN an alert window is shown, it shall display: detection type, source IP or process name, PID (if host event), executable path (if host event), risk score, risk band, timestamp, and buttons: **Kill Process** (host only) / **Block IP** (network only), **Ignore**, **Always Allow** (host only), **Details**.

**Accept:**  
(a) Manual: all required fields are visible and non-empty for a network event.  
(b) Manual: all required fields are visible and non-empty for a host event.  
(c) The "Details" button opens the event detail view in the dashboard.

### REQ-NB-07 Confirmed action only — the engine never acts automatically
The engine shall **never** automatically kill a process or block an IP, even when dry-run is off and the risk score exceeds the response threshold. Every kill and block requires a confirmed click by the user in the alert window.

WHEN the user clicks **Kill Process** or **Block IP**, the system shall show a confirmation dialog before acting. WHILE `dry_run` is `True`, the confirmation dialog shall show "Dry run — no change was made" and shall not execute.

**Accept:**  
(a) Unit test: `ResponseEngine.respond` called directly on a high-risk event with `dry_run=False` results in `action == "pending_confirmation"` (not "blocked" or "terminated") — the engine queues the action but does not execute until `confirm_action(event_id)` is called.  
(b) Unit test: calling `confirm_action(event_id)` with `dry_run=False` executes the block/terminate.  
(c) Unit test: calling `confirm_action(event_id)` with `dry_run=True` returns "Dry run — no change was made" and does not execute.  
(d) Existing `test_dry_run_never_executes` passes.

### REQ-NB-08 Process-kill safety checks
BEFORE terminating a process, the system shall verify that the PID is still alive, the process name and executable path match the event, and the process start time matches the event record. The system shall refuse to kill PIDs 0, 1, 4, its own PID, its parent's PID, or any process whose executable path starts with a trusted system prefix.

**Accept:**  
(a) Unit test: stale PID (process exited) results in `action == "failed"` with reason "process no longer exists".  
(b) Unit test: PID reuse (name mismatch) results in `action == "failed"` with reason containing "PID reuse".  
(c) Unit test: start-time mismatch results in `action == "failed"` with reason "start time mismatch".  
(d) Existing `test_never_terminates_itself_or_parent` passes.

### REQ-NB-09 Always-Allow by path
WHEN the user clicks **Always Allow** for a process event, the system shall add the process's full executable path to a persistent path-based allowlist and not raise further alerts for that path.

**Accept:**  
(a) Unit test: after `always_allow_path("/usr/bin/ffmpeg")`, a subsequent `CRYPTOMINING` event from `/usr/bin/ffmpeg` does not trigger an alert callback.  
(b) Unit test: a different path (`/tmp/ffmpeg`) is not suppressed.  
(c) The allowlist entry survives an engine restart (persisted to the database).

### REQ-NB-10 Unblock IP
The system shall provide an **Unblock IP** action accessible from the dashboard and the response log, which removes the firewall rule added by CyberShield and logs the removal.

**Accept:**  
(a) `ResponseEngine.unblock_ip(ip)` removes the rule, logs the action, and returns `(True, message)`.  
(b) Calling `unblock_ip` for an IP that was not blocked returns a failure with an informative message rather than raising an exception.  
(c) Existing `--unblock` CLI path still works.

### REQ-NB-11 Sensor-status visibility
WHEN a sensor fails to start or stops during operation (e.g. Npcap missing, permission denied), the system shall display a prominent error on the dashboard and in the tray menu. The status chip shall never read "Live capture" or "Protected" if neither sensor is running.

**Accept:**  
(a) Unit test: mock `LiveNetworkSensor` to set `self.error = "Npcap not found"`; assert `/api/status` response includes that string in `sensor_errors`.  
(b) **Manual check:** remove Npcap and launch; the dashboard shows the sensor error clearly and no "Live capture" chip is shown.

---

## 4. Security

### REQ-SEC-01 Localhost-only dashboard
The dashboard Flask server shall bind exclusively to `127.0.0.1`. It shall never bind to `0.0.0.0` or any external interface.

**Accept:** Unit test: `create_app` and the launch path only pass `cfg.host = "127.0.0.1"` to `make_server`; a config with `host = "0.0.0.0"` is rejected at startup with an error message.

### REQ-SEC-02 Shared-secret authentication between components
The tray app, the dashboard browser client, and the engine shall authenticate using a per-install HMAC token. The token shall be stored in a file readable only by the SYSTEM account, the installing user, and members of the Administrators group (Windows: NTFS ACL; macOS: mode 0640, owner root, group admin). It shall never be written to log files. The tray app shall open the dashboard using a one-time login link containing a short-lived signed token so the browser does not need to know the master token.

**Accept:**  
(a) Unit test: a request to any state-changing API endpoint without the correct token receives HTTP 403.  
(b) The master token is not present in any log file.  
(c) The token is generated with `secrets.token_hex(32)` at install time.  
(d) Unit test: a one-time login link token is accepted exactly once; a second use of the same token returns HTTP 403.

### REQ-SEC-03 CSRF protection
Every state-changing API endpoint (simulate, respond, pause, unblock) shall require a valid CSRF token submitted in a request header or body, in addition to the shared-secret authentication.

**Accept:**  
(a) Unit test: a POST to `/api/respond` without a CSRF token receives HTTP 403.  
(b) Unit test: a POST with a valid CSRF token and correct auth succeeds.

### REQ-SEC-04 Privilege separation
Standard (non-admin) users shall not be able to modify the engine executable, its configuration, or its startup registration. The tray app shall run as the logged-in user; only the engine runs as SYSTEM / root.

**Accept:**  
(a) Post-install: the engine binary and config directory are owned by SYSTEM/root with no write permission for standard users (checked by `icacls` / `ls -l`).  
(b) **Manual check:** as a standard user, attempt to modify the engine config file; the OS denies it.

### REQ-SEC-05 No secrets in code
The system shall not contain API keys, passwords, tokens, or private credentials in any source file, config file committed to version control, or log output.

**Accept:** Grep of the repository for patterns `password\s*=`, `api_key\s*=`, `token\s*=` with literal string values finds no matches (environment variable references are allowed).

---

## 5. Installation

### REQ-INS-01 One-step installer — Windows
`install.bat` shall, when run with admin rights on Windows 10/11:
1. Display readable progress and errors; write a log to `%TEMP%\cybershield_install.log`.
2. Install Python 3.11+ via `winget` or the python.org installer if not present.
3. Download and launch the official Npcap installer from `https://npcap.com`; verify SHA-256 before running.
4. Install the engine binary to `C:\Program Files\CyberShield\`.
5. Create `%PROGRAMDATA%\CyberShield\` with ACL: SYSTEM (Full), Administrators (Full), Users (Read & Execute).
6. Install the venv under `%PROGRAMDATA%\CyberShield\venv`.
7. Install pinned dependencies from `requirements-pinned.txt`.
8. Build `CyberShieldEngine.exe` and `CyberShieldTray.exe` with PyInstaller.
9. Register a Scheduled Task named `CyberShieldEngine` (SYSTEM account, trigger At Startup, run hidden).
10. Generate the auth token and write it to `%PROGRAMDATA%\CyberShield\.token` with NTFS ACL: SYSTEM (Full), Administrators (Read), installing user (Read). No other users.
11. Start the task and verify both sensors report no errors within 30 seconds.
12. Create a desktop shortcut and a Start Menu entry for `CyberShieldTray.exe`.
13. Register `CyberShieldTray.exe` in `HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Run`.
14. Be safe to run twice (idempotent).

**Accept:**  
(a) `bash -n` (or `cmd /c "install.bat" /?`) exits without syntax errors.  
(b) Manual: run on a clean Windows VM; all steps complete; `schtasks /Query /TN CyberShieldEngine` shows the task.

### REQ-INS-02 One-step installer — macOS
`install.command` shall, when run on macOS 12+:
1. Display readable progress; write a log to `/tmp/cybershield_install.log`.
2. Install Python 3.11+ via Homebrew or the python.org package if not present.
3. Install the engine binary to `/Library/CyberShield/`.
4. Create `/Library/Application Support/CyberShield/` with owner root:admin, mode 0750.
5. Install the venv under `/Library/Application Support/CyberShield/venv`.
6. Install pinned dependencies.
7. Build `CyberShieldEngine` and `CyberShieldTray.app` with PyInstaller.
8. Write the auth token to `/Library/Application Support/CyberShield/.token` with owner root:admin, mode 0640.
9. Write and load `/Library/LaunchDaemons/com.cybershield.engine.plist`.
10. Install `CyberShieldTray.app` to `/Applications/`.
11. Write `~/Library/LaunchAgents/com.cybershield.tray.plist` for the per-user tray.
12. Verify both sensors report no errors within 30 seconds.
13. Be safe to run twice.

**Accept (untested on a Mac):**  
(a) `bash -n install.command` exits 0 (syntax check only).  
(b) All paths and `launchctl` commands use correct macOS conventions.

### REQ-INS-03 Uninstallers
`uninstall.bat` (Windows) and `uninstall.command` (macOS) shall remove: the scheduled task/daemon, all startup entries, all firewall rules added by CyberShield, the program binary directory, shortcuts, and the venv. They shall **not** remove the SQLite database or the shared data directory unless the user explicitly confirms.

**Accept:**  
(a) Post-uninstall: `schtasks /Query /TN CyberShieldEngine` returns "not found" (Windows).  
(b) Post-uninstall: no CyberShield firewall rules remain.  
(c) Post-uninstall: database file still exists unless the user confirmed deletion.

### REQ-INS-04 Pinned dependencies
A `requirements-pinned.txt` file shall contain exact versions for all runtime dependencies (Flask, psutil, requests, scapy, pystray or rumps, pyinstaller, and any new additions). Development-only packages (pytest) shall be in a separate `requirements-dev.txt`.

**Accept:** `pip install -r requirements-pinned.txt` in a clean venv completes without resolver conflicts.

---

## 6. Demo mode

### REQ-DEMO-01 Separate Demo mode
Simulation scenarios shall be available only when the engine is started with an explicit `--demo` flag. The dashboard shall show the "Run a scenario" panel only in Demo mode.

**Accept:**  
(a) Existing `test_simulation_endpoint_forbidden_in_live_mode` passes.  
(b) Unit test: start engine without `--demo`; `/api/status` returns `scenarios: {}`.  
(c) Unit test: start engine with `--demo`; `/api/status` returns all five scenario names.

---

## 7. Paper corrections

### REQ-PAPER-01 Paper corrections document
The system shall include `docs/paper_corrections.md` listing every result, figure, table, or quantitative claim in the accompanying paper that the codebase and its tests do not reproduce, with the paper section reference and a neutral "to be measured" replacement text.

**Accept:**  
(a) `docs/paper_corrections.md` exists and is non-empty.  
(b) It references at least: the public-dataset test results, the confusion matrix, the 30-run averages, the latency figures, and the 80-entry software inventory claim.  
(c) It contains no invented numbers.

---

## 8. Acceptance test plan

### REQ-TEST-01 Automated regression suite
All items in sections 1–3 shall have automated pytest tests. The full suite shall pass with `pytest --tb=short -q` on Windows (CI) and shall not require a network connection, Npcap, or admin rights to run.

**Accept:** `pytest` exits 0 with ≥ 43 tests collected (prior baseline) and no new failures.

### REQ-TEST-02 Manual checklist — Windows and macOS
The following manual tests shall be documented in `docs/manual_test_checklist.md` and carried out before any release:

| # | Test | Expected |
|---|------|----------|
| M1 | Port scan from a second machine (nmap) | `PORT_SCAN` appears on dashboard; **no pop-up** (not Critical, not correlated) |
| M2 | Packet flood from a second machine | `DDOS` appears on dashboard; **no pop-up** (not Critical, not correlated) |
| M3 | Rename a harmless binary to `mimikatz.exe` and run it | `MALICIOUS_PROC` on dashboard; **no pop-up** (not correlated) |
| M4 | CPU-load process (stress/prime95) for >30 s | `CRYPTOMINING` event in dashboard with label; no pop-up |
| M5 | Correlated attack (scan + malicious proc within 30 s) | Single alert window showing correlated incident |
| M6 | Confirm kill of a test process (dry-run off, spare VM) | Process terminated; log entry; "would kill" in dry-run |
| M7 | Block and unblock an IP | Rule added; traffic blocked; unblock removes rule |
| M8 | Reboot | Engine and tray restart automatically |
| M9 | Uninstall | No task, no rules, no shortcuts remain; database kept |
| M10 | 30-minute normal use (browsing, download, video call) | Zero alerts |

**Accept:** Each row is recorded with a pass/fail and tester initials in the checklist document.

### REQ-TEST-03 Dry-run safety guarantee
WHILE `dry_run` is `True`, the system shall display "would block" or "would terminate" for every action that would otherwise execute, and shall make no changes to the firewall or the process table.

**Accept:**  
(a) Existing `test_dry_run_never_executes` passes.  
(b) Manual: with dry-run on, click **Kill Process** in the alert window; dialog says "Dry run — no change was made"; process still running.

---

## Deviations from the paper found in the code

| Paper claim | Code reality |
|-------------|-------------|
| Dashboard requires no authentication | Correct per existing code; REQ-SEC-02 adds auth as a new requirement |
| Firewall support: Windows + Linux only | Code returns `None` for macOS; REQ-FIX-03 adds `pf` support |
| Allowlist is name-only | REQ-FIX-05 adds path checking for all allowlisted names |
| Paths are relative to CWD | REQ-FIX-06 moves paths to protected application-data folders |
| CVE lookup is synchronous | REQ-FIX-07 makes it asynchronous |
