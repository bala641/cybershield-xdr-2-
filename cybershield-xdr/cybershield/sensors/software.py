"""Resolve a process or service to (vendor, product, version) for CPE matching.

psutil cannot read a program's version, so we combine three sources:
  1. an optional user inventory file (data/software_inventory.json), the most
     reliable source: {"httpd": {"vendor": "apache", "product": "http_server", "version": "2.4.49"}}
  2. a version regex over the executable path / command line (e.g. nginx-1.18.0)
  3. a small alias table mapping process names to vendor/product.
If the version cannot be determined the software is NOT matched, because a
CVE lookup without a version would produce misleading matches.
"""
from __future__ import annotations
import json
import os
import re
import difflib
from ..models import Software

ALIASES = {
    "httpd": ("apache", "http_server"), "apache2": ("apache", "http_server"),
    "nginx": ("nginx", "nginx"), "sshd": ("openbsd", "openssh"),
    "mysqld": ("oracle", "mysql"), "postgres": ("postgresql", "postgresql"),
    "redis-server": ("redis", "redis"), "mongod": ("mongodb", "mongodb"),
    "python": ("python", "python"), "python3": ("python", "python"),
    "node": ("nodejs", "node.js"), "php-fpm": ("php", "php"),
    "tomcat": ("apache", "tomcat"), "vsftpd": ("beasts", "vsftpd"),
}
VERSION_RE = re.compile(r"(\d+\.\d+(?:\.\d+){0,2}(?:p\d+)?)")


class SoftwareResolver:
    def __init__(self, inventory_path: str | None = None, inventory: dict | None = None):
        self.inventory: dict = {}
        if inventory:
            self.inventory = {k.lower(): v for k, v in inventory.items()}
        elif inventory_path and os.path.exists(inventory_path):
            try:
                with open(inventory_path, encoding="utf-8") as fh:
                    self.inventory = {k.lower(): v for k, v in json.load(fh).items()
                                      if not k.startswith("_")}
            except (OSError, ValueError):
                self.inventory = {}

    @staticmethod
    def normalize(name: str) -> str:
        n = os.path.basename(name or "").lower().strip()
        return n[:-4] if n.endswith(".exe") else n

    def resolve(self, name: str, exe: str = "", cmdline: str = "") -> Software | None:
        n = self.normalize(name)
        inv = self.inventory.get(n)
        if inv and inv.get("version"):
            return Software(inv["vendor"], inv["product"], inv["version"])
        vp = self._match_alias(n)
        if not vp:
            return None
        m = VERSION_RE.search(f"{exe} {cmdline}")
        return Software(vp[0], vp[1], m.group(1)) if m else None

    @staticmethod
    def _match_alias(n: str):
        if n in ALIASES:
            return ALIASES[n]
        close = difflib.get_close_matches(n, ALIASES.keys(), n=1, cutoff=0.9)
        return ALIASES[close[0]] if close else None
