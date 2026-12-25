"""Safety-gated response engine (Algorithm 6).

Order of checks, each of which can stop the action:
  1. risk threshold      R >= R_min, otherwise log only
  2. allowlist           IPs / processes that must never be touched
  3. dry-run             log what WOULD happen (the default)
  4. sanity guards       never own PID / parent / loopback / own IPs; PID reuse check
Only then is a firewall rule added or a process terminated. Commands are built
as argument lists (no shell), and the target IP is validated first.
"""
from __future__ import annotations
import ipaddress
import os
import socket
import subprocess
import sys
from .models import Event, Domain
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

    # ---- main entry ------------------------------------------------------
    def respond(self, event: Event) -> None:
        action, detail = self._decide(event)
        event.action, event.action_detail = action, detail
        if action not in ("none",):
            target = self._target(event)
            self.db.add_action(event.id, action, target, "ok" if action != "failed" else "error", detail)

    def _decide(self, e: Event) -> tuple[str, str]:
        if e.risk < self.cfg.response_threshold:
            return "logged", f"R={e.risk:.2f} below threshold {self.cfg.response_threshold}"
        target = self._target(e)
        if self._allowlisted(e):
            return "skipped", f"{target} is allowlisted"
        verb = "block IP" if e.domain == Domain.NETWORK else "terminate process"
        if self.cfg.dry_run:
            return "dry-run", f"would {verb} {target}"
        key = (e.domain.value, target)
        if key in self._done:
            return "already-handled", f"{target} was already handled"
        ok, msg = (self._block_ip(e.source) if e.domain == Domain.NETWORK else self._terminate(e))
        if ok:
            self._done.add(key)
            return ("blocked" if e.domain == Domain.NETWORK else "terminated"), msg
        return "failed", msg

    @staticmethod
    def _target(e: Event) -> str:
        return e.source if e.domain == Domain.NETWORK else f"{e.source} (pid {e.detail.get('pid')})"

    def _allowlisted(self, e: Event) -> bool:
        if e.domain == Domain.NETWORK:
            try:
                ip = ipaddress.ip_address(e.source)
            except ValueError:
                return True                      # unparsable source: never act
            return any(ip in n for n in self._allow_nets)
        return SoftwareResolver.normalize(e.source) in self._allow_procs

    # ---- network ---------------------------------------------------------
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
        if addr.is_loopback or addr.is_unspecified or addr.is_multicast or ip in self._own_ips():
            return False, f"refused: {ip} is local or reserved"
        cmd = self._block_cmd(ip, add=True)
        if cmd is None:
            return False, f"no firewall backend for platform {self.platform}"
        return self._exec(cmd, f"blocked {ip}")

    def unblock_ip(self, ip: str) -> tuple[bool, str]:
        ipaddress.ip_address(ip)                 # raises ValueError if invalid
        cmd = self._block_cmd(ip, add=False)
        if cmd is None:
            return False, f"no firewall backend for platform {self.platform}"
        ok, msg = self._exec(cmd, f"unblocked {ip}")
        self.db.add_action("manual", "unblock", ip, "ok" if ok else "error", msg)
        return ok, msg

    def _block_cmd(self, ip: str, add: bool):
        if self.platform.startswith("linux"):
            op = "-I" if add else "-D"
            return ["iptables", op, "INPUT", "-s", ip, "-j", "DROP",
                    "-m", "comment", "--comment", "CyberShield XDR"]
        if self.platform.startswith("win"):
            name = f"CyberShield-{ip}"
            if add:
                return ["netsh", "advfirewall", "firewall", "add", "rule", f"name={name}",
                        "dir=in", "action=block", f"remoteip={ip}"]
            return ["netsh", "advfirewall", "firewall", "delete", "rule", f"name={name}"]
        return None

    def _exec(self, cmd: list, ok_msg: str) -> tuple[bool, str]:
        try:
            r = self._run(cmd, capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.SubprocessError) as exc:
            return False, f"command failed: {exc}"
        if r.returncode != 0:
            return False, f"command exited {r.returncode}: {(r.stderr or r.stdout or '').strip()[:200]}"
        return True, ok_msg

    # ---- host ------------------------------------------------------------
    def _terminate(self, e: Event) -> tuple[bool, str]:
        import psutil
        pid = e.detail.get("pid")
        if not isinstance(pid, int) or pid in (0, 1, 4) or pid in (os.getpid(), os.getppid()):
            return False, f"refused: pid {pid} is protected"
        try:
            proc = psutil.Process(pid)
            if SoftwareResolver.normalize(proc.name()) != SoftwareResolver.normalize(e.source):
                return False, f"refused: pid {pid} is now '{proc.name()}', not '{e.source}' (PID reuse)"
            proc.terminate()
            try:
                proc.wait(3)
            except psutil.TimeoutExpired:
                proc.kill()
            return True, f"terminated {e.source} (pid {pid})"
        except psutil.NoSuchProcess:
            return False, f"process {pid} no longer exists"
        except psutil.AccessDenied:
            return False, f"access denied terminating pid {pid} (run with higher privileges)"
