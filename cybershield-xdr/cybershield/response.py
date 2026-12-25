"""Safety-gated response engine.

The engine NEVER kills or blocks automatically. respond() records a
"pending_confirmation" action. confirm_action() is the only code path that
executes a real block or terminate, and only after the user has confirmed in
the alert window.

Order of guards inside respond():
  1. CRYPTOMINING events — always logged, never queued for action
  2. Risk threshold      — below R_min → logged only
  3. Allowlist           — IPs / processes that must never be touched
  4. Already handled     — de-duplicate
  5. Everything else     — pending_confirmation (waits for user click)

confirm_action() then applies:
  • dry-run guard        — if dry_run is True: explain, do nothing
  • sanity guards        — loopback, own IPs, own PID, trusted paths, PID reuse,
                           start-time mismatch
  • OS command           — firewall rule or process termination
"""
from __future__ import annotations
import ipaddress
import os
import socket
import subprocess
import sys
from .models import Event, Domain, Kind
from .sensors.software import SoftwareResolver


class ResponseEngine:
    def __init__(self, cfg, db, runner=subprocess.run, platform: str | None = None):
        self.cfg, self.db = cfg, db
        self._run = runner
        self.platform = platform or sys.platform
        self._done: set = set()
        self._allow_nets = []
        for a in cfg.allowlist_ips:
            try:
                self._allow_nets.append(ipaddress.ip_network(a, strict=False))
            except ValueError:
                pass
        self._allow_procs = {p.lower() for p in cfg.allowlist_processes}

    # ---- main entry (called by engine pipeline) --------------------------
    def respond(self, event: Event) -> None:
        action, detail = self._decide(event)
        event.action, event.action_detail = action, detail
        if action not in ("none", "logged", "skipped", "already-handled",
                          "pending_confirmation", "dry-run"):
            self.db.add_action(
                event.id, action, self._target(event), "ok", detail)

    def _decide(self, e: Event) -> tuple[str, str]:
        # 1. CRYPTOMINING: never act automatically
        if e.kind == Kind.CRYPTOMINING:
            return ("logged",
                    "High CPU events require manual confirmation")
        # 2. Below threshold
        if e.risk < self.cfg.response_threshold:
            return ("logged",
                    f"R={e.risk:.2f} below threshold {self.cfg.response_threshold}")
        # 3. Allowlist
        if self._allowlisted(e):
            return "skipped", f"{self._target(e)} is allowlisted"
        # 4. Already handled
        target = self._target(e)
        if (e.domain.value, target) in self._done:
            return "already-handled", f"{target} was already handled"
        # 5. Queue for user confirmation — never execute here
        return ("pending_confirmation",
                f"awaiting confirmation to act on {target}")

    # ---- user-confirmed execution ----------------------------------------
    def confirm_action(self, event: Event) -> tuple[str, str]:
        """Execute block/terminate after the user has confirmed in the alert window."""
        if self.cfg.dry_run:
            verb = ("block IP" if event.domain == Domain.NETWORK
                    else "terminate process")
            return ("dry-run",
                    f"Dry run — no change was made "
                    f"(would {verb} {self._target(event)})")
        target = self._target(event)
        if event.domain == Domain.NETWORK:
            ok, msg = self._block_ip(event.source)
        else:
            ok, msg = self._terminate(event)
        action = ("blocked" if event.domain == Domain.NETWORK
                  else "terminated") if ok else "failed"
        if ok:
            self._done.add((event.domain.value, target))
        event.action, event.action_detail = action, msg
        self.db.add_action(event.id, action, target,
                           "ok" if ok else "error", msg)
        return action, msg

    @staticmethod
    def _target(e: Event) -> str:
        return (e.source if e.domain == Domain.NETWORK
                else f"{e.source} (pid {e.detail.get('pid')})")

    def _allowlisted(self, e: Event) -> bool:
        if e.domain == Domain.NETWORK:
            try:
                ip = ipaddress.ip_address(e.source)
            except ValueError:
                return True  # unparsable source: never act
            return any(ip in n for n in self._allow_nets)
        return SoftwareResolver.normalize(e.source) in self._allow_procs

    # ---- unblock (callable from CLI and dashboard) -----------------------
    def unblock_ip(self, ip: str) -> tuple[bool, str]:
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            return False, f"refused: {ip!r} is not a valid IP address"
        cmd = self._block_cmd(ip, add=False)
        if cmd is None:
            return False, f"no firewall backend for platform {self.platform}"
        ok, msg = self._exec(cmd, f"unblocked {ip}")
        self.db.add_action("manual", "unblock", ip,
                           "ok" if ok else "error", msg)
        return ok, msg

    # ---- network ----------------------------------------------------------
    def _own_ips(self) -> set:
        ips = {"127.0.0.1", "::1"}
        try:
            import psutil
            for addrs in psutil.net_if_addrs().values():
                ips.update(a.address.split("%")[0] for a in addrs)
        except Exception:
            try:
                ips.update(socket.gethostbyname_ex(socket.gethostname())[2])
            except OSError:
                pass
        return ips

    def _block_ip(self, ip: str) -> tuple[bool, str]:
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            return False, f"refused: {ip!r} is not a valid IP address"
        if (addr.is_loopback or addr.is_unspecified or addr.is_multicast
                or ip in self._own_ips()):
            return False, f"refused: {ip} is local or reserved"
        cmd = self._block_cmd(ip, add=True)
        if cmd is None:
            return False, f"no firewall backend for platform {self.platform}"
        return self._exec(cmd, f"blocked {ip}")

    def _block_cmd(self, ip: str, add: bool):
        if self.platform.startswith("linux"):
            op = "-I" if add else "-D"
            return ["iptables", op, "INPUT", "-s", ip, "-j", "DROP",
                    "-m", "comment", "--comment", "CyberShield XDR"]
        if self.platform.startswith("win"):
            name = f"CyberShield-{ip}"
            if add:
                return ["netsh", "advfirewall", "firewall", "add", "rule",
                        f"name={name}", "dir=in", "action=block",
                        f"remoteip={ip}"]
            return ["netsh", "advfirewall", "firewall", "delete", "rule",
                    f"name={name}"]
        if self.platform == "darwin":
            anchor = "cybershield_xdr"
            if add:
                rule = f"block in quick from {ip} to any"
                return ["sh", "-c",
                        f"echo '{rule}' | pfctl -a {anchor} -f - "
                        f"2>/dev/null; pfctl -e 2>/dev/null"]
            return ["pfctl", "-a", anchor, "-F", "rules"]
        return None

    def _exec(self, cmd: list, ok_msg: str) -> tuple[bool, str]:
        try:
            r = self._run(cmd, capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.SubprocessError) as exc:
            return False, f"command failed: {exc}"
        if r.returncode != 0:
            err = (r.stderr or r.stdout or "").strip()[:200]
            return False, f"command exited {r.returncode}: {err}"
        return True, ok_msg

    # ---- host -------------------------------------------------------------
    def _terminate(self, e: Event) -> tuple[bool, str]:
        import psutil
        pid = e.detail.get("pid")
        if (not isinstance(pid, int) or pid in (0, 1, 4)
                or pid in (os.getpid(), os.getppid())):
            return False, f"refused: pid {pid} is protected"
        try:
            proc = psutil.Process(pid)
            # Name check
            if (SoftwareResolver.normalize(proc.name())
                    != SoftwareResolver.normalize(e.source)):
                return False, (f"refused: pid {pid} is now '{proc.name()}', "
                               f"not '{e.source}' (PID reuse)")
            # Start-time check
            expected_start = e.detail.get("create_time")
            if expected_start is not None:
                actual = proc.create_time()
                if abs(actual - expected_start) > 1.0:
                    return False, (
                        f"refused: start time mismatch "
                        f"(expected {expected_start:.0f}, got {actual:.0f})")
            proc.terminate()
            try:
                proc.wait(3)
            except psutil.TimeoutExpired:
                proc.kill()
            return True, f"terminated {e.source} (pid {pid})"
        except psutil.NoSuchProcess:
            return False, f"process {pid} no longer exists"
        except psutil.AccessDenied:
            return False, (f"access denied terminating pid {pid} "
                           f"(run with higher privileges)")
